"""Вікно «Джерела задуму»: файли, посилання й нотатки, з яких агент бере сюжет гри."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
    QProgressBar, QPushButton, QSplitter, QVBoxLayout, QWidget,
)

from ..core import idea_source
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
    """Власний текст: новий або доповнення вже написаного. need — скільки знаків радимо (0 — без лічильника)."""

    def __init__(self, parent=None, title: str = "", text: str = "", need: int = 0):
        super().__init__(parent)
        self.setWindowTitle("Доповнити свій текст" if text else "Написати задум самому")
        self.resize(720, 560)
        lay = QVBoxLayout(self)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Назва, наприклад «Мої ідеї про світ»")
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Розкажіть історію своїми словами:\n\n• " + "\n• ".join(idea_source.ASK))
        self.title.setText(title)
        self.text.setPlainText(text)
        self.count = QLabel()
        self._need = need
        self.text.textChanged.connect(self._count)
        lay.addWidget(self.title)
        lay.addWidget(self.text)
        lay.addWidget(self.count)
        self._count()
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Зберегти" if text else "Додати")
        buttons.button(QDialogButtonBox.Cancel).setText("Скасувати")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)


    def _count(self) -> None:
        n = len(" ".join(self.text.toPlainText().split()))
        self.count.setText(f"{n} знаків" + (f" · потрібно ще {self._need - n}" if self._need > n else " · ✓ досить" if self._need else ""))


class SourcesDialog(QDialog):
    """gate=True — перший крок нової гри: «Далі» відкриється, коли тексту досить. on_next(done) переносить дані в паспорт
    у фоні й викликає done(), коли можна закривати вікно."""

    def __init__(self, library: SourceLibrary, log=None, parent=None, gate: bool = False, on_next=None):
        super().__init__(parent)
        self.library = library
        self.log = log or (lambda _t: None)
        self.pool = QThreadPool.globalInstance()
        self._jobs: list[_ReadJob] = []

        self.gate, self.on_next = gate, on_next
        self._alive = True
        self.setWindowTitle("Крок 1 з 3 · Джерело задуму" if gate else "Джерела задуму")
        self.resize(1000, 620)
        root = QVBoxLayout(self)
        intro = QLabel("Додайте книги, документи, посилання на сторінки або власні нотатки. "
                       "Станція витягне з них текст, а агент прочитає його на етапі «Задум».")
        if gate:
            intro.setText("<b>Спершу — джерело задуму.</b> З нього агент дізнається, про що гра: додайте казку, книгу, документ чи посилання "
                          "або напишіть історію самі. Потім відкриється паспорт гри, і відоме з джерела вже буде в ньому.")
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setTextVisible(False)
        self.meter.setFixedHeight(10)
        self.verdict = QLabel()
        self.verdict.setWordWrap(True)
        if gate:
            root.addWidget(self.meter)
            root.addWidget(self.verdict)

        add_row = QHBoxLayout()
        for text, slot in (("📄  Додати файл…", self._add_file),
                           ("🔗  Додати посилання…", self._add_url),
                           ("✍  Написати самому…", self._add_note)):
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
        self.btn_edit = QPushButton("✍ Доповнити")
        self.btn_edit.setToolTip("Відкрити свій текст і дописати")
        self.btn_edit.clicked.connect(self._edit_note)
        btns.addWidget(self.btn_edit)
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
        self.btn_close = QPushButton("Пізніше" if gate else "Закрити")
        self.btn_close.clicked.connect(self.reject if gate else self.accept)
        self.btn_next = QPushButton("Далі: паспорт гри →")
        self.btn_next.setObjectName("primary")
        self.btn_next.clicked.connect(self._next)
        if gate:
            bottom.addWidget(self.btn_next)
        bottom.addWidget(self.btn_close)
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
        self._judge()
        self._show_preview()

    def _judge(self) -> None:
        """Чи досить джерела, щоб іти до паспорта."""
        if not self.gate:
            return
        m = idea_source.measure(self.library)
        reading = any(s.status == READING for s in self.library.sources)
        self.meter.setValue(int(m["share"] * 100))
        self.verdict.setText("⏳ Читаю джерело…" if reading and not m["ok"] else m["text"])
        self.btn_next.setEnabled(m["ok"] and not reading)
        self.btn_next.setToolTip("" if m["ok"] else "Спершу доповніть джерело")

    def _next(self) -> None:
        if not idea_source.measure(self.library)["ok"]:
            self._judge()
            return
        if self.on_next is None:
            self.accept()
            return
        self.btn_next.setEnabled(False)
        self.btn_next.setText("⏳ Агент читає джерело…")
        self.verdict.setText("Агент переносить відоме з джерела в паспорт. Це триває до кількох хвилин.")
        self.meter.setRange(0, 0)
        for b in self.findChildren(QPushButton):
            if b is not self.btn_close:
                b.setEnabled(False)
        self.on_next(self._done)

    def _done(self) -> None:
        if self._alive:
            self.accept()

    def done(self, code: int) -> None:
        self._alive = False
        super().done(code)

    def _selected(self) -> Source | None:
        item = self.list.currentItem()
        return self.library.get(item.data(Qt.UserRole)) if item else None

    def _show_preview(self, *_args) -> None:
        s = self._selected()
        has = s is not None
        self.btn_reread.setEnabled(has and s.kind != "note")
        self.btn_remove.setEnabled(has)
        self.btn_edit.setVisible(has and s.kind == "note")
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
        have = idea_source.measure(self.library)["chars"] if self.gate else 0
        dlg = NoteDialog(self, need=max(0, idea_source.MIN_CHARS - have) if self.gate else 0)
        if dlg.exec() and dlg.text.toPlainText().strip():
            s = self.library.add_note(dlg.title.text().strip(), dlg.text.toPlainText())
            self.log(f"Додано нотатку «{s.title}»")
            self.refresh(select=s.id)

    def _edit_note(self) -> None:
        s = self._selected()
        if not s or s.kind != "note":
            return
        others = idea_source.measure(self.library)["chars"] - len(" ".join(s.note.split())) if self.gate else 0
        dlg = NoteDialog(self, s.title, s.note, need=max(0, idea_source.MIN_CHARS - others) if self.gate else 0)
        if dlg.exec() and dlg.text.toPlainText().strip():
            self.library.update_note(s.id, dlg.title.text().strip(), dlg.text.toPlainText())
            self.log(f"Доповнено «{s.title}»: {s.describe()}")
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
