"""Зупинка 2 «Карта»: жива сцена рівня, де розробник бачить об'єкти, перетягує їх, додає нові й прибирає зайві.
Видно, що береш і куди ставиш. «✓ Карта готова» — агент іде до «Перевірки»."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton

from .bg import run_bg
from .scene_gate import SceneGateDialog

MODEL_EXT = (".gltf", ".glb")


ROLE = {"player": "герой", "boss": "головний суперник", "enemy": "суперник", "npc": "персонаж", "critter": "тварина", "goal": "ціль", "checkpoint": "точка збереження",
        "ground": "підлога", "obstacle": "споруда", "decor": "оздоба", "item": "предмет", "pickup": "монети", "hazard": "небезпека", "terrain": "земля", "water": "вода"}


class MapDialog(SceneGateDialog):
    def __init__(self, orc, parent=None, log=None):
        super().__init__(orc, "Карта розділу", "🗺 Карта: перетягуйте об'єкти (увімкніть «✋ Пересувати»), "
                         "додавайте й прибирайте. Не подобається річ — «🔁 Переліпити». Видно, що берете й куди ставите. Коли готово — «✓ Карта готова».",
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
        self.wish = QLineEdit()
        self.wish.setPlaceholderText("Побажання (необов'язково): довша труба, мідний колір… або посилання на сторінку")
        self.side.addWidget(self.wish)
        self.btn_redo = QPushButton("🔁 Переліпити вибране")
        self.btn_redo.setToolTip("Агент зліпить цю річ заново, подивиться на неї й поставить на те саме місце. Витрачає запити до ШІ.")
        self.btn_redo.clicked.connect(self._redo)
        self.side.addWidget(self.btn_redo)
        self.btn_palette = QPushButton("🎨 Палітра світу…")
        self.btn_palette.setToolTip("Світло, хвилі, серпанок, яри, вітер — прийоми, якими намальовано рівень")
        self.btn_palette.clicked.connect(self._palette)
        self.side.addWidget(self.btn_palette)
        self._fill_objects()

    def _palette(self):
        if not self.orc.project:
            return
        from .palette_dialog import PaletteDialog
        PaletteDialog(self.orc, self, self._log, self._show_level).exec()

    def _build_controls(self, row):
        self.btn_move = QPushButton("✋ Пересувати")
        self.btn_move.setCheckable(True)
        self.btn_move.setToolTip("Перетягуйте об'єкти мишею. Агент збереже ваші позиції.")
        self.btn_move.toggled.connect(lambda on: setattr(self.view, "move_mode", on))
        row.addWidget(self.btn_move)
        self.models = QComboBox()
        self.models.setMinimumWidth(150)
        self.models.setToolTip("Яку модель додати в рівень")
        self.side.addWidget(self.models)
        self.btn_add = QPushButton("＋ Додати модель у сцену")
        self.btn_add.clicked.connect(self._add)
        self.side.addWidget(self.btn_add)
        self.btn_del = QPushButton("➖ Прибрати")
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
        from ..core import sculptor
        self._levels = {}
        rough = sculptor.unresolved(self.orc.project.root) if self.orc.project else []
        first = {r["id"] for r in rough if r["level"] == 1}
        for r in rough:                              # спершу те, що агентові не вдалося: рішення за людиною
            it = QListWidgetItem(("👁 " if r["made"] else "⚠ ") + r["name"] + (f" · рівень {r['level']}" if r["level"] > 1 else "")
                                 + (" — гляньте, чи схоже" if r["made"] else " — проста фігура"))
            it.setData(256, r["id"])
            it.setData(257, r["level"])
            it.setToolTip(r["why"] or "Для цього ще немає фігури. Переліпіть або приберіть.")
            self.objects.addItem(it)
        for o in self._level_objects():
            oid = str(o.get("id", ""))
            if not oid or oid in first:
                continue
            if o.get("of"):                         # супутники гурту рухаються разом із головним
                continue
            label = str(o.get("name") or oid) + (f" · {ROLE.get(str(o.get('role')), o.get('role'))}" if o.get("role") else "")
            it = QListWidgetItem(label)
            it.setData(256, oid)
            it.setToolTip(oid)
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
        self._level = int(item.data(257) or 1)
        if oid and self._level > 1:
            self._selected = oid                     # сцена показує перший рівень — річ з іншого рівня лише вибираємо
            self.status.setText(f"Вибрано «{item.text()}» — її можна переліпити або прибрати")
        elif oid:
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
        report = self.orc.delete_object(getattr(self, "_level", 1) - 1, oid)
        self._send({"cmd": "remove", "id": oid})
        self._selected = ""
        self._fill_objects()
        self.status.setText(report or f"Прибрано «{oid}»")

    def _redo(self):
        oid, root = self._selected, self.orc.project.root if self.orc.project else None
        if not oid or root is None:
            self.status.setText("Спершу виберіть, що переліпити, — у сцені або у списку.")
            return
        from ..core import sculptor
        from ..core.ai_client import ask, ask_images, sees_images
        ai = self.orc.connector("ai_model")
        prov, model, key = ai.value("provider"), ai.value("model"), ai.value("api_key")
        level, wish, title = getattr(self, "_level", 1), self.wish.text(), self.orc.project.name
        sculptor.godot_exe = str(self.orc.connector("godot").value("godot_path") or "")
        who = "Ти — вимогливий скульптор ігрових фігур. Пиши українською. Відповідай лише JSON."

        def order(text):
            r = ask(prov, model, key, who, [{"role": "user", "content": text}], max_tokens=sculptor.LIMIT, timeout=300)
            return r.ok and not r.truncated, r.text

        def look(text, shots):
            r = ask_images(prov, model, key, who, text, shots, max_tokens=sculptor.LIMIT)
            return r.ok, r.text

        def web(text):
            from ..core import claude_cli
            return claude_cli.search(model, text)[:2]

        def book():
            from ..core import story
            src = self.orc.sources
            return story.collect_text([(x.title, str(src.text_path(x.id))) for x in src.ready()]) if src else ""

        from ..core import config
        online = bool(config.load().get("web_lookup", True))

        def done(res, err):
            if not self._alive:
                return
            self.btn_redo.setEnabled(True)
            self.btn_redo.setText("🔁 Переліпити вибране")
            ok, text = res if res else (False, f"Не вдалося: {err}")
            self.status.setText(("✓ " if ok else "⚠ ") + text)
            self._log(("🔁 " if ok else "⚠ ") + text)
            if ok:
                self.wish.clear()
                self._show_level()
            self._fill_objects()

        self.btn_redo.setEnabled(False)
        self.btn_redo.setText("⏳ агент ліпить…")
        self.status.setText("Агент ліпить і дивиться на результат. Це може тривати кілька хвилин.")
        run_bg(lambda: sculptor.redo(root, oid, level, title, wish, order, look if sees_images(prov) else None,
                                     book(), web if str(prov).startswith("Claude (моя") else None, online), done)

    def _picked(self, oid):
        self._level = 1
        self.status.setText(f"Вибрано: {oid}" if oid else "Нічого не вибрано")

    def _moved(self, oid, pos):
        self.status.setText(f"✋ «{oid}» пересунуто")
