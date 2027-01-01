"""Робоча зона: вкладки «Огляд», «Сцена», «Гра». Сцена й гра поки є заготовками під Godot."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from . import theme


# ------------------------------------------------------------------ сцена
class SceneView(QWidget):
    """Вікно сцени. Коли Godot на зв'язку — показує його живі кадри й передає рухи миші;
    інакше малює заготовку з перспективною сіткою й осями."""

    orbit = Signal(float, float)
    zoom = Signal(float)
    pick = Signal(float, float)        # режим пересування: клацнули по об'єкту (u, v — частка кадру)
    drag = Signal(float, float)
    drop = Signal()

    def __init__(self, title: str, hint: str, parent=None):
        super().__init__(parent)
        self.title = title
        self.hint = hint
        self.image = None
        self.overlay = ""
        self._drag = None
        self.move_mode = False
        self._moving = False
        self.setMinimumSize(220, 180)
        self.setMouseTracking(False)

    def set_frame(self, image) -> None:
        self.image = image
        self.update()

    def clear_frame(self) -> None:
        self.image = None
        self.update()

    def _uv(self, pos):
        """Точка віджета → частка кадру Godot (0..1), з урахуванням того, як кадр вписано у віджет."""
        img = self.image
        w, h = self.width(), self.height()
        pick = min if getattr(self, "fit", "cover") == "contain" else max
        scale = pick(w / img.width(), h / img.height())
        tw, th = img.width() * scale, img.height() * scale
        return (pos.x() - (w - tw) / 2) / tw, (pos.y() - (h - th) / 2) / th

    def mousePressEvent(self, e):
        self._drag = e.position()
        if self.move_mode and self.image is not None and e.button() == Qt.LeftButton:
            self._moving = True
            self.pick.emit(*self._uv(e.position()))

    def mouseMoveEvent(self, e):
        if self._moving and self.image is not None:
            self.drag.emit(*self._uv(e.position()))
            return
        if self._drag is not None and self.image is not None:
            d = e.position() - self._drag
            self._drag = e.position()
            self.orbit.emit(d.x(), d.y())

    def mouseReleaseEvent(self, _e):
        if self._moving:
            self._moving = False
            self.drop.emit()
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
            fit = getattr(self, "fit", "cover")
            pick = min if fit == "contain" else max            # contain — цілком; cover — без смуг
            scale = pick(w / img.width(), h / img.height())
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
class CycleView(QWidget):
    """Коридор-спіраль: етапи по колу, у центрі — версія гри й номер кола."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.run = None
        self.setMinimumSize(330, 290)      # вужче — назви етапів обрізаються
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(340, 310)

    def set_run(self, run):
        self.run = run
        self.update()

    def paintEvent(self, _event):
        import math
        from ..core.corridor import STUCK
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = theme.C
        w, h = self.width(), self.height()
        cx, cy, r = w / 2, 140, 98
        run = self.run
        stages = run.stages if run else []
        n = max(len(stages), 1)
        pts = [QPointF(cx + r * math.cos(-math.pi / 2 + 2 * math.pi * i / n),
                       cy + r * math.sin(-math.pi / 2 + 2 * math.pi * i / n)) for i in range(n)]
        current = run.stage if run else -1
        # кільце
        p.setPen(QPen(QColor(c["border"]), 3))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, cy), r, r)
        # пройдена частина кола
        if run and current > 0:
            pen = QPen(QColor(c["accent"]), 4)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), 90 * 16, int(-360 * 16 * current / n))
        # стрілка малого циклу «Перевірка → Будівництво»
        if run and run.attempts > 0 and len(pts) >= 4:
            pen = QPen(QColor(theme.ERR), 2, Qt.DashLine)
            p.setPen(pen)
            a, b = pts[3], pts[2]
            mid = QPointF((a.x() + b.x()) / 2 + (cx - (a.x() + b.x()) / 2) * 0.45,
                          (a.y() + b.y()) / 2 + (cy - (a.y() + b.y()) / 2) * 0.45)
            from PySide6.QtGui import QPainterPath
            path = QPainterPath(a)
            path.quadTo(mid, b)
            p.drawPath(path)
        # вузли
        for i, st in enumerate(stages):
            pt = pts[i]
            done = i < current or (run and run.status == "гру завершено")
            active = i == current and run.status != "гру завершено"
            stuck = active and run.status in (STUCK, "бюджет вичерпано")
            if done:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(c["accent"]))
            elif active:
                p.setPen(QPen(QColor(theme.ERR if stuck else c["accent"]), 3))
                p.setBrush(QColor(c["panel_2"]))
            else:
                p.setPen(QPen(QColor(c["scroll"]), 2))
                p.setBrush(QColor(c["panel_2"]))
            rad = 19 if active else 16
            p.drawEllipse(pt, rad, rad)
            p.setPen(QColor(c["accent_text"]) if done else QColor(theme.ERR if stuck else c["text"]))
            p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            p.drawText(QRectF(pt.x() - rad, pt.y() - rad, 2 * rad, 2 * rad), Qt.AlignCenter,
                       "✓" if done else ("!" if stuck else str(i + 1)))
            # підпис зовні кола
            ang = math.atan2(pt.y() - cy, pt.x() - cx)
            lx, ly = cx + (r + 40) * math.cos(ang), cy + (r + 34) * math.sin(ang)
            p.setPen(QColor(c["text"] if (done or active) else c["muted"]))
            p.setFont(QFont("Segoe UI", 9, QFont.DemiBold if active else QFont.Normal))
            p.drawText(QRectF(lx - 60, ly - 10, 120, 20), Qt.AlignCenter, st.title)
        # центр
        if run:
            p.setPen(QColor(c["text"]))
            p.setFont(QFont("Segoe UI", 20, QFont.Bold))
            p.drawText(QRectF(cx - 70, cy - 40, 140, 34), Qt.AlignCenter, f"Розділ {run.version + 1}")
            p.setFont(QFont("Segoe UI", 10, QFont.DemiBold))
            title = run.version_title if len(run.version_title) <= 18 else run.version_title[:17] + "…"
            p.drawText(QRectF(cx - 70, cy - 6, 140, 20), Qt.AlignCenter, title)
            p.setPen(QColor(c["muted"]))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(cx - 70, cy + 14, 140, 20), Qt.AlignCenter, f"коло {run.lap}")
        # розділи гри внизу (як у книжці): готові, поточний, попереду
        total = run.chapter_count if run else 1
        shown = min(total, 7)
        start = 0 if not run or total <= shown else min(max(run.version - 3, 0), total - shown)
        pill = 44
        x = cx - shown * (pill + 6) / 2
        for k in range(shown):
            i = start + k
            code, title = f"Р{i + 1}", ""
            rect = QRectF(x + k * (pill + 6), h - 30, pill, 24)
            done_v = run and (i < run.version or run.status == "гру завершено")
            cur_v = run and i == run.version and run.status != "гру завершено"
            p.setPen(QPen(QColor(c["accent"] if (done_v or cur_v) else c["border"]), 1.5))
            p.setBrush(QColor(c["accent"]) if done_v else QColor(c["panel_2"]))
            p.drawRoundedRect(rect, 12, 12)
            p.setPen(QColor(c["accent_text"]) if done_v else QColor(c["text"] if cur_v else c["muted"]))
            p.setFont(QFont("Segoe UI", 8, QFont.DemiBold if cur_v else QFont.Normal))
            p.drawText(rect, Qt.AlignCenter, f"{'✓' if done_v else ''}{code}{title}")
        p.end()


class DecisionCard(QFrame):
    """Коли агент чекає людину: затвердити паспорт, оцінити версію або допомогти, якщо застряг."""

    approve_passport = Signal()
    open_passport = Signal()
    accept_version = Signal()
    send_back = Signal(str, bool)     # побажання, почати з «Задуму»
    unstick = Signal(str)
    raise_budget = Signal()
    open_settings = Signal()
    take_feedback = Signal()          # узяти побажання з відгуків гравців
    resume = Signal()                 # продовжити роботу з місця, де зупинилися
    open_resources = Signal()         # вітрина ресурсів перед будівництвом
    auto_resources = Signal()         # «хай вибере агент усе» (варіанти з ★)
    open_preview = Signal()           # пробний кадр світу перед будівництвом
    approve_preview = Signal()        # «підтвердити кадр як є»
    open_bible = Signal()             # «Характеристика гри» на затвердження
    play_game = Signal()              # гру завершено: «▶ Пограти»
    build_game = Signal()             # гру завершено: «📦 Зібрати гру»
    approve_bible = Signal()
    keep_paused = Signal()
    open_scenario = Signal()          # зупинка «Сценарій»: кольорове вікно
    approve_scenario = Signal()       # «✓ Сценарій готовий»
    open_characters = Signal()        # зупинка 1: вікно перегляду/правок персонажів
    approve_characters = Signal()     # «✓ Персонажі готові»
    open_map = Signal()               # зупинка 2: вікно карти (розміщення об'єктів)
    approve_map = Signal()            # «✓ Карта готова»

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("decision")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        self.title = QLabel()
        self.title.setObjectName("h2")
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.feedback = QPlainTextEdit()
        self.feedback.setFixedHeight(70)
        from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton
        self.from_idea = QCheckBox("Почати нове коло з «Задуму» (змінити паспорт гри)")
        row = QHBoxLayout()
        self.b1 = QPushButton()
        self.b1.setObjectName("primary")
        self.b2 = QPushButton()
        self.b3 = QPushButton()
        self.b3.clicked.connect(self.take_feedback)
        self.b_play = QPushButton("▶ Пограти")
        self.b_play.setObjectName("primary")
        self.b_play.setToolTip("Відкрити вкладку «Гра» й зіграти")
        self.b_play.clicked.connect(self.play_game)
        self.b_build = QPushButton("📦 Зібрати гру (інсталятор)")
        self.b_build.setObjectName("primary")
        self.b_build.setToolTip("Haviton збере .exe та інсталятор у теці гри «builds»")
        self.b_build.clicked.connect(self.build_game)
        done_row = QHBoxLayout()
        done_row.addWidget(self.b_play)
        done_row.addWidget(self.b_build)
        done_row.addStretch()
        self.done_row = done_row
        self.tip = QLabel()
        self.tip.setWordWrap(True)
        self.tip.setStyleSheet(f"color: {theme.WARN};")
        row.addWidget(self.b1)
        row.addWidget(self.b2)
        row.addWidget(self.b3)
        row.addStretch()
        self.shots = QHBoxLayout()           # знімки рівнів, які зробив агент на «Перевірці»
        self.shots.setSpacing(6)
        self.shots_box = QFrame()
        self.shots_box.setLayout(self.shots)
        self.shots.setContentsMargins(0, 0, 0, 0)
        for wdg in (self.title, self.text, self.shots_box, self.tip, self.feedback, self.from_idea):
            lay.addWidget(wdg)
        lay.addLayout(done_row)
        lay.addLayout(row)
        self.b1.clicked.connect(self._b1)
        self.b2.clicked.connect(self._b2)
        self.mode = ""
        self.hide()

    def show_for(self, run, new_feedback: int = 0, resume: bool = False) -> None:
        from ..core.corridor import BUDGET, DONE, PAUSED, STUCK, WAITING
        c = theme.C
        stage = run.current()
        mode = ""
        if run.status == WAITING and stage and stage.id == "idea":
            mode = "idea"
            try:
                from ..core import bible
                if getattr(run, "root", None) and bible.is_pending(run.root):
                    mode = "bible"
                elif getattr(run, "root", None) and bible.scenario_pending(run.root):
                    mode = "scenario"
            except Exception:  # noqa: BLE001
                pass
        elif run.status == WAITING and stage and stage.id == "review":
            mode = "review"
        elif run.status == WAITING and stage and stage.id == "build":
            mode = "resources"
            try:
                from ..core import stage_gate as _sg
                from ..core import world_preview as wp
                gk = _sg.pending_kind(run.root) if getattr(run, "root", None) else ""
                if gk:                                   # зупинки наприкінці будівництва: Персонажі / Карта
                    mode = gk
                elif getattr(run, "root", None) and wp.load_state(run.root).get("status") == "pending":
                    mode = "preview"
            except Exception:  # noqa: BLE001
                pass
        elif run.status == STUCK:
            mode = "stuck"
        elif run.status == BUDGET:
            mode = "budget"
        elif run.status == PAUSED and resume and stage is not None:
            mode = "resume"
        elif run.status == DONE:
            mode = "done"
        if mode != self.mode:
            self.feedback.clear()
            self.from_idea.setChecked(False)
        self.mode = mode
        if not mode:
            self.hide()
            return
        border = theme.ERR if mode in ("stuck", "budget") else c["accent"]
        from ..core import scope
        tip = scope.review_tip(run) if mode == "review" else ""
        self.tip.setText(tip)
        self.tip.setVisible(bool(tip))
        self.b3.setVisible(mode in ("review", "done") and new_feedback > 0)
        self.b2.setVisible(mode != "done")
        self.b_play.setVisible(mode == "done")
        self.b_build.setVisible(mode == "done")
        self.b3.setText(f"💬 З відгуків гравців ({new_feedback})")
        self.setStyleSheet(f"QFrame#decision {{ background: {c['panel_2']}; border: 2px solid {border}; border-radius: 10px; }}")
        if mode == "idea":
            self.title.setText("👤  Потрібне ваше рішення: паспорт гри")
            self.text.setText("Агент доповнив паспорт. Перевірте його й затвердьте — після цього агент піде далі.")
            self.feedback.hide()
            self.from_idea.hide()
            self.b1.setText("Відкрити паспорт")
            self.b2.setText("✓ Затвердити як є")
        elif mode == "bible":
            from ..core import bible
            b = bible.load(run.root) or {}
            self.title.setText("📋  Потрібне ваше рішення: характеристика гри")
            self.text.setText("Агент " + ("прочитав книгу" if b.get("source") == "book" else "склав за паспортом")
                              + " і підготував чернетку: " + bible.summary(b) + ". Перегляньте, поправте описи, "
                              "подивіться ескізи персонажів і об'єктів — і затвердьте. Розділи гри братимуть усе звідси.")
            self.feedback.hide()
            self.from_idea.hide()
            self.b1.setText("📋 Відкрити характеристику")
            self.b2.setText("✓ Затвердити як є")
        elif mode == "scenario":
            self.title.setText("📜  Зупинка: сценарій")
            self.text.setText("Характеристику затверджено. Перегляньте сценарій по розділах: 🔵 опис сцени, "
                              "🟢 подія, 🔴 діалог. За потреби виправте (агент перевірить) і підтвердіть — "
                              "далі агент перейде до будівництва.")
            self.feedback.hide()
            self.from_idea.hide()
            self.b1.setText("📜 Відкрити сценарій")
            self.b2.setText("✓ Сценарій готовий")
        elif mode == "characters":
            self.title.setText("👤  Зупинка 1: персонажі")
            self.text.setText("Розділ збудовано. Перегляньте персонажів у живому вікні: виберіть зі списку, "
                              "подивіться модель, у розмові з агентом поправте вигляд і збережіть. Коли готові — "
                              "агент піде до карти.")
            self.feedback.hide()
            self.from_idea.hide()
            self.b1.setText("👤 Відкрити персонажів")
            self.b2.setText("✓ Персонажі готові")
        elif mode == "map":
            self.title.setText("🗺  Зупинка 2: карта")
            self.text.setText("Перегляньте розміщення об'єктів у живому вікні: перетягуйте, додавайте й прибирайте. "
                              "Видно, що берете й куди ставите. Коли готові — агент піде до «Перевірки».")
            self.feedback.hide()
            self.from_idea.hide()
            self.b1.setText("🗺 Відкрити карту")
            self.b2.setText("✓ Карта готова")
        elif mode == "resources":
            self.title.setText("🎨  Виберіть ресурси для гри")
            self.text.setText("Перед будівництвом агент знайшов варіанти текстур, моделей, музики, звуків і неба "
                              "з ваших роз'ємів. ★ — що радить агент. Виберіть самі або доручіть агенту.")
            self.feedback.hide()
            self.from_idea.hide()
            self.b1.setText("🎨 Відкрити вибір ресурсів")
            self.b2.setText("★ Хай вибере агент усе")
        elif mode == "preview":
            from ..core import world_preview as wp
            r = wp.last_round(run.root)
            miss = [i for i in r.get("items") or [] if not i.get("ok")]
            self.title.setText(f"👁  Пробний кадр світу №{r.get('n', 1)} — подивіться перед будівництвом")
            self.text.setText("Godot зняв світ гри з тих самих файлів, що підуть у гру"
                              + (f"; не завантажено: {', '.join(i['name'] for i in miss[:4])}" if miss else "")
                              + ". Підтвердьте або відкрийте кадр і напишіть, що змінити.")
            self.feedback.hide()
            self.from_idea.hide()
            self.b1.setText("👁 Відкрити кадр")
            self.b2.setText("✓ Підтвердити як є")
        elif mode == "done":
            self.title.setText("🏁  Гру завершено! Що далі?")
            self.text.setText("<b>▶ Пограти</b> — зіграти гру у вкладці «Гра».<br>"
                              "<b>📦 Зібрати гру</b> — Haviton зробить .exe та інсталятор (тека гри → <i>builds</i>), "
                              "щоб грати без станції чи дати гру іншим.<br>"
                              "<b>↺ Покращити</b> — напишіть нижче, що змінити, і натисніть «Нове коло з побажаннями»: "
                              "агент перебудує розділ. Галочка — почати з «Задуму» (змінити паспорт).<br>"
                              "<b>＋ Нова гра</b> — кнопка вгорі. «▶ Старт» для завершеної гри вимкнено — "
                              "агентові нема чого продовжувати.")
            self.feedback.show()
            self.feedback.setPlaceholderText("Що змінити? Наприклад: «Додай текстури: трава, дерев'яні містки, "
                                             "камінь», «Ціль ближче»…")
            self.from_idea.show()
            self.b1.setText("↺ Нове коло з побажаннями")
        elif mode == "review":
            self.title.setText(f"👤  Оцінка: розділ {run.version + 1} з {run.chapter_count} «{run.version_title}» · коло {run.lap}")
            last = run.version + 1 >= run.chapter_count
            self.text.setText("Пограйте розділ у вкладці «Гра» й подивіться сцену. Прийміть розділ — агент "
                              + ("завершить гру" if last else f"почне розділ {run.version + 2} з «Задуму»")
                              + ", або напишіть, що змінити, — і почнеться нове коло цього розділу.")
            self.feedback.show()
            self.feedback.setPlaceholderText("Що змінити? Наприклад: «Додай більше ящиків-укриттів», «Маяк задалеко»…")
            self.from_idea.show()
            self.b1.setText("✓ Прийняти розділ")
            self.b2.setText("↺ Повернути на доопрацювання")
        elif mode == "resume":
            last = run.events[-1].text.split("\n")[0] if run.events else ""
            interrupted = any("посеред кроку" in e.text or "Крок обірвався" in e.text for e in run.events[-3:])
            self.title.setText("⏸  Роботу перервано" if interrupted else "⏸  Агент на паузі")
            self.text.setText(f"Розділ {run.version + 1} з {run.chapter_count} «{run.version_title}» · етап "
                              f"«{stage.title}» · коло {run.lap}.\nАгент продовжить саме з цього етапу; уже збудовані "
                              f"рівні й витрачені токени збережено.\nОстання подія: {last[:160]}")
            self.feedback.hide()
            self.from_idea.hide()
            self.b1.setText("▶ Продовжити з цього місця")
            self.b2.setText("Залишити на паузі")
        elif mode == "budget":
            self.title.setText("💰  Бюджет на цю гру вичерпано")
            self.text.setText(run.events[-1].text if run.events else "Агент зупинився, щоб не витратити більше, ніж ви дозволили.")
            self.feedback.hide()
            self.from_idea.hide()
            self.b1.setText("+ $10 до ліміту й продовжити")
            self.b2.setText("Налаштування моделі")
        else:
            self.title.setText("⚠  Агент застряг — потрібна ваша допомога")
            errs = "\n".join(run.last_errors[:4]) or "див. журнал у вкладці «Агент»"
            self.text.setText(f"Етап «{stage.title if stage else '—'}» не пройшов після кількох спроб.\n{errs}")
            self.feedback.show()
            self.feedback.setPlaceholderText("Підказка агенту (необов'язково), або виправте код у вкладці «Код»")
            self.from_idea.hide()
            self.b1.setText("Спробувати ще раз")
            self.b2.setText("Відкрити паспорт")
        self._fill_shots(run if mode == "review" else None)
        self.show()

    def _fill_shots(self, run) -> None:
        """Мініатюри знімків агента (очима героя й згори) — видно одразу, без пошуку теки logs/shots."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices, QPixmap
        from PySide6.QtWidgets import QToolButton
        from ..core.agent import shot_files
        files = shot_files(getattr(run, "root", None), run.version + 1) if run is not None else []
        key = tuple((f.name, f.stat().st_mtime) for f in files[:4] if f.exists())
        if key == getattr(self, "_shots_key", None):
            return                                  # картка оновлюється часто — ті самі знімки не перемальовуємо
        self._shots_key = key
        while self.shots.count():
            it = self.shots.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for f in files[:4]:
            pm = QPixmap(str(f))
            if pm.isNull():
                continue
            b = QToolButton()
            b.setIcon(pm.scaledToWidth(200))
            b.setIconSize(pm.scaledToWidth(200).size())
            b.setToolTip(f"{f.name} — натисніть, щоб відкрити повністю")
            b.setAutoRaise(True)
            b.clicked.connect(lambda _=False, p=str(f): QDesktopServices.openUrl(QUrl.fromLocalFile(p)))
            self.shots.addWidget(b)
        if self.shots.count():
            self.shots.addStretch()
        self.shots_box.setVisible(self.shots.count() > 0)

    def _b1(self):
        txt = self.feedback.toPlainText().strip()
        if self.mode == "idea":
            self.open_passport.emit()
        elif self.mode == "review":
            self.accept_version.emit()
        elif self.mode == "stuck":
            self.unstick.emit(txt)
        elif self.mode == "budget":
            self.raise_budget.emit()
        elif self.mode == "resume":
            self.resume.emit()
        elif self.mode == "resources":
            self.open_resources.emit()
        elif self.mode == "preview":
            self.open_preview.emit()
        elif self.mode == "bible":
            self.open_bible.emit()
        elif self.mode == "scenario":
            self.open_scenario.emit()
        elif self.mode == "characters":
            self.open_characters.emit()
        elif self.mode == "map":
            self.open_map.emit()
        elif self.mode == "done":
            if txt:
                self.send_back.emit(txt, self.from_idea.isChecked())
            else:
                self.feedback.setFocus()
                self.feedback.setPlaceholderText("Напишіть, що змінити, — і натисніть ще раз")

    def _b2(self):
        txt = self.feedback.toPlainText().strip()
        if self.mode == "idea":
            self.approve_passport.emit()
        elif self.mode == "review":
            if txt:
                self.send_back.emit(txt, self.from_idea.isChecked())
            else:
                self.feedback.setFocus()
                self.feedback.setPlaceholderText("Напишіть, що змінити, — і натисніть ще раз")
        elif self.mode == "budget":
            self.open_settings.emit()
        elif self.mode == "resume":
            self.keep_paused.emit()
        elif self.mode == "resources":
            self.auto_resources.emit()
        elif self.mode == "preview":
            self.approve_preview.emit()
        elif self.mode == "bible":
            self.approve_bible.emit()
        elif self.mode == "scenario":
            self.approve_scenario.emit()
        elif self.mode == "characters":
            self.approve_characters.emit()
        elif self.mode == "map":
            self.approve_map.emit()
        else:
            self.open_passport.emit()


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
        cl = QHBoxLayout(corridor)
        cl.setContentsMargins(16, 12, 16, 12)
        self._corridor_row = cl
        self.stepper = CycleView()
        cl.addWidget(self.stepper, 0, Qt.AlignTop)
        right = QVBoxLayout()
        head = QLabel("🔄  Коридор-спіраль")
        head.setObjectName("h2")
        self.agent_status = QLabel()
        self.agent_status.setWordWrap(True)
        events_head = QLabel("Останні події агента")
        events_head.setObjectName("muted")
        self.events = QLabel()
        self.events.setWordWrap(True)
        self.events.setTextFormat(Qt.RichText)
        self.events.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.decision = DecisionCard()
        right.addWidget(head)
        right.addWidget(self.agent_status)
        right.addSpacing(4)
        right.addWidget(self.decision)
        right.addWidget(events_head)
        right.addWidget(self.events, 1)
        cl.addLayout(right, 1)
        lay.addWidget(corridor)

        grid = QGridLayout()
        grid.setSpacing(14)
        self.card_passport = Card("📋", "Паспорт гри", "Відкрити паспорт")
        self.card_sources = Card("📚", "Джерела задуму", "Керувати джерелами")
        self.card_connectors = Card("🔌", "Роз'єми", "Перевірити")
        self.card_rules = Card("📏", "Правила агента", "Відкрити правила")
        self.card_feedback = Card("💬", "Відгуки гравців", "Дати пограти")
        self.card_resources = Card("🎨", "Ресурси гри", "Що в грі й звідки")
        for i, c in enumerate((self.card_passport, self.card_sources, self.card_connectors)):
            grid.addWidget(c, 0, i)
        grid.addWidget(self.card_rules, 1, 0)
        grid.addWidget(self.card_feedback, 1, 1)
        grid.addWidget(self.card_resources, 1, 2)
        lay.addLayout(grid)
        lay.addStretch()
        self.setWidget(body)

    def resizeEvent(self, event):  # noqa: N802
        """Вузько (планшет з відкритим асистентом) — коло вгорі, рішення й події під ним на всю ширину, а не обрізані."""
        super().resizeEvent(event)
        want = QHBoxLayout.TopToBottom if self.viewport().width() < 860 else QHBoxLayout.LeftToRight
        if self._corridor_row.direction() != want:
            self._corridor_row.setDirection(want)
