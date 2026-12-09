"""Вікно «Джерела задуму»: файли, посилання й нотатки, з яких агент бере сюжет гри."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
    QPushButton, QSplitter, QVBoxLayout, QWidget,
)

from ..core.sources import ERROR, FILE_TYPES, KIND_LABEL, OK, READING, Source, SourceLibrary

ICON = {"file": "📄", "url": "🔗", "note": "📝"}
STATUS_ICON = {OK: "🟢", ERROR: "🔴", READING: "⏳"}


class _Signals(QObject):
    done = Signal(str)


class _ReadJob(QRunnable):
    """Читання джерела у фоні, щоб вікно не зависало на великій книзі чи повільному сайті."""

    def __init__(self, library: SourceLibrary, source: Source):
        super().__init__()
        self.library = library
        self.source = source
        self.signals = _Signals()

    def run(self):
        self.library.extract(self.source)
        self.signals.done.emit(self.source.id)


class NoteDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Нова нотатка")
        self.resize(520, 360)
        lay = QVBoxLayout(self)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Назва, наприклад «Мої ідеї про світ»")
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Опишіть задум, персонажів, сцени — усе, що агент має знати.")
        lay.addWidget(self.title)
        lay.addWidget(self.text)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Додати")
        buttons.button(QDialogButtonBox.Cancel).setText("Скасувати")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)


class SourcesDialog(QDialog):
    def __init__(self, library: SourceLibrary, log=None, parent=None):
        super().__init__(parent)
        self.library = library
        self.log = log or (lambda _t: None)
        self.pool = QThreadPool.globalInstance()
        self._jobs: list[_ReadJob] = []

        self.setWindowTitle("Джерела задуму")
        self.resize(1000, 620)
        root = QVBoxLayout(self)
        intro = QLabel("Додайте книги, документи, посилання на сторінки або власні нотатки. "
                       "Станція витягне з них текст, а агент прочитає його на етапі «Задум».")
        intro.setWordWrap(True)
        root.addWidget(intro)

        add_row = QHBoxLayout()
        for text, slot in (("📄  Додати файл…", self._add_file),
                           ("🔗  Додати посилання…", self._add_url),
                           ("📝  Додати нотатку…", self._add_note)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            add_row.addWidget(b)
        add_row.addStretch()
        root.addLayout(add_row)

        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        llay = QVBoxLayout(left)
        llay.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._show_preview)
        llay.addWidget(self.list)
        btns = QHBoxLayout()
        self.btn_reread = QPushButton("Прочитати знову")
        self.btn_reread.clicked.connect(self._reread)
        self.btn_remove = QPushButton("Видалити")
        self.btn_remove.clicked.connect(self._remove)
        btns.addWidget(self.btn_reread)
        btns.addWidget(self.btn_remove)
        llay.addLayout(btns)

        right = QWidget()
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        self.info = QLabel("Виберіть джерело, щоб побачити витягнутий текст.")
        self.info.setWordWrap(True)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        rlay.addWidget(self.info)
        rlay.addWidget(self.preview)

        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([420, 580])
        root.addWidget(split, 1)

        self.summary = QLabel()
        bottom = QHBoxLayout()
        bottom.addWidget(self.summary, 1)
        close = QPushButton("Закрити")
        close.clicked.connect(self.accept)
        bottom.addWidget(close)
        root.addLayout(bottom)

        self.refresh()

    # ---------- список ----------
    def refresh(self, select: str | None = None) -> None:
        current = select or (self.list.currentItem().data(Qt.UserRole) if self.list.currentItem() else None)
        self.list.blockSignals(True)
        self.list.clear()
        for s in self.library.sources:
            mark = STATUS_ICON.get(s.status, "⚪")
            item = QListWidgetItem(f"{mark} {ICON[s.kind]}  {s.title}\n      {KIND_LABEL[s.kind]} · {s.describe()}")
            item.setData(Qt.UserRole, s.id)
            self.list.addItem(item)
            if s.id == current:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.summary.setText(self.library.summary())
        self._show_preview()

    def _selected(self) -> Source | None:
        item = self.list.currentItem()
        return self.library.get(item.data(Qt.UserRole)) if item else None

    def _show_preview(self, *_args) -> None:
        s = self._selected()
        has = s is not None
        self.btn_reread.setEnabled(has and s.kind != "note")
        self.btn_remove.setEnabled(has)
        if not s:
            self.info.setText("Виберіть джерело, щоб побачити витягнутий текст.")
            self.preview.clear()
            return
        where = f"<br>{s.location}" if s.location else ""
        self.info.setText(f"<b>{s.title}</b> · {KIND_LABEL[s.kind]} · {s.describe()}{where}")
        text = self.library.text(s.id)
        self.preview.setPlainText(text[:20000] + ("\n\n… (показано початок)" if len(text) > 20000 else ""))

    # ---------- читання ----------
    def _read(self, s: Source) -> None:
        s.status = READING
        self.refresh(select=s.id)
        job = _ReadJob(self.library, s)
        job.signals.done.connect(self._on_read)
        self._jobs.append(job)
        self.pool.start(job)

    def _on_read(self, sid: str) -> None:
        self._jobs = [j for j in self._jobs if j.source.id != sid]
        s = self.library.get(sid)
        if s:
            self.log(f"Джерело «{s.title}»: {s.describe()}")
        self.refresh()

    def wait_all(self, msecs: int = 60000) -> bool:
        return self.pool.waitForDone(msecs)

    # ---------- дії ----------
    def _add_file(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Виберіть книги чи документи", "", FILE_TYPES)
        for p in paths:
            self._read(self.library.add_file(p))

    def _add_url(self) -> None:
        url, ok = QInputDialog.getText(self, "Посилання", "Адреса сторінки (книга, стаття, вікі):")
        if ok and url.strip():
            self._read(self.library.add_url(url))

    def _add_note(self) -> None:
        dlg = NoteDialog(self)
        if dlg.exec() and dlg.text.toPlainText().strip():
            s = self.library.add_note(dlg.title.text().strip(), dlg.text.toPlainText())
            self.log(f"Додано нотатку «{s.title}»")
            self.refresh(select=s.id)

    def _reread(self) -> None:
        s = self._selected()
        if s and s.kind != "note":
            self._read(s)

    def _remove(self) -> None:
        s = self._selected()
        if not s:
            return
        if QMessageBox.question(self, "Видалити джерело", f"Видалити «{s.title}» зі списку джерел?") \
                == QMessageBox.Yes:
            self.library.remove(s.id)
            self.log(f"Джерело «{s.title}» видалено")
            self.refresh()
