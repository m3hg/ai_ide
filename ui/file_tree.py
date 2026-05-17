"""File tree panel for workspace navigation."""

from __future__ import annotations

import os

from PySide6.QtCore import QDir, Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFileSystemModel,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from utils.security import normalize_path


class FileTreePanel(QWidget):
    """File tree panel for navigating workspace files."""

    file_selected = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._workspace_path: str | None = None
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(12, 8, 12, 8)

        title = QLabel("EXPLORER")
        title.setStyleSheet("color: #8b949e; font-size: 11px; font-weight: 600; letter-spacing: 0.5px;")
        header.addWidget(title)

        header.addStretch()
        layout.addLayout(header)

        self._tree_view = QTreeView(self)
        self._tree_view.setHeaderHidden(True)
        self._tree_view.setAnimated(True)
        self._tree_view.setIndentation(16)
        self._tree_view.setUniformRowHeights(True)
        self._tree_view.setSortingEnabled(True)
        self._tree_view.setSelectionBehavior(QTreeView.SelectionBehavior.SelectRows)
        self._tree_view.setEditTriggers(QTreeView.EditTrigger.NoEditTriggers)
        self._tree_view.doubleClicked.connect(self._on_item_double_clicked)

        self._file_model = QFileSystemModel(self)
        self._file_model.setFilter(
            QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot
        )
        self._file_model.setNameFilterDisables(False)

        self._tree_view.setModel(self._file_model)

        for col in range(1, 4):
            self._tree_view.setColumnHidden(col, True)

        layout.addWidget(self._tree_view)

    def set_workspace(self, workspace_path: str) -> None:
        """Set the workspace root for the file tree."""
        self._workspace_path = normalize_path(workspace_path)
        self._file_model.setRootPath(self._workspace_path)
        self._tree_view.setRootIndex(self._file_model.index(self._workspace_path))

    def clear(self) -> None:
        """Clear the file tree."""
        self._workspace_path = None
        self._file_model.setRootPath("")

    def _on_item_double_clicked(self, index) -> None:
        """Handle double-click on a file."""
        path = self._file_model.filePath(index)
        if os.path.isfile(path):
            self.file_selected.emit(path)

    def get_selected_file(self) -> str | None:
        """Get the currently selected file path."""
        indexes = self._tree_view.selectedIndexes()
        if indexes:
            return self._file_model.filePath(indexes[0])
        return None
