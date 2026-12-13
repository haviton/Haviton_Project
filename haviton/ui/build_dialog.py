"""Окреме вікно «Збирання гри»: видно, що процес іде, навіть коли консоль схована."""

from __future__ import annotations

import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout


class BuildDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📦 Збирання гри")
        self.setModal(False)
        self.resize(560, 340)
        lay = QVBoxLayout(self)
        self.title = QLabel("<b>Збираю гру…</b> Це займає кілька хвилин. Програмою можна користуватися далі.")
        self.title.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)          # «біжить», поки не готово
        self.timer_lbl = QLabel("0:00")
        row = QHBoxLayout()
        row.addWidget(self.bar, 1)
        row.addWidget(self.timer_lbl)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.btn = QPushButton("Сховати (збирання триває)")
        self.btn.clicked.connect(self.hide)
        lay.addWidget(self.title)
        lay.addLayout(row)
        lay.addWidget(self.log, 1)
        lay.addWidget(self.btn)
        self._t0 = time.monotonic()
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._update_time)

    def begin(self):
        self._t0 = time.monotonic()
        self.log.clear()
        self.bar.setRange(0, 0)
        self.title.setText("<b>Збираю гру…</b> Це займає кілька хвилин. Програмою можна користуватися далі.")
        self.btn.setText("Сховати (збирання триває)")
        self._tick.start(1000)
        self.reveal()

    def reveal(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def add_line(self, text: str):
        self.log.appendPlainText(text)

    def _update_time(self):
        s = int(time.monotonic() - self._t0)
        self.timer_lbl.setText(f"{s // 60}:{s % 60:02d}")

    def finish(self, ok: bool):
        self._tick.stop()
        self.bar.setRange(0, 1)
        self.bar.setValue(1)
        self.title.setText("<b>✓ Гру зібрано</b>" if ok else "<b>× Гру не зібрано</b> — причина нижче.")
        self.btn.setText("Закрити")
        if ok:
            self.hide()                 # далі — вікно «Гру зібрано!» з кнопкою «Відкрити теку»
