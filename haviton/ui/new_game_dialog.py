"""«Нова гра»: назва й рушій. Рушій у гри завжди один — Godot або Unity; змінити його можна в меню «Гра»."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QDialogButtonBox, QLabel, QLineEdit, QPushButton, QRadioButton, QVBoxLayout,
)

from ..core.connector import Status
from . import theme

ABOUT = {
    "godot": "Повний шлях: гра, перевірка, готовий .exe — усе в Haviton.",
    "unity": "Godot не потрібен: Haviton сам складає світ і готує проєкт Unity — відкрити, побачити, доробити руками.",
}


class NewGameDialog(QDialog):
    def __init__(self, orc, parent=None, edit_connector=None):
        super().__init__(parent)
        self.orc, self._edit = orc, edit_connector
        self.setWindowTitle("Нова гра · Haviton")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Назва гри:"))
        self.name = QLineEdit()
        self.name.setMaxLength(80)
        lay.addWidget(self.name)
        lay.addWidget(QLabel("Рушій:"))
        self.group = QButtonGroup(self)
        self.radio: dict[str, QRadioButton] = {}
        for key, title in (("godot", "🎮 Godot"), ("unity", "◧ Unity")):
            b = QRadioButton(title)
            self.group.addButton(b)
            self.radio[key] = b
            lay.addWidget(b)
            note = QLabel(ABOUT[key])
            note.setWordWrap(True)
            note.setContentsMargins(24, 0, 0, 6)
            note.setStyleSheet(f"color: {theme.C['muted']};")
            lay.addWidget(note)
        self.radio["godot"].setChecked(True)
        self.state = QLabel()
        self.state.setWordWrap(True)
        self.state.setContentsMargins(24, 0, 0, 0)
        lay.addWidget(self.state)
        self.btn_unity = QPushButton("Налаштувати роз'єм Unity…")
        self.btn_unity.clicked.connect(self._setup)
        lay.addWidget(self.btn_unity)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("Створити")
        self.buttons.button(QDialogButtonBox.Cancel).setText("Скасувати")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self.name.textChanged.connect(self._sync)
        self._sync()
        self.name.setFocus()

    def _setup(self):
        if self._edit:
            self._edit("unity")
        self._sync()

    def _sync(self, *_a):
        r = self.orc.connector("unity").check()
        ok = r.status == Status.READY
        self.radio["unity"].setEnabled(ok)
        if not ok and self.radio["unity"].isChecked():
            self.radio["godot"].setChecked(True)
        self.state.setText(f"✓ {r.message}" if ok else f"Unity поки не підключено: {r.message}")
        self.btn_unity.setVisible(not ok and self._edit is not None)
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(bool(self.name.text().strip()))

    def engine(self) -> str:
        return "unity" if self.radio["unity"].isChecked() else "godot"
