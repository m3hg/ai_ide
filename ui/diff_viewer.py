"""Diff viewer panel for reviewing code changes."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from diff.diff_engine import DiffSet


class DiffViewerPanel(QWidget):
    """Panel for viewing and approving code changes."""

    approve_clicked = Signal()
    reject_clicked = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._current_diff: DiffSet | None = None
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(12, 8, 12, 8)

        self._summary_label = QLabel("No changes")
        self._summary_label.setStyleSheet("color: #484f58; font-size: 12px;")
        header.addWidget(self._summary_label)

        header.addStretch()

        self._approve_btn = QPushButton("✓ Approve")
        self._approve_btn.setObjectName("success")
        self._approve_btn.setFixedSize(90, 28)
        self._approve_btn.setEnabled(False)
        self._approve_btn.clicked.connect(self._on_approve)
        header.addWidget(self._approve_btn)

        self._reject_btn = QPushButton("✗ Reject")
        self._reject_btn.setObjectName("danger")
        self._reject_btn.setFixedSize(90, 28)
        self._reject_btn.setEnabled(False)
        self._reject_btn.clicked.connect(self._on_reject)
        header.addWidget(self._reject_btn)

        layout.addLayout(header)

        self._tab_widget = QTabWidget()
        self._tab_widget.setStyleSheet("""
            QTabWidget::pane { border: none; }
            QTabBar::tab {
                background-color: #0d1117;
                color: #484f58;
                padding: 6px 12px;
                border: none;
                border-bottom: 2px solid transparent;
                font-size: 12px;
            }
            QTabBar::tab:selected {
                color: #c9d1d9;
                border-bottom: 2px solid #58a6ff;
            }
            QTabBar::tab:hover:!selected {
                color: #8b949e;
            }
        """)
        layout.addWidget(self._tab_widget)

        self._unified_view = QTextEdit()
        self._unified_view.setObjectName("diff_unified")
        self._unified_view.setReadOnly(True)
        self._unified_view.setFont(QFont("Consolas", 13))
        self._unified_view.setPlaceholderText("Select a task to view changes")
        self._tab_widget.addTab(self._unified_view, "Unified")

        self._side_by_side_widget = QWidget()
        side_layout = QHBoxLayout(self._side_by_side_widget)
        side_layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        self._original_view = QTextEdit()
        self._original_view.setReadOnly(True)
        self._original_view.setFont(QFont("Consolas", 13))
        self._original_view.setPlaceholderText("Original")
        splitter.addWidget(self._original_view)

        self._modified_view = QTextEdit()
        self._modified_view.setReadOnly(True)
        self._modified_view.setFont(QFont("Consolas", 13))
        self._modified_view.setPlaceholderText("Modified")
        splitter.addWidget(self._modified_view)

        side_layout.addWidget(splitter)
        self._tab_widget.addTab(self._side_by_side_widget, "Side by Side")

    def show_diff(self, diff_set: DiffSet) -> None:
        """Display a diff set in the viewer."""
        self._current_diff = diff_set

        if not diff_set.has_changes:
            self._unified_view.setPlainText("No changes to display.")
            self._approve_btn.setEnabled(False)
            self._reject_btn.setEnabled(False)
            self._summary_label.setText("No changes")
            return

        unified_text = ""
        for diff in diff_set.diffs:
            status = "NEW" if diff.is_new_file else ("DELETED" if diff.is_deleted else "MODIFIED")
            unified_text += f"--- {diff.old_path}\n+++ {diff.new_path} [{status}]\n"
            unified_text += diff.unified_diff + "\n\n"

        self._unified_view.setPlainText(unified_text)

        if diff_set.diffs:
            first_diff = diff_set.diffs[0]
            self._original_view.setPlainText(first_diff.old_content)
            self._modified_view.setPlainText(first_diff.new_content)

        self._summary_label.setText(
            f"{diff_set.files_changed} files, +{diff_set.total_additions} -{diff_set.total_deletions}"
        )
        self._approve_btn.setEnabled(True)
        self._reject_btn.setEnabled(True)

    def clear(self) -> None:
        """Clear the diff viewer."""
        self._current_diff = None
        self._unified_view.clear()
        self._original_view.clear()
        self._modified_view.clear()
        self._summary_label.setText("No changes")
        self._approve_btn.setEnabled(False)
        self._reject_btn.setEnabled(False)

    def _on_approve(self) -> None:
        self.approve_clicked.emit()

    def _on_reject(self) -> None:
        self.reject_clicked.emit()
