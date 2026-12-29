"""Рівень гри (level.json) → команди для вікна сцени Godot (viewer.gd).

Сцена показує будь-який рівень: дерева, каміння, кущі, персонажі, пагорби й воду — тими самими фігурами, що й гра.
"""

from __future__ import annotations

import json
from pathlib import Path

EXTRA = ("role", "height", "seed", "roughness", "deep", "name", "kind", "human", "species", "style", "mat", "points", "file", "turn", "afloat")


def load_levels(godot_dir: Path) -> list[dict]:
    path = Path(godot_dir) / "haviton" / "level.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(doc, dict):
        return []
    levels = [x for x in (doc.get("levels") or []) if isinstance(x, dict) and isinstance(x.get("objects"), list)]
    if not levels and isinstance(doc.get("objects"), list):
        levels = [{"title": "", "objects": doc["objects"]}]
    return levels


def _anchors(objects: list[dict]) -> tuple[list, list]:
    """Опорні точки й шляхи героя до цілей — біля них пагорби рівні (як у грі)."""
    anchors, start, goals = [], [0.0, 2.0], []
    for o in objects:
        role = str(o.get("role", "obstacle"))
        if role in ("terrain", "water", "decor"):
            continue
        p = o.get("position") or [0, 0, 0]
        xz = [float(p[0]), float(p[2])]
        anchors.append(xz)
        if role == "player":
            start = xz
        elif role == "goal":
            goals.append(xz)
    return anchors, [[start, g] for g in goals]


def view_commands(level: dict, godot_dir: Path) -> list[dict]:
    objects = [o for o in level.get("objects", []) if isinstance(o, dict)]
    anchors, paths = _anchors(objects)
    cmds: list[dict] = [{"cmd": "clear"}]
    playable = any(o.get("role") == "goal" for o in objects) and len(objects) > 3
    if playable:     # надворі: земля, трава, село — як у грі
        keys = ("id", "name", "role", "shape", "size", "position", "style", "height", "seed", "roughness", "points", "afloat")
        cmds.append({"cmd": "world", "level": {k: level[k] for k in ("scatter", "zones", "room", "floor_area", "look") if k in level},
                     "objects": [{k: o[k] for k in keys if k in o} for o in objects]})
    for o in objects:
        oid = str(o.get("id", "obj"))
        pos = [float(v) for v in (o.get("position") or [0, 0, 0])[:3]]
        asset = str(o.get("asset", ""))
        if asset.startswith("res://"):
            cmds.append({"cmd": "spawn_model", "id": oid, "position": pos, "fit": bool(o.get("fit")),
                         "size": [float(v) for v in (o.get("size") or [1, 1, 1])[:3]],
                         "path": str(Path(godot_dir) / asset[len("res://"):]),
                         "smooth": str(o.get("role", "")) in ("player", "npc", "enemy", "boss", "critter")})
            continue
        cmd = {"cmd": "spawn_shape", "id": oid, "shape": str(o.get("shape", "box")),
               "size": [float(v) for v in (o.get("size") or [1, 1, 1])[:3]], "position": pos}
        if o.get("color"):
            cmd["color"] = str(o["color"])
        for k in EXTRA:
            if k in o:
                cmd[k] = o[k]
        if cmd.get("role") == "terrain":
            cmd["anchors"], cmd["paths"] = anchors, paths
        cmds.append(cmd)
    cmds.append({"cmd": "focus"})
    return cmds
