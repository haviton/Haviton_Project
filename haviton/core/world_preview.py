"""Пробний кадр світу: Godot знімає маленьку сцену з тих самих файлів, що підуть у гру.

Нічого не вигадується: на кадрі лише завантажені текстури, моделі й небо; чого не вдалося завантажити —
червона позначка «не завантажено: …». Людина дивиться, пише правки — агент шукає справжні ресурси в
роз'ємах і знімає новий кадр, доки людина не натисне «Підтвердити». Стан — agent/preview/state.json.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import safe_io

PREVIEW_DIR = "agent/preview"
STATE = "agent/preview/state.json"
HISTORY = "agent/preview/history"
MISSING_COLOR = "#e5484d"
_TALL = r"tree|pine|birch|oak|palm|дерев|ялин|сосн|берез|дуб|house|будин|tower|вежа|маяк|lighthouse|castle|замок"
_HERO = r"геро|hero|player|гравц"


# ------------------------------------------------------------------ стан
def load_state(root: Path) -> dict:
    data, _n = safe_io.read_json(Path(root) / STATE, default=None)
    return data if isinstance(data, dict) else {}


def save_state(root: Path, st: dict) -> None:
    path = Path(root) / STATE
    path.parent.mkdir(parents=True, exist_ok=True)
    safe_io.write_json(path, st)


def stamp(s: dict) -> str:
    """Новий кадр — лише коли змінився сам набір потреб (новий розділ чи інші моделі/текстури),
    а не на кожному колі: коло покращень без нових ресурсів не питає підтвердження вдруге."""
    import hashlib
    from . import resources
    keys = sorted(n["key"] for n in resources.needs(s.get("design_text", "")))
    return f"розділ {s.get('chapter', 1)}|" + hashlib.sha1("|".join(keys).encode("utf-8")).hexdigest()[:12]


def approve(root: Path) -> None:
    st = load_state(root)
    st["status"] = "approved"
    save_state(root, st)


def ask_changes(root: Path, text: str) -> None:
    st = load_state(root)
    st["status"] = "feedback"
    st["feedback"] = text.strip()
    save_state(root, st)


def last_round(root: Path) -> dict:
    rounds = load_state(root).get("rounds") or []
    return rounds[-1] if rounds else {}


# ------------------------------------------------------------------ склад сцени
def _height(query: str, why: str) -> float:
    text = f"{query} {why}".lower()
    if re.search(_HERO, why, re.I):
        return 1.6
    if re.search(_TALL, text):
        return 4.0
    return 1.2


def _model_folder(s: dict, query: str) -> str:
    """Тека завантаженої моделі для запиту з «## Моделі» (design/models.json) — або порожньо."""
    from .agent import MODEL_NOTES, have_model
    from . import resources
    root = Path(s["root"])
    notes, _n = safe_io.read_json(root / MODEL_NOTES, default=None)
    have = {Path(a).parent.name: a for a in s.get("assets", [])}
    ch = resources.load(root)["choices"].get(f"model:{query}")
    if isinstance(ch, dict) and ch.get("applied") and Path(ch["applied"]).parent.name in have:
        return Path(ch["applied"]).parent.name          # вибране людиною (чи правками) — саме воно в грі
    if isinstance(notes, dict):
        for folder, info in notes.items():
            if isinstance(info, dict) and info.get("query") == query and folder in have:
                return folder
    if have_model(s.get("assets", []), query):
        q = query.lower().replace(" ", "_")
        return next((f for f in have if q in f.lower() or query.lower() in f.lower()), "")
    return ""


def compose(ag, s: dict, pdir: Path) -> tuple[dict, list[dict]]:
    """Рівень пробного кадру й список того, з чого він складається (ok — є на кадрі, False — не завантажено)."""
    from .agent import MODEL_NOTES, wanted_models, wanted_sky, wanted_sounds, wanted_textures
    root = Path(s["root"])
    items: list[dict] = []
    objects: list[dict] = []
    design = s.get("design_text", "")
    notes = s.get("texture_notes") or {}
    # --- земля
    floor = ag._floor_ref(s, pdir, "", objects)
    ground_folder = Path(floor).stem if floor else ""
    wanted_tex = wanted_textures(design)
    if floor:
        info = notes.get(ground_folder) or {}
        items.append({"kind": "texture", "what": info.get("why") or "земля", "name": info.get("name") or ground_folder,
                      "source": info.get("source", ""), "file": next((t for t in s.get("textures", [])
                                                                      if Path(t).parent.name == ground_folder), ""),
                      "ok": True, "on_frame": "земля"})
    elif wanted_tex:
        items.append({"kind": "texture", "what": "земля", "name": wanted_tex[0][0], "ok": False,
                      "on_frame": "земля — звичайний колір"})
    # --- інші текстури: кубики з текстурою, підписані
    from .agent import tex_folder
    have_tex = {tex_folder(t): t for t in s.get("textures", [])}
    x = -4.5
    lift = 0.0
    for ti, (query, why) in enumerate(wanted_tex):
        if ti == 0 and not floor:
            continue                       # ця текстура вже в списку як «земля — звичайний колір»
        folder = next((f for f, inf in notes.items() if isinstance(inf, dict) and inf.get("query") == query
                       and f in have_tex), "")
        if folder == ground_folder and floor:
            continue
        if folder:
            ref = ag._texture_ref(s, pdir, folder)
            info = notes.get(folder) or {}
            objects.append({"id": f"tex_{folder}"[:40], "role": "decor", "shape": "box", "size": [1.2, 1.2 + lift, 1.2],
                            "position": [x, (1.2 + lift) * 0.5, 0.0], "texture": ref, "color": "#ffffff",
                            "label": f"{why or query}"[:40]})
            items.append({"kind": "texture", "what": why or query, "name": info.get("name") or folder,
                          "source": info.get("source", ""), "file": have_tex[folder], "ok": True,
                          "on_frame": "кубик з текстурою"})
        else:
            objects.append({"id": f"tex_miss_{len(objects)}", "role": "decor", "shape": "box",
                            "size": [1.0, 1.0 + lift, 1.0], "position": [x, (1.0 + lift) * 0.5, 0.0], "color": MISSING_COLOR,
                            "label": f"НЕ ЗАВАНТАЖЕНО: {query}"[:48], "label_color": "#ff8080"})
            items.append({"kind": "texture", "what": why or query, "name": query, "ok": False,
                          "on_frame": "червоний кубик"})
        x += 3.0
        lift = 0.8 - lift                  # підписи сусідів на різній висоті — не налазять
    # --- моделі: герой — гравець, решта — дугою перед ним
    mnotes, _n = safe_io.read_json(root / MODEL_NOTES, default=None)
    mnotes = mnotes if isinstance(mnotes, dict) else {}
    player = {"id": "player", "role": "player", "shape": "capsule", "size": [0.6, 1.6, 0.6],
              "position": [0.0, 0.8, 3.0], "color": "#f08a2c"}
    slots_low = [[-3.0, -4.0], [3.0, -4.5], [-6.0, -6.5], [6.0, -7.0], [0.0, -8.0], [-3.0, -10.5], [3.0, -11.0]]
    slots_tall = [[-6.0, -9.0], [6.0, -9.0], [-3.0, -11.0], [3.0, -11.0], [0.0, -13.0], [-8.0, -6.0], [8.0, -6.0]]
    hero_done = False
    for query, why in wanted_models(design):
        folder = _model_folder(s, query)
        h = _height(query, why)
        is_hero = bool(re.search(_HERO, why, re.I)) and not hero_done
        if folder:
            src = root / next(a for a in s["assets"] if Path(a).parent.name == folder)
            dst = pdir / "assets" / folder
            if not dst.exists():
                shutil.copytree(src.parent, dst)
            ref = f"res://assets/{folder}/{src.name}"
            info = mnotes.get(folder) or {}
            items.append({"kind": "model", "what": why or query, "name": info.get("name") or folder,
                          "source": info.get("source", ""), "file": str(src.relative_to(root).as_posix()), "ok": True,
                          "on_frame": "герой" if is_hero else "модель"})
            if is_hero:
                player.update(asset=ref, fit=True, label=f"герой: {info.get('name') or folder}"[:40])
                hero_done = True
                continue
            slots = slots_tall if h > 2 else slots_low
            pos = slots.pop(0) if slots else [len(objects) * 1.5 - 6.0, -8.0]
            objects.append({"id": f"m_{folder}"[:40], "role": "decor", "asset": ref, "fit": True,
                            "size": [h * 0.6, h, h * 0.6], "position": [pos[0], h * 0.5, pos[1]],
                            "label": f"{why or query}"[:40]})
        elif is_hero:                      # героя гра покаже простою фігурою — так і на кадрі, з підписом
            player.update(label=f"НЕ ЗАВАНТАЖЕНО: {query} — герой фігурою"[:52], label_color="#ff8080")
            hero_done = True
            items.append({"kind": "model", "what": why or query, "name": query, "ok": False,
                          "on_frame": "герой — проста фігура"})
        else:
            pos = slots_low.pop(0) if slots_low else [len(objects) * 1.5 - 6.0, -8.0]
            objects.append({"id": f"miss_{len(objects)}", "role": "decor", "shape": "box", "size": [1.0, 1.0, 1.0],
                            "position": [pos[0], 0.5, pos[1]], "color": MISSING_COLOR,
                            "label": f"НЕ ЗАВАНТАЖЕНО: {query}"[:48], "label_color": "#ff8080"})
            items.append({"kind": "model", "what": why or query, "name": query, "ok": False,
                          "on_frame": "червоний куб замість моделі"})
    objects.insert(0, player)
    # --- небо
    sky = "day"
    sq, swhy = wanted_sky(design)
    note = s.get("sky_note") or {}
    if note.get("folder"):
        ref = ag._sky_ref(s, pdir, note["folder"])
        if ref:
            sky = ref
            items.append({"kind": "sky", "what": swhy or "небо", "name": note.get("name") or note["folder"],
                          "source": "Poly Haven", "file": next((x for x in s.get("skies", [])
                                                               if Path(x).parent.name == note["folder"]), ""),
                          "ok": True, "on_frame": "небо"})
    elif sq:
        items.append({"kind": "sky", "what": swhy or "небо", "name": sq, "ok": False,
                      "on_frame": "вбудоване небо"})
    # --- музика й звуки: на кадрі їх не видно — у списку, з файлом, щоб прослухати
    snotes = s.get("sound_notes") or {}
    for ev, query, why in wanted_sounds(design):
        info = snotes.get(ev) if isinstance(snotes.get(ev), dict) else None
        ok = bool(info and info.get("file") in s.get("sounds", []))
        items.append({"kind": "music" if ev == "music" else "sound", "what": why or ev,
                      "name": (info or {}).get("name") or query, "source": (info or {}).get("source", ""),
                      "file": (info or {}).get("file", ""), "ok": ok,
                      "on_frame": "послухати" if ok else "гра синтезує сама"})
    level = {"title": "Пробний кадр світу", "objects": objects, "sky": sky}
    if floor:
        level["floor"] = floor
    return level, items


def write_project(pdir: Path, title: str, level: dict) -> None:
    from ..bridge.godot_files import ensure_viewer
    ensure_viewer(pdir, f"{title} · пробний кадр")       # інша назва — свій user://, не чіпає збереження гри
    doc = {"title": title, "levels": [level], "objects": [], "sounds": {}}
    (pdir / "haviton" / "level.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")


def clean_assets(pdir: Path) -> None:
    shutil.rmtree(Path(pdir) / "assets", ignore_errors=True)


def godot_binary(path: str) -> str:
    """Шлях до програми Godot (на Mac вибирають Godot.app — запускати треба файл усередині)."""
    import os
    if path and path.endswith(".app") and os.path.isdir(path):
        return os.path.join(path, "Contents", "MacOS", "Godot")
    return path or ""


def shoot(exe: str, pdir: Path, base: Path, timeout: int = 120) -> list[Path]:
    """Godot знімає рівень 1 проєкту pdir: base_hero.png і base_top.png. Повертає знімки, що вдалися."""
    from . import proc
    from ..bridge.godot_files import GAME_SCENE
    exe = godot_binary(exe)
    for suf in ("_hero.png", "_top.png"):
        Path(str(base) + suf).unlink(missing_ok=True)
    proc.run([exe, "--path", str(pdir), "--resolution", "960x540", "--position", "-4000,-4000",
              GAME_SCENE, "--", f"--haviton-shot={Path(base).as_posix()}", "--haviton-level=1"], timeout=timeout)
    return [Path(str(base) + suf) for suf in ("_hero.png", "_top.png") if Path(str(base) + suf).is_file()]
