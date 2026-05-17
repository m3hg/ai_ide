"""AI chat panel for interactive AI conversations."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from utils.state_manager import app_state


class ChatMessage(QWidget):
    """Single chat message widget."""

    def __init__(self, role: str, content: str, parent=None) -> None:
        super().__init__(parent)
        self._role = role
        self._content = content
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(4)

        header = QHBoxLayout()
        role_label = QLabel(self._role.upper())
        if self._role == "user":
            role_label.setStyleSheet("color: #58a6ff; font-weight: 600; font-size: 11px;")
        elif self._role == "ai":
            role_label.setStyleSheet("color: #3fb950; font-weight: 600; font-size: 11px;")
        else:
            role_label.setStyleSheet("color: #8b949e; font-weight: 600; font-size: 11px;")
        header.addWidget(role_label)

        time_label = QLabel(time.strftime("%H:%M"))
        time_label.setStyleSheet("color: #484f58; font-size: 10px;")
        header.addStretch()
        header.addWidget(time_label)
        layout.addLayout(header)

        content_label = QLabel(self._content)
        content_label.setWordWrap(True)
        content_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        if self._role == "user":
            content_label.setStyleSheet(
                "color: #c9d1d9; font-size: 13px; padding: 8px 12px;"
                "background-color: #161b22; border-radius: 8px;"
                "border: 1px solid #21262d;"
            )
        elif self._role == "ai":
            content_label.setStyleSheet(
                "color: #c9d1d9; font-size: 13px; padding: 8px 12px;"
                "background-color: #0d1117; border-radius: 8px;"
                "border: 1px solid #21262d;"
            )
        else:
            content_label.setStyleSheet(
                "color: #8b949e; font-size: 12px; padding: 6px 10px;"
                "background-color: transparent; font-style: italic;"
            )
        layout.addWidget(content_label)


class AIChatPanel(QWidget):
    """AI chat panel for interactive conversations."""

    message_sent = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._init_ui()
        app_state.chat_message_received.connect(self._on_chat_message)

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(12, 8, 12, 8)

        title = QLabel("AI CHAT")
        title.setStyleSheet("color: #8b949e; font-size: 11px; font-weight: 600; letter-spacing: 0.5px;")
        header.addWidget(title)

        header.addStretch()

        self._clear_btn = QPushButton("Clear")
        self._clear_btn.setObjectName("ghost")
        self._clear_btn.setFixedSize(50, 24)
        self._clear_btn.clicked.connect(self._clear_chat)
        header.addWidget(self._clear_btn)

        layout.addLayout(header)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setStyleSheet(
            "QScrollArea { border: none; background-color: #0d1117; }"
        )

        self._messages_container = QWidget()
        self._messages_layout = QVBoxLayout(self._messages_container)
        self._messages_layout.setContentsMargins(0, 0, 0, 0)
        self._messages_layout.setSpacing(2)
        self._messages_layout.addStretch()

        self._scroll.setWidget(self._messages_container)
        layout.addWidget(self._scroll)

        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(8, 4, 8, 8)

        self._input = QLineEdit()
        self._input.setPlaceholderText("Ask AI anything...")
        self._input.returnPressed.connect(self._send_message)
        self._input.setStyleSheet("""
            QLineEdit {
                background-color: #161b22;
                color: #c9d1d9;
                border: 1px solid #30363d;
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #58a6ff;
            }
        """)
        input_layout.addWidget(self._input)

        self._send_btn = QPushButton("Send")
        self._send_btn.setObjectName("primary")
        self._send_btn.setFixedSize(60, 34)
        self._send_btn.clicked.connect(self._send_message)
        input_layout.addWidget(self._send_btn)

        layout.addLayout(input_layout)

    def _send_message(self) -> None:
        text = self._input.text().strip()
        if not text:
            return

        self._add_message("user", text)
        self._input.clear()
        self.message_sent.emit(text)

    def _add_message(self, role: str, content: str) -> None:
        msg = ChatMessage(role, content)
        self._messages_layout.insertWidget(
            self._messages_layout.count() - 1, msg
        )
        self._scroll.verticalScrollBar().setValue(
            self._scroll.verticalScrollBar().maximum()
        )

    def _on_chat_message(self, role: str, content: str) -> None:
        self._add_message(role, content)

    def _clear_chat(self) -> None:
        while self._messages_layout.count() > 1:
            item = self._messages_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def add_ai_response(self, content: str) -> None:
        """Add an AI response message."""
        self._add_message("ai", content)

    def add_system_message(self, content: str) -> None:
        """Add a system message."""
        self._add_message("system", content)
