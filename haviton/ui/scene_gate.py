"""Спільна основа вікон-зупинок (Персонажі, Карта): модальне вікно по центру з живою 3D-сценою Godot.

Перевикористовує той самий godot_link, що й вкладка «Сцена»: показує рівень, передає рухи миші,
ловить вибір об'єкта. Підкласи додають свій список і кнопки й перекривають _picked/_moved.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import theme
from .workspace_views import SceneView


class SceneGateDialog(QDialog):
    def __init__(self, orc, title: str, hint: str, parent=None, log=None):
        super().__init__(parent)
        self.orc = orc
        self.link = getattr(orc, "godot_link", None)
        self._log = log or (lambda _t: None)
        self._alive = True
        self.confirmed = False
        self._selected = ""
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumSize(900, 580)

        root = QVBoxLayout(self)
        self.head = QLabel(hint)
        self.head.setWordWrap(True)
        self.head.setObjectName("h2")
        root.addWidget(self.head)

        body = QHBoxLayout()
        root.addLayout(body, 1)
        self.side = QVBoxLayout()               # ліва колонка: підклас заповнює (список, розмова…)
        side_box = QWidget()
        side_box.setLayout(self.side)
        side_box.setFixedWidth(300)
        body.addWidget(side_box)

        self.view = SceneView("Сцена", "Натисніть «▶ Запустити Godot» — тут з'явиться жива сцена. "
                                       "Обертайте камеру мишею, коліщатко — наближення.")
        self.view.orbit.connect(self._orbit)
        self.view.zoom.connect(self._zoom)
        self.view.pick.connect(self._pick)
        self.view.drag.connect(self._drag)
        self.view.drop.connect(self._drop)
        body.addWidget(self.view, 1)

        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {theme.C['muted']};")
        root.addWidget(self.status)

        ctrl = QHBoxLayout()
        root.addLayout(ctrl)
        self.btn_run = QPushButton("▶ Запустити Godot")
        self.btn_run.clicked.connect(self._toggle_run)
        self.btn_focus = QPushButton("◎ Показати все")
        self.btn_focus.clicked.connect(lambda: self._send({"cmd": "focus"}))
        ctrl.addWidget(self.btn_run)
        ctrl.addWidget(self.btn_focus)
        self._build_controls(ctrl)              # підклас додає свої кнопки (Додати, Прибрати…)
        ctrl.addStretch()
        self.btn_confirm = QPushButton(self._confirm_text())
        self.btn_confirm.setObjectName("primary")
        self.btn_confirm.clicked.connect(self._confirm)
        self.btn_close = QPushButton("Закрити")
        self.btn_close.clicked.connect(self.reject)
        ctrl.addWidget(self.btn_confirm)
        ctrl.addWidget(self.btn_close)

        if self.link is not None:
            self.link.frame.connect(self._on_frame)
            self.link.state_changed.connect(self._on_state)
            self.link.message.connect(self._on_message)
        self._build_side()
        QTimer.singleShot(0, self._enter)

    # --- гачки для підкласів ---
    def _confirm_text(self) -> str:
        return "✓ Готово"

    def _build_side(self) -> None:
        ...

    def _build_controls(self, row) -> None:
        ...

    def _picked(self, oid: str) -> None:
        ...

    def _moved(self, oid: str, pos: list) -> None:
        ...

    # --- сцена ---
    def _enter(self):
        if self.link is not None and self.link.connected:
            self._on_state(self.link.state)
            self._show_level()
        else:
            if self.link is not None and self.link.state.startswith(("помилка", "зупинено")):
                self.link.revive()               # без Godot тут нема на що дивитися — піднімаємо самі
            self.status.setText(f"{self.link.state if self.link else 'Godot не на зв’язку'} — персонажів і сцену малює Godot, "
                                "вони з'являться, щойно він вийде на зв'язок")

    def _show_level(self):
        if self.link is None or not self.orc.project:
            return
        from ..bridge.level_view import load_levels, view_commands
        godot_dir = self.orc.project.root / "godot"
        levels = load_levels(godot_dir)
        if levels:
            self.link.apply_level(view_commands(levels[0], godot_dir))

    def _toggle_run(self):
        if self.link is None:
            return
        if self.link.state in ("на зв'язку", "запуск…"):
            self.link.stop()
        else:
            self.link.revive()

    def _send(self, cmd: dict):
        if self.link is not None:
            self.link.send(cmd)

    def _orbit(self, dx, dy):
        self._send({"cmd": "orbit", "dx": dx, "dy": dy})

    def _zoom(self, steps):
        self._send({"cmd": "zoom", "steps": steps})

    def _pick(self, u, v):
        self._send({"cmd": "pick", "u": u, "v": v})

    def _drag(self, u, v):
        self._send({"cmd": "drag", "u": u, "v": v})

    def _drop(self):
        self._send({"cmd": "drop"})

    def _on_frame(self, img):
        if self._alive:
            self.view.set_frame(img)

    def _on_state(self, state: str):
        if not self._alive:
            return
        running = state in ("на зв'язку", "запуск…")
        self.btn_run.setText("■ Зупинити Godot" if running else "▶ Запустити Godot")
        if state == "на зв'язку":
            self.status.setText("● Godot на зв'язку")
            QTimer.singleShot(300, self._show_level)
        else:
            self.status.setText(state + (". Персонажів і сцену малює Godot — без нього їх не видно" if state.startswith("помилка") else ""))

    def _on_message(self, msg: dict):
        if not self._alive or not isinstance(msg, dict):
            return
        t = msg.get("type")
        if t == "picked":
            self._selected = str(msg.get("id", ""))
            self._picked(self._selected)
        elif t == "moved" and self.orc.project:
            oid = str(msg.get("id", ""))
            self.orc.move_object(0, oid, msg.get("position") or [])
            self._moved(oid, msg.get("position") or [])

    def _confirm(self):
        self.confirmed = True
        self.accept()

    def closeEvent(self, e):
        self._alive = False
        for sig, slot in ((getattr(self.link, "frame", None), self._on_frame),
                          (getattr(self.link, "state_changed", None), self._on_state),
                          (getattr(self.link, "message", None), self._on_message)):
            try:
                sig.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        super().closeEvent(e)
