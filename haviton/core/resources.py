"""Вибір ресурсів гри людиною: текстури, моделі, музика, звуки й небо.

Режими (agent/resources.json → «mode»):
  agent — агент вибирає сам (як раніше, повний автомат);
  me    — перед будівництвом агент показує 3–4 варіанти на кожну потребу, людина вибирає;
  main  — людина вибирає лише головне (земля, герой, музика, небо), решту — агент.

Вибір запам'ятовується («choices»: ключ потреби → вибраний ресурс) і не змінюється на нових колах,
поки людина сама не скине його («Вибрати ресурси заново»).
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path

from . import safe_io

FILE = "agent/resources.json"
CANDIDATES = "agent/resource_candidates.json"
MODES = {"agent": "вибирає агент (повний автомат)", "me": "вибираю я", "main": "я вибираю лише головне"}
AUTO = "auto"          # вибір «хай вибере агент»
PER_NEED = 4           # скільки варіантів показувати на одну потребу
KIND_TITLE = {"texture": "🧱 Текстура", "model": "🧊 Модель", "music": "🎵 Музика", "sound": "🔊 Звук",
              "sky": "🌅 Небо"}


# ------------------------------------------------------------------ збереження
def load(root: Path) -> dict:
    data, _note = safe_io.read_json(Path(root) / FILE, default=None)
    if not isinstance(data, dict):
        data = {}
    if data.get("mode") not in MODES:
        data["mode"] = "agent"
    if not isinstance(data.get("choices"), dict):
        data["choices"] = {}
    return data


def save(root: Path, data: dict) -> None:
    path = Path(root) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def mode(root: Path | None) -> str:
    return load(root)["mode"] if root else "agent"


def set_mode(root: Path, value: str) -> None:
    data = load(root)
    data["mode"] = value if value in MODES else "agent"
    save(root, data)


def reset_choices(root: Path) -> None:
    data = load(root)
    data["choices"] = {}
    save(root, data)
    (Path(root) / CANDIDATES).unlink(missing_ok=True)


# ------------------------------------------------------------------ потреби гри
def needs(design_text: str) -> list[dict]:
    """Що потрібно грі за дизайн-документом. key — постійний ключ потреби (для запам'ятовування вибору)."""
    from .agent import wanted_models, wanted_sky, wanted_sounds, wanted_textures
    out: list[dict] = []
    for i, (q, why) in enumerate(wanted_textures(design_text)):
        main = bool(re.search(r"підлог|земл|ґрунт|floor|ground|grass|трав", f"{why} {q}", re.I)) or i == 0
        out.append({"key": f"texture:{q}", "kind": "texture", "query": q, "why": why, "main": main})
    for i, (q, why) in enumerate(wanted_models(design_text)):
        main = bool(re.search(r"геро|player|гравц", why, re.I))
        out.append({"key": f"model:{q}", "kind": "model", "query": q, "why": why, "main": main})
    for ev, q, why in wanted_sounds(design_text):
        kind = "music" if ev == "music" else "sound"
        out.append({"key": f"sound:{ev}", "kind": kind, "event": ev, "query": q, "why": why or ev,
                    "main": kind == "music"})
    q, why = wanted_sky(design_text)
    if q:
        out.append({"key": "sky", "kind": "sky", "query": q, "why": why or "небо", "main": True})
    if not any(n["main"] for n in out if n["kind"] == "model"):
        first = next((n for n in out if n["kind"] == "model"), None)
        if first:
            first["main"] = True
    return out


def pending(root: Path, design_text: str) -> list[dict]:
    """Потреби, для яких людина ще не вибрала (з урахуванням режиму). Режим agent — нічого не питаємо."""
    data = load(root)
    if data["mode"] == "agent":
        return []
    return [n for n in needs(design_text) if n["key"] not in data["choices"]
            and (data["mode"] == "me" or n["main"])]


# ------------------------------------------------------------------ варіанти
def asset_to_dict(lib_id: str, a) -> dict:
    d = asdict(a) if hasattr(a, "__dataclass_fields__") else dict(vars(a))
    for extra in ("landing", "ftype"):
        if hasattr(a, extra):
            d[extra] = getattr(a, extra)
    d["lib"] = lib_id
    return d


def dict_to_asset(d: dict):
    from ..connectors.library import Asset
    fields = {k: d[k] for k in Asset.__dataclass_fields__ if k in d}
    a = Asset(**fields)
    for extra in ("landing", "ftype"):
        if d.get(extra):
            setattr(a, extra, d[extra])
    return a


def save_candidates(root: Path, rows: list[dict]) -> None:
    path = Path(root) / CANDIDATES
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def load_candidates(root: Path) -> list[dict]:
    data, _note = safe_io.read_json(Path(root) / CANDIDATES, default=None)
    return data if isinstance(data, list) else []


def choose(root: Path, picks: dict, new_mode: str | None = None) -> None:
    """picks: ключ потреби → словник ресурсу (з «lib») або AUTO. Зберігає разом із попереднім вибором."""
    data = load(root)
    for key, val in picks.items():
        data["choices"][key] = val if isinstance(val, dict) else AUTO
    if new_mode in MODES:
        data["mode"] = new_mode
    save(root, data)


def accept_suggestions(root: Path) -> int:
    """«Хай вибере агент усе»: для кожної потреби — варіант із ★ (якщо є), інакше вибирає агент під час будівництва."""
    picks = {}
    already = load(root)["choices"]
    for row in load_candidates(root):
        if row["key"] in already:
            continue
        star = row.get("star")
        opts = row.get("options") or []
        picks[row["key"]] = opts[star] if isinstance(star, int) and 0 <= star < len(opts) else AUTO
    choose(root, picks)
    return len(picks)


def chosen(root: Path | None, key: str) -> dict | None:
    """Вибраний людиною ресурс для потреби (None — вибирає агент)."""
    if not root:
        return None
    val = load(root)["choices"].get(key)
    return val if isinstance(val, dict) and val.get("lib") else None
