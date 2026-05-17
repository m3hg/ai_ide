"""Code editor panel with syntax highlighting and file management."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextFormat,
)
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

PYTHON_KEYWORDS = frozenset({
    "and", "as", "assert", "async", "await", "break", "class", "continue",
    "def", "del", "elif", "else", "except", "finally", "for", "from",
    "global", "if", "import", "in", "is", "lambda", "nonlocal", "not",
    "or", "pass", "raise", "return", "try", "while", "with", "yield",
    "True", "False", "None",
})

JS_KEYWORDS = frozenset({
    "async", "await", "break", "case", "catch", "class", "const", "continue",
    "debugger", "default", "delete", "do", "else", "export", "extends",
    "finally", "for", "function", "if", "import", "in", "instanceof",
    "let", "new", "of", "return", "static", "super", "switch", "this",
    "throw", "try", "typeof", "var", "void", "while", "with", "yield",
    "true", "false", "null", "undefined",
})

LANGUAGE_KEYWORDS = {
    ".py": PYTHON_KEYWORDS,
    ".pyw": PYTHON_KEYWORDS,
    ".js": JS_KEYWORDS,
    ".jsx": JS_KEYWORDS,
    ".ts": JS_KEYWORDS,
    ".tsx": JS_KEYWORDS,
    ".mjs": JS_KEYWORDS,
}


class CodeHighlighter(QSyntaxHighlighter):
    """Syntax highlighter for code files."""

    def __init__(self, document, language: str = "python") -> None:
        super().__init__(document)
        self._language = language
        self._formats = self._create_formats()

    def _create_formats(self) -> dict[str, QTextCharFormat]:
        keyword_fmt = QTextCharFormat()
        keyword_fmt.setForeground(QColor("#ff7b72"))
        keyword_fmt.setFontWeight(700)

        string_fmt = QTextCharFormat()
        string_fmt.setForeground(QColor("#a5d6ff"))

        comment_fmt = QTextCharFormat()
        comment_fmt.setForeground(QColor("#8b949e"))
        comment_fmt.setFontItalic(True)

        number_fmt = QTextCharFormat()
        number_fmt.setForeground(QColor("#79c0ff"))

        function_fmt = QTextCharFormat()
        function_fmt.setForeground(QColor("#d2a8ff"))

        return {
            "keyword": keyword_fmt,
            "string": string_fmt,
            "comment": comment_fmt,
            "number": number_fmt,
            "function": function_fmt,
        }

    def highlightBlock(self, text: str) -> None:
        keywords = LANGUAGE_KEYWORDS.get(
            f".{self._language}",
            PYTHON_KEYWORDS,
        )

        in_string = False
        string_char = None

        i = 0
        while i < len(text):
            char = text[i]

            if in_string:
                if char == "\\":
                    i += 2
                    continue
                if char == string_char:
                    self.setFormat(
                        text.find(string_char),
                        i + 1 - text.find(string_char),
                        self._formats["string"],
                    )
                    in_string = False
                i += 1
                continue

            if char in ('"', "'"):
                rest = text[i:]
                if rest.startswith('"""') or rest.startswith("'''"):
                    string_char = rest[:3]
                    end = text.find(string_char, i + 3)
                    if end != -1:
                        self.setFormat(i, end + 3 - i, self._formats["string"])
                        i = end + 3
                    else:
                        self.setFormat(i, len(text) - i, self._formats["string"])
                        break
                    continue
                string_char = char
                in_string = True
                i += 1
                continue

            if char == "#":
                self.setFormat(i, len(text) - i, self._formats["comment"])
                break

            if char == "/" and i + 1 < len(text) and text[i + 1] == "/":
                self.setFormat(i, len(text) - i, self._formats["comment"])
                break

            if char.isdigit() or (char == "." and i + 1 < len(text) and text[i + 1].isdigit()):
                start = i
                while i < len(text) and (text[i].isdigit() or text[i] in ".xXaAbBcCdDeEfFoO"):
                    i += 1
                self.setFormat(start, i - start, self._formats["number"])
                continue

            if char.isalpha() or char == "_":
                start = i
                while i < len(text) and (text[i].isalnum() or text[i] == "_"):
                    i += 1
                word = text[start:i]

                if word in keywords:
                    self.setFormat(start, i - start, self._formats["keyword"])
                elif i < len(text) and text[i] == "(":
                    self.setFormat(start, i - start, self._formats["function"])
                continue

            i += 1


class LineNumberArea(QWidget):
    """Line number gutter for the code editor."""

    def __init__(self, editor: QPlainTextEdit) -> None:
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self):
        return self._editor.sizeHint()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(event.rect(), QColor("#0d1117"))

        block = self._editor.firstVisibleBlock()
        block_number = block.blockNumber()
        top = self._editor.blockBoundingGeometry(block).translated(
            self._editor.contentOffset()
        ).top()
        bottom = top + self._editor.blockBoundingRect(block).height()

        font_metrics = self._editor.fontMetrics()
        line_height = font_metrics.height()

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                painter.setPen(QColor("#484f58"))
                painter.drawText(
                    0,
                    int(top),
                    self.width() - 4,
                    line_height,
                    Qt.AlignmentFlag.AlignRight,
                    number,
                )
            block = block.next()
            top = bottom
            bottom = top + self._editor.blockBoundingRect(block).height()
            block_number += 1


class CodeEditor(QPlainTextEdit):
    """Professional code editor with line numbers and syntax highlighting."""

    file_modified = Signal(bool)
    cursor_position_changed = Signal(int, int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._current_file: str | None = None
        self._is_modified = False
        self._highlighter: CodeHighlighter | None = None

        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)

        font = QFont("Consolas", 14)
        self.setFont(font)

        self._line_number_area = LineNumberArea(self)
        self.blockCountChanged.connect(self._update_line_number_area_width)
        self.updateRequest.connect(self._update_line_number_area)
        self.cursorPositionChanged.connect(self._highlight_current_line)
        self.cursorPositionChanged.connect(self._on_cursor_position)
        self.textChanged.connect(self._on_text_changed)

        self._update_line_number_area_width(0)
        self._highlight_current_line()

    def _update_line_number_area_width(self, _new_block_count: int = 0) -> None:
        digits = 1
        max_num = max(1, self.blockCount())
        while max_num >= 10:
            max_num //= 10
            digits += 1
        space = 12 + self.fontMetrics().horizontalAdvance("9") * digits
        self.setViewportMargins(space, 0, 0, 0)

    def _update_line_number_area(self, rect, dy: int) -> None:
        if dy:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(
                0, rect.y(), self._line_number_area.width(), rect.height()
            )
        if rect.contains(self.viewport().rect()):
            self._update_line_number_area_width(0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_number_area.setGeometry(
            cr.left(), cr.top(), self._line_number_area.width(), cr.height()
        )

    def _highlight_current_line(self) -> None:
        extras = []
        if not self.isReadOnly():
            selection = QTextEdit.ExtraSelection()
            line_color = QColor("#161b22")
            selection.format.setBackground(line_color)
            selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            selection.cursor = self.textCursor()
            selection.cursor.clearSelection()
            extras.append(selection)
        self.setExtraSelections(extras)

    def _on_cursor_position(self) -> None:
        cursor = self.textCursor()
        self.cursor_position_changed.emit(cursor.blockNumber() + 1, cursor.columnNumber())

    def _on_text_changed(self) -> None:
        self._is_modified = True
        self.file_modified.emit(True)

    def load_file(self, file_path: str) -> bool:
        """Load a file into the editor."""
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as fh:
                content = fh.read()
            self.setPlainText(content)
            self._current_file = file_path
            self._is_modified = False
            self.file_modified.emit(False)
            self._setup_highlighting(file_path)
            self.moveCursor(self.textCursor().MoveOperation.Start)
            return True
        except (OSError, IOError) as exc:
            self.setPlainText(f"Error loading file: {exc}")
            return False

    def save_file(self, file_path: str | None = None) -> bool:
        """Save the current content to a file."""
        target = file_path or self._current_file
        if not target:
            return False

        try:
            content = self.toPlainText()
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(content)
            self._is_modified = False
            self.file_modified.emit(False)
            return True
        except (OSError, IOError) as exc:
            return False

    @property
    def current_file(self) -> str | None:
        return self._current_file

    @property
    def is_modified(self) -> bool:
        return self._is_modified

    def _setup_highlighting(self, file_path: str) -> None:
        """Set up syntax highlighting based on file extension."""
        ext = Path(file_path).suffix.lower().lstrip(".")
        if self._highlighter:
            del self._highlighter
        self._highlighter = CodeHighlighter(self.document(), language=ext)

    def get_selected_text(self) -> str:
        """Get currently selected text."""
        return self.textCursor().selectedText()

    def insert_text(self, text: str) -> None:
        """Insert text at the current cursor position."""
        cursor = self.textCursor()
        cursor.insertText(text)
