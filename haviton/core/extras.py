"""Що з твору гра показує й дає зробити: кадри кіно перед рівнем і поїздки (ластівка, листок латаття)."""
from __future__ import annotations

FLY = ("лет", "полет", "крила", "fly", "flew")
SWIM = ("плив", "плис", "поплив", "float", "sail", "swim")


def shots(scenes: list[dict]) -> list[dict]:
    """До п'яти кадрів: що відбувається і на кого дивитися."""
    out = []
    for sc in scenes:
        text = str(sc.get("action") or sc.get("place") or "").strip()
        who = sc.get("who")
        who = who if isinstance(who, list) else [who]
        if text:
            out.append({"text": text[:140], "who": ", ".join(str(w) for w in who if w)[:80]})
    return out[:5]


def _says(scenes: list[dict], stems: tuple) -> bool:
    words = " ".join(str(sc.get("action") or "") for sc in scenes).lower().replace(",", " ").replace(".", " ").split()
    return any(w.startswith(stems) for w in words)


def rides(scenes: list[dict], objects: list[dict]) -> list[dict]:
    """Надворі: герой летить чи пливе за твором — додаємо ластівку або листок (з водою під ним)."""
    hero = next((o for o in objects if o.get("role") == "player"), None)
    goal = next((o for o in objects if o.get("role") == "goal"), None)
    if not hero or not goal or any(o.get("role") == "ride" for o in objects):
        return []
    kind = "bird" if _says(scenes, FLY) else "leaf" if _says(scenes, SWIM) else ""
    if not kind:
        return []
    a, b = hero.get("position") or [0, 0, 0], goal.get("position") or [0, 0, 0]
    dx, dz = float(b[0]) - float(a[0]), float(b[2]) - float(a[2])
    dist = (dx * dx + dz * dz) ** 0.5
    if dist < 9:
        return []
    ux, uz = dx / dist, dz / dist
    start = [round(float(a[0]) + ux * 3.5, 2), 0, round(float(a[2]) + uz * 3.5, 2)]
    end = [round(float(b[0]) - ux * 4.0, 2), 0, round(float(b[2]) - uz * 4.0, 2)]
    out = [{"id": "lastivka" if kind == "bird" else "lystok_lattia", "role": "ride", "ride": kind, "shape": "box",
            "size": [1.6, 0.4, 1.6], "position": start, "to": end}]
    if kind == "leaf":
        out.append({"id": "richka_dlia_lystka", "role": "water", "shape": "box",
                    "size": [round(abs(end[0] - start[0]) + 3, 2), 0.3, round(abs(end[2] - start[2]) + 3, 2)],
                    "position": [round((start[0] + end[0]) / 2, 2), 0.0, round((start[2] + end[2]) / 2, 2)]})
    return out
