"""⚙ Налаштування агента — крок 3 нової гри (джерело → паспорт → налаштування → старт) і будь-коли потім.

Галочка = агентові дозволено; силу й місце він вибирає сам за твором. Свої правила словами — на окремій вкладці."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from ..core import agent_settings, palette
from ..core import rules as rules_mod
from . import theme

TABS = ("graphics", "work", "rules")


class AgentSettingsDialog(QDialog):
    def __init__(self, orc, parent=None, log=None, step: bool = False, tab: str = "graphics", on_change=None, open_file=None):
        super().__init__(parent)
        self.orc, self.root = orc, orc.project.root
        self._log, self._on_change, self._open_file = log or (lambda _t: None), on_change, open_file
        self.setWindowTitle("Крок 3 з 3 · Налаштування агента" if step else "⚙ Налаштування агента")
        self.resize(780, 680)
        lay = QVBoxLayout(self)
        intro = QLabel(("<b>Останній крок перед стартом.</b> Рекомендоване вже ввімкнено — можна одразу почати. " if step else "")
                       + "Галочка означає «агентові можна»: де саме й наскільки сильно, він вирішує за твором. Без галочки — не використовує ніколи.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)
        self.tabs.addTab(self._graphics(), "🎨 Графіка")
        self.tabs.addTab(self._work(), "🤖 Робота агента")
        self.tabs.addTab(self._rules(), "💬 Мої правила")
        self.tabs.setCurrentIndex(TABS.index(tab) if tab in TABS else 0)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        row = QHBoxLayout()
        row.addStretch()
        self.btn_ok = QPushButton("▶ Зберегти й почати" if step else "✓ Зберегти")
        self.btn_ok.setObjectName("primary")
        self.btn_ok.clicked.connect(self._save)
        self.btn_close = QPushButton("Пізніше" if step else "Закрити")
        self.btn_close.clicked.connect(self.reject)
        row.addWidget(self.btn_ok)
        row.addWidget(self.btn_close)
        lay.addLayout(row)
        self._count()

    @staticmethod
    def _scroll(box: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(box)
        return area

    def _check(self, lay: QVBoxLayout, title: str, what: str, on: bool) -> QCheckBox:
        c = QCheckBox(title)
        c.setChecked(on)
        note = QLabel(what)
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {theme.C['muted']}; margin-left: 26px; margin-bottom: 6px;")
        lay.addWidget(c)
        lay.addWidget(note)
        return c

    def _graphics(self) -> QWidget:
        page = QWidget()
        out = QVBoxLayout(page)
        row = QHBoxLayout()
        b1 = QPushButton("★ Рекомендовані")
        b1.setToolTip("Увімкнути всі прийоми — агент сам добере потрібні")
        b1.clicked.connect(lambda: self._preset(agent_settings.recommended()))
        b2 = QPushButton("🪶 Для слабкого комп'ютера")
        b2.setToolTip("Вимкнути те, що навантажує відеокарту")
        b2.clicked.connect(lambda: self._preset(agent_settings.light()))
        self.btn_levels = QPushButton("Сила прийомів по рівнях…")
        self.btn_levels.setToolTip("Самому підкрутити світло, хвилі, серпанок на готовому рівні")
        self.btn_levels.clicked.connect(self._levels)
        self.btn_levels.setEnabled((self.root / "godot" / "haviton" / "level.json").is_file())
        for b in (b1, b2):
            row.addWidget(b)
        row.addStretch()
        row.addWidget(self.btn_levels)
        out.addLayout(row)
        box = QWidget()
        lay = QVBoxLayout(box)
        on = agent_settings.graphics(self.root)
        weight = ("", "", "", "  ⚡ важкий: лише з окремою відеокартою")
        self.gfx: dict[str, QCheckBox] = {}
        for k, (name, term, what, _w, cost, _o) in palette.TECHNIQUES.items():
            self.gfx[k] = self._check(lay, f"{name}  ·  {term}{weight[cost]}", what[0].upper() + what[1:], on[k])
            self.gfx[k].toggled.connect(lambda _v: self._count())
        lay.addStretch()
        out.addWidget(self._scroll(box), 1)
        return page

    def _work(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        note = QLabel("Спільне для всіх ваших ігор.")
        note.setStyleSheet(f"color: {theme.C['muted']};")
        lay.addWidget(note)
        now = agent_settings.work()
        self.ways = {k: self._check(lay, n, w, now[k]) for k, (n, w, _d) in agent_settings.WORK.items()}
        lay.addStretch()
        return self._scroll(box)

    def _rules(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        note = QLabel("Напишіть своїми словами, по одному правилу в рядку. Це порада: агент читає її перед кожним кроком і старається дотриматися, "
                      "але перевіряйте результат.")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.rules = QPlainTextEdit()
        self.rules.setPlaceholderText("Вороги ніколи не швидші за героя\nДіалоги короткі, без насильства\nНе більше трьох монет на рівень")
        self._was = "\n".join(rules_mod.own_rules(rules_mod.text(self.root)))
        self.rules.setPlainText(self._was)
        lay.addWidget(self.rules, 1)
        if self._open_file:
            b = QPushButton("Відкрити весь файл правил (для програмістів)")
            b.clicked.connect(self._file)
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        return page

    def _preset(self, values: dict) -> None:
        for k, c in self.gfx.items():
            c.setChecked(values.get(k, True))

    def _count(self) -> None:
        if hasattr(self, "status"):
            n = sum(c.isChecked() for c in self.gfx.values())
            self.status.setText(f"Дозволено прийомів картинки: {n} з {len(self.gfx)}")

    def _levels(self) -> None:
        from .palette_dialog import PaletteDialog
        self._store()
        PaletteDialog(self.orc, self, self._log, self._on_change).exec()

    def _file(self) -> None:
        self._store()
        self.accept()
        self._open_file()

    def _store(self) -> None:
        n = agent_settings.save(self.root, {k: c.isChecked() for k, c in self.gfx.items()}, {k: c.isChecked() for k, c in self.ways.items()})
        text = self.rules.toPlainText()
        if text != self._was:
            rules_mod.set_own(self.root, text.splitlines())
            self._was = text
        off = [palette.TECHNIQUES[k][0] for k, c in self.gfx.items() if not c.isChecked()]
        self._log("⚙ Налаштування агента збережено" + (f"; вимкнено: {', '.join(off)}" if off else "") + (f"; змінено рівнів: {n}" if n else ""))
        if n and self._on_change:
            self._on_change()

    def _save(self) -> None:
        self._store()
        self.accept()
