"""Робоча зона: вкладки «Огляд», «Сцена», «Гра». Сцена й гра поки є заготовками під Godot."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from ..core.corridor import StageState
from . import theme


# ------------------------------------------------------------------ сцена
class SceneView(QWidget):
    """Вікно сцени. Коли Godot на зв'язку — показує його живі кадри й передає рухи миші;
    інакше малює заготовку з перспективною сіткою й осями."""

    orbit = Signal(float, float)
    zoom = Signal(float)

    def __init__(self, title: str, hint: str, parent=None):
        super().__init__(parent)
        self.title = title
        self.hint = hint
        self.image = None
        self.overlay = ""
        self._drag = None
        self.setMinimumSize(320, 240)
        self.setMouseTracking(False)

    def set_frame(self, image) -> None:
        self.image = image
        self.update()

    def clear_frame(self) -> None:
        self.image = None
        self.update()

    def mousePressEvent(self, e):
        self._drag = e.position()

    def mouseMoveEvent(self, e):
        if self._drag is not None and self.image is not None:
            d = e.position() - self._drag
            self._drag = e.position()
            self.orbit.emit(d.x(), d.y())

    def mouseReleaseEvent(self, _e):
        self._drag = None

    def wheelEvent(self, e):
        if self.image is not None:
            self.zoom.emit(e.angleDelta().y() / 120.0)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        if self.image is not None:
            p.fillRect(self.rect(), QColor("#111216"))
            img = self.image
            scale = max(w / img.width(), h / img.height())   # заповнити вікно без смуг
            tw, th = img.width() * scale, img.height() * scale
            p.drawImage(QRectF((w - tw) / 2, (h - th) / 2, tw, th), img)
            self._paint_overlay(p, w)
            p.end()
            return
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor(theme.C["scene_top"]))
        g.setColorAt(0.55, QColor(theme.C["scene_mid"]))
        g.setColorAt(1, QColor(theme.C["scene_bottom"]))
        p.fillRect(self.rect(), g)

        horizon = h * 0.42
        cx = w / 2
        # лінії, що сходяться до горизонту
        for i in range(-24, 25):
            alpha = 70 if i % 4 else 120
            p.setPen(QPen(QColor(*theme.C["scene_grid"], alpha), 1))
            p.drawLine(QPointF(cx + i * 18, horizon), QPointF(cx + i * w / 6, h))
        # поперечні лінії з перспективою
        y = horizon
        step = 3.0
        k = 0
        while y < h:
            alpha = 60 if k % 4 else 110
            p.setPen(QPen(QColor(*theme.C["scene_grid"], alpha), 1))
            p.drawLine(QPointF(0, y), QPointF(w, y))
            y += step
            step *= 1.18
            k += 1
        # осі X і Z
        p.setPen(QPen(QColor(theme.ERR), 2))
        p.drawLine(QPointF(0, horizon + (h - horizon) * 0.55), QPointF(w, horizon + (h - horizon) * 0.55))
        p.setPen(QPen(QColor("#5aa0f0"), 2))
        p.drawLine(QPointF(cx, horizon), QPointF(cx, h))

        # гізмо орієнтації в правому верхньому куті
        gx, gy = w - 56, 56
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawEllipse(QPointF(gx, gy), 34, 34)
        for color, dx, dy, label in ((theme.ERR, 24, 8, "X"), ("#6fdc8c", 0, -26, "Y"), ("#5aa0f0", -18, 16, "Z")):
            pen = QPen(QColor(color), 3)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(gx, gy), QPointF(gx + dx, gy + dy))
            p.setPen(QColor(color))
            p.setFont(QFont("Segoe UI", 8, QFont.Bold))
            p.drawText(QPointF(gx + dx * 1.3 - 4, gy + dy * 1.3 + 4), label)

        # підпис
        p.setPen(QColor(theme.C['text']))
        p.setFont(QFont("Segoe UI", 13, QFont.DemiBold))
        p.drawText(QRectF(0, h * 0.16, w, 30), Qt.AlignCenter, self.title)
        p.setPen(QColor(theme.C['muted']))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(QRectF(w * 0.15, h * 0.16 + 30, w * 0.7, 44), Qt.AlignCenter | Qt.TextWordWrap, self.hint)
        self._paint_overlay(p, w)
        p.end()

    def _paint_overlay(self, p: QPainter, w: int):
        if not self.overlay:
            return
        p.setFont(QFont("Segoe UI", 9))
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(self.overlay) + 24
        rect = QRectF(12, 12, tw, 26)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 16, 20, 170))
        p.drawRoundedRect(rect, 13, 13)
        p.setPen(QColor("#f2f3f5"))
        p.drawText(rect, Qt.AlignCenter, self.overlay)


class GameView(QWidget):
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(theme.C["game_bg"]))
        w, h = self.width(), self.height()
        r = 34
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(240, 138, 44, 60))
        p.drawEllipse(QPointF(w / 2, h / 2 - 20), r, r)
        p.setBrush(QColor(theme.C['accent']))
        tri = [QPointF(w / 2 - 9, h / 2 - 34), QPointF(w / 2 - 9, h / 2 - 6), QPointF(w / 2 + 15, h / 2 - 20)]
        p.drawPolygon(tri)
        p.setPen(QColor("#9aa0ab"))
        p.setFont(QFont("Segoe UI", 10))
        p.drawText(QRectF(0, h / 2 + 24, w, 24), Qt.AlignCenter,
                   "Тут з'явиться гра, коли Godot її запустить")
        p.end()


# ------------------------------------------------------------------ огляд
class StageStepper(QWidget):
    """Коридор етапів у вигляді кроків, з'єднаних лінією."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.stages = []
        self.setMinimumHeight(96)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_stages(self, stages):
        self.stages = stages
        self.update()

    def paintEvent(self, _event):
        if not self.stages:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = len(self.stages)
        w = self.width()
        margin = 46
        xs = [margin + i * (w - 2 * margin) / max(n - 1, 1) for i in range(n)]
        y = 30
        current = next((i for i, s in enumerate(self.stages) if s.state != StageState.DONE), n)
        for i in range(n - 1):
            color = QColor(theme.C['accent']) if i < current else QColor(theme.C['border'])
            p.setPen(QPen(color, 3))
            p.drawLine(QPointF(xs[i] + 15, y), QPointF(xs[i + 1] - 15, y))
        for i, s in enumerate(self.stages):
            done = s.state == StageState.DONE
            active = i == current
            if done:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(theme.C['accent']))
            elif active:
                p.setPen(QPen(QColor(theme.C['accent']), 2))
                p.setBrush(QColor(theme.C['panel_2']))
            else:
                p.setPen(QPen(QColor(theme.C["scroll"]), 2))
                p.setBrush(QColor(theme.C['panel_2']))
            p.drawEllipse(QPointF(xs[i], y), 14, 14)
            p.setPen(QColor(theme.C["accent_text"]) if done else QColor(theme.C['text'] if active else theme.C['muted']))
            p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            p.drawText(QRectF(xs[i] - 14, y - 14, 28, 28), Qt.AlignCenter, "✓" if done else str(i + 1))
            p.setPen(QColor(theme.C['text'] if (done or active) else theme.C['muted']))
            p.setFont(QFont("Segoe UI", 9, QFont.DemiBold if active else QFont.Normal))
            p.drawText(QRectF(xs[i] - 70, y + 22, 140, 36), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, s.title)
        p.end()


class Card(QFrame):
    clicked = Signal()

    def __init__(self, icon: str, title: str, button: str, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        head = QLabel(f"{icon}  {title}")
        head.setObjectName("h2")
        self.value = QLabel("—")
        self.value.setObjectName("big")
        self.detail = QLabel("")
        self.detail.setObjectName("muted")
        self.detail.setWordWrap(True)
        self.button = QPushButton(button)
        self.button.clicked.connect(self.clicked)
        lay.addWidget(head)
        lay.addWidget(self.value)
        lay.addWidget(self.detail)
        lay.addStretch()
        lay.addWidget(self.button, 0, Qt.AlignLeft)


class OverviewView(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 22, 28, 22)
        lay.setSpacing(14)

        self.title = QLabel("Відкрийте або створіть гру")
        self.title.setObjectName("h1")
        self.subtitle = QLabel("Кнопка «＋ Нова гра» на панелі вгорі")
        self.subtitle.setObjectName("muted")
        lay.addWidget(self.title)
        lay.addWidget(self.subtitle)

        corridor = QFrame()
        corridor.setObjectName("card")
        cl = QVBoxLayout(corridor)
        cl.setContentsMargins(16, 12, 16, 8)
        head = QLabel("🧭  Коридор етапів")
        head.setObjectName("h2")
        cl.addWidget(head)
        self.stepper = StageStepper()
        cl.addWidget(self.stepper)
        lay.addWidget(corridor)

        grid = QGridLayout()
        grid.setSpacing(14)
        self.card_passport = Card("📋", "Паспорт гри", "Відкрити паспорт")
        self.card_sources = Card("📚", "Джерела задуму", "Керувати джерелами")
        self.card_connectors = Card("🔌", "Роз'єми", "Перевірити")
        for i, c in enumerate((self.card_passport, self.card_sources, self.card_connectors)):
            grid.addWidget(c, 0, i)
        lay.addLayout(grid)
        lay.addStretch()
        self.setWidget(body)
