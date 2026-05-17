"""AI IDE - Professional AI-Powered Development Environment.

Entry point for the desktop application.
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow
from ui.theme import CURSOR_THEME

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("ai_ide.log", encoding="utf-8"),
    ],
)

logger = logging.getLogger(__name__)


def main() -> int:
    """Application entry point."""
    app = QApplication(sys.argv)
    app.setApplicationName("AI IDE")
    app.setOrganizationName("AI IDE")
    app.setApplicationVersion("1.0.0")

    app.setFont(QFont("Segoe UI", 10))

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
