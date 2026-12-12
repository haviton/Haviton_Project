"""Відгуки гравців: з гри у вкладці «Гра» (через міст) або з файлу відгуків, який надіслав друг.

Кожен відгук — рядок у feedback/feedback.jsonl проєкту. Ще не враховані відгуки агент отримує як побажання
для нового кола: Haviton складає з них короткий підсумок.
"""

from __future__ import annotations

import datetime as dt
import json
import uuid
from collections import Counter
from pathlib import Path

from . import safe_io

FILE = "feedback/feedback.jsonl"
STATE = "feedback/state.json"
TAGS = ["Легко", "Важко", "Цікаво", "Нудно", "Є помилки"]
GAME_FILE = "feedback.json"         # так називається файл відгуків у папці користувача гри


def _clean(e: dict, source: str) -> dict | None:
    if not isinstance(e, dict):
        return None
    try:
        rating = min(max(int(e.get("rating", 0)), 0), 5)
    except (TypeError, ValueError):
        rating = 0
    tags = [t for t in (e.get("tags") or []) if t in TAGS] if isinstance(e.get("tags"), list) else []
    text = str(e.get("text", "")).strip()[:1000]
    if not rating and not tags and not text:
        return None
    try:
        level = max(int(e.get("level", 0)), 0)
    except (TypeError, ValueError):
        level = 0
    return {
        "id": str(e.get("id") or uuid.uuid4().hex[:12])[:40],
        "time": str(e.get("time") or dt.datetime.now().isoformat(timespec="seconds"))[:25],
        "rating": rating, "tags": tags, "text": text,
        "level": level, "level_title": str(e.get("level_title", ""))[:60],
        "version": str(e.get("version", ""))[:10],
        "lap": int(e["lap"]) if isinstance(e.get("lap"), (int, float)) else 0,
        "deaths": int(e["deaths"]) if isinstance(e.get("deaths"), (int, float)) else 0,
        "player": str(e.get("player", ""))[:40], "source": source,
    }


class Feedback:
    def __init__(self, root: Path | None):
        self.root = Path(root) if root else None

    @property
    def file(self) -> Path | None:
        return self.root / FILE if self.root else None

    def all(self) -> list[dict]:
        if not self.file or not self.file.exists():
            return []
        out = []
        for line in self.file.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue          # пошкоджений рядок не губить решту відгуків
            if isinstance(e, dict):
                out.append(e)
        return out

    def add(self, entry: dict, source: str = "гра в Haviton") -> dict | None:
        e = _clean(entry, source)
        if not e or not self.file:
            return None
        if any(x.get("id") == e["id"] for x in self.all()):
            return None           # той самий відгук двічі не додаємо
        self.file.parent.mkdir(parents=True, exist_ok=True)
        with self.file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
        return e

    def import_file(self, path: Path, player: str = "") -> int:
        """Файл відгуків із гри друга (feedback.json — список відгуків). Повертає, скільки додано."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        items = data.get("items", []) if isinstance(data, dict) else data
        n = 0
        for e in items if isinstance(items, list) else []:
            if isinstance(e, dict) and player and not e.get("player"):
                e = dict(e, player=player)
            if self.add(e, source=f"файл {Path(path).name}"):
                n += 1
        return n

    # ---------------------------------------------------------------- враховані / нові
    def _used(self) -> set[str]:
        if not self.root:
            return set()
        data, _ = safe_io.read_json(self.root / STATE, default={})
        return set(data.get("used", [])) if isinstance(data, dict) else set()

    def new(self) -> list[dict]:
        used = self._used()
        return [e for e in self.all() if e.get("id") not in used]

    def mark_used(self, entries: list[dict]) -> None:
        if not self.root:
            return
        used = self._used() | {e.get("id") for e in entries}
        safe_io.write_json(self.root / STATE, {"used": sorted(x for x in used if x)})

    # ---------------------------------------------------------------- підсумок
    @staticmethod
    def summary(entries: list[dict]) -> dict:
        rated = [e["rating"] for e in entries if e.get("rating")]
        tags = Counter(t for e in entries for t in e.get("tags", []))
        by_level: dict[int, list[dict]] = {}
        for e in entries:
            by_level.setdefault(int(e.get("level") or 0), []).append(e)
        return {"count": len(entries), "avg": round(sum(rated) / len(rated), 1) if rated else 0.0,
                "tags": tags.most_common(), "levels": by_level,
                "texts": [e["text"] for e in entries if e.get("text")]}

    @classmethod
    def wishes(cls, entries: list[dict]) -> str:
        """Побажання для нового кола з відгуків гравців."""
        if not entries:
            return ""
        s = cls.summary(entries)
        lines = [f"Відгуки гравців ({s['count']})" + (f": середня оцінка {s['avg']:g} з 5" if s["avg"] else "") + "."]
        if s["tags"]:
            lines.append("Часто відзначали: " + ", ".join(f"«{t}» ×{n}" for t, n in s["tags"]) + ".")
        hard = [(lvl, es) for lvl, es in s["levels"].items() if lvl and sum("Важко" in e.get("tags", []) for e in es)]
        for lvl, es in sorted(hard):
            title = next((e.get("level_title") for e in es if e.get("level_title")), "")
            lines.append(f"Рівень {lvl}{' «' + title + '»' if title else ''} здається важким — спрости його.")
        bugs = [e for e in entries if "Є помилки" in e.get("tags", [])]
        if bugs:
            lines.append("Гравці бачили помилки — перевір рівні, про які вони пишуть.")
        boring = sum("Нудно" in e.get("tags", []) for e in entries)
        if boring:
            lines.append("Комусь нудно — додай цікавості (нова перешкода, секрет, монети в несподіваних місцях).")
        for t in s["texts"][:8]:
            lines.append(f"— «{t[:200]}»")
        return "\n".join(lines)
