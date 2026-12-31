"""Кожне вікно програми цілком уміщається в екран: нижні кнопки не ховаються за панеллю завдань."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QRect, QTimer
from PySide6.QtWidgets import QApplication, QDialog


def fitted(area: QRect, frame: QRect, extra_w: int, extra_h: int) -> QRect:
    """Рамка вікна → місце всередині видимої площі: (x, y рамки; ширина й висота вмісту без рамки)."""
    w, h = min(frame.width(), area.width()), min(frame.height(), area.height())
    x = max(area.x(), min(frame.x(), area.x() + area.width() - w))
    y = max(area.y(), min(frame.y(), area.y() + area.height() - h))
    return QRect(x, y, w - extra_w, h - extra_h)


def fit(win) -> None:
    scr = win.screen() or QApplication.primaryScreen()
    if scr is None or win.isMaximized() or win.isFullScreen() or win.isMinimized():
        return
    area, frame = scr.availableGeometry(), win.frameGeometry()
    if area.contains(frame):
        return
    r = fitted(area, frame, frame.width() - win.width(), frame.height() - win.height())
    win.resize(r.size())
    win.move(r.topLeft())


class DialogFitter(QObject):
    """Фільтр подій програми: щойно вікно показалося (і відома його рамка) — вміщаємо в екран."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Show and isinstance(obj, QDialog) and obj.isWindow():
            QTimer.singleShot(0, obj, lambda: fit(obj))
        return False
