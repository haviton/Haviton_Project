"""Переклад гри англійською: тексти рівнів (назви, завдання, репліки, сценки) отримують поля *_en.

Інтерфейс гри (меню, кнопки) перекладає сама гра; тут — лише те, що написав агент. Перекладає ШІ-модель Haviton
одним запитом на пачку рядків. Уже перекладене не чіпаємо, тож після нового кола достатньо запустити ще раз.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable

from . import safe_io

LEVEL_JSON = Path("godot") / "haviton" / "level.json"
# (поле, чи це список рядків)
LEVEL_FIELDS = [("title", False), ("quest", False), ("outro", False), ("chapter_title", False), ("cutscene", True)]
CHAPTER_FIELDS = [("title", False), ("intro", False)]
CHUNK = 60


def _jobs(doc: dict) -> list[tuple[dict, str, bool]]:
    """Що ще не перекладено: (словник, поле, список?)."""
    jobs: list[tuple[dict, str, bool]] = []

    def add(d: dict, key: str, is_list: bool):
        v = d.get(key)
        if (key + "_en") in d or not v:
            return
        if is_list and isinstance(v, list) and any(str(x).strip() for x in v):
            jobs.append((d, key, True))
        elif not is_list and isinstance(v, str) and v.strip():
            jobs.append((d, key, False))

    for ch in doc.get("chapters") or []:
        if isinstance(ch, dict):
            for k, lst in CHAPTER_FIELDS:
                add(ch, k, lst)
    for lv in doc.get("levels") or []:
        if not isinstance(lv, dict):
            continue
        for k, lst in LEVEL_FIELDS:
            add(lv, k, lst)
        for st in lv.get("quest_steps") or []:
            if isinstance(st, dict):
                add(st, "text", False)
        for o in lv.get("objects") or []:
            if isinstance(o, dict) and o.get("role") == "npc":
                add(o, "dialog", True)
    return jobs


def pending(root: Path) -> int:
    """Скільки текстів гри ще без англійської версії."""
    try:
        doc = json.loads((Path(root) / LEVEL_JSON).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    return len(_jobs(doc))


def _parse_list(text: str, n: int) -> list[str] | None:
    text = re.sub(r"```(?:json)?", "", text or "")
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start:end + 1])
    except ValueError:
        return None
    if not isinstance(data, list) or len(data) != n:
        return None
    return [str(x) for x in data]


def translate(root: Path, ask: Callable[[str, str], tuple[bool, str]], progress=lambda _t: None) -> tuple[int, str]:
    """Перекладає все, що ще не перекладено. ask(system, prompt) → (ok, text). Повертає (скільки, звіт)."""
    path = Path(root) / LEVEL_JSON
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0, "Гри ще немає — спершу агент має збудувати рівні"
    jobs = _jobs(doc)
    if not jobs:
        return 0, "Усе вже перекладено англійською"
    # плоский список рядків: список-поле розкладається на окремі рядки
    flat: list[str] = []
    spans: list[tuple[int, int]] = []
    for d, key, is_list in jobs:
        vals = [str(x) for x in d[key]] if is_list else [str(d[key])]
        spans.append((len(flat), len(vals)))
        flat += vals
    out: list[str] = []
    system = ("Ти перекладач відеоігор. Перекладай українські тексти гри природною англійською для гравців: коротко, "
              "живо, без пояснень. Імена персонажів транслітеруй (Капітан Смолетт → Captain Smollett).")
    for i in range(0, len(flat), CHUNK):
        part = flat[i:i + CHUNK]
        progress(f"Перекладаю тексти гри: {i + 1}–{i + len(part)} з {len(flat)}")
        ok, text = ask(system, "Переклади англійською. Відповідай ЛИШЕ JSON-масивом рядків тієї ж довжини й у тому ж "
                               f"порядку ({len(part)} рядків):\n" + json.dumps(part, ensure_ascii=False))
        got = _parse_list(text, len(part)) if ok else None
        if got is None:
            return 0, ("Переклад не вдався: " + (text[:200] if not ok else "ШІ відповіла не тим форматом")
                       + ". Спробуйте ще раз.")
        out += got
    for (d, key, is_list), (at, n) in zip(jobs, spans, strict=True):
        d[key + "_en"] = out[at:at + n] if is_list else out[at]
    if doc.get("levels"):
        doc["objects"] = doc["levels"][0].get("objects", [])
    safe_io.write_text(path, json.dumps(doc, ensure_ascii=False, indent=2))
    return len(jobs), f"Перекладено англійською: {len(jobs)} текстів гри ({len(flat)} рядків)"
