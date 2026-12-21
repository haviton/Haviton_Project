"""Вікно «Умови використання»: дві колонки (зліва англійська, справа українська), одна галочка внизу
й кнопка «Підтвердити». Поки умови не прийнято, платні роз'єми не активуються."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ..core import terms


def _column(title: str, body: str) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setFrameShape(QFrame.StyledPanel)
    inner = QLabel(body)
    inner.setWordWrap(True)
    inner.setTextInteractionFlags(Qt.TextSelectableByMouse)
    inner.setAlignment(Qt.AlignTop)
    inner.setContentsMargins(12, 10, 12, 10)
    holder = QWidget()
    hl = QVBoxLayout(holder)
    hl.setContentsMargins(0, 0, 0, 0)
    hl.addWidget(inner)
    hl.addStretch()
    sc.setWidget(holder)
    lay.addWidget(sc)
    return w


class TermsDialog(QDialog):
    """gate=True — викликано перед увімкненням платного роз'єму (кнопка «Скасувати» лишається)."""

    def __init__(self, parent=None, gate: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Умови використання · Terms of Use · Haviton")
        self.resize(1040, 680)
        lay = QVBoxLayout(self)
        head = QLabel("Умови використання та платні сервіси")
        head.setObjectName("h1")
        lay.addWidget(head)
        intro = QLabel("Прочитайте умови. Платні сервіси (ключі API, підписка, Meshy, Tripo тощо) активуються "
                       "лише після прийняття умов. · Paid services are enabled only after you accept these terms.")
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        cols = QHBoxLayout()
        cols.addWidget(_column("English", terms.TERMS_EN))
        cols.addWidget(_column("Українською", terms.TERMS_UK))
        lay.addLayout(cols, 1)
        self.agree = QCheckBox("I have read and agree  ·  Я прочитав(ла) і погоджуюся з умовами")
        lay.addWidget(self.agree)
        row = QHBoxLayout()
        row.addStretch()
        if gate:
            cancel = QPushButton("Скасувати / Cancel")
            cancel.clicked.connect(self.reject)
            row.addWidget(cancel)
        self.ok = QPushButton("Підтвердити / Confirm")
        self.ok.setObjectName("primary")
        self.ok.setEnabled(False)
        self.ok.clicked.connect(self._confirm)
        row.addWidget(self.ok)
        lay.addLayout(row)
        self.agree.toggled.connect(self.ok.setEnabled)

    def _confirm(self):
        terms.accept()
        self.accept()


class TextDialog(QDialog):
    """Проста сторінка тексту (політика конфіденційності, системні вимоги) з «Довідки»."""

    def __init__(self, title: str, body: str, body2: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title + " · Haviton")
        self.resize(900 if body2 else 620, 640)
        lay = QVBoxLayout(self)
        if body2:
            cols = QHBoxLayout()
            cols.addWidget(_column("English", body))
            cols.addWidget(_column("Українською", body2))
            lay.addLayout(cols, 1)
        else:
            lay.addWidget(_column(title, body), 1)
        close = QPushButton("Закрити")
        close.clicked.connect(self.accept)
        r = QHBoxLayout()
        r.addStretch()
        r.addWidget(close)
        lay.addLayout(r)
