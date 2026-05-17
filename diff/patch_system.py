"""Patch system with approval workflow and rollback support."""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from diff.diff_engine import DiffEngine, DiffSet, FileDiff
from utils.security import SecurityViolation, normalize_path

logger = logging.getLogger(__name__)


class PatchStatus(Enum):
    """Status of a patch in the approval workflow."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPLIED = "applied"
    ROLLED_BACK = "rolled_back"


@dataclass
class Patch:
    """Represents a set of file changes awaiting approval."""

    patch_id: str
    task_description: str
    diff_set: DiffSet
    file_changes: dict[str, str]
    original_files: dict[str, str]
    status: PatchStatus = PatchStatus.PENDING
    created_at: float = field(default_factory=time.time)
    applied_at: float | None = None
    rejected_reason: str = ""
    review_notes: str = ""


class PatchSystem:
    """Manages patch creation, approval, application, and rollback."""

    def __init__(self, workspace_path: str | None = None) -> None:
        self._workspace_path = workspace_path
        self._patches: dict[str, Patch] = {}
        self._rollback_data: dict[str, dict[str, str]] = {}

    @property
    def workspace_path(self) -> str | None:
        return self._workspace_path

    @workspace_path.setter
    def workspace_path(self, path: str | None) -> None:
        self._workspace_path = path

    def create_patch(
        self,
        patch_id: str,
        task_description: str,
        file_changes: dict[str, str],
        original_files: dict[str, str],
    ) -> Patch:
        """Create a new patch from file changes.

        Args:
            patch_id: Unique identifier for the patch.
            task_description: Description of the task.
            file_changes: Dict mapping file paths to new content.
            original_files: Dict mapping file paths to original content.

        Returns:
            Created Patch object.
        """
        diff_set = DiffEngine.generate_diff_set(file_changes, original_files)

        patch = Patch(
            patch_id=patch_id,
            task_description=task_description,
            diff_set=diff_set,
            file_changes=file_changes,
            original_files=original_files,
        )

        self._patches[patch_id] = patch
        self._rollback_data[patch_id] = dict(original_files)

        logger.info(
            "Created patch %s: %d files, %d additions, %d deletions",
            patch_id,
            diff_set.files_changed,
            diff_set.total_additions,
            diff_set.total_deletions,
        )

        return patch

    def approve_patch(self, patch_id: str, notes: str = "") -> bool:
        """Approve a patch for application.

        Args:
            patch_id: Patch identifier.
            notes: Review notes.

        Returns:
            True if patch was approved.
        """
        patch = self._patches.get(patch_id)
        if not patch:
            logger.warning("Patch %s not found", patch_id)
            return False

        if patch.status != PatchStatus.PENDING:
            logger.warning("Patch %s is not pending (current: %s)", patch_id, patch.status.value)
            return False

        patch.status = PatchStatus.APPROVED
        patch.review_notes = notes
        logger.info("Patch %s approved", patch_id)
        return True

    def reject_patch(self, patch_id: str, reason: str = "") -> bool:
        """Reject a patch.

        Args:
            patch_id: Patch identifier.
            reason: Rejection reason.

        Returns:
            True if patch was rejected.
        """
        patch = self._patches.get(patch_id)
        if not patch:
            return False

        patch.status = PatchStatus.REJECTED
        patch.rejected_reason = reason
        logger.info("Patch %s rejected: %s", patch_id, reason)
        return True

    def apply_patch(self, patch_id: str, write_fn: Any = None) -> bool:
        """Apply an approved patch to the filesystem.

        Args:
            patch_id: Patch identifier.
            write_fn: Optional custom write function (path, content) -> bool.

        Returns:
            True if patch was applied successfully.
        """
        patch = self._patches.get(patch_id)
        if not patch:
            return False

        if patch.status != PatchStatus.APPROVED:
            logger.warning("Patch %s is not approved (current: %s)", patch_id, patch.status.value)
            return False

        errors = []
        for file_path, content in patch.file_changes.items():
            try:
                if self._workspace_path:
                    normalized = normalize_path(file_path)
                    ws_normalized = normalize_path(self._workspace_path)
                    if not normalized.startswith(ws_normalized + os.sep) and normalized != ws_normalized:
                        errors.append(f"Path outside workspace: {file_path}")
                        continue

                if write_fn:
                    success = write_fn(file_path, content)
                else:
                    os.makedirs(os.path.dirname(file_path), exist_ok=True)
                    with open(file_path, "w", encoding="utf-8") as fh:
                        fh.write(content)
                    success = True

                if not success:
                    errors.append(f"Failed to write: {file_path}")

            except Exception as exc:
                errors.append(f"Error writing {file_path}: {exc}")

        if errors:
            logger.error("Patch %s application errors: %s", patch_id, errors)
            patch.status = PatchStatus.PENDING
            return False

        patch.status = PatchStatus.APPLIED
        patch.applied_at = time.time()
        logger.info("Patch %s applied successfully", patch_id)
        return True

    def rollback_patch(self, patch_id: str, write_fn: Any = None) -> bool:
        """Rollback an applied patch to restore original files.

        Args:
            patch_id: Patch identifier.
            write_fn: Optional custom write function.

        Returns:
            True if rollback was successful.
        """
        patch = self._patches.get(patch_id)
        if not patch:
            return False

        if patch.status not in (PatchStatus.APPLIED, PatchStatus.ROLLED_BACK):
            logger.warning("Cannot rollback patch %s (status: %s)", patch_id, patch.status.value)
            return False

        original_files = self._rollback_data.get(patch_id, {})

        for file_path, original_content in original_files.items():
            try:
                if not original_content:
                    if os.path.exists(file_path):
                        os.remove(file_path)
                    continue

                if write_fn:
                    write_fn(file_path, original_content)
                else:
                    os.makedirs(os.path.dirname(file_path), exist_ok=True)
                    with open(file_path, "w", encoding="utf-8") as fh:
                        fh.write(original_content)

            except Exception as exc:
                logger.error("Rollback error for %s: %s", file_path, exc)

        patch.status = PatchStatus.ROLLED_BACK
        logger.info("Patch %s rolled back", patch_id)
        return True

    def get_patch(self, patch_id: str) -> Patch | None:
        """Get a patch by ID."""
        return self._patches.get(patch_id)

    def get_pending_patches(self) -> list[Patch]:
        """Get all pending patches."""
        return [p for p in self._patches.values() if p.status == PatchStatus.PENDING]

    def get_all_patches(self) -> list[Patch]:
        """Get all patches."""
        return list(self._patches.values())

    def clear_old_patches(self, max_age_seconds: float = 3600) -> int:
        """Clear patches older than max_age_seconds."""
        now = time.time()
        to_remove = [
            pid for pid, patch in self._patches.items()
            if (now - patch.created_at) > max_age_seconds
            and patch.status in (PatchStatus.APPLIED, PatchStatus.REJECTED, PatchStatus.ROLLED_BACK)
        ]
        for pid in to_remove:
            del self._patches[pid]
            self._rollback_data.pop(pid, None)
        return len(to_remove)
