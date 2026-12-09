"""Перемикач теми: овальна доріжка з кружечком, що плавно переїжджає між ☀ (світла) і ☾ (темна)."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton


class ThemeSwitch(QAbstractButton):
    """checked = темна тема."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Світла / темна тема")
        self._pos = 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.toggled.connect(self._animate)

    def sizeHint(self):
        return QSize(64, 30)

    def _get_knob(self) -> float:
        return self._pos

    def _set_knob(self, value: float) -> None:
        self._pos = value
        self.update()

    knob = Property(float, _get_knob, _set_knob)

    def _animate(self, checked: bool):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def set_dark(self, dark: bool) -> None:
        """Встановити стан без анімації (наприклад, під час запуску)."""
        self.blockSignals(True)
        self.setChecked(dark)
        self.blockSignals(False)
        self._anim.stop()
        self._pos = 1.0 if dark else 0.0
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        track = QRectF(1, 1, w - 2, h - 2)
        r = track.height() / 2
        t = self._pos

        def mix(a: QColor, b: QColor) -> QColor:
            return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                          int(a.blue() + (b.blue() - a.blue()) * t))

        # доріжка: тепла світла → глибока синя
        p.setPen(QPen(mix(QColor("#e5c9a3"), QColor("#3a4256")), 1))
        p.setBrush(mix(QColor("#fde8cc"), QColor("#222838")))
        p.drawRoundedRect(track, r, r)

        # значки на доріжці
        p.setFont(QFont("Segoe UI Symbol", 10))
        p.setPen(QColor(232, 121, 28, int(255 * (1 - t) * 0.35 + 40)))
        p.drawText(QRectF(4, 0, h - 4, h), Qt.AlignCenter, "☀")
        p.setPen(QColor(200, 210, 255, int(255 * t * 0.35 + 40)))
        p.drawText(QRectF(w - h, 0, h - 4, h), Qt.AlignCenter, "☾")

        # кружечок
        d = h - 8
        x = 4 + (w - 8 - d) * t
        knob = QRectF(x, 4, d, d)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(knob.translated(0, 1))
        p.setBrush(mix(QColor("#ffffff"), QColor("#cfd6ff")))
        p.drawEllipse(knob)
        p.setFont(QFont("Segoe UI Symbol", 9, QFont.Bold))
        p.setPen(mix(QColor("#e8791c"), QColor("#3a4bb8")))
        p.drawText(knob, Qt.AlignCenter, "☾" if t > 0.5 else "☀")
        if self.hasFocus():
            p.setPen(QPen(QColor(232, 121, 28, 120), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(track.adjusted(-0.5, -0.5, 0.5, 0.5), r, r)
        p.end()

    def hitButton(self, pos):
        return self.rect().contains(pos)

