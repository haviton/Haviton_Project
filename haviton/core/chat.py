"""Історія розмови з ШІ-асистентом для однієї гри (зберігається в папці гри chat.json)."""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

USER = "user"
ASSISTANT = "assistant"
SYSTEM = "system"   # службові повідомлення станції (не йдуть до моделі)


@dataclass
class ChatMessage:
    role: str
    text: str
    time: str = field(default_factory=lambda: dt.datetime.now().strftime("%H:%M"))
    tokens: int = 0


class ChatHistory:
    FILE_NAME = "chat.json"

    def __init__(self, project_root: Path | None = None):
        self.root = Path(project_root) if project_root else None
        self.messages: list[ChatMessage] = []
        self.tokens_in = 0
        self.tokens_out = 0
        self.load()

    def load(self) -> None:
        if not self.root:
            return
        try:
            data = json.loads((self.root / self.FILE_NAME).read_text(encoding="utf-8"))
            self.messages = [ChatMessage(**m) for m in data.get("messages", [])]
            self.tokens_in = data.get("tokens_in", 0)
            self.tokens_out = data.get("tokens_out", 0)
        except (OSError, ValueError, TypeError):
            self.messages = []

    def save(self) -> None:
        if not self.root:
            return
        data = {"messages": [asdict(m) for m in self.messages],
                "tokens_in": self.tokens_in, "tokens_out": self.tokens_out}
        (self.root / self.FILE_NAME).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def add(self, role: str, text: str, tokens: int = 0) -> ChatMessage:
        m = ChatMessage(role, text, tokens=tokens)
        self.messages.append(m)
        self.save()
        return m

    def clear(self) -> None:
        self.messages = []
        self.save()

    def for_model(self, limit: int = 30) -> list[dict]:
        """Останні повідомлення у форматі моделі (без службових), що починаються з user."""
        msgs = [{"role": m.role, "content": m.text} for m in self.messages if m.role in (USER, ASSISTANT)][-limit:]
        while msgs and msgs[0]["role"] != USER:
            msgs.pop(0)
        merged: list[dict] = []   # моделі чекають, що ролі чергуються
        for m in msgs:
            if merged and merged[-1]["role"] == m["role"]:
                merged[-1]["content"] += "\n\n" + m["content"]
            else:
                merged.append(dict(m))
        return merged
