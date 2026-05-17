"""Task execution pipeline - orchestrates the full AI task flow."""

from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from agents.orchestrator import OrchestratorAgent
from core.filesystem import FilesystemEngine
from core.puter_client import PuterAI
from core.workspace import WorkspaceManager
from diff.diff_engine import DiffEngine, DiffSet
from diff.patch_system import PatchStatus, PatchSystem
from utils.security import SecurityViolation, normalize_path
from utils.state_manager import TaskContext, TaskStatus, app_state

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Result of a pipeline execution."""

    task_id: str
    success: bool
    diff_set: DiffSet | None = None
    patch_id: str | None = None
    error: str | None = None
    duration: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


class TaskPipeline:
    """Executes the full task pipeline from user input to file write approval."""

    def __init__(
        self,
        puter_ai: PuterAI,
        workspace_manager: WorkspaceManager,
        filesystem: FilesystemEngine,
        patch_system: PatchSystem,
    ) -> None:
        self._puter_ai = puter_ai
        self._workspace = workspace_manager
        self._filesystem = filesystem
        self._patch_system = patch_system
        self._orchestrator = OrchestratorAgent(puter_ai)
        self._approval_callback: Callable[[str, DiffSet], bool] | None = None
        self._active_pipelines: dict[str, PipelineResult] = {}

    def set_approval_callback(self, callback: Callable[[str, DiffSet], bool]) -> None:
        """Set the callback for user approval of changes.

        Args:
            callback: Function that takes (task_description, diff_set) and returns bool.
        """
        self._approval_callback = callback

    async def execute_task(self, task_description: str) -> PipelineResult:
        """Execute the full task pipeline.

        Steps:
        1. Parse and validate task
        2. Read relevant files
        3. Run orchestrator (plan -> develop -> review)
        4. Generate diffs
        5. Create patch
        6. Request approval
        7. Apply or reject

        Args:
            task_description: User's task description.

        Returns:
            PipelineResult with execution outcome.
        """
        task_id = str(uuid.uuid4())[:8]
        start_time = time.time()

        context = TaskContext(
            task_id=task_id,
            user_input=task_description,
        )
        app_state.add_task(context)

        try:
            if not self._workspace.is_active:
                raise SecurityViolation("No workspace is open", "no_workspace")

            workspace_path = self._workspace.workspace_path or ""
            app_state.update_task_status(task_id, TaskStatus.PLANNING)

            file_list = []
            try:
                entries = self._filesystem.list_files(recursive=True)
                file_list = [e["path"] for e in entries if not e["is_directory"]]
            except Exception as exc:
                logger.warning("Failed to list files: %s", exc)

            file_contents = {}
            for path in file_list[:30]:
                try:
                    content = self._filesystem.read_file(path)
                    file_contents[path] = content
                except Exception:
                    continue

            context_data = {
                "workspace_path": workspace_path,
                "file_list": file_list,
                "file_contents": file_contents,
                "task_id": task_id,
            }

            app_state.update_task_status(task_id, TaskStatus.EXECUTING)

            orchestrator_result = await self._orchestrator.execute(task_description, context_data)

            if not orchestrator_result.success:
                app_state.update_task_status(task_id, TaskStatus.FAILED)
                return PipelineResult(
                    task_id=task_id,
                    success=False,
                    error=orchestrator_result.error or "Orchestrator failed",
                    duration=time.time() - start_time,
                )

            result_data = orchestrator_result.data or {}
            file_changes = result_data.get("file_changes", {})

            if not file_changes:
                app_state.update_task_status(task_id, TaskStatus.COMPLETED)
                return PipelineResult(
                    task_id=task_id,
                    success=True,
                    duration=time.time() - start_time,
                    metadata={"message": "No file changes needed"},
                )

            original_files = {path: file_contents.get(path, "") for path in file_changes}

            diff_set = DiffEngine.generate_diff_set(file_changes, original_files)

            app_state.update_task_status(task_id, TaskStatus.AWAITING_APPROVAL)

            patch_id = f"patch-{task_id}"
            patch = self._patch_system.create_patch(
                patch_id=patch_id,
                task_description=task_description,
                file_changes=file_changes,
                original_files=original_files,
            )

            if self._approval_callback:
                approved = self._approval_callback(task_description, diff_set)
                if not approved:
                    self._patch_system.reject_patch(patch_id, "User rejected changes")
                    app_state.update_task_status(task_id, TaskStatus.FAILED)
                    return PipelineResult(
                        task_id=task_id,
                        success=False,
                        diff_set=diff_set,
                        patch_id=patch_id,
                        error="Changes rejected by user",
                        duration=time.time() - start_time,
                    )

            self._patch_system.approve_patch(patch_id)

            def safe_write(path: str, content: str) -> bool:
                return self._filesystem.write_file(path, content)

            applied = self._patch_system.apply_patch(patch_id, write_fn=safe_write)

            if applied:
                app_state.update_task_status(task_id, TaskStatus.COMPLETED)
                result = PipelineResult(
                    task_id=task_id,
                    success=True,
                    diff_set=diff_set,
                    patch_id=patch_id,
                    duration=time.time() - start_time,
                )
            else:
                app_state.update_task_status(task_id, TaskStatus.FAILED)
                result = PipelineResult(
                    task_id=task_id,
                    success=False,
                    diff_set=diff_set,
                    patch_id=patch_id,
                    error="Failed to apply patch",
                    duration=time.time() - start_time,
                )

            self._active_pipelines[task_id] = result
            return result

        except Exception as exc:
            logger.error("Pipeline execution failed: %s", exc)
            app_state.update_task_status(task_id, TaskStatus.FAILED)
            result = PipelineResult(
                task_id=task_id,
                success=False,
                error=str(exc),
                duration=time.time() - start_time,
            )
            self._active_pipelines[task_id] = result
            return result

    def approve_pending_patch(self, patch_id: str) -> bool:
        """Approve a pending patch from the UI."""
        return self._patch_system.approve_patch(patch_id)

    def reject_pending_patch(self, patch_id: str, reason: str = "") -> bool:
        """Reject a pending patch from the UI."""
        return self._patch_system.reject_patch(patch_id, reason)

    def apply_approved_patch(self, patch_id: str) -> bool:
        """Apply an approved patch."""
        def safe_write(path: str, content: str) -> bool:
            return self._filesystem.write_file(path, content)
        return self._patch_system.apply_patch(patch_id, write_fn=safe_write)

    def rollback_patch(self, patch_id: str) -> bool:
        """Rollback an applied patch."""
        return self._patch_system.rollback_patch(patch_id)

    def get_pending_patches(self) -> list:
        """Get all pending patches."""
        return self._patch_system.get_pending_patches()

    def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task."""
        self._orchestrator.cancel_all()
        app_state.update_task_status(task_id, TaskStatus.CANCELLED)
        return True
