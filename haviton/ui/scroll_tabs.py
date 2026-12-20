"""Вкладки, які не розпирають вікно: кожна сторінка — у прокрутці.

На вузькому екрані (планшет) сторінка, ширша за вікно, отримує горизонтальну прокрутку,
а не виштовхує вікно станції за край екрана. Для решти коду це звичайний QTabWidget:
setCurrentWidget / indexOf / widget / currentWidget працюють із самими сторінками, а не з прокруткою.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QTabWidget


class ScrollTabs(QTabWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._wrap: dict[int, QScrollArea] = {}

    def _scroll(self, page):
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        sc.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        sc.setWidget(page)
        sc.setProperty("hv_page", True)
        self._wrap[id(page)] = sc
        return sc

    def addTab(self, page, *args):                     # noqa: N802 — назва з Qt
        return super().addTab(self._scroll(page), *args)

    def insertTab(self, index, page, *args):           # noqa: N802
        return super().insertTab(index, self._scroll(page), *args)

    def widget(self, index):
        w = super().widget(index)
        return w.widget() if isinstance(w, QScrollArea) and w.property("hv_page") else w

    def currentWidget(self):                           # noqa: N802
        return self.widget(self.currentIndex())

    def indexOf(self, page):                           # noqa: N802
        return super().indexOf(self._wrap.get(id(page), page))

    def setCurrentWidget(self, page):                  # noqa: N802
        super().setCurrentWidget(self._wrap.get(id(page), page))
