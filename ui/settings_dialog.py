"""Settings dialog for configuring Puter auth token and other options."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class SettingsDialog(QDialog):
    """Settings dialog for application configuration."""

    def __init__(self, puter_ai, parent=None) -> None:
        super().__init__(parent)
        self._puter_ai = puter_ai
        self.setWindowTitle("Settings")
        self.setMinimumWidth(500)
        self.setModal(True)
        self._init_ui()
        self._load_settings()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        title = QLabel("Settings")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #e2e8f0;")
        layout.addWidget(title)

        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        form_layout.setContentsMargins(0, 8, 0, 8)

        self._token_input = QLineEdit()
        self._token_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._token_input.setPlaceholderText("Enter your Puter auth token...")
        self._token_input.setMinimumHeight(36)
        self._token_input.setStyleSheet("""
            QLineEdit {
                background-color: #1e293b;
                color: #e2e8f0;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #6366f1;
            }
        """)
        form_layout.addRow("Puter Auth Token", self._token_input)

        token_help = QLabel(
            'Get your token from <a href="https://puter.com">puter.com</a> '
            "→ Settings → Developer → Auth Token"
        )
        token_help.setOpenExternalLinks(True)
        token_help.setStyleSheet("color: #94a3b8; font-size: 11px;")
        token_help.setWordWrap(True)
        form_layout.addRow("", token_help)

        layout.addLayout(form_layout)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self._test_btn = QPushButton("Test Connection")
        self._test_btn.setStyleSheet("""
            QPushButton {
                background-color: #334155;
                color: #e2e8f0;
                border: 1px solid #475569;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
        """)
        self._test_btn.clicked.connect(self._test_connection)
        btn_layout.addWidget(self._test_btn)

        self._save_btn = QPushButton("Save")
        self._save_btn.setStyleSheet("""
            QPushButton {
                background-color: #6366f1;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px 24px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #818cf8;
            }
        """)
        self._save_btn.clicked.connect(self._save_settings)
        btn_layout.addWidget(self._save_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #94a3b8;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #1e293b;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        layout.addLayout(btn_layout)

    def _load_settings(self) -> None:
        stored = self._puter_ai.kv.get("settings:auth_token")
        if stored:
            self._token_input.setText(stored)

    def _test_connection(self) -> None:
        token = self._token_input.text().strip()
        if not token:
            QMessageBox.warning(self, "Error", "Please enter an auth token first.")
            return

        self._test_btn.setEnabled(False)
        self._test_btn.setText("Testing...")

        import requests
        try:
            session = requests.Session()
            session.headers.update({
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
            })
            resp = session.post(
                "https://api.puter.com/puterai/openai/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "Say 'connected'"}],
                    "model": "openai/gpt-5-nano",
                    "max_tokens": 10,
                },
                timeout=15,
            )
            resp.raise_for_status()
            QMessageBox.information(self, "Success", "Connection successful! Puter AI is working.")
        except requests.exceptions.HTTPError as exc:
            if resp.status_code == 401:
                QMessageBox.critical(self, "Auth Error", "Invalid auth token. Please check your token and try again.")
            else:
                QMessageBox.critical(self, "Error", f"HTTP error: {exc}")
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Connection failed: {exc}")
        finally:
            self._test_btn.setEnabled(True)
            self._test_btn.setText("Test Connection")

    def _save_settings(self) -> None:
        token = self._token_input.text().strip()
        if token:
            self._puter_ai.kv.set("settings:auth_token", token)
            self._puter_ai._api_key = token
            if token:
                self._puter_ai._session.headers["Authorization"] = f"Bearer {token}"
        else:
            self._puter_ai.kv.delete("settings:auth_token")
            self._puter_ai._api_key = None
            self._puter_ai._session.headers.pop("Authorization", None)
        self.accept()

    def get_token(self) -> str | None:
        return self._token_input.text().strip() or None
