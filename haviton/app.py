"""Запуск станції Haviton."""

from __future__ import annotations

import sys

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from . import APP_NAME
from .ui import theme
from .ui.main_window import MainWindow

STYLE = theme.STYLE


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    theme.apply(app, QSettings("haviton", "Haviton").value("theme", "light"))
    win = MainWindow()
    win.show()
    return app.exec()
