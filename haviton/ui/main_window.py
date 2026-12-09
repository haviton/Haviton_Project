"""Головне вікно станції: роз'єми ліворуч, коридор і журнал у центрі, робочий простір праворуч."""

from __future__ import annotations

import os
import subprocess
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
    QVBoxLayout, QWidget,
)

from .. import APP_NAME, VERSION
from ..core.connector import Status
from ..core.corridor import StageState
from ..core.orchestrator import Orchestrator
from ..core.workspace import GameProject
from .connector_dialog import ConnectorDialog

STATUS_MARK = {
    Status.READY: "🟢",
    Status.NOT_CONFIGURED: "⚪",
    Status.ERROR: "🔴",
}
STAGE_MARK = {
    StageState.WAITING: "○",
    StageState.ACTIVE: "▶",
    StageState.CHECKING: "…",
    StageState.DONE: "✓",
    StageState.FAILED: "✗",
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — станція для створення 3D-ігор · версія {VERSION}")
        self.resize(1280, 760)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.orc = Orchestrator(log=self._append_log)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._build_connectors_panel())
        splitter.addWidget(self._build_center_panel())
        splitter.addWidget(self._build_workspace_panel())
        splitter.setSizes([300, 640, 340])
        self.setCentralWidget(splitter)
        self.statusBar().showMessage(f"Haviton {VERSION}")

        self._append_log("Станцію запущено. Налаштуйте роз'єми ліворуч (подвійний клік).")
        self.refresh_all()

    # ---------- панелі ----------
    def _build_connectors_panel(self) -> QWidget:
        box = QGroupBox("Роз'єми")
        lay = QVBoxLayout(box)
        self.connector_list = QListWidget()
        self.connector_list.itemDoubleClicked.connect(self._edit_connector)
        lay.addWidget(self.connector_list)
        btn_edit = QPushButton("Налаштувати")
        btn_edit.clicked.connect(lambda: self._edit_connector(self.connector_list.currentItem()))
        btn_check = QPushButton("Перевірити всі")
        btn_check.clicked.connect(self._check_all)
        lay.addWidget(btn_edit)
        lay.addWidget(btn_check)
        return box

    def _build_center_panel(self) -> QWidget:
        box = QGroupBox("Оркестратор · коридор етапів")
        lay = QVBoxLayout(box)

        row = QHBoxLayout()
        self.project_name = QLineEdit()
        self.project_name.setPlaceholderText("Назва гри")
        btn_open = QPushButton("Створити / відкрити гру")
        btn_open.clicked.connect(self._open_project)
        row.addWidget(self.project_name)
        row.addWidget(btn_open)
        lay.addLayout(row)

        self.project_label = QLabel("Гра не вибрана")
        lay.addWidget(self.project_label)

        self.stage_list = QListWidget()
        lay.addWidget(self.stage_list, 2)

        self.btn_start = QPushButton("▶  Старт коридору")
        self.btn_start.setObjectName("primary")
        self.btn_start.clicked.connect(self._start)
        lay.addWidget(self.btn_start)

        lay.addWidget(QLabel("Журнал"))
        lay.addWidget(self.log_view, 3)
        return box

    def _build_workspace_panel(self) -> QWidget:
        box = QGroupBox("Робочий простір")
        lay = QVBoxLayout(box)
        self.storage_label = QLabel()
        self.storage_label.setWordWrap(True)
        lay.addWidget(self.storage_label)
        lay.addWidget(QLabel("Ігри у сховищі:"))
        self.projects_list = QListWidget()
        self.projects_list.itemDoubleClicked.connect(
            lambda it: (self.project_name.setText(it.text()), self._open_project()))
        lay.addWidget(self.projects_list)
        btn_folder = QPushButton("Відкрити папку сховища")
        btn_folder.clicked.connect(self._open_storage_folder)
        lay.addWidget(btn_folder)
        return box

    # ---------- оновлення ----------
    def refresh_all(self) -> None:
        self.connector_list.clear()
        for c in self.orc.connectors:
            r = c.check()
            item = QListWidgetItem(f"{STATUS_MARK[r.status]}  {c.name}\n      {c.kind.value} · {r.message}")
            item.setData(Qt.UserRole, c.id)
            self.connector_list.addItem(item)

        self.stage_list.clear()
        for i, s in enumerate(self.orc.corridor.stages, 1):
            self.stage_list.addItem(f"{STAGE_MARK[s.state]}  {i}. {s.title} — {s.goal}\n      перевірка: {s.check}")

        folder = self.orc.connector("storage").value("folder")
        self.storage_label.setText(f"Сховище: {folder}")
        self.projects_list.clear()
        self.projects_list.addItems(GameProject.list_projects(folder))

        done, total = self.orc.corridor.progress()
        self.statusBar().showMessage(f"Haviton {VERSION} · етапів пройдено: {done} з {total}")

    def _append_log(self, text: str) -> None:
        self.log_view.appendPlainText(text)

    # ---------- дії ----------
    def _edit_connector(self, item) -> None:
        if item is None:
            return
        connector = self.orc.connector(item.data(Qt.UserRole))
        if ConnectorDialog(connector, self).exec():
            self.orc.save_settings()
            r = connector.check()
            self._append_log(f"Роз'єм «{connector.name}» збережено: {r.message}")
            self.refresh_all()

    def _check_all(self) -> None:
        self.orc.check_all()
        self.refresh_all()

    def _open_project(self) -> None:
        name = self.project_name.text().strip()
        if not name:
            QMessageBox.information(self, APP_NAME, "Введіть назву гри.")
            return
        try:
            project = self.orc.open_project(name)
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, f"Не вдалося створити папку гри:\n{exc}")
            return
        self.project_label.setText(f"Гра: {project.name}  ·  {project.root}")
        self.refresh_all()

    def _start(self) -> None:
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        self.orc.start()
        self.refresh_all()

    def _open_storage_folder(self) -> None:
        folder = self.orc.connector("storage").value("folder")
        os.makedirs(folder, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(folder)  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])
