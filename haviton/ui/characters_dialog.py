"""Зупинка 1 «Персонажі»: список персонажів гри, жива 3D-моделька вибраного і розмова з агентом,
щоб поправити вигляд (колір, розмір, вид). Правки накладаються одразу й зберігаються. «✓ Персонажі готові»
— агент іде до карти."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QLabel, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
)

from ..core import char_edit
from .bg import run_bg
from .scene_gate import SceneGateDialog


ROLE = {"player": "герой", "boss": "головний суперник", "enemy": "суперник", "npc": "персонаж", "critter": "тварина"}


class CharactersDialog(SceneGateDialog):
    def __init__(self, orc, agent, parent=None, log=None):
        self.agent = agent
        super().__init__(orc, "Персонажі розділу", "👤 Персонажі: виберіть персонажа зі списку, подивіться модель, "
                         "у розмові з агентом попросіть поправити вигляд. Правки зберігаються одразу. "
                         "Коли готово — «✓ Персонажі готові».", parent, log)

    def _confirm_text(self):
        return "✓ Персонажі готові"

    def _build_side(self):
        self.side.addWidget(QLabel("Персонажі (клацніть, щоб вибрати):"))
        self.chars = QListWidget()
        self.chars.itemClicked.connect(self._select)
        self.side.addWidget(self.chars, 1)
        self.who = QLabel("")
        self.who.setWordWrap(True)
        self.side.addWidget(self.who)
        self.side.addWidget(QLabel("✍ Напишіть, що змінити в персонажі:"))
        self.msg = QPlainTextEdit()               # сюди набирають — велике поле для введення
        self.msg.setPlaceholderText("Напр.: зроби більшим і сірішим; додай бороду; одягни в сорочку")
        self.msg.setFixedHeight(80)
        self.side.addWidget(self.msg)
        self.btn_send = QPushButton("✦ Попросити агента")
        self.btn_send.clicked.connect(self._ask_agent)
        self.side.addWidget(self.btn_send)
        self.side.addWidget(QLabel("Відповіді агента:"))
        self.talk = QPlainTextEdit()              # тільки для читання — що відповів агент
        self.talk.setReadOnly(True)
        self.talk.setFixedHeight(90)
        self.side.addWidget(self.talk)
        self._fill_chars()

    @staticmethod
    def _role(ch: dict) -> str:
        n = int(ch.get("group") or 1)
        return f"гурт, {n} разом" if n > 1 else ROLE.get(ch["role"], ch["role"])

    def _fill_chars(self):
        self.chars.clear()
        for ch in char_edit.characters(self.orc.project.root) if self.orc.project else []:
            it = QListWidgetItem(f"{ch['name']} · {self._role(ch)}")
            it.setData(256, ch)
            self.chars.addItem(it)
        if self.chars.count():
            self.chars.setCurrentRow(0)
            self._select(self.chars.item(0))

    def _current(self) -> dict:
        it = self.chars.currentItem()
        return it.data(256) if it else {}

    def _select(self, item):
        ch = item.data(256) if item else {}
        if not ch:
            return
        bits = [x for x in (ch.get("kind"), ch.get("color")) if x]
        self.who.setText(f"<b>{ch['name']}</b> ({self._role(ch)})" + (f"<br>{', '.join(bits)}" if bits else ""))
        self._show_one(ch["id"])

    def _show_one(self, oid: str):
        """Показати в сцені лише цього персонажа (ізольовано), щоб роздивитися модель."""
        if self.link is None or not self.link.connected or not self.orc.project:
            return
        from ..bridge.level_view import load_levels, view_commands
        godot_dir = self.orc.project.root / "godot"
        levels = load_levels(godot_dir)
        shown = next((g for g in (char_edit.standing_group(lv, oid) for lv in levels) if g), [])
        if shown:
            self.link.apply_level(view_commands({"objects": shown}, godot_dir))

    def _show_level(self):
        ch = self._current()        # у цьому вікні показуємо вибраного персонажа, а не весь рівень
        if ch:
            self._show_one(ch["id"])

    def _ask_agent(self):
        ch = self._current()
        text = self.msg.toPlainText().strip()
        if not ch or not text:
            return
        from ..core.ai_client import ask
        ai = self.orc.connector("ai_model")
        prov, model, key = ai.value("provider"), ai.value("model"), ai.value("api_key")
        prompt = char_edit.edit_prompt(ch, text)
        self.talk.appendPlainText(f"Ви: {text}")
        self.msg.clear()
        self.btn_send.setEnabled(False)
        self.btn_send.setText("⏳ агент думає…")

        def job():
            return ask(prov, model, key, "Ти — художник-моделяр гри. Пиши українською. Відповідай лише JSON.",
                       [{"role": "user", "content": prompt}], max_tokens=600, timeout=120)

        def done(reply, err):
            if not self._alive:
                return
            self.btn_send.setEnabled(True)
            self.btn_send.setText("✦ Попросити агента")
            if reply is None or not reply.ok:
                self.talk.appendPlainText(f"Агент: не вдалося ({err or 'немає відповіді'})")
                return
            changes = char_edit.parse_edit(reply.text)
            if not changes:
                self.talk.appendPlainText("Агент: не зрозумів, що саме змінити — спробуйте конкретніше.")
                return
            msg = char_edit.apply_edit(self.orc.project.root, ch["id"], changes)
            self.talk.appendPlainText(f"Агент: {changes.get('note') or 'оновив вигляд'}")
            self._log(msg)
            self._fill_chars_keep(ch["id"])
            self._show_one(ch["id"])

        run_bg(job, done)

    def _fill_chars_keep(self, oid: str):
        self._fill_chars()
        for i in range(self.chars.count()):
            if (self.chars.item(i).data(256) or {}).get("id") == oid:
                self.chars.setCurrentRow(i)
                break

    def _picked(self, oid):
        if oid:
            self.status.setText(f"Вибрано: {oid}")
