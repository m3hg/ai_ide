"""Main application window - Cursor/Kiro-style professional AI IDE."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path
from threading import Thread

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontDatabase, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.filesystem import FilesystemEngine
from core.model_router import ModelRouter
from core.puter_client import PuterAI
from core.task_pipeline import PipelineResult, TaskPipeline
from core.workspace import WorkspaceManager
from diff.diff_engine import DiffEngine, DiffSet
from diff.patch_system import PatchSystem
from ui.ai_chat import AIChatPanel
from ui.code_editor import CodeEditor
from ui.diff_viewer import DiffViewerPanel
from ui.file_tree import FileTreePanel
from ui.model_picker import ModelPicker
from ui.settings_dialog import SettingsDialog
from ui.terminal import TerminalPanel
from ui.theme import CURSOR_THEME
from utils.security import SecurityViolation, normalize_path
from utils.state_manager import TaskStatus, app_state

logger = logging.getLogger(__name__)


class TaskRunner(QThread):
    """Background thread for running async tasks."""

    task_complete = Signal(object)
    task_error = Signal(str)

    def __init__(self, pipeline: TaskPipeline, task_description: str) -> None:
        super().__init__()
        self._pipeline = pipeline
        self._task_description = task_description

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(
                self._pipeline.execute_task(self._task_description)
            )
            self.task_complete.emit(result)
        except Exception as exc:
            self.task_error.emit(str(exc))
        finally:
            loop.close()


class ActivityBarButton(QPushButton):
    """Activity bar button with icon and active indicator."""

    def __init__(self, icon_text: str, tooltip: str, parent=None) -> None:
        super().__init__(icon_text, parent)
        self.setObjectName("activity_btn")
        self.setCheckable(True)
        self.setToolTip(tooltip)
        self.setFixedSize(48, 48)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton#activity_btn {
                background-color: transparent;
                color: #484f58;
                border: none;
                border-radius: 0;
                font-size: 20px;
            }
            QPushButton#activity_btn:hover {
                color: #c9d1d9;
            }
            QPushButton#activity_btn:checked {
                color: #c9d1d9;
            }
        """)


class MainWindow(QMainWindow):
    """Main application window - Cursor/Kiro-style layout."""

    def __init__(self) -> None:
        super().__init__()
        self._puter_ai = PuterAI()
        self._load_auth_token()
        self._model_router = ModelRouter(self._puter_ai)
        self._workspace_manager = WorkspaceManager(self)
        self._filesystem = FilesystemEngine()
        self._patch_system = PatchSystem()
        self._pipeline = TaskPipeline(
            self._puter_ai,
            self._workspace_manager,
            self._filesystem,
            self._patch_system,
        )
        self._task_runner: TaskRunner | None = None
        self._init_ui()
        self._wire_signals()
        self._load_models_async()

    def _load_auth_token(self) -> None:
        token = self._puter_ai.kv.get("settings:auth_token")
        if token:
            self._puter_ai._api_key = token
            self._puter_ai._session.headers["Authorization"] = f"Bearer {token}"

    def _init_ui(self) -> None:
        self.setWindowTitle("AI IDE")
        self.setMinimumSize(1280, 800)
        self.resize(1500, 950)
        self.setStyleSheet(CURSOR_THEME)

        self._create_central_widget()
        self._create_menu_bar()
        self._create_status_bar()

    def _create_central_widget(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        activity_bar = self._create_activity_bar()
        layout.addWidget(activity_bar)

        main_splitter = QSplitter(Qt.Orientation.Horizontal)

        sidebar = self._create_sidebar()
        main_splitter.addWidget(sidebar)

        editor_area = self._create_editor_area()
        main_splitter.addWidget(editor_area)

        right_panel = self._create_right_panel()
        main_splitter.addWidget(right_panel)

        main_splitter.setStretchFactor(0, 0)
        main_splitter.setStretchFactor(1, 1)
        main_splitter.setStretchFactor(2, 0)
        main_splitter.setSizes([260, 900, 340])

        layout.addWidget(main_splitter)

        bottom_panel = self._create_bottom_panel()
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        main_layout.addWidget(main_splitter)
        main_layout.addWidget(bottom_panel)

    def _create_activity_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("activity_bar")
        bar.setFixedWidth(48)
        layout = QVBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._btn_explorer = ActivityBarButton("📁", "Explorer (Ctrl+Shift+E)")
        self._btn_explorer.setChecked(True)
        self._btn_explorer.clicked.connect(lambda: self._switch_sidebar("explorer"))

        self._btn_search = ActivityBarButton("🔍", "Search (Ctrl+Shift+F)")

        self._btn_git = ActivityBarButton("🔀", "Source Control")

        self._btn_ai = ActivityBarButton("🤖", "AI Task (Ctrl+Enter)")
        self._btn_ai.clicked.connect(lambda: self._switch_sidebar("ai"))

        self._btn_settings = ActivityBarButton("⚙️", "Settings")
        self._btn_settings.clicked.connect(self._open_settings)

        layout.addSpacing(4)
        layout.addWidget(self._btn_explorer)
        layout.addWidget(self._btn_search)
        layout.addWidget(self._btn_git)
        layout.addSpacing(12)
        layout.addWidget(self._btn_ai)
        layout.addStretch()
        layout.addWidget(self._btn_settings)

        return bar

    def _create_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setMinimumWidth(200)
        sidebar.setMaximumWidth(400)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._sidebar_stack = QTabWidget()
        self._sidebar_stack.setTabPosition(QTabWidget.TabPosition.North)
        self._sidebar_stack.setStyleSheet("""
            QTabWidget::pane { border: none; }
            QTabBar { background-color: #0d1117; }
            QTabBar::tab {
                background-color: #0d1117;
                color: #484f58;
                padding: 8px 12px;
                border: none;
                border-bottom: 2px solid transparent;
                font-size: 12px;
                font-weight: 600;
            }
            QTabBar::tab:selected {
                color: #c9d1d9;
                border-bottom: 2px solid #58a6ff;
            }
        """)

        self._file_tree = FileTreePanel(self)
        self._file_tree.file_selected.connect(self._open_file)
        self._sidebar_stack.addTab(self._file_tree, "Explorer")

        self._ai_task_panel = self._create_ai_task_panel()
        self._sidebar_stack.addTab(self._ai_task_panel, "AI Task")

        layout.addWidget(self._sidebar_stack)
        return sidebar

    def _create_ai_task_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        title = QLabel("AI TASK")
        title.setStyleSheet("color: #8b949e; font-size: 11px; font-weight: 600; letter-spacing: 0.5px;")
        layout.addWidget(title)

        self._task_input = QTextEdit()
        self._task_input.setPlaceholderText("Describe what you want to build or change...")
        self._task_input.setMinimumHeight(120)
        self._task_input.setMaximumHeight(200)
        self._task_input.setStyleSheet("""
            QTextEdit {
                background-color: #161b22;
                color: #c9d1d9;
                border: 1px solid #30363d;
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            }
            QTextEdit:focus {
                border-color: #58a6ff;
            }
        """)
        layout.addWidget(self._task_input)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        self._run_btn = QPushButton("▶  Run Task")
        self._run_btn.setObjectName("primary")
        self._run_btn.setMinimumHeight(36)
        self._run_btn.clicked.connect(self._run_task)
        btn_layout.addWidget(self._run_btn)

        self._swarm_btn = QPushButton("🐝  Swarm")
        self._swarm_btn.setMinimumHeight(36)
        self._swarm_btn.clicked.connect(self._run_swarm)
        btn_layout.addWidget(self._swarm_btn)

        layout.addLayout(btn_layout)

        self._task_status = QLabel("Ready")
        self._task_status.setStyleSheet("color: #8b949e; font-size: 12px;")
        layout.addWidget(self._task_status)

        self._task_progress = QProgressBar()
        self._task_progress.setVisible(False)
        self._task_progress.setMaximumHeight(4)
        layout.addWidget(self._task_progress)

        layout.addStretch()
        return panel

    def _create_editor_area(self) -> QWidget:
        area = QWidget()
        layout = QVBoxLayout(area)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        top_bar = self._create_editor_top_bar()
        layout.addWidget(top_bar)

        editor_splitter = QSplitter(Qt.Orientation.Vertical)

        self._editor_tabs = QTabWidget()
        self._editor_tabs.setTabsClosable(True)
        self._editor_tabs.tabBar().setObjectName("editor_tabs")
        self._editor_tabs.tabCloseRequested.connect(self._close_tab)
        self._editor_tabs.setStyleSheet("""
            QTabWidget::pane { border: none; }
        """)

        self._editor = CodeEditor(self)
        self._editor_tabs.addTab(self._editor, "Welcome")

        editor_splitter.addWidget(self._editor_tabs)

        self._diff_viewer = DiffViewerPanel(self)
        self._diff_viewer.approve_clicked.connect(self._approve_diff)
        self._diff_viewer.reject_clicked.connect(self._reject_diff)
        editor_splitter.addWidget(self._diff_viewer)

        editor_splitter.setSizes([600, 0])
        layout.addWidget(editor_splitter)

        return area

    def _create_editor_top_bar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(40)
        bar.setStyleSheet("background-color: #0d1117; border-bottom: 1px solid #21262d;")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(8)

        self._workspace_label = QLabel("No Workspace")
        self._workspace_label.setObjectName("workspace_path")
        layout.addWidget(self._workspace_label)

        layout.addStretch()

        self._model_picker = ModelPicker(self._model_router, self)
        self._model_picker.setStyleSheet("""
            QComboBox {
                background-color: #161b22;
                color: #c9d1d9;
                border: 1px solid #30363d;
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
                min-width: 160px;
            }
            QComboBox::drop-down { border: none; }
        """)
        layout.addWidget(self._model_picker)

        self._open_workspace_btn = QPushButton("Open Workspace")
        self._open_workspace_btn.setObjectName("ghost")
        self._open_workspace_btn.clicked.connect(self._open_workspace)
        layout.addWidget(self._open_workspace_btn)

        return bar

    def _create_right_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(280)
        panel.setMaximumWidth(500)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._ai_chat = AIChatPanel(self)
        self._ai_chat.message_sent.connect(self._handle_chat_message)
        layout.addWidget(self._ai_chat)

        return panel

    def _create_bottom_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumHeight(150)
        panel.setMaximumHeight(400)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._terminal = TerminalPanel(self)
        layout.addWidget(self._terminal)

        return panel

    def _create_menu_bar(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&File")

        open_action = QAction("&Open Workspace", self)
        open_action.setShortcut(QKeySequence("Ctrl+Shift+O"))
        open_action.triggered.connect(self._open_workspace)
        file_menu.addAction(open_action)

        file_menu.addSeparator()

        save_action = QAction("&Save", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self._save_file)
        file_menu.addAction(save_action)

        save_as_action = QAction("Save &As...", self)
        save_as_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        save_as_action.triggered.connect(self._save_file_as)
        file_menu.addAction(save_as_action)

        file_menu.addSeparator()

        settings_action = QAction("Sett&ings", self)
        settings_action.setShortcut(QKeySequence("Ctrl+,"))
        settings_action.triggered.connect(self._open_settings)
        file_menu.addAction(settings_action)

        file_menu.addSeparator()

        exit_action = QAction("E&xit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        edit_menu = menubar.addMenu("&Edit")
        undo_action = QAction("&Undo", self)
        undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        undo_action.triggered.connect(lambda: self._editor.undo())
        edit_menu.addAction(undo_action)

        redo_action = QAction("&Redo", self)
        redo_action.setShortcut(QKeySequence.StandardKey.Redo)
        redo_action.triggered.connect(lambda: self._editor.redo())
        edit_menu.addAction(redo_action)

        view_menu = menubar.addMenu("&View")

        ai_menu = menubar.addMenu("&AI")
        run_task_action = QAction("&Run Task", self)
        run_task_action.setShortcut(QKeySequence("Ctrl+Enter"))
        run_task_action.triggered.connect(self._run_task)
        ai_menu.addAction(run_task_action)

        help_menu = menubar.addMenu("&Help")
        about_action = QAction("&About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _create_status_bar(self) -> None:
        status = QStatusBar()
        self.setStatusBar(status)
        status.setStyleSheet("QStatusBar { padding: 0 8px; }")

        self._status_label = QLabel("Ready")
        self._status_label.setObjectName("status_info")
        status.addWidget(self._status_label)

        status.addPermanentWidget(QLabel("  "))

        self._cursor_label = QLabel("Ln 1, Col 1")
        self._cursor_label.setStyleSheet("color: #484f58; font-size: 12px;")
        status.addPermanentWidget(self._cursor_label)

        status.addPermanentWidget(QLabel("  "))

        self._encoding_label = QLabel("UTF-8")
        self._encoding_label.setStyleSheet("color: #484f58; font-size: 12px;")
        status.addPermanentWidget(self._encoding_label)

    def _wire_signals(self) -> None:
        app_state.task_status_changed.connect(self._on_task_status_changed)
        app_state.workspace_changed.connect(self._on_workspace_changed)
        app_state.error_occurred.connect(self._on_error)
        self._editor.cursor_position_changed.connect(self._update_cursor_label)
        self._editor.file_modified.connect(self._update_window_title)

    def _switch_sidebar(self, panel: str) -> None:
        if panel == "explorer":
            self._btn_explorer.setChecked(True)
            self._btn_ai.setChecked(False)
            self._sidebar_stack.setCurrentIndex(0)
        elif panel == "ai":
            self._btn_ai.setChecked(True)
            self._btn_explorer.setChecked(False)
            self._sidebar_stack.setCurrentIndex(1)

    def _open_workspace(self) -> None:
        try:
            path = self._workspace_manager.open_workspace_dialog()
            if path:
                self._filesystem.workspace_path = path
                self._patch_system.workspace_path = path
                self._file_tree.set_workspace(path)
                self._terminal.set_workspace(path)
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Failed to open workspace: {exc}")

    def _open_file(self, file_path: str) -> None:
        try:
            if self._workspace_manager.is_active:
                self._workspace_manager.validate_path(file_path)

            if self._editor.is_modified:
                reply = QMessageBox.question(
                    self, "Unsaved Changes",
                    "Save changes to current file?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
                )
                if reply == QMessageBox.StandardButton.Yes:
                    self._save_file()
                elif reply == QMessageBox.StandardButton.Cancel:
                    return

            success = self._editor.load_file(file_path)
            if success:
                app_state.current_file = file_path
                self._update_window_title(False)
                filename = os.path.basename(file_path)
                for i in range(self._editor_tabs.count()):
                    if self._editor_tabs.widget(i) == self._editor:
                        self._editor_tabs.setTabText(i, filename)
                        break
            else:
                QMessageBox.warning(self, "Error", f"Failed to open file: {file_path}")

        except SecurityViolation as exc:
            QMessageBox.warning(self, "Security", str(exc))
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Failed to open file: {exc}")

    def _save_file(self) -> None:
        if not self._editor.current_file:
            self._save_file_as()
            return
        try:
            if self._workspace_manager.is_active:
                self._workspace_manager.validate_path(self._editor.current_file)
            success = self._editor.save_file()
            if success:
                self._status_label.setText("File saved")
                app_state.file_saved.emit(self._editor.current_file)
        except SecurityViolation as exc:
            QMessageBox.warning(self, "Security", str(exc))

    def _save_file_as(self) -> None:
        if not self._workspace_manager.is_active:
            QMessageBox.warning(self, "Warning", "Open a workspace first")
            return
        dialog = QFileDialog(self, "Save File", self._workspace_manager.workspace_path)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        if dialog.exec() == QFileDialog.DialogCode.Accepted:
            path = dialog.selectedFiles()[0]
            try:
                self._workspace_manager.validate_path(path)
                success = self._editor.save_file(path)
                if success:
                    app_state.current_file = path
                    self._update_window_title(False)
            except SecurityViolation as exc:
                QMessageBox.warning(self, "Security", str(exc))

    def _close_tab(self, index: int) -> None:
        if self._editor_tabs.count() > 1:
            self._editor_tabs.removeTab(index)

    def _run_task(self) -> None:
        task = self._task_input.toPlainText().strip()
        if not task:
            return
        if not self._workspace_manager.is_active:
            QMessageBox.warning(self, "Warning", "Open a workspace first")
            return
        self._execute_pipeline(task)

    def _run_swarm(self) -> None:
        task = self._task_input.toPlainText().strip()
        if not task:
            return
        if not self._workspace_manager.is_active:
            QMessageBox.warning(self, "Warning", "Open a workspace first")
            return
        self._ai_chat.add_system_message(f"Swarm mode: {task}")
        self._ai_chat.add_ai_response("Swarm mode is executing across multiple models...")

    def _execute_pipeline(self, task: str) -> None:
        self._run_btn.setEnabled(False)
        self._task_progress.setVisible(True)
        self._task_progress.setValue(0)
        self._task_status.setText("Running...")

        self._pipeline.set_approval_callback(self._show_approval_dialog)

        self._task_runner = TaskRunner(self._pipeline, task)
        self._task_runner.task_complete.connect(self._on_task_complete)
        self._task_runner.task_error.connect(self._on_task_error)
        self._task_runner.start()

    def _show_approval_dialog(self, task_desc: str, diff_set: DiffSet) -> bool:
        self._diff_viewer.show_diff(diff_set)

        splitter = self.findChild(QSplitter)
        if splitter:
            sizes = splitter.sizes()
            if len(sizes) >= 2:
                total = sizes[0] + sizes[1]
                splitter.setSizes([int(total * 0.55), int(total * 0.45)])

        msg = QMessageBox(self)
        msg.setWindowTitle("Review Changes")
        msg.setIcon(QMessageBox.Icon.Question)
        msg.setText(f"AI wants to modify {diff_set.files_changed} file(s)")
        msg.setInformativeText(
            f"+{diff_set.total_additions} -{diff_set.total_deletions} lines\n\n"
            "Review the diff in the Diff Viewer panel below."
        )
        approve_btn = msg.addButton("✓  Approve", QMessageBox.ButtonRole.AcceptRole)
        reject_btn = msg.addButton("✗  Reject", QMessageBox.ButtonRole.RejectRole)
        msg.setDefaultButton(reject_btn)

        result = msg.exec()
        return result == QMessageBox.DialogCode.Accepted

    def _on_task_complete(self, result: PipelineResult) -> None:
        self._run_btn.setEnabled(True)
        self._task_progress.setVisible(False)

        if result.success:
            self._task_status.setText("Completed")
            self._ai_chat.add_ai_response("Task completed successfully.")
            if result.diff_set:
                summary = DiffEngine.format_diff_summary(result.diff_set)
                self._ai_chat.add_ai_response(summary)
        else:
            self._task_status.setText(f"Failed: {result.error}")
            self._ai_chat.add_ai_response(f"Task failed: {result.error}")

        if result.diff_set:
            self._diff_viewer.show_diff(result.diff_set)

        if self._editor.current_file and os.path.exists(self._editor.current_file):
            self._editor.load_file(self._editor.current_file)

    def _on_task_error(self, error: str) -> None:
        self._run_btn.setEnabled(True)
        self._task_progress.setVisible(False)
        self._task_status.setText(f"Error: {error}")
        self._ai_chat.add_ai_response(f"Error: {error}")

    def _on_task_status_changed(self, task_id: str, status: str) -> None:
        labels = {
            TaskStatus.PENDING.value: "Pending",
            TaskStatus.PLANNING.value: "Planning...",
            TaskStatus.EXECUTING.value: "Executing...",
            TaskStatus.REVIEWING.value: "Reviewing...",
            TaskStatus.AWAITING_APPROVAL.value: "Awaiting approval",
            TaskStatus.COMPLETED.value: "Completed",
            TaskStatus.FAILED.value: "Failed",
            TaskStatus.CANCELLED.value: "Cancelled",
        }
        display = labels.get(status, status)
        self._task_status.setText(display)
        self._status_label.setText(display)

        if status in (TaskStatus.PLANNING.value, TaskStatus.EXECUTING.value, TaskStatus.REVIEWING.value):
            self._task_progress.setValue(0)
            self._task_progress.setVisible(True)
        elif status in (TaskStatus.COMPLETED.value, TaskStatus.FAILED.value, TaskStatus.CANCELLED.value):
            self._task_progress.setVisible(False)

    def _on_workspace_changed(self, path: str) -> None:
        self._workspace_label.setText(path if path else "No Workspace")

    def _on_error(self, error: str) -> None:
        self._status_label.setText(f"Error: {error}")

    def _handle_chat_message(self, message: str) -> None:
        if not self._workspace_manager.is_active:
            self._ai_chat.add_ai_response("Please open a workspace first.")
            return

        self._ai_chat.add_ai_response("Processing...")

        try:
            messages = [
                {"role": "system", "content": "You are an AI assistant in a professional IDE. Be helpful and concise."},
                {"role": "user", "content": message},
            ]
            response = self._puter_ai.chat_sync(messages)
            self._ai_chat.add_ai_response(response)
        except Exception as exc:
            self._ai_chat.add_ai_response(f"AI error: {exc}")

    def _approve_diff(self) -> None:
        patches = self._patch_system.get_pending_patches()
        if patches:
            patch = patches[0]
            self._patch_system.approve_patch(patch.patch_id)
            self._pipeline.apply_approved_patch(patch.patch_id)
            self._status_label.setText("Changes applied")
            self._diff_viewer.clear()
            if self._editor.current_file and os.path.exists(self._editor.current_file):
                self._editor.load_file(self._editor.current_file)

    def _reject_diff(self) -> None:
        patches = self._patch_system.get_pending_patches()
        if patches:
            patch = patches[0]
            self._patch_system.reject_patch(patch.patch_id, "Rejected by user")
            self._status_label.setText("Changes rejected")
            self._diff_viewer.clear()

    def _update_cursor_label(self, line: int, col: int) -> None:
        self._cursor_label.setText(f"Ln {line}, Col {col}")

    def _update_window_title(self, modified: bool) -> None:
        base = "AI IDE"
        if self._editor.current_file:
            filename = os.path.basename(self._editor.current_file)
            prefix = "* " if modified else ""
            self.setWindowTitle(f"{prefix}{filename} — {base}")
        else:
            self.setWindowTitle(base)

    def _load_models_async(self) -> None:
        def load() -> None:
            try:
                self._model_router.refresh_models()
                self._model_picker.load_models()
            except Exception as exc:
                logger.warning("Failed to load models: %s", exc)

        thread = Thread(target=load, daemon=True)
        thread.start()

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._puter_ai, self)
        if dialog.exec() == SettingsDialog.DialogCode.Accepted:
            self._load_auth_token()

    def _show_about(self) -> None:
        QMessageBox.about(
            self, "About AI IDE",
            "AI IDE — Professional AI-Powered Development Environment\n\n"
            "Built with PySide6 and Puter AI\n"
            "Multi-agent AI system with workspace security",
        )

    def closeEvent(self, event) -> None:
        if self._editor.is_modified:
            reply = QMessageBox.question(
                self, "Unsaved Changes",
                "You have unsaved changes. Save before closing?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Yes:
                self._save_file()
            elif reply == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
        self._workspace_manager.close_workspace()
        event.accept()
