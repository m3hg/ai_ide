"""Professional dark theme - Cursor/Kiro-inspired styling."""

from __future__ import annotations

CURSOR_THEME = """
/* ===== MAIN WINDOW ===== */
QMainWindow {
    background-color: #0d1117;
    color: #c9d1d9;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

/* ===== MENU BAR ===== */
QMenuBar {
    background-color: #0d1117;
    color: #8b949e;
    border: none;
    padding: 0;
    height: 30px;
    font-size: 13px;
}
QMenuBar::item {
    padding: 6px 10px;
    background-color: transparent;
    border-radius: 4px;
    margin: 2px 1px;
}
QMenuBar::item:selected {
    background-color: #161b22;
    color: #c9d1d9;
}
QMenu {
    background-color: #161b22;
    color: #c9d1d9;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 6px;
}
QMenu::item {
    padding: 6px 32px 6px 12px;
    border-radius: 4px;
    font-size: 13px;
}
QMenu::item:selected {
    background-color: #1f6feb33;
    color: #58a6ff;
}
QMenu::separator {
    height: 1px;
    background: #30363d;
    margin: 4px 8px;
}

/* ===== TOOLBAR ===== */
QToolBar {
    background-color: #0d1117;
    border: none;
    border-bottom: 1px solid #21262d;
    padding: 4px 8px;
    spacing: 6px;
}
QToolBar::separator {
    background-color: #30363d;
    width: 1px;
    margin: 4px 6px;
}

/* ===== ACTIVITY BAR ===== */
QWidget#activity_bar {
    background-color: #0d1117;
    border-right: 1px solid #21262d;
}
QPushButton#activity_btn {
    background-color: transparent;
    color: #484f58;
    border: none;
    border-radius: 0;
    padding: 0;
    width: 48px;
    height: 48px;
    font-size: 20px;
}
QPushButton#activity_btn:hover {
    color: #c9d1d9;
    background-color: transparent;
}
QPushButton#activity_btn:checked {
    color: #c9d1d9;
    background-color: transparent;
}
QPushButton#activity_btn::indicator {
    width: 2px;
    background-color: #58a6ff;
}

/* ===== SIDEBAR ===== */
QWidget#sidebar {
    background-color: #0d1117;
    border-right: 1px solid #21262d;
}

/* ===== BUTTONS ===== */
QPushButton {
    background-color: #21262d;
    color: #c9d1d9;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 13px;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}
QPushButton:hover {
    background-color: #30363d;
    border-color: #484f58;
}
QPushButton:pressed {
    background-color: #388bfd33;
    border-color: #58a6ff;
}
QPushButton:disabled {
    background-color: #161b22;
    color: #484f58;
    border-color: #21262d;
}
QPushButton#primary {
    background-color: #238636;
    color: #ffffff;
    border: 1px solid #2ea043;
    font-weight: 600;
}
QPushButton#primary:hover {
    background-color: #2ea043;
}
QPushButton#primary:pressed {
    background-color: #1a7f37;
}
QPushButton#danger {
    background-color: transparent;
    color: #f85149;
    border: 1px solid #f8514933;
}
QPushButton#danger:hover {
    background-color: #f8514922;
}
QPushButton#success {
    background-color: transparent;
    color: #3fb950;
    border: 1px solid #3fb95033;
}
QPushButton#success:hover {
    background-color: #3fb95022;
}
QPushButton#ghost {
    background-color: transparent;
    color: #8b949e;
    border: none;
    padding: 4px 8px;
}
QPushButton#ghost:hover {
    background-color: #161b22;
    color: #c9d1d9;
}
QPushButton#icon_btn {
    background-color: transparent;
    color: #8b949e;
    border: none;
    border-radius: 6px;
    padding: 6px;
    width: 32px;
    height: 32px;
}
QPushButton#icon_btn:hover {
    background-color: #161b22;
    color: #c9d1d9;
}

/* ===== LINE EDITS ===== */
QLineEdit {
    background-color: #0d1117;
    color: #c9d1d9;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 7px 10px;
    font-size: 13px;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}
QLineEdit:focus {
    border-color: #58a6ff;
    outline: none;
    box-shadow: 0 0 0 2px #58a6ff33;
}
QLineEdit:disabled {
    background-color: #161b22;
    color: #484f58;
}
QLineEdit#search {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 6px;
}
QLineEdit#search:focus {
    border-color: #58a6ff;
}
QLineEdit#task_input {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 13px;
}

/* ===== TEXT EDITS ===== */
QPlainTextEdit, QTextEdit {
    background-color: #0d1117;
    color: #c9d1d9;
    border: none;
    font-family: 'JetBrains Mono', 'Cascadia Code', 'Fira Code', 'Consolas', monospace;
    font-size: 14px;
    line-height: 1.6;
    selection-background-color: #264f78;
    padding: 0;
}
QPlainTextEdit {
    padding: 8px;
}
QTextEdit {
    padding: 8px;
}

/* ===== COMBO BOXES ===== */
QComboBox {
    background-color: #161b22;
    color: #c9d1d9;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    min-width: 140px;
}
QComboBox:hover {
    border-color: #484f58;
}
QComboBox::drop-down {
    border: none;
    padding-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #161b22;
    color: #c9d1d9;
    border: 1px solid #30363d;
    border-radius: 6px;
    selection-background-color: #1f6feb33;
    outline: none;
    padding: 4px;
}

/* ===== TREE WIDGET (FILE TREE) ===== */
QTreeWidget {
    background-color: #0d1117;
    color: #c9d1d9;
    border: none;
    font-size: 13px;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    outline: none;
    padding: 4px 0;
}
QTreeWidget::item {
    padding: 4px 8px;
    border-radius: 4px;
    margin: 0 4px;
}
QTreeWidget::item:hover {
    background-color: #161b22;
}
QTreeWidget::item:selected {
    background-color: #1f6feb33;
    color: #58a6ff;
}
QTreeWidget::branch:selected {
    background-color: #1f6feb33;
}

/* ===== TAB WIDGET ===== */
QTabWidget::pane {
    border: none;
    background-color: #0d1117;
}
QTabWidget::tab-bar {
    left: 0;
}
QTabBar::tab {
    background-color: #0d1117;
    color: #484f58;
    padding: 8px 16px;
    border: none;
    border-bottom: 2px solid transparent;
    font-size: 13px;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}
QTabBar::tab:selected {
    color: #c9d1d9;
    border-bottom: 2px solid #58a6ff;
    background-color: #0d1117;
}
QTabBar::tab:hover:!selected {
    color: #8b949e;
    background-color: #161b22;
}

/* ===== EDITOR TABS ===== */
QTabBar#editor_tabs::tab {
    background-color: #0d1117;
    color: #484f58;
    padding: 8px 20px 8px 12px;
    border: none;
    border-right: 1px solid #21262d;
    font-size: 13px;
    min-width: 120px;
    max-width: 200px;
}
QTabBar#editor_tabs::tab:selected {
    color: #c9d1d9;
    background-color: #0d1117;
    border-bottom: 1px solid #58a6ff;
}
QTabBar#editor_tabs::tab:hover:!selected {
    background-color: #161b22;
    color: #8b949e;
}

/* ===== SPLITTER ===== */
QSplitter::handle {
    background-color: #21262d;
}
QSplitter::handle:hover {
    background-color: #30363d;
}
QSplitter::handle:horizontal {
    width: 1px;
}
QSplitter::handle:vertical {
    height: 1px;
}

/* ===== SCROLL BARS ===== */
QScrollBar:vertical {
    background-color: transparent;
    width: 10px;
}
QScrollBar::handle:vertical {
    background-color: #30363d;
    border-radius: 5px;
    min-height: 30px;
    margin: 2px;
}
QScrollBar::handle:vertical:hover {
    background-color: #484f58;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background-color: transparent;
    height: 10px;
}
QScrollBar::handle:horizontal {
    background-color: #30363d;
    border-radius: 5px;
    min-width: 30px;
    margin: 2px;
}
QScrollBar::handle:horizontal:hover {
    background-color: #484f58;
}

/* ===== STATUS BAR ===== */
QStatusBar {
    background-color: #0d1117;
    color: #8b949e;
    border-top: 1px solid #21262d;
    font-size: 12px;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    padding: 0 8px;
}

/* ===== LABELS ===== */
QLabel {
    color: #c9d1d9;
    font-size: 13px;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}
QLabel#section_title {
    color: #8b949e;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    padding: 8px 12px 4px;
}
QLabel#workspace_path {
    color: #3fb950;
    font-size: 11px;
    font-weight: 500;
    padding: 0 8px;
}
QLabel#status_info {
    color: #58a6ff;
    font-size: 12px;
}
QLabel#status_error {
    color: #f85149;
    font-size: 12px;
}
QLabel#status_success {
    color: #3fb950;
    font-size: 12px;
}

/* ===== GROUP BOX ===== */
QGroupBox {
    color: #c9d1d9;
    border: 1px solid #21262d;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 20px;
    font-weight: 600;
    font-size: 13px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #8b949e;
}

/* ===== PROGRESS BAR ===== */
QProgressBar {
    background-color: #161b22;
    border: none;
    border-radius: 4px;
    text-align: center;
    color: #c9d1d9;
    height: 4px;
}
QProgressBar::chunk {
    background-color: #58a6ff;
    border-radius: 4px;
}

/* ===== TOOLTIP ===== */
QToolTip {
    background-color: #161b22;
    color: #c9d1d9;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

/* ===== DIALOG ===== */
QDialog {
    background-color: #0d1117;
    color: #c9d1d9;
}

/* ===== MESSAGE BOX ===== */
QMessageBox {
    background-color: #0d1117;
    color: #c9d1d9;
}

/* ===== CHECKBOX ===== */
QCheckBox {
    color: #c9d1d9;
    spacing: 8px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #30363d;
    border-radius: 4px;
    background-color: #0d1117;
}
QCheckBox::indicator:checked {
    background-color: #58a6ff;
    border-color: #58a6ff;
}

/* ===== LIST WIDGET ===== */
QListWidget {
    background-color: #0d1117;
    color: #c9d1d9;
    border: none;
    outline: none;
    padding: 4px;
}
QListWidget::item {
    padding: 6px 8px;
    border-radius: 4px;
    margin: 1px 0;
}
QListWidget::item:hover {
    background-color: #161b22;
}
QListWidget::item:selected {
    background-color: #1f6feb33;
    color: #58a6ff;
}

/* ===== FILE TREE HEADER ===== */
QWidget#tree_header {
    background-color: #0d1117;
    border-bottom: 1px solid #21262d;
}
QPushButton#tree_header_btn {
    background-color: transparent;
    color: #8b949e;
    border: none;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    padding: 8px 12px;
}

/* ===== CHAT MESSAGES ===== */
QWidget#chat_user {
    background-color: #161b22;
    border-radius: 8px;
}
QWidget#chat_ai {
    background-color: #0d1117;
    border-radius: 8px;
}

/* ===== DIFF VIEWER ===== */
QTextEdit#diff_unified {
    background-color: #0d1117;
    font-family: 'JetBrains Mono', 'Cascadia Code', 'Consolas', monospace;
    font-size: 13px;
}

/* ===== TERMINAL ===== */
QTextEdit#terminal_output {
    background-color: #010409;
    color: #c9d1d9;
    font-family: 'JetBrains Mono', 'Cascadia Code', 'Consolas', monospace;
    font-size: 13px;
    border: none;
    padding: 8px;
}
"""
