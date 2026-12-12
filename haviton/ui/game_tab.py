"""Вкладка «Гра»: зіграти в рівень, який збудував агент, — прямо в Haviton або в окремому вікні Godot."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .workspace_views import SceneView

KEYS = {
    Qt.Key_W: "forward", Qt.Key_Up: "forward", Qt.Key_S: "back", Qt.Key_Down: "back",
    Qt.Key_A: "left", Qt.Key_Left: "left", Qt.Key_D: "right", Qt.Key_Right: "right",
    Qt.Key_Space: "jump", Qt.Key_Q: "cam_left", Qt.Key_E: "cam_right",
    Qt.Key_Return: "accept", Qt.Key_Enter: "accept", Qt.Key_Escape: "pause", Qt.Key_P: "pause",
}
SCREENS = {"menu": "головне меню", "pause": "пауза", "settings": "налаштування", "credits": "титри",
           "levels": "вибір рівня"}


class GamePlayView(SceneView):
    """Картинка гри з Godot; клавіші йдуть у гру, коли вікно у фокусі (клацніть по ньому)."""

    def __init__(self, link, parent=None):
        super().__init__("Гра", "Натисніть «▶ Грати тут» або «⧉ Грати у вікні». Агент спершу має збудувати рівень.")
        self.link = link
        self._down: set[str] = set()
        self.setFocusPolicy(Qt.StrongFocus)
        self.fit = "contain"      # гру показуємо цілком: меню й написи не обрізаються
        link.message.connect(lambda m: m.get("type") == "hello" and self.send_size())

    def send_size(self):
        """Вікно Godot малює кадр того ж розміру, що й ця панель — без обрізання й смуг."""
        w, h = max(320, self.width()), max(240, self.height())
        if self.link.connected:
            self.link.send({"cmd": "resize", "w": w, "h": h})

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.send_size()

    def mousePressEvent(self, e):
        self.setFocus()

    def mouseMoveEvent(self, e):
        pass

    def wheelEvent(self, e):
        pass

    def keyPressEvent(self, e):
        if e.isAutoRepeat():
            return
        if e.key() == Qt.Key_R:
            self.link.restart_level()
            return
        action = KEYS.get(e.key())
        if action:
            self._down.add(action)
            self.link.key(action, True)
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.isAutoRepeat():
            return
        action = KEYS.get(e.key())
        if action:
            self._down.discard(action)
            self.link.key(action, False)

    def focusOutEvent(self, e):
        for a in list(self._down):
            self.link.key(a, False)
        self._down.clear()
        super().focusOutEvent(e)


class GameTab(QWidget):
    def __init__(self, link, orchestrator, parent=None):
        super().__init__(parent)
        self.link = link
        self.orc = orchestrator
        self.coins = ""
        self.result = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QWidget()
        bar.setObjectName("codebar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(10, 5, 10, 5)
        bl.setSpacing(6)
        self.btn_here = QPushButton("▶  Грати тут")
        self.btn_here.setObjectName("primary")
        self.btn_here.clicked.connect(lambda: self._play(hidden=True))
        self.btn_window = QPushButton("⧉  Грати у вікні")
        self.btn_window.setToolTip("Справжнє вікно Godot — найплавніше")
        self.btn_window.clicked.connect(lambda: self._play(hidden=False))
        self.btn_restart = QPushButton("↺  Заново")
        self.btn_restart.clicked.connect(self.link.restart_level)
        self.btn_stop = QPushButton("■  Зупинити")
        self.btn_stop.clicked.connect(self.link.stop)
        self.btn_build = QPushButton("📦  Зібрати гру")
        self.btn_build.setToolTip("Експорт .exe та інсталятор з номером версії (Ctrl+B)")
        self.btn_feedback = QPushButton("💬  Дати пограти й відгуки")
        self.btn_feedback.setToolTip("Як передати гру друзям, відгуки гравців і побажання для агента")
        self.state = QLabel("Гру не запущено")
        self.state.setObjectName("muted")
        for w in (self.btn_here, self.btn_window, self.btn_restart, self.btn_stop, self.btn_build, self.btn_feedback):
            bl.addWidget(w)
        bl.addSpacing(10)
        bl.addWidget(self.state, 1)
        hint = QLabel("Клацніть по картинці → WASD / стрілки, пробіл — стрибок, Q/E — камера, R — заново")
        hint.setObjectName("muted")
        bl.addWidget(hint)
        lay.addWidget(bar)
        self.view = GamePlayView(link)
        lay.addWidget(self.view, 1)
        link.frame.connect(self._on_frame)
        link.state_changed.connect(self._on_state)
        link.message.connect(self._on_message)
        self._on_state(link.state)

    def _play(self, hidden: bool):
        self.result = ""
        self.coins = ""
        if self.link.start(hidden=hidden) and hidden:
            self.view.setFocus()

    def _on_frame(self, img):
        bits = ["● Гра", f"{self.link.fps:.0f} к/с"]
        if self.coins:
            bits.append(self.coins)
        if self.result:
            bits.append(self.result)
        self.view.overlay = " · ".join(bits)
        self.view.set_frame(img)

    def _on_message(self, m: dict):
        if m.get("type") == "game":
            ev = m.get("event")
            if ev == "coin":
                self.coins = f"монети {m.get('coins')}/{m.get('total')}"
            elif ev == "win":
                self.result = "★ перемога"
            elif ev == "lose":
                self.result = "× " + str(m.get("text", "поразка"))
            elif ev == "screen":
                scr = str(m.get("screen", ""))
                if scr in SCREENS:
                    self.result = SCREENS[scr] + " · Enter — вибрати, стрілки — рух по меню"
                elif scr == "play":
                    self.result = ""
            self._on_state(self.link.state)
        elif m.get("type") == "hello":
            self.result = ""
            self.coins = ""

    def _on_state(self, state: str):
        running = state in ("на зв'язку", "запуск…")
        windowed = self.link.hidden_override is False
        self.btn_here.setEnabled(not running)
        self.btn_window.setEnabled(not running)
        self.btn_restart.setEnabled(state == "на зв'язку")
        self.btn_stop.setEnabled(running)
        if state == "на зв'язку":
            txt = "● Гра у вікні Godot — дивіться окреме вікно" if windowed else "● Гра йде тут"
            if self.result:
                txt += f" · {self.result}"
            self.state.setText(txt)
        elif state == "запуск…":
            self.state.setText("Запускаю гру…")
        elif state == "зупинено":
            self.state.setText("Гру не запущено")
        else:
            self.state.setText(state)
        if state != "на зв'язку" or windowed:
            self.view.clear_frame()
            self.view.overlay = "Гра відкрита в окремому вікні Godot" if (windowed and state == "на зв'язку") else ""
            self.view.update()
