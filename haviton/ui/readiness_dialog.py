"""Вікно «Готовність до роботи»: при запуску станції й перед «▶ Старт» показує трьома кольорами,
чи вистачить роз'ємів для якісної гри: 🟢 готові, 🟡 мінімум є — що покращити, 🔴 гру не збудувати."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ..core import config, readiness
from . import theme
from .bg import run_bg

COLORS = {readiness.GREEN: theme.OK, readiness.YELLOW: theme.WARN, readiness.RED: theme.ERR}
GROUPS = [
    (readiness.RED, "🔴 Не відповідає вимогам — результату не буде досягнуто"),
    (readiness.YELLOW, "🟡 Мінімальні вимоги досягнуто — для покращення змініть"),
    (readiness.GREEN, "🟢 Готово до якісної роботи"),
]
SETTING = "readiness_only_problems"     # у config: показувати при запуску лише коли є що покращити


def startup_wanted(level: str) -> bool:
    """Чи показувати вікно при запуску: завжди, або лише коли не все зелене (вибір розробника)."""
    only = bool(config.load().get(SETTING, False))
    return level != readiness.GREEN or not only


class ReadinessDialog(QDialog):
    """gate=True — перед «▶ Старт»: кнопка «Почати» (або «Все одно почати» при червоному)."""

    def __init__(self, orc, report=None, open_connector=None, open_catalog=None, gate=False, parent=None):
        super().__init__(parent)
        self.orc = orc
        self.report = report
        self.open_connector = open_connector
        self.open_catalog = open_catalog
        self.gate = gate
        self.setWindowTitle("Готовність до роботи · Haviton")
        self.resize(760, 640)
        lay = QVBoxLayout(self)
        self.banner = QLabel()
        self.banner.setWordWrap(True)
        self.banner.setTextFormat(Qt.RichText)
        lay.addWidget(self.banner)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        lay.addWidget(self.scroll, 1)
        self.only = QCheckBox("Показувати при запуску лише тоді, коли є що покращити")
        self.only.setChecked(bool(config.load().get(SETTING, False)))
        self.only.toggled.connect(self._save_only)
        lay.addWidget(self.only)
        row = QHBoxLayout()
        self.recheck_btn = QPushButton("↻ Перевірити ще раз")
        self.recheck_btn.clicked.connect(self.recheck)
        row.addWidget(self.recheck_btn)
        if open_catalog:
            cat = QPushButton("Каталог роз'ємів…")
            cat.clicked.connect(self._catalog)
            row.addWidget(cat)
        row.addStretch(1)
        self.cancel_btn = QPushButton("Скасувати" if gate else "Закрити")
        self.cancel_btn.clicked.connect(self.reject)
        self.go_btn = QPushButton("▶ Почати роботу")
        self.go_btn.setObjectName("primary")
        self.go_btn.clicked.connect(self.accept)
        row.addWidget(self.cancel_btn)
        row.addWidget(self.go_btn)
        lay.addLayout(row)
        if report is None:
            self.recheck()
        else:
            self.show_report(report)

    # ------------------------------------------------------------------
    def _save_only(self, on: bool):
        data = config.load()
        data[SETTING] = bool(on)
        config.save(data)

    def _catalog(self):
        self.open_catalog()
        self.recheck()

    def _fix(self, cid: str):
        if self.open_connector:
            self.open_connector(cid)
            self.recheck()

    def recheck(self):
        self.recheck_btn.setEnabled(False)
        self.banner.setText("<b>Перевіряю роз'єми…</b>")
        run_bg(lambda: readiness.assess(self.orc), self._done)

    def _done(self, rep, err):
        self.recheck_btn.setEnabled(True)
        if err or rep is None:
            self.banner.setText(f"<span style='color:{theme.ERR}'><b>Не вдалося перевірити роз'єми:</b> {err}</span>")
            return
        self.show_report(rep)

    def show_report(self, rep):
        self.report = rep
        col = COLORS[rep.level]
        self.banner.setText(
            f"<div style='border-left:6px solid {col}; padding:6px 10px'>"
            f"<span style='color:{col}; font-size:17px'><b>{rep.headline}</b></span><br>"
            f"<span>{rep.summary}</span></div>")
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(4, 4, 4, 4)
        for level, title in GROUPS:
            items = rep.of(level)
            if not items:
                continue
            head = QLabel(f"<span style='color:{COLORS[level]}'><b>{title}</b></span>")
            bl.addWidget(head)
            for it in items:
                bl.addWidget(self._row(it))
        bl.addStretch(1)
        self.scroll.setWidget(body)
        red = rep.level == readiness.RED
        if self.gate:
            self.go_btn.setText("Все одно почати" if red else "▶ Почати")
        else:
            self.go_btn.setText("Зрозуміло, далі" if red else "▶ Почати роботу")

    def _row(self, it) -> QWidget:
        col = COLORS[it.level]
        w = QFrame()
        w.setObjectName("readinessRow")
        w.setStyleSheet(f"#readinessRow {{ border:1px solid {col}; border-radius:6px; }}")
        h = QHBoxLayout(w)
        h.setContentsMargins(10, 6, 10, 6)
        txt = (f"<span style='color:{col}'>●</span> <b>{it.title}</b> — "
               f"<span style='color:{col}'>{it.text}</span>")
        if it.fix:
            txt += f"<br><span style='color:{theme.C['muted']}'>Що змінити: </span>{it.fix}"
        lab = QLabel(txt)
        lab.setWordWrap(True)
        lab.setTextFormat(Qt.RichText)
        h.addWidget(lab, 1)
        if it.fix and it.connector and self.open_connector:
            b = QPushButton("Налаштувати")
            b.clicked.connect(lambda _=False, cid=it.connector: self._fix(cid))
            h.addWidget(b, 0, Qt.AlignTop)
        return w
