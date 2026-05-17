"""Workspace management with permission boundary enforcement."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from utils.security import SecurityViolation, is_path_within_workspace, normalize_path
from utils.state_manager import app_state

logger = logging.getLogger(__name__)


class WorkspaceManager:
    """Manages workspace selection, validation, and permission boundaries."""

    def __init__(self, parent_widget: QWidget | None = None) -> None:
        self._parent = parent_widget
        self._workspace_path: str | None = None
        self._is_active = False

    @property
    def workspace_path(self) -> str | None:
        return self._workspace_path

    @property
    def is_active(self) -> bool:
        return self._is_active and self._workspace_path is not None

    def open_workspace_dialog(self) -> str | None:
        """Show folder picker dialog for workspace selection.

        Returns:
            Selected workspace path or None if cancelled.
        """
        dialog = QFileDialog(
            self._parent,
            "Open Workspace",
            str(Path.home()),
            "Directories",
        )
        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)

        if dialog.exec() == QFileDialog.DialogCode.Accepted:
            selected = dialog.selectedFiles()
            if selected:
                path = normalize_path(selected[0])
                return self._set_workspace(path)
        return None

    def _set_workspace(self, path: str) -> str:
        """Set and validate a new workspace.

        Args:
            path: Absolute path to workspace directory.

        Returns:
            Normalized workspace path.

        Raises:
            ValueError: If path is invalid or inaccessible.
        """
        resolved = normalize_path(path)

        if not os.path.isdir(resolved):
            raise ValueError(f"Path is not a directory: {resolved}")

        if not os.access(resolved, os.R_OK):
            raise ValueError(f"Directory is not readable: {resolved}")

        self._workspace_path = resolved
        self._is_active = True
        app_state.workspace_path = resolved
        app_state.add_audit_entry("workspace_open", f"Opened workspace: {resolved}")
        logger.info("Workspace set to: %s", resolved)
        return resolved

    def validate_path(self, file_path: str) -> bool:
        """Validate that a path is within the active workspace.

        Args:
            file_path: Path to validate.

        Returns:
            True if path is within workspace.

        Raises:
            SecurityViolation: If path is outside workspace.
        """
        if not self.is_active:
            raise SecurityViolation("No workspace is open", "no_workspace")
        return is_path_within_workspace(file_path, self._workspace_path)

    def resolve_workspace_path(self, relative_path: str) -> str:
        """Resolve a relative path within the workspace.

        Args:
            relative_path: Path relative to workspace root.

        Returns:
            Absolute path within workspace.

        Raises:
            SecurityViolation: If resolved path escapes workspace.
        """
        if not self.is_active:
            raise SecurityViolation("No workspace is open", "no_workspace")

        full_path = os.path.normpath(os.path.join(self._workspace_path, relative_path))
        return normalize_path(full_path)

    def get_relative_path(self, absolute_path: str) -> str:
        """Get the workspace-relative path for an absolute path.

        Args:
            absolute_path: Absolute file path.

        Returns:
            Relative path from workspace root.
        """
        if not self.is_active:
            return absolute_path
        try:
            return os.path.relpath(absolute_path, self._workspace_path)
        except ValueError:
            return absolute_path

    def close_workspace(self) -> None:
        """Close the current workspace."""
        if self._workspace_path:
            app_state.add_audit_entry("workspace_close", f"Closed workspace: {self._workspace_path}")
        self._workspace_path = None
        self._is_active = False
        app_state.workspace_path = None

    def get_workspace_display_name(self) -> str:
        """Get a display-friendly name for the workspace."""
        if not self._workspace_path:
            return "No Workspace"
        return os.path.basename(self._workspace_path)

    def get_workspace_tree_data(self) -> list[dict[str, Any]]:
        """Get workspace directory structure for UI tree view.

        Returns:
            List of dicts representing directory entries.
        """
        if not self.is_active:
            return []

        entries = []
        try:
            for item in sorted(os.listdir(self._workspace_path)):
                full_path = os.path.join(self._workspace_path, item)
                try:
                    is_dir = os.path.isdir(full_path)
                    entries.append({
                        "name": item,
                        "path": full_path,
                        "is_directory": is_dir,
                        "size": os.path.getsize(full_path) if not is_dir else 0,
                    })
                except (PermissionError, OSError):
                    continue
        except (PermissionError, OSError) as exc:
            logger.error("Failed to read workspace: %s", exc)

        return entries
