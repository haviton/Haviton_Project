"""Запуск станції Haviton."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from . import APP_NAME
from .ui.main_window import MainWindow

STYLE = """
QWidget { font-size: 10pt; }
QMainWindow, QWidget { background: #1e1f24; color: #e8e8ea; }
QGroupBox { border: 1px solid #3a3c45; border-radius: 8px; margin-top: 14px; padding: 10px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #f2a65a; }
QListWidget, QPlainTextEdit, QLineEdit, QComboBox {
    background: #26282f; border: 1px solid #3a3c45; border-radius: 6px; padding: 4px; }
QListWidget::item { padding: 6px; }
QListWidget::item:selected { background: #3b3f4c; }
QPushButton { background: #31343d; border: 1px solid #454856; border-radius: 6px; padding: 7px 12px; }
QPushButton:hover { background: #3b3f4a; }
QPushButton#primary { background: #e07b2a; border: none; color: #1e1f24; font-weight: bold; padding: 10px; }
QPushButton#primary:hover { background: #f08c3a; }
"""


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(STYLE)
    win = MainWindow()
    win.show()
    return app.exec()
