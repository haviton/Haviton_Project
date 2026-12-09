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
        self.models = QComboBox()
        self.models.setMinimumWidth(220)
        self.models.setPlaceholderText("Моделі гри…")
        self.btn_add = QPushButton("＋ Додати в сцену")
        self.btn_add.clicked.connect(self._add)
        self.btn_focus = QPushButton("◎ Показати все")
        self.btn_focus.clicked.connect(self.link.focus)
        self.btn_clear = QPushButton("Очистити")
        self.btn_clear.setObjectName("flat")
        self.btn_clear.clicked.connect(self.link.clear_scene)
        for w in (self.btn_run, self.state):
            bl.addWidget(w)
        bl.addStretch()
        for w in (self.models, self.btn_add, self.btn_focus, self.btn_clear):
            bl.addWidget(w)
        lay.addWidget(bar)

        self.view = SceneView("Сцена", "Натисніть «▶ Запустити Godot» — тут з'явиться живе вікно сцени. "
                                       "Обертайте камеру мишею, коліщатко — наближення.")
        self.view.orbit.connect(self.link.orbit)
        self.view.zoom.connect(self.link.zoom)
        lay.addWidget(self.view, 1)

        link.frame.connect(self._on_frame)
        link.state_changed.connect(self._on_state)
        self._on_state(link.state)

    # ------------------------------------------------------------------
    def refresh_models(self):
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
            self.link.start()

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
