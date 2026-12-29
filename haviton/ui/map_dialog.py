"""Зупинка 2 «Карта»: жива сцена рівня, де розробник бачить об'єкти, перетягує їх, додає нові й прибирає зайві.
Видно, що береш і куди ставиш. «✓ Карта готова» — агент іде до «Перевірки»."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QComboBox, QLabel, QListWidget, QListWidgetItem, QPushButton

from .scene_gate import SceneGateDialog

MODEL_EXT = (".gltf", ".glb")


class MapDialog(SceneGateDialog):
    def __init__(self, orc, parent=None, log=None):
        super().__init__(orc, "Карта розділу", "🗺 Карта: перетягуйте об'єкти (увімкніть «✋ Пересувати»), "
                         "додавайте й прибирайте. Видно, що берете й куди ставите. Коли готово — «✓ Карта готова».",
                         parent, log)

    def _confirm_text(self):
        return "✓ Карта готова"

    def _build_side(self):
        self.side.addWidget(QLabel("Об'єкти рівня (клацніть, щоб вибрати):"))
        self.objects = QListWidget()
        self.objects.itemClicked.connect(self._list_pick)
        self.side.addWidget(self.objects, 1)
        self.hint2 = QLabel("Вибраний об'єкт обведено помаранчевим. «➖ Прибрати» — забрати його з рівня.")
        self.hint2.setWordWrap(True)
        self.side.addWidget(self.hint2)
        self._fill_objects()

    def _build_controls(self, row):
        self.btn_move = QPushButton("✋ Пересувати")
        self.btn_move.setCheckable(True)
        self.btn_move.setToolTip("Перетягуйте об'єкти мишею. Агент збереже ваші позиції.")
        self.btn_move.toggled.connect(lambda on: setattr(self.view, "move_mode", on))
        row.addWidget(self.btn_move)
        self.models = QComboBox()
        self.models.setMinimumWidth(150)
        row.addWidget(self.models)
        self.btn_add = QPushButton("＋ Додати в сцену")
        self.btn_add.clicked.connect(self._add)
        row.addWidget(self.btn_add)
        self.btn_del = QPushButton("➖ Прибрати вибране")
        self.btn_del.clicked.connect(self._delete)
        row.addWidget(self.btn_del)
        self._fill_models()

    # --- список об'єктів ---
    def _level_objects(self) -> list[dict]:
        if not self.orc.project:
            return []
        from ..core import safe_io
        doc, _n = safe_io.read_json(self.orc.project.root / "godot" / "haviton" / "level.json", default=None)
        if not isinstance(doc, dict):
            return []
        levels = doc.get("levels") or ([{"objects": doc.get("objects", [])}] if doc.get("objects") else [])
        return (levels[0].get("objects", []) if levels else [])

    def _fill_objects(self):
        self.objects.clear()
        for o in self._level_objects():
            oid = str(o.get("id", ""))
            if not oid:
                continue
            label = f"{oid}" + (f" · {o.get('role')}" if o.get("role") else "")
            it = QListWidgetItem(label)
            it.setData(256, oid)
            self.objects.addItem(it)

    def _fill_models(self):
        self.models.clear()
        if not self.orc.project:
            return
        assets = self.orc.project.root / "assets"
        for p in sorted(assets.rglob("*")) if assets.exists() else []:
            if p.suffix.lower() in MODEL_EXT:
                name = p.parent.name if p.parent.name != "models" else p.stem
                self.models.addItem(f"🧊 {name}", str(p))

    def _list_pick(self, item):
        oid = item.data(256)
        if oid:
            self._send({"cmd": "pick", "u": 0.5, "v": 0.5, "id": oid})
            self._selected = oid

    def _add(self):
        path = self.models.currentData()
        if path and self.link is not None and self.link.connected:
            self.link.spawn_model(Path(path))
            self._log(f"＋ Додано модель «{self.models.currentText()}» у сцену")
        elif not (self.link and self.link.connected):
            self.status.setText("Спершу «▶ Запустити Godot».")

    def _delete(self):
        oid = self._selected
        if not oid:
            self.status.setText("Спершу виберіть об'єкт — клацніть по ньому у сцені або у списку зліва.")
            return
        report = self.orc.delete_object(0, oid)
        self._send({"cmd": "remove", "id": oid})
        self._selected = ""
        self._fill_objects()
        self.status.setText(report or f"Прибрано «{oid}»")

    def _picked(self, oid):
        self.status.setText(f"Вибрано: {oid}" if oid else "Нічого не вибрано")

    def _moved(self, oid, pos):
        self.status.setText(f"✋ «{oid}» пересунуто")
