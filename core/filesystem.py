"""Filesystem engine with path validation, change tracking, and rollback snapshots."""

from __future__ import annotations

import logging
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from utils.security import SecurityViolation, is_path_within_workspace, normalize_path, sanitize_filename

logger = logging.getLogger(__name__)


@dataclass
class FileSnapshot:
    """Snapshot of a file's content for rollback."""

    file_path: str
    content: str
    timestamp: float = field(default_factory=time.time)
    snapshot_id: str = field(default_factory=lambda: str(time.time()))


class FilesystemEngine:
    """Safe filesystem operations scoped to workspace with snapshot-based rollback."""

    def __init__(self, workspace_path: str | None = None) -> None:
        self._workspace_path = workspace_path
        self._snapshots: dict[str, list[FileSnapshot]] = {}
        self._max_snapshots_per_file = 10

    @property
    def workspace_path(self) -> str | None:
        return self._workspace_path

    @workspace_path.setter
    def workspace_path(self, path: str | None) -> None:
        self._workspace_path = path

    def validate_path(self, file_path: str) -> None:
        """Validate that a path is within the workspace boundary.

        Args:
            file_path: Path to validate.

        Raises:
            SecurityViolation: If path is outside workspace or blocked.
        """
        if not self._workspace_path:
            raise SecurityViolation("No workspace is configured", "no_workspace")
        is_path_within_workspace(file_path, self._workspace_path)

    def read_file(self, file_path: str) -> str:
        """Read file content with workspace validation.

        Args:
            file_path: Path to file.

        Returns:
            File content as string.

        Raises:
            SecurityViolation: If path is outside workspace.
            FileNotFoundError: If file does not exist.
        """
        self.validate_path(file_path)
        normalized = normalize_path(file_path)

        if not os.path.isfile(normalized):
            raise FileNotFoundError(f"File not found: {normalized}")

        with open(normalized, "r", encoding="utf-8", errors="replace") as fh:
            content = fh.read()

        logger.debug("Read file: %s (%d bytes)", normalized, len(content))
        return content

    def write_file(self, file_path: str, content: str) -> bool:
        """Write content to file with workspace validation and snapshot.

        Args:
            file_path: Path to file.
            content: Content to write.

        Returns:
            True if write was successful.

        Raises:
            SecurityViolation: If path is outside workspace.
        """
        self.validate_path(file_path)
        normalized = normalize_path(file_path)

        if os.path.exists(normalized):
            self._create_snapshot(normalized)

        os.makedirs(os.path.dirname(normalized), exist_ok=True)

        with open(normalized, "w", encoding="utf-8") as fh:
            fh.write(content)

        logger.info("Wrote file: %s (%d bytes)", normalized, len(content))
        return True

    def create_snapshot(self, file_path: str) -> FileSnapshot | None:
        """Create a snapshot of current file content for rollback.

        Args:
            file_path: Path to file.

        Returns:
            FileSnapshot object or None if file doesn't exist.
        """
        try:
            self.validate_path(file_path)
            normalized = normalize_path(file_path)
            if not os.path.isfile(normalized):
                return None
            content = self.read_file(normalized)
            return self._create_snapshot(normalized, content)
        except (SecurityViolation, FileNotFoundError):
            return None

    def _create_snapshot(self, file_path: str, content: str | None = None) -> FileSnapshot | None:
        """Internal snapshot creation."""
        if content is None:
            try:
                content = self.read_file(file_path)
            except (FileNotFoundError, SecurityViolation):
                return None

        snapshot = FileSnapshot(file_path=file_path, content=content)

        if file_path not in self._snapshots:
            self._snapshots[file_path] = []

        self._snapshots[file_path].append(snapshot)

        if len(self._snapshots[file_path]) > self._max_snapshots_per_file:
            self._snapshots[file_path] = self._snapshots[file_path][-self._max_snapshots_per_file:]

        return snapshot

    def rollback(self, file_path: str, snapshot_id: str | None = None) -> bool:
        """Rollback a file to a previous snapshot.

        Args:
            file_path: Path to file.
            snapshot_id: Specific snapshot ID, or None for most recent.

        Returns:
            True if rollback was successful.
        """
        self.validate_path(file_path)
        normalized = normalize_path(file_path)

        if normalized not in self._snapshots or not self._snapshots[normalized]:
            logger.warning("No snapshots available for: %s", normalized)
            return False

        if snapshot_id:
            target = None
            for snap in self._snapshots[normalized]:
                if snap.snapshot_id == snapshot_id:
                    target = snap
                    break
            if not target:
                logger.warning("Snapshot %s not found for: %s", snapshot_id, normalized)
                return False
        else:
            target = self._snapshots[normalized][-1]

        self._create_snapshot(normalized)

        with open(normalized, "w", encoding="utf-8") as fh:
            fh.write(target.content)

        logger.info("Rolled back file: %s to snapshot %s", normalized, target.snapshot_id)
        return True

    def get_snapshots(self, file_path: str) -> list[FileSnapshot]:
        """Get all snapshots for a file."""
        normalized = normalize_path(file_path)
        return list(self._snapshots.get(normalized, []))

    def list_files(self, directory: str | None = None, recursive: bool = False) -> list[dict[str, Any]]:
        """List files in workspace directory.

        Args:
            directory: Directory to list (None for workspace root).
            recursive: Whether to recurse into subdirectories.

        Returns:
            List of file entry dicts.
        """
        target = directory or self._workspace_path
        if not target:
            raise SecurityViolation("No workspace is configured", "no_workspace")

        self.validate_path(target)
        normalized = normalize_path(target)

        if not os.path.isdir(normalized):
            return []

        entries = []
        try:
            for item in sorted(os.listdir(normalized)):
                full_path = os.path.join(normalized, item)
                try:
                    is_dir = os.path.isdir(full_path)
                    entry = {
                        "name": sanitize_filename(item),
                        "path": normalize_path(full_path),
                        "is_directory": is_dir,
                        "size": os.path.getsize(full_path) if not is_dir else 0,
                    }
                    entries.append(entry)

                    if recursive and is_dir:
                        entries.extend(self.list_files(full_path, recursive=True))
                except (PermissionError, OSError):
                    continue
        except (PermissionError, OSError) as exc:
            logger.error("Failed to list directory %s: %s", normalized, exc)

        return entries

    def delete_file(self, file_path: str) -> bool:
        """Delete a file with workspace validation and pre-delete snapshot.

        Args:
            file_path: Path to file.

        Returns:
            True if deletion was successful.
        """
        self.validate_path(file_path)
        normalized = normalize_path(file_path)

        if not os.path.exists(normalized):
            return False

        self._create_snapshot(normalized)

        os.remove(normalized)
        logger.info("Deleted file: %s", normalized)
        return True

    def file_exists(self, file_path: str) -> bool:
        """Check if a file exists within workspace."""
        try:
            self.validate_path(file_path)
            return os.path.isfile(normalize_path(file_path))
        except SecurityViolation:
            return False

    def get_file_info(self, file_path: str) -> dict[str, Any] | None:
        """Get metadata about a file."""
        try:
            self.validate_path(file_path)
            normalized = normalize_path(file_path)
            if not os.path.exists(normalized):
                return None
            stat = os.stat(normalized)
            return {
                "path": normalized,
                "name": os.path.basename(normalized),
                "size": stat.st_size,
                "modified": stat.st_mtime,
                "created": stat.st_ctime,
                "is_directory": os.path.isdir(normalized),
            }
        except SecurityViolation:
            return None
