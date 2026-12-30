"""🎨 Палітра світу: людина вибирає прийоми картинки (світло, хвилі, серпанок…) для кожного рівня.
Агент добирає їх сам; збережене тут старше за його вибір."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget

from ..bridge.level_view import load_levels
from ..core import agent_settings, palette


class PaletteDialog(QDialog):
    def __init__(self, orc, parent=None, log=None, on_change=None):
        super().__init__(parent)
        self.orc, self._log, self._on_change = orc, log or (lambda _t: None), on_change
        self.root = orc.project.root
        self.setWindowTitle("🎨 Палітра світу")
        self.resize(620, 640)
        lay = QVBoxLayout(self)
        intro = QLabel("Прийоми, якими рушій малює світ. Агент добирає їх за твором; якщо змінити тут і зберегти — лишиться так, як ви вирішили.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.levels = QComboBox()
        lay.addWidget(self.levels)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        lay.addWidget(self.area, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        row = QHBoxLayout()
        self.btn_agent = QPushButton("↺ Повернути типову")
        self.btn_agent.setToolTip("Прибрати ваші зміни; під час наступного будівництва агент добере палітру сам")
        self.btn_agent.clicked.connect(lambda: self._save(None))
        self.btn_save = QPushButton("✓ Зберегти")
        self.btn_save.setObjectName("primary")
        self.btn_save.clicked.connect(lambda: self._save(self.values()))
        close = QPushButton("Закрити")
        close.clicked.connect(self.accept)
        row.addWidget(self.btn_agent)
        row.addStretch()
        row.addWidget(self.btn_save)
        row.addWidget(close)
        lay.addLayout(row)
        self.rows: dict = {}
        for i, lv in enumerate(load_levels(self.root / "godot"), 1):
            self.levels.addItem(f"Рівень {i}. {lv.get('title', '')}".rstrip(". "), i)
        self.levels.currentIndexChanged.connect(lambda _i: self._fill())
        self._fill()

    def _view(self) -> dict:
        all_ = load_levels(self.root / "godot")
        i = self.levels.currentData() or 0
        view = all_[i - 1].get("look") if 0 < i <= len(all_) else None
        return view if isinstance(view, dict) else {}

    def _fill(self, told: str = "") -> None:
        view = self._view()
        world, fx = str(view.get("world", "")), view.get("fx") or {}
        box = QWidget()
        grid = QGridLayout(box)
        self.rows = {}
        allowed = agent_settings.graphics(self.root)
        for r, k in enumerate([k for k in palette.fits(world) if allowed[k]] if world else []):
            name, term, what, _w, cost, options = palette.TECHNIQUES[k]
            label = QLabel(f"{name}" + (" ⚡" if cost >= 3 else ""))
            label.setToolTip(f"{term}: {what}" + (" · важкий прийом, працює лише з окремою відеокартою" if cost >= 3 else ""))
            grid.addWidget(label, r, 0)
            if options:
                w = QComboBox()
                for o, t in options.items():
                    w.addItem(t, o)
                w.setCurrentIndex(max(0, w.findData(fx.get(k))))
                grid.addWidget(w, r, 1, 1, 2)
            else:
                w = QSlider(Qt.Orientation.Horizontal)
                w.setRange(0, 100)
                w.setValue(int(round(float(fx.get(k, 0) or 0) * 100)))
                num = QLabel(f"{w.value()}%")
                num.setMinimumWidth(44)
                w.valueChanged.connect(lambda v, n=num: n.setText(f"{v}%"))
                grid.addWidget(w, r, 1)
                grid.addWidget(num, r, 2)
            w.setToolTip(what)
            self.rows[k] = w
        grid.setRowStretch(len(self.rows), 1)
        self.area.setWidget(box)
        has = bool(self.rows)
        self.btn_save.setEnabled(has)
        self.btn_agent.setEnabled(has)
        who = "Палітру вибрали ви." if view.get("fx_human") else "Зараз: " + (palette.say(view) or "типова палітра світу") + "."
        self.status.setText(told or (who if has else "Тут порожньо: рівнів ще немає або всі прийоми вимкнено в «Налаштуваннях агента»."))

    def values(self) -> dict:
        return {k: (w.currentData() if isinstance(w, QComboBox) else w.value() / 100) for k, w in self.rows.items()}

    def _save(self, fx) -> None:
        n = self.levels.currentData()
        if not n or not palette.set_human(self.root, n, fx):
            return
        text = f"Палітру рівня {n} збережено — її видно в «Сцені» й у грі." if fx is not None else f"Рівень {n}: типова палітра, далі добиратиме агент."
        self._log("🎨 " + text)
        self._fill(text)
        if self._on_change:
            self._on_change()
