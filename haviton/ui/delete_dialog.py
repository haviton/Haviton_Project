"""«Видалити гру»: вибрані ігри переносяться в кошик комп'ютера — звідти їх можна повернути."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFile, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout,
)

from .. import APP_NAME
from ..core.workspace import GameProject


def to_trash(path: Path) -> bool:
    res = QFile.moveToTrash(str(path))
    return bool(res[0] if isinstance(res, tuple) else res)


class DeleteGameDialog(QDialog):
    """before_delete(назва_папки) → False, якщо цю гру зараз чіпати не можна (агент працює)."""

    def __init__(self, folder: str, parent=None, current: str = "", before_delete=None, log=None):
        super().__init__(parent)
        self.folder, self._before, self._log = folder, before_delete, log or (lambda _t: None)
        self.deleted: list[str] = []
        self.setWindowTitle("Видалити гру · Haviton")
        self.resize(560, 520)
        lay = QVBoxLayout(self)
        note = QLabel("Виберіть невдалі ігри (можна кілька) і натисніть «Видалити». "
                      "Папка гри переїде в кошик комп'ютера — звідти її можна повернути.")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.MultiSelection)
        for name in GameProject.list_projects(folder):
            title = GameProject.display_name(folder, name)
            text = title if title == name else f"{title}  ({name})"
            it = QListWidgetItem(text + ("  — відкрита зараз" if name == current else ""))
            it.setData(Qt.UserRole, name)
            self.list.addItem(it)
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addStretch()
        self.btn_delete = QPushButton("🗑 Видалити")
        self.btn_delete.setEnabled(False)
        self.btn_delete.clicked.connect(self._delete)
        self.list.itemSelectionChanged.connect(lambda: self.btn_delete.setEnabled(bool(self.list.selectedItems())))
        close = QPushButton("Закрити")
        close.clicked.connect(self.accept)
        row.addWidget(self.btn_delete)
        row.addWidget(close)
        lay.addLayout(row)

    def _confirm(self, titles: list[str]) -> bool:
        box = QMessageBox(QMessageBox.Warning, APP_NAME,
                          "Перенести в кошик?\n\n" + "\n".join(titles), parent=self)
        yes = box.addButton("Видалити", QMessageBox.AcceptRole)
        no = box.addButton("Ні", QMessageBox.RejectRole)
        box.setDefaultButton(no)
        box.exec()
        return box.clickedButton() is yes

    def _delete(self) -> None:
        items = self.list.selectedItems()
        if not items or not self._confirm([it.text() for it in items]):
            return
        failed = []
        for it in items:
            name = it.data(Qt.UserRole)
            if self._before and not self._before(name):
                continue
            path = Path(self.folder) / name
            if to_trash(path):
                self.deleted.append(name)
                self._log(f"🗑 Гру «{it.text()}» перенесено в кошик")
                self.list.takeItem(self.list.row(it))
            else:
                failed.append(str(path))
        if failed:
            QMessageBox.warning(self, APP_NAME, "Не вдалося перенести в кошик (можливо, файли ще зайняті):\n\n"
                                + "\n".join(failed) + "\n\nПерезапустіть Haviton і спробуйте ще раз.")
