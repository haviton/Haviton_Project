"""Зупинка «Персонажі»: розробник у розмові з агентом править вигляд персонажа (колір, розмір, вид,
форма, опис). Агент повертає JSON — ми накладаємо його на об'єкти в godot/haviton/level.json одразу
(видно в живому вікні) і зберігаємо в design/manual_appearance.json, щоб агент не скасував правку в
наступних колах.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import safe_io

APPEARANCE = "design/manual_appearance.json"
_FIELDS = ("color", "kind", "shape", "name", "size")
_HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")


def characters(root: Path) -> list[dict]:
    """Персонажі гри з level.json: гравець, npc, вороги, боси, тваринки — кого можна бачити й правити."""
    doc, _n = safe_io.read_json(Path(root) / "godot" / "haviton" / "level.json", default=None)
    if not isinstance(doc, dict):
        return []
    levels = doc.get("levels") or ([{"objects": doc.get("objects", []), "chapter": 1}] if doc.get("objects") else [])
    seen: dict[str, dict] = {}
    roles = {"player", "npc", "enemy", "boss", "critter"}
    for i, lv in enumerate(levels):
        for o in lv.get("objects", []) or []:
            if str(o.get("role")) in roles and o.get("id"):
                oid = str(o["id"])
                if oid not in seen:
                    seen[oid] = {"id": oid, "name": str(o.get("name") or o.get("id")), "role": str(o.get("role")),
                                 "shape": str(o.get("shape", "")), "kind": str(o.get("kind", "")),
                                 "color": str(o.get("color", "")), "size": o.get("size"),
                                 "level": i, "chapter": int(lv.get("chapter", 1))}
    return list(seen.values())


def edit_prompt(ch: dict, instruction: str) -> str:
    return (
        "Розробник просить змінити вигляд персонажа 3D-гри. Ось персонаж (JSON):\n"
        + json.dumps(ch, ensure_ascii=False) + "\n\n"
        "Прохання розробника: " + instruction.strip() + "\n\n"
        "Відповідай ЛИШЕ JSON-об'єктом тільки з тими полями, які треба змінити:\n"
        '{"color": "#rrggbb", "size": [x, y, z] (метри), "kind": "вид тварини англійською, напр. wolf/fox/rabbit", '
        '"shape": "character|animal|box|sphere|capsule", "note": "1 речення, що змінив"}\n'
        "Правила: людей лиши shape \"character\" (колір — під одяг); тварин — shape \"animal\" і kind. "
        "Великий — більший size, маленький — менший. Не вигадуй полів поза списком."
    )


def parse_edit(text: str) -> dict:
    """JSON-відповідь агента → лише дозволені поля вигляду (валідовані)."""
    try:
        m = re.sub(r"```(?:json)?", "", text)
        data = json.loads(m[m.find("{"): m.rfind("}") + 1])
    except (ValueError, TypeError):
        return {}
    out: dict = {}
    if isinstance(data.get("color"), str) and _HEX.match(data["color"].strip()):
        c = data["color"].strip()
        out["color"] = c if c.startswith("#") else "#" + c
    if isinstance(data.get("kind"), str) and data["kind"].strip():
        out["kind"] = re.sub(r"[^a-z]", "", data["kind"].strip().lower())[:20]
    if isinstance(data.get("shape"), str) and data["shape"].strip().lower() in \
            ("character", "animal", "box", "sphere", "capsule", "cylinder"):
        out["shape"] = data["shape"].strip().lower()
    if isinstance(data.get("name"), str) and data["name"].strip():
        out["name"] = data["name"].strip()[:40]
    size = data.get("size")
    if isinstance(size, list) and len(size) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in size):
        out["size"] = [round(min(max(float(x), 0.05), 12.0), 2) for x in size]
    note = data.get("note")
    if isinstance(note, str) and note.strip():
        out["note"] = note.strip()[:200]
    return out


def apply_edit(root: Path, oid: str, changes: dict) -> str:
    """Накласти зміни вигляду на об'єкт у всіх рівнях level.json і запам'ятати в manual_appearance.json."""
    root = Path(root)
    fields = {k: v for k, v in changes.items() if k in _FIELDS}
    if not fields:
        return ""
    path = root / "godot" / "haviton" / "level.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "Рівня ще немає"
    levels = doc.get("levels") or [{"objects": doc.get("objects", []), "chapter": 1}]
    touched = 0
    chapter = 1
    for lv in levels:
        for o in lv.get("objects", []) or []:
            if str(o.get("id")) == oid:
                o.update(fields)
                chapter = int(lv.get("chapter", 1))
                touched += 1
    if not touched:
        return f"Персонажа {oid} не знайдено"
    if doc.get("levels"):
        doc["objects"] = doc["levels"][0].get("objects", [])
    safe_io.write_text(path, json.dumps(doc, ensure_ascii=False, indent=2))
    store, _n = safe_io.read_json(root / APPEARANCE, default=None)
    store = store if isinstance(store, dict) else {}
    store[f"{chapter}|{oid}"] = {**store.get(f"{chapter}|{oid}", {}), **fields}
    safe_io.write_json(root / APPEARANCE, store)
    note = changes.get("note") or ("оновлено: " + ", ".join(fields))
    return f"✓ {oid}: {note}"


def load_appearance(root: Path) -> dict:
    data, _n = safe_io.read_json(Path(root) / APPEARANCE, default=None)
    return data if isinstance(data, dict) else {}
