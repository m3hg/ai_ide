"""Security policy enforcement for workspace isolation and path validation."""

from __future__ import annotations

import os
import platform
from pathlib import Path
from typing import Final

BLOCKED_COMMANDS: Final[frozenset[str]] = frozenset({
    "rm -rf /",
    "rm -rf /*",
    "mkfs",
    "dd if=/dev/zero",
    "shutdown",
    "reboot",
    "halt",
    "poweroff",
    "format",
    "del /f /s /q",
    "deltree",
    "fdisk",
    "diskpart",
    "net user",
    "passwd",
    "sudo",
    "su ",
    "chmod 777",
    "chown root",
    "curl",
    "wget",
    "powershell -enc",
    "powershell -encodedcommand",
    "certutil",
    "bitsadmin",
    "reg delete",
    "sc delete",
})

BLOCKED_PATH_PATTERNS: Final[frozenset[str]] = frozenset({
    "..",
    "/etc/",
    "/var/",
    "/usr/",
    "/bin/",
    "/sbin/",
    "/proc/",
    "/sys/",
    "/dev/",
    "Windows\\System32",
    "Windows\\SysWOW64",
    "Windows\\WinSxS",
    "Program Files",
    "Program Files (x86)",
    "AppData\\Local",
    "AppData\\Roaming",
    "NTUSER.DAT",
    "boot.ini",
    "pagefile.sys",
    "hiberfil.sys",
})


class SecurityViolation(Exception):
    """Raised when a security policy is violated."""

    def __init__(self, message: str, violation_type: str = "path_traversal") -> None:
        super().__init__(message)
        self.violation_type = violation_type


def normalize_path(path: str) -> str:
    """Normalize a path to its canonical absolute form."""
    return os.path.realpath(os.path.normpath(path))


def is_path_within_workspace(file_path: str, workspace_root: str) -> bool:
    """Check if a file path is within the workspace boundary.

    Args:
        file_path: Path to validate.
        workspace_root: Root directory of the workspace.

    Returns:
        True if file_path is within workspace_root.

    Raises:
        SecurityViolation: If path traversal is detected.
    """
    if not workspace_root:
        raise SecurityViolation("No workspace is open", "no_workspace")

    normalized_file = normalize_path(file_path)
    normalized_workspace = normalize_path(workspace_root)

    for pattern in BLOCKED_PATH_PATTERNS:
        if pattern.lower() in normalized_file.lower():
            raise SecurityViolation(
                f"Access to blocked path pattern: {pattern}",
                "blocked_path",
            )

    if not normalized_file.startswith(normalized_workspace + os.sep) and normalized_file != normalized_workspace:
        raise SecurityViolation(
            f"Path '{file_path}' is outside workspace '{workspace_root}'",
            "path_traversal",
        )

    return True


def validate_command(command: str, workspace_root: str) -> tuple[bool, str]:
    """Validate a shell command for safety and workspace scope.

    Args:
        command: Command string to validate.
        workspace_root: Workspace root for path validation.

    Returns:
        Tuple of (is_safe, reason_if_unsafe).
    """
    cmd_lower = command.lower().strip()

    for blocked in BLOCKED_COMMANDS:
        if blocked.lower() in cmd_lower:
            return False, f"Blocked command pattern: {blocked}"

    if "cd " in cmd_lower:
        parts = cmd_lower.split("cd ", 1)
        if len(parts) > 1:
            target_dir = parts[1].strip().strip('"').strip("'")
            if target_dir and target_dir != "." and target_dir != "..":
                try:
                    is_path_within_workspace(target_dir, workspace_root)
                except SecurityViolation as exc:
                    return False, str(exc)

    return True, ""


def sanitize_filename(filename: str) -> str:
    """Remove dangerous characters from filenames."""
    if platform.system() == "Windows":
        dangerous_chars = '<>:"|?*'
        for char in dangerous_chars:
            filename = filename.replace(char, "_")
    return filename.strip()
