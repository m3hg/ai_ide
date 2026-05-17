"""Terminal panel with workspace-scoped command execution."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from threading import Thread

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from utils.security import SecurityViolation, normalize_path, validate_command
from utils.state_manager import app_state

logger = logging.getLogger(__name__)


class TerminalWorker(QThread):
    """Background thread for terminal command execution."""

    output_received = Signal(str)
    finished = Signal(int)
    error_occurred = Signal(str)

    def __init__(self, command: str, cwd: str) -> None:
        super().__init__()
        self._command = command
        self._cwd = cwd
        self._process: subprocess.Popen | None = None

    def run(self) -> None:
        try:
            self._process = subprocess.Popen(
                self._command,
                shell=True,
                cwd=self._cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.PIPE,
                text=True,
                bufsize=1,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )

            if self._process.stdout:
                for line in iter(self._process.stdout.readline, ""):
                    if line:
                        self.output_received.emit(line.rstrip("\n"))

            self._process.wait()
            self.finished.emit(self._process.returncode or 0)

        except Exception as exc:
            self.error_occurred.emit(str(exc))

    def stop(self) -> None:
        if self._process:
            self._process.terminate()


class TerminalPanel(QWidget):
    """Terminal panel for workspace-scoped command execution."""

    command_executed = Signal(str, int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._workspace_path: str | None = None
        self._worker: TerminalWorker | None = None
        self._is_running = False
        self._init_ui()
        app_state.terminal_output.connect(self._append_output)

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(12, 6, 12, 6)

        title = QLabel("TERMINAL")
        title.setStyleSheet("color: #8b949e; font-size: 11px; font-weight: 600; letter-spacing: 0.5px;")
        header.addWidget(title)

        self._cwd_label = QLabel("")
        self._cwd_label.setStyleSheet("color: #484f58; font-size: 11px;")
        header.addWidget(self._cwd_label)

        header.addStretch()

        self._clear_btn = QPushButton("Clear")
        self._clear_btn.setObjectName("ghost")
        self._clear_btn.setFixedSize(50, 24)
        self._clear_btn.clicked.connect(self._clear_terminal)
        header.addWidget(self._clear_btn)

        self._stop_btn = QPushButton("Stop")
        self._stop_btn.setObjectName("danger")
        self._stop_btn.setFixedSize(50, 24)
        self._stop_btn.setEnabled(False)
        self._stop_btn.clicked.connect(self._stop_command)
        header.addWidget(self._stop_btn)

        layout.addLayout(header)

        self._output = QTextEdit()
        self._output.setObjectName("terminal_output")
        self._output.setReadOnly(True)
        font = QFont("Consolas", 13)
        self._output.setFont(font)
        layout.addWidget(self._output)

        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(8, 4, 8, 6)

        self._prompt_label = QLabel("$")
        self._prompt_label.setStyleSheet("color: #3fb950; font-weight: bold; font-size: 13px;")
        input_layout.addWidget(self._prompt_label)

        self._input = QLineEdit()
        self._input.setPlaceholderText("Enter command...")
        self._input.returnPressed.connect(self._execute_command)
        input_layout.addWidget(self._input)

        self._run_btn = QPushButton("Run")
        self._run_btn.setObjectName("primary")
        self._run_btn.setFixedSize(50, 30)
        self._run_btn.clicked.connect(self._execute_command)
        input_layout.addWidget(self._run_btn)

        layout.addLayout(input_layout)

    def set_workspace(self, workspace_path: str) -> None:
        """Set the workspace for terminal execution."""
        self._workspace_path = normalize_path(workspace_path)
        self._cwd_label.setText(os.path.basename(workspace_path))

    def _execute_command(self) -> None:
        command = self._input.text().strip()
        if not command:
            return

        if self._is_running:
            self._append_output("A command is already running.")
            return

        if not self._workspace_path:
            self._append_output("Error: No workspace is open.")
            return

        is_safe, reason = validate_command(command, self._workspace_path)
        if not is_safe:
            self._append_output(f"Blocked: {reason}")
            return

        self._input.clear()
        self._append_output(f"$ {command}")

        self._is_running = True
        self._stop_btn.setEnabled(True)
        self._run_btn.setEnabled(False)

        self._worker = TerminalWorker(command, self._workspace_path)
        self._worker.output_received.connect(self._append_output)
        self._worker.finished.connect(self._on_command_finished)
        self._worker.error_occurred.connect(self._on_command_error)
        self._worker.start()

    def _on_command_finished(self, return_code: int) -> None:
        self._is_running = False
        self._stop_btn.setEnabled(False)
        self._run_btn.setEnabled(True)
        self._append_output(f"\nProcess exited with code {return_code}\n")
        self.command_executed.emit("", return_code)

    def _on_command_error(self, error: str) -> None:
        self._is_running = False
        self._stop_btn.setEnabled(False)
        self._run_btn.setEnabled(True)
        self._append_output(f"Error: {error}\n")

    def _stop_command(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self._append_output("\nCommand stopped.\n")

    def _append_output(self, text: str) -> None:
        self._output.moveCursor(self._output.textCursor().MoveOperation.End)
        self._output.insertPlainText(text + "\n")
        self._output.moveCursor(self._output.textCursor().MoveOperation.End)

    def _clear_terminal(self) -> None:
        self._output.clear()
