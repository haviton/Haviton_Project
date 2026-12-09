"""Вкладка «Помилки» в консолі: таблиця помилок, попереджень і підказок з фільтрами."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from ..core.issues import ERROR, INFO, WARNING, Issue
from . import theme

ICON = {ERROR: "⛔", WARNING: "⚠️", INFO: "ℹ️"}
COLOR = {ERROR: theme.ERR, WARNING: theme.WARN, INFO: theme.BLUE}


class IssuesView(QWidget):
    open_location = Signal(str, int)   # файл, рядок

    def __init__(self, parent=None):
        super().__init__(parent)
        self.issues: list[Issue] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QWidget()
        bar.setObjectName("codebar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(8, 3, 8, 3)
        self.filters: dict[str, QPushButton] = {}
        for level, label in ((ERROR, "Помилки"), (WARNING, "Попередження"), (INFO, "Підказки")):
            b = QPushButton()
            b.setObjectName("flat")
            b.setCheckable(True)
            b.setChecked(True)
            b.toggled.connect(self._fill)
            b.setProperty("label", label)
            self.filters[level] = b
            bl.addWidget(b)
        bl.addStretch()
        lay.addWidget(bar)

        self.table = QTreeWidget()
        self.table.setRootIsDecorated(False)
        self.table.setHeaderLabels(["", "Повідомлення", "Джерело", "Файл", "Рядок"])
        self.table.setAlternatingRowColors(False)
        h = self.table.header()
        h.setStretchLastSection(False)
        h.setSectionResizeMode(0, QHeaderView.Fixed)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        for col in (2, 3, 4):
            h.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.table.setColumnWidth(0, 34)
        self.table.itemDoubleClicked.connect(self._activated)
        lay.addWidget(self.table, 1)

    def set_issues(self, issues: list[Issue]) -> None:
        self.issues = list(issues)
        self._fill()

    def counts(self) -> dict[str, int]:
        return {lvl: sum(1 for i in self.issues if i.level == lvl) for lvl in (ERROR, WARNING, INFO)}

    def _fill(self, *_):
        counts = self.counts()
        for level, b in self.filters.items():
            b.setText(f"{ICON[level]}  {b.property('label')}: {counts[level]}")
        self.table.clear()
        for i in self.issues:
            if not self.filters[i.level].isChecked():
                continue
            it = QTreeWidgetItem([ICON[i.level], i.message, i.source, i.file, str(i.line) if i.line else ""])
            it.setForeground(0, QColor(COLOR[i.level]))
            it.setData(0, Qt.UserRole, (i.file, i.line))
            it.setToolTip(1, i.message)
            self.table.addTopLevelItem(it)

    def _activated(self, item, _col):
        file, line = item.data(0, Qt.UserRole)
        if file:
            self.open_location.emit(file, line)
