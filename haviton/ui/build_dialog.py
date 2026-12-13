"""Окреме вікно «Збирання гри»: видно, що процес іде, навіть коли консоль схована."""

from __future__ import annotations

import re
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
        self.bar.setRange(0, 100)
        self.bar.setFormat("%p%")
        self.bar.setTextVisible(True)
        self.bar.setMinimumHeight(26)
        self.step_lbl = QLabel("Готуюся…")
        self.timer_lbl = QLabel("0:00")
        row = QHBoxLayout()
        row.addWidget(self.bar, 1)
        row.addWidget(self.timer_lbl)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.btn = QPushButton("Сховати (збирання триває)")
        self.btn.clicked.connect(self.hide)
        lay.addWidget(self.title)
        lay.addWidget(self.step_lbl)
        lay.addLayout(row)
        lay.addWidget(self.log, 1)
        lay.addWidget(self.btn)
        self._t0 = time.monotonic()
        self._pct, self._cap, self._rate = 0.0, 4.0, 1.0
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._update_time)

    def begin(self):
        self._t0 = time.monotonic()
        self.log.clear()
        self._pct, self._cap, self._rate = 0.0, 4.0, 1.0
        self.bar.setValue(0)
        self.step_lbl.setText("Готуюся…")
        self.title.setText("<b>Збираю гру…</b> Це займає кілька хвилин. Програмою можна користуватися далі.")
        self.btn.setText("Сховати (збирання триває)")
        self._tick.start(1000)
        self.reveal()

    def reveal(self):
        self.show()
        self.raise_()
        self.activateWindow()

    # Відсоток за кроками компілятора: число — звідки крок починається, cap — куди повзе, поки триває,
    # rate — % за секунду (автотест довгий, тож повзе повільно й ніколи не «застрягає» на місці).
    def _stage(self, start: float, cap: float, rate: float, label: str):
        self._pct = max(self._pct, start)
        self._cap, self._rate = cap, rate
        self.step_lbl.setText(label)
        self.bar.setValue(int(self._pct))

    def add_line(self, text: str):
        self.log.appendPlainText(text)
        t = text.strip()
        m = re.match(r"(\d)/(\d)\s+(.*)", t)
        if not m:
            return
        n, total, rest = int(m.group(1)), int(m.group(2)), m.group(3)
        label = f"Крок {n} з {total}: {rest.split(':')[0].split('…')[0].strip()}"
        if n == 1 and "Пакую" in rest:
            self._stage(3, 22, 1.5, label)
        elif n == 1:
            self._stage(25, 32, 1.0, label)
        elif n == 2 and "Перевіряю" in rest:
            lim = re.search(r"до (\d+) хв", rest)
            secs = (int(lim.group(1)) * 60) if lim else 120
            self._stage(38, 80, max(0.03, 42 / (secs * 0.6)), "Крок 2 з 4: бот проходить гру (автотест)")
        elif n == 2:
            self._stage(33, 37, 1.0, label)
        elif n == 3:
            self._stage(82, 94, 0.6, "Крок 4 з 4: роблю інсталятор")
        elif n == 4:
            self._stage(95, 99, 0.5, label)
        elif n == 5:
            self._stage(96, 99, 0.2, label)

    def _update_time(self):
        s = int(time.monotonic() - self._t0)
        self.timer_lbl.setText(f"{s // 60}:{s % 60:02d}")
        if self._pct < self._cap:
            self._pct = min(self._cap, self._pct + self._rate)
            self.bar.setValue(int(self._pct))

    def finish(self, ok: bool):
        self._tick.stop()
        if ok:
            self.bar.setValue(100)
        self.step_lbl.setText("Готово" if ok else "Зупинено")
        self.title.setText("<b>✓ Гру зібрано</b>" if ok else "<b>× Гру не зібрано</b> — причина нижче.")
        self.btn.setText("Закрити")
        if ok:
            self.hide()                 # далі — вікно «Гру зібрано!» з кнопкою «Відкрити теку»
