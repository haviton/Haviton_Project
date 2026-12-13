"""Історія версій гри (Git): переглянути збережені версії й повернутися до будь-якої."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QVBoxLayout)

from .. import APP_NAME


class VersionsDialog(QDialog):
    def __init__(self, orc, parent=None):
        super().__init__(parent)
        self.orc = orc
        self.restored = ""
        self.setWindowTitle("Історія версій гри")
        self.resize(640, 460)
        root = QVBoxLayout(self)
        title = QLabel("Історія версій гри")
        title.setObjectName("h2")
        root.addWidget(title)
        hint = QLabel("Кожне «💾 Версія» і кожна прийнята версія записуються сюди. Поверніться до будь-якої — "
                      "поточний стан спершу збережеться окремою версією, тож повернення теж можна скасувати.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        root.addWidget(hint)
        self.list = QListWidget()
        self.list.itemSelectionChanged.connect(self._selected)
        self.list.itemDoubleClicked.connect(lambda _i: self.restore())
        root.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.status = QLabel("")
        self.status.setObjectName("muted")
        row.addWidget(self.status, 1)
        self.btn_compare = QPushButton("⇄ Що змінилося відтоді")
        self.btn_compare.setEnabled(False)
        self.btn_compare.clicked.connect(self.compare)
        row.addWidget(self.btn_compare)
        self.btn_restore = QPushButton("↶ Повернутися до цієї версії")
        self.btn_restore.setObjectName("primary")
        self.btn_restore.setEnabled(False)
        self.btn_restore.clicked.connect(self.restore)
        close = QPushButton("Закрити")
        close.clicked.connect(self.reject)
        row.addWidget(self.btn_restore)
        row.addWidget(close)
        root.addLayout(row)
        self.reload()

    def reload(self):
        self.list.clear()
        history = self.orc.version_history()
        if not history:
            problem = self.orc._git_ready()
            self.status.setText(problem or "Ще немає збережених версій — натисніть «💾 Версія».")
            return
        for i, (sha, date, msg) in enumerate(history):
            it = QListWidgetItem(f"{date}   ·   {msg}" + ("   (поточна)" if i == 0 else ""))
            it.setData(Qt.UserRole, sha)
            it.setToolTip(f"Версія {sha}")
            self.list.addItem(it)
        self.status.setText(f"Версій: {len(history)}")

    def _selected(self):
        it = self.list.currentItem()
        self.btn_restore.setEnabled(bool(it) and self.list.currentRow() > 0)
        self.btn_compare.setEnabled(bool(it) and self.list.currentRow() > 0)

    def compare(self):
        it = self.list.currentItem()
        if not it or self.list.currentRow() == 0:
            return
        text = self.orc.compare_version(it.data(Qt.UserRole))
        QMessageBox.information(self, APP_NAME, f"Версія від «{it.text().split('   ·   ')[0]}» → зараз\n\n{text}")

    def restore(self, confirm: bool = True):
        it = self.list.currentItem()
        if not it or self.list.currentRow() == 0:
            return
        sha = it.data(Qt.UserRole)
        if confirm and QMessageBox.question(
                self, APP_NAME, f"Повернути гру до версії від «{it.text().split('   ·   ')[0]}»?\n\n"
                                "Поточний стан збережеться окремою версією.") != QMessageBox.Yes:
            return
        self.restored = self.orc.restore_version(sha)
        self.status.setText(self.restored)
        self.reload()
