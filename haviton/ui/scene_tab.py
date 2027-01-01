"""Вкладка «Сцена»: живе вікно Godot і керування сценою."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .workspace_views import SceneView

MODEL_EXT = (".gltf", ".glb")


class SceneTab(QWidget):
    def __init__(self, link, orchestrator, parent=None):
        super().__init__(parent)
        self.link = link
        self.orc = orchestrator
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QWidget()
        bar.setObjectName("codebar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(10, 5, 10, 5)
        bl.setSpacing(6)
        self.btn_run = QPushButton("▶  Запустити Godot")
        self.btn_run.setObjectName("primary")
        self.btn_run.clicked.connect(self._toggle)
        self.state = QLabel("Godot не запущено")
        self.state.setObjectName("muted")
        self.levels = QComboBox()
        self.levels.setMinimumWidth(130)
        self.levels.setToolTip("Який рівень гри показати в сцені")
        self.levels.activated.connect(self._show_level)
        self.models = QComboBox()
        self.models.setMinimumWidth(150)
        self.models.setPlaceholderText("Моделі гри…")
        self.btn_add = QPushButton("＋ Додати в сцену")
        self.btn_add.clicked.connect(self._add)
        self.btn_move = QPushButton("✋ Пересувати")
        self.btn_move.setCheckable(True)
        self.btn_move.setToolTip("Перетягуйте об'єкти мишею. Агент збереже ваші позиції в наступних колах.")
        self.btn_move.toggled.connect(self._move_mode)
        self.btn_focus = QPushButton("◎ Показати все")
        self.btn_focus.clicked.connect(self.link.focus)
        self.btn_clear = QPushButton("Очистити")
        self.btn_clear.setObjectName("flat")
        self.btn_clear.clicked.connect(self.link.clear_scene)
        for w in (self.btn_run, self.state):
            bl.addWidget(w)
        bl.addSpacing(10)
        bl.addWidget(self.levels)
        bl.addStretch()
        for w in (self.models, self.btn_add, self.btn_move, self.btn_focus, self.btn_clear):
            bl.addWidget(w)
        lay.addWidget(bar)

        self.view = SceneView("Сцена", "Натисніть «▶ Запустити Godot» — тут з'явиться живе вікно сцени. "
                                       "Обертайте камеру мишею, коліщатко — наближення.")
        self.view.orbit.connect(self.link.orbit)
        self.view.zoom.connect(self.link.zoom)
        self.view.pick.connect(self.link.pick)
        self.view.drag.connect(self.link.drag)
        self.view.drop.connect(self.link.drop)
        link.message.connect(self._on_message)
        lay.addWidget(self.view, 1)

        link.frame.connect(self._on_frame)
        link.state_changed.connect(self._on_state)
        self._on_state(link.state)

    # ------------------------------------------------------------------
    def refresh_levels(self):
        """Рівні з level.json — у перемикач «Рівень»."""
        from ..bridge.level_view import load_levels
        cur = self.levels.currentIndex()
        self.levels.clear()
        levels = load_levels(self.orc.project.root / "godot") if self.orc.project else []
        for i, lvl in enumerate(levels, 1):
            self.levels.addItem(f"Рівень {i}" + (f" · {lvl.get('title')}" if lvl.get("title") else ""))
        if levels:
            self.levels.setCurrentIndex(cur if 0 <= cur < len(levels) else 0)
        self.levels.setVisible(bool(levels))

    def _move_mode(self, on: bool):
        self.view.move_mode = on
        self.view.overlay = "✋ Перетягуйте об'єкти мишею" if on else ""
        self.view.update()

    def _on_message(self, msg: dict):
        if msg.get("type") != "moved" or not self.orc.project:
            return
        idx = max(self.levels.currentIndex(), 0)
        report = self.orc.move_object(idx, str(msg.get("id", "")), msg.get("position") or [])
        self.state.setText(report)

    def _show_level(self, index: int):
        from ..bridge.level_view import load_levels, view_commands
        levels = load_levels(self.orc.project.root / "godot") if self.orc.project else []
        if 0 <= index < len(levels):
            self.link.apply_level(view_commands(levels[index], self.orc.project.root / "godot"))

    def refresh_models(self):
        self.refresh_levels()
        current = self.models.currentData()
        self.models.clear()
        if self.orc.project:
            assets = self.orc.project.root / "assets"
            for p in sorted(assets.rglob("*")) if assets.exists() else []:
                if p.suffix.lower() in MODEL_EXT:
                    self.models.addItem(f"🧊 {p.parent.name if p.parent.name != 'models' else p.stem}", str(p))
        if current:
            idx = self.models.findData(current)
            if idx >= 0:
                self.models.setCurrentIndex(idx)
        elif self.models.count():
            self.models.setCurrentIndex(0)
        self._update_buttons()

    def _update_buttons(self):
        on = self.link.connected
        self.btn_add.setEnabled(on and self.models.count() > 0)
        self.btn_focus.setEnabled(on)
        self.btn_clear.setEnabled(on)

    def _toggle(self):
        if self.link.state in ("на зв'язку", "запуск…"):
            self.link.stop()
        else:
            self.link.revive()

    def _add(self):
        path = self.models.currentData()
        if path:
            self.link.spawn_model(Path(path))

    def _on_frame(self, img):
        self.view.overlay = f"● Godot на зв'язку · {self.link.fps:.0f} к/с · {len(self.link.scene.items)} об'єкт(и)"
        self.view.set_frame(img)

    def _on_state(self, state: str):
        running = state in ("на зв'язку", "запуск…")
        self.btn_run.setText("■  Зупинити Godot" if running else "▶  Запустити Godot")
        self.btn_run.setObjectName("" if running else "primary")
        self.btn_run.style().unpolish(self.btn_run)
        self.btn_run.style().polish(self.btn_run)
        label = {"на зв'язку": f"● Godot {self.link.godot_version} на зв'язку",
                 "запуск…": "Запускаю Godot…", "зупинено": "Godot не запущено"}.get(state, state)
        self.state.setText(label)
        if state != "на зв'язку":
            self.view.clear_frame()
            self.view.overlay = "" if state == "зупинено" else label
            self.view.update()
        self._update_buttons()
