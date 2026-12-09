"""Вкладка «Код»: файли гри ліворуч, редактор з номерами рядків і підсвічуванням GDScript праворуч."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDir, QRect, QRegularExpression, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor, QFont, QKeySequence, QPainter, QShortcut, QSyntaxHighlighter, QTextCharFormat, QTextFormat,
)
from PySide6.QtWidgets import (
    QFileSystemModel, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSplitter, QTextEdit, QTreeView,
    QVBoxLayout, QWidget,
)

from . import theme

TEXT_SUFFIXES = {".gd", ".tscn", ".tres", ".gdshader", ".cfg", ".godot", ".json", ".md", ".txt", ".import", ".cs"}

GD_KEYWORDS = (
    "and as assert await break breakpoint class class_name const continue elif else enum export extends for func "
    "if in is match not onready or pass preload return self setget signal static super tool var void while yield "
    "true false null"
).split()
GD_TYPES = ("int float bool String Vector2 Vector3 Color Node Node2D Node3D CharacterBody3D RigidBody3D Area3D "
            "Camera3D MeshInstance3D Array Dictionary Input Transform3D Basis PackedScene Resource").split()

SYNTAX = {
    "light": {"keyword": "#c2410c", "type": "#0e7490", "string": "#15803d", "comment": "#8b93a1",
              "number": "#7c3aed", "func": "#1d4ed8", "decorator": "#b45309"},
    "dark": {"keyword": "#ff9d5c", "type": "#5fd3e6", "string": "#8bd17c", "comment": "#6c7280",
             "number": "#c79bff", "func": "#7cb7ff", "decorator": "#f2c14e"},
}


class GDScriptHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self.rules: list[tuple[QRegularExpression, QTextCharFormat]] = []
        self.comment_fmt = QTextCharFormat()
        self.rebuild()

    def rebuild(self):
        colors = SYNTAX[theme.MODE]

        def fmt(color, bold=False, italic=False):
            f = QTextCharFormat()
            f.setForeground(QColor(color))
            if bold:
                f.setFontWeight(QFont.DemiBold)
            f.setFontItalic(italic)
            return f

        self.rules = [
            (QRegularExpression(r"\b(" + "|".join(GD_KEYWORDS) + r")\b"), fmt(colors["keyword"], bold=True)),
            (QRegularExpression(r"\b(" + "|".join(GD_TYPES) + r")\b"), fmt(colors["type"])),
            (QRegularExpression(r"\b[0-9]+(\.[0-9]+)?\b"), fmt(colors["number"])),
            (QRegularExpression(r"(?<=\bfunc\s)\w+"), fmt(colors["func"], bold=True)),
            (QRegularExpression(r"@\w+"), fmt(colors["decorator"])),
            (QRegularExpression(r"\$[\w/]+"), fmt(colors["type"])),
            (QRegularExpression(r'"[^"\\]*(\\.[^"\\]*)*"'), fmt(colors["string"])),
            (QRegularExpression(r"'[^'\\]*(\\.[^'\\]*)*'"), fmt(colors["string"])),
        ]
        self.comment_fmt = fmt(colors["comment"], italic=True)
        self.rehighlight()

    def highlightBlock(self, text):
        for rx, f in self.rules:
            it = rx.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), f)
        # коментар — до кінця рядка, якщо # не в рядку-строці
        in_str = None
        for i, ch in enumerate(text):
            if ch in "\"'" and in_str is None:
                in_str = ch
            elif ch == in_str:
                in_str = None
            elif ch == "#" and in_str is None:
                self.setFormat(i, len(text) - i, self.comment_fmt)
                break


class _LineNumbers(QWidget):
    def __init__(self, editor: "CodeEditor"):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.gutter_width(), 0)

    def paintEvent(self, event):
        self.editor.paint_gutter(event)


class CodeEditor(QPlainTextEdit):
    """Редактор коду з номерами рядків і підсвіткою поточного рядка."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("code")
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        font = QFont("Cascadia Mono")
        font.setStyleHint(QFont.Monospace)
        font.setPointSize(10)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.gutter = _LineNumbers(self)
        self.error_lines: set[int] = set()
        self.blockCountChanged.connect(self._update_margins)
        self.updateRequest.connect(self._update_gutter)
        self.cursorPositionChanged.connect(self._highlight_line)
        self._update_margins()
        self._highlight_line()

    def gutter_width(self) -> int:
        digits = max(3, len(str(self.blockCount())))
        return 18 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_margins(self, *_):
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)

    def _update_gutter(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.gutter.setGeometry(QRect(cr.left(), cr.top(), self.gutter_width(), cr.height()))

    def paint_gutter(self, event):
        p = QPainter(self.gutter)
        p.fillRect(event.rect(), QColor(theme.C["code_gutter"]))
        block = self.firstVisibleBlock()
        num = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        current = self.textCursor().blockNumber()
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                if num + 1 in self.error_lines:
                    p.setBrush(QColor(theme.ERR))
                    p.setPen(Qt.NoPen)
                    p.drawEllipse(5, top + (bottom - top) // 2 - 3, 6, 6)
                p.setPen(QColor(theme.C["text"] if num == current else theme.C["placeholder"]))
                p.drawText(0, top, self.gutter.width() - 8, self.fontMetrics().height(), Qt.AlignRight, str(num + 1))
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            num += 1
        p.end()

    def _highlight_line(self):
        sel = QTextEdit.ExtraSelection()
        sel.format.setBackground(QColor(theme.C["code_line"]))
        sel.format.setProperty(QTextFormat.FullWidthSelection, True)
        sel.cursor = self.textCursor()
        sel.cursor.clearSelection()
        extras = [sel]
        for line in sorted(self.error_lines):
            block = self.document().findBlockByNumber(line - 1)
            if block.isValid():
                e = QTextEdit.ExtraSelection()
                e.format.setBackground(QColor(229, 72, 77, 40))
                e.format.setProperty(QTextFormat.FullWidthSelection, True)
                e.cursor = self.textCursor()
                e.cursor.setPosition(block.position())
                extras.append(e)
        self.setExtraSelections(extras)
        self.gutter.update()

    def go_to_line(self, line: int):
        block = self.document().findBlockByNumber(max(line - 1, 0))
        cur = self.textCursor()
        cur.setPosition(block.position())
        self.setTextCursor(cur)
        self.centerCursor()
        self.setFocus()


class CodeView(QWidget):
    """Файли проєкту гри + редактор. Агент писатиме код, а людина може дивитися й правити."""

    saved = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.root: Path | None = None
        self.path: Path | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QWidget()
        bar.setObjectName("codebar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 6, 8, 6)
        self.file_label = QLabel("Файл не відкрито")
        self.file_label.setObjectName("muted")
        self.pos_label = QLabel("")
        self.pos_label.setObjectName("muted")
        self.btn_save = QPushButton("Зберегти")
        self.btn_save.setEnabled(False)
        self.btn_save.clicked.connect(self.save)
        bl.addWidget(self.file_label, 1)
        bl.addWidget(self.pos_label)
        bl.addWidget(self.btn_save)
        lay.addWidget(bar)

        split = QSplitter(Qt.Horizontal)
        self.model = QFileSystemModel(self)
        self.model.setFilter(QDir.AllDirs | QDir.Files | QDir.NoDotAndDotDot)
        self.model.setNameFilters([f"*{s}" for s in sorted(TEXT_SUFFIXES)])
        self.model.setNameFilterDisables(False)
        self.files = QTreeView()
        self.files.setModel(self.model)
        self.files.setHeaderHidden(True)
        for col in (1, 2, 3):
            self.files.hideColumn(col)
        self.files.clicked.connect(self._file_clicked)
        self.editor = CodeEditor()
        self.highlighter = GDScriptHighlighter(self.editor.document())
        self.editor.textChanged.connect(self._changed)
        self.editor.cursorPositionChanged.connect(self._cursor_moved)
        split.addWidget(self.files)
        split.addWidget(self.editor)
        split.setSizes([220, 800])
        lay.addWidget(split, 1)
        QShortcut(QKeySequence.Save, self, activated=self.save)
        self._loading = False
        self.editor.setPlaceholderText("Виберіть файл ліворуч. Тут з'являтиметься код, який пише агент.")

    def set_root(self, root: Path | None):
        self.root = Path(root) if root else None
        if self.root:
            idx = self.model.setRootPath(str(self.root))
            self.files.setRootIndex(idx)
        else:
            self.files.setRootIndex(self.model.index(""))

    def open_file(self, path: str | Path, line: int | None = None, error_lines: set[int] | None = None):
        path = Path(path)
        if not path.is_absolute() and self.root:
            path = self.root / path
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            self.file_label.setText(f"Не вдалося відкрити: {exc}")
            return
        self._loading = True
        self.editor.setPlainText(text)
        self._loading = False
        self.path = path
        self.editor.error_lines = set(error_lines or ())
        self._show_name(modified=False)
        if self.root:
            idx = self.model.index(str(path))
            if idx.isValid():
                self.files.setCurrentIndex(idx)
        if line:
            self.editor.go_to_line(line)
        self.editor._highlight_line()

    def _show_name(self, modified: bool):
        rel = self.path.relative_to(self.root) if (self.root and self.path and self.root in self.path.parents) else self.path
        self.file_label.setText(f"{rel}{'  ●' if modified else ''}")
        self.btn_save.setEnabled(modified)

    def _file_clicked(self, idx):
        p = Path(self.model.filePath(idx))
        if p.is_file():
            self.open_file(p)

    def _changed(self):
        if not self._loading and self.path:
            self._show_name(modified=True)

    def _cursor_moved(self):
        c = self.editor.textCursor()
        self.pos_label.setText(f"Рядок {c.blockNumber() + 1}, стовпець {c.positionInBlock() + 1}")

    def save(self):
        if not self.path:
            return
        self.path.write_text(self.editor.toPlainText(), encoding="utf-8")
        self._show_name(modified=False)
        self.saved.emit(str(self.path))

    def retheme(self):
        was_loading, self._loading = self._loading, True
        modified = self.btn_save.isEnabled()
        self.highlighter.rebuild()
        self._loading = was_loading
        if self.path:
            self._show_name(modified=modified)
        self.editor._highlight_line()
        self.editor.gutter.update()

