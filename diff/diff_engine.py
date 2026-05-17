"""Unified diff generation engine."""

from __future__ import annotations

import difflib
import os
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DiffHunk:
    """A single hunk in a unified diff."""

    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: list[str] = field(default_factory=list)


@dataclass
class FileDiff:
    """Diff for a single file."""

    old_path: str
    new_path: str
    hunks: list[DiffHunk] = field(default_factory=list)
    is_new_file: bool = False
    is_deleted: bool = False
    old_content: str = ""
    new_content: str = ""
    unified_diff: str = ""


@dataclass
class DiffSet:
    """Collection of file diffs."""

    diffs: list[FileDiff] = field(default_factory=list)
    total_additions: int = 0
    total_deletions: int = 0
    files_changed: int = 0

    @property
    def has_changes(self) -> bool:
        return len(self.diffs) > 0


class DiffEngine:
    """Generates unified diffs between file versions."""

    @staticmethod
    def generate_diff(old_content: str, new_content: str, old_path: str = "", new_path: str = "") -> FileDiff:
        """Generate a unified diff between two file contents.

        Args:
            old_content: Original file content.
            new_content: Modified file content.
            old_path: Original file path.
            new_path: Modified file path.

        Returns:
            FileDiff object with diff data.
        """
        old_path = old_path or "original"
        new_path = new_path or "modified"

        is_new = not old_content
        is_deleted = not new_content

        old_lines = old_content.splitlines(keepends=True) if old_content else []
        new_lines = new_content.splitlines(keepends=True) if new_content else []

        diff_lines = list(difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=old_path,
            tofile=new_path,
            lineterm="",
        ))

        unified = "".join(diff_lines)

        hunks = DiffEngine._parse_hunks(diff_lines)

        additions = sum(1 for line in diff_lines if line.startswith("+") and not line.startswith("+++"))
        deletions = sum(1 for line in diff_lines if line.startswith("-") and not line.startswith("---"))

        return FileDiff(
            old_path=old_path,
            new_path=new_path,
            hunks=hunks,
            is_new_file=is_new,
            is_deleted=is_deleted,
            old_content=old_content,
            new_content=new_content,
            unified_diff=unified,
        )

    @staticmethod
    def generate_diff_set(
        file_changes: dict[str, str],
        original_files: dict[str, str],
    ) -> DiffSet:
        """Generate diffs for multiple file changes.

        Args:
            file_changes: Dict mapping file paths to new content.
            original_files: Dict mapping file paths to original content.

        Returns:
            DiffSet with all file diffs.
        """
        diff_set = DiffSet()
        all_paths = set(list(file_changes.keys()) + list(original_files.keys()))

        for path in sorted(all_paths):
            old_content = original_files.get(path, "")
            new_content = file_changes.get(path, "")

            if old_content == new_content:
                continue

            file_diff = DiffEngine.generate_diff(
                old_content=old_content,
                new_content=new_content,
                old_path=path,
                new_path=path,
            )

            diff_set.diffs.append(file_diff)
            diff_set.total_additions += sum(
                1 for line in file_diff.unified_diff.split("\n")
                if line.startswith("+") and not line.startswith("+++")
            )
            diff_set.total_deletions += sum(
                1 for line in file_diff.unified_diff.split("\n")
                if line.startswith("-") and not line.startswith("---")
            )

        diff_set.files_changed = len(diff_set.diffs)
        return diff_set

    @staticmethod
    def generate_side_by_side(old_content: str, new_content: str) -> list[tuple[str, str, str]]:
        """Generate side-by-side diff lines.

        Returns:
            List of (old_line, new_line, change_type) tuples.
            change_type is 'equal', 'insert', 'delete', or 'replace'.
        """
        old_lines = old_content.splitlines() if old_content else []
        new_lines = new_content.splitlines() if new_content else []

        matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
        result = []

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for i in range(i1, i2):
                    result.append((old_lines[i], old_lines[i], "equal"))
            elif tag == "replace":
                max_len = max(i2 - i1, j2 - j1)
                for k in range(max_len):
                    old_line = old_lines[i1 + k] if i1 + k < i2 else ""
                    new_line = new_lines[j1 + k] if j1 + k < j2 else ""
                    result.append((old_line, new_line, "replace"))
            elif tag == "delete":
                for i in range(i1, i2):
                    result.append((old_lines[i], "", "delete"))
            elif tag == "insert":
                for j in range(j1, j2):
                    result.append(("", new_lines[j], "insert"))

        return result

    @staticmethod
    def _parse_hunks(diff_lines: list[str]) -> list[DiffHunk]:
        """Parse unified diff lines into structured hunks."""
        hunks = []
        current_hunk = None

        for line in diff_lines:
            if line.startswith("@@"):
                if current_hunk:
                    hunks.append(current_hunk)
                parts = line.split("@@")
                if len(parts) >= 2:
                    ranges = parts[1].strip().split(" ")
                    old_range = ranges[0] if ranges else "-0,0"
                    new_range = ranges[1] if len(ranges) > 1 else "-0,0"

                    old_start, old_count = DiffEngine._parse_range(old_range)
                    new_start, new_count = DiffEngine._parse_range(new_range)

                    current_hunk = DiffHunk(
                        old_start=old_start,
                        old_count=old_count,
                        new_start=new_start,
                        new_count=new_count,
                        lines=[],
                    )
            elif current_hunk:
                current_hunk.lines.append(line)

        if current_hunk:
            hunks.append(current_hunk)

        return hunks

    @staticmethod
    def _parse_range(range_str: str) -> tuple[int, int]:
        """Parse a diff range string like '-1,5' into (start, count)."""
        range_str = range_str.lstrip("-").lstrip("+")
        if "," in range_str:
            parts = range_str.split(",")
            return int(parts[0]), int(parts[1])
        return int(range_str), 1

    @staticmethod
    def format_diff_summary(diff_set: DiffSet) -> str:
        """Format a human-readable summary of changes."""
        if not diff_set.has_changes:
            return "No changes."

        lines = [
            f"Files changed: {diff_set.files_changed}",
            f"Additions: {diff_set.total_additions}",
            f"Deletions: {diff_set.total_deletions}",
            "",
        ]

        for diff in diff_set.diffs:
            status = "NEW" if diff.is_new_file else ("DELETED" if diff.is_deleted else "MODIFIED")
            lines.append(f"  [{status}] {diff.new_path}")

        return "\n".join(lines)
