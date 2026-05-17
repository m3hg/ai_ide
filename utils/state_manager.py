"""Shared state manager for inter-agent communication and application state."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from PySide6.QtCore import QObject, Signal


class TaskStatus(Enum):
    """Status of a task in the pipeline."""

    PENDING = "pending"
    PLANNING = "planning"
    EXECUTING = "executing"
    REVIEWING = "reviewing"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class AgentResult:
    """Structured result from an agent execution."""

    agent_name: str
    success: bool
    data: Any = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


@dataclass
class TaskContext:
    """Context for a running task."""

    task_id: str
    user_input: str
    status: TaskStatus = TaskStatus.PENDING
    results: list[AgentResult] = field(default_factory=list)
    current_agent: str | None = None
    error: str | None = None
    started_at: float = field(default_factory=time.time)
    completed_at: float | None = None


class AppState(QObject):
    """Centralized application state with Qt signal support for UI updates."""

    task_status_changed = Signal(str, str)
    file_opened = Signal(str)
    file_saved = Signal(str)
    workspace_changed = Signal(str)
    agent_result_received = Signal(str, bool, str)
    terminal_output = Signal(str)
    chat_message_received = Signal(str, str)
    diff_generated = Signal(str)
    error_occurred = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.RLock()
        self._state: dict[str, Any] = {}
        self._active_tasks: dict[str, TaskContext] = {}
        self._workspace_path: str | None = None
        self._open_files: dict[str, str] = {}
        self._current_file: str | None = None
        self._audit_log: list[dict[str, Any]] = []

    @property
    def workspace_path(self) -> str | None:
        with self._lock:
            return self._workspace_path

    @workspace_path.setter
    def workspace_path(self, path: str | None) -> None:
        with self._lock:
            self._workspace_path = path
        self.workspace_changed.emit(path or "")

    @property
    def current_file(self) -> str | None:
        with self._lock:
            return self._current_file

    @current_file.setter
    def current_file(self, path: str | None) -> None:
        with self._lock:
            self._current_file = path
        if path:
            self.file_opened.emit(path)

    def set_state(self, key: str, value: Any) -> None:
        with self._lock:
            self._state[key] = value

    def get_state(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._state.get(key, default)

    def add_task(self, context: TaskContext) -> None:
        with self._lock:
            self._active_tasks[context.task_id] = context
        self.task_status_changed.emit(context.task_id, context.status.value)

    def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        with self._lock:
            if task_id in self._active_tasks:
                self._active_tasks[task_id].status = status
                if status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
                    self._active_tasks[task_id].completed_at = time.time()
        self.task_status_changed.emit(task_id, status.value)

    def get_task(self, task_id: str) -> TaskContext | None:
        with self._lock:
            return self._active_tasks.get(task_id)

    def add_agent_result(self, task_id: str, result: AgentResult) -> None:
        with self._lock:
            if task_id in self._active_tasks:
                self._active_tasks[task_id].results.append(result)
        self.agent_result_received.emit(result.agent_name, result.success, result.error or "")

    def add_audit_entry(self, action: str, details: str, agent: str = "system") -> None:
        entry = {
            "timestamp": time.time(),
            "action": action,
            "details": details,
            "agent": agent,
        }
        with self._lock:
            self._audit_log.append(entry)

    def get_audit_log(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._audit_log)

    def register_open_file(self, path: str, content: str) -> None:
        with self._lock:
            self._open_files[path] = content

    def get_open_file_content(self, path: str) -> str | None:
        with self._lock:
            return self._open_files.get(path)

    def clear_open_file(self, path: str) -> None:
        with self._lock:
            self._open_files.pop(path, None)


app_state = AppState()
