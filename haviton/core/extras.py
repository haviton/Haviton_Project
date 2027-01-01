"""Що з твору гра показує й дає зробити: кадри кіно перед рівнем і поїздки (ластівка, листок латаття)."""
from __future__ import annotations

import re

FLY = ("летить", "летят", "летів", "летіл", "летим", "полет", "політ", "fly", "flew", "flies")
SWIM = ("пливе", "пливуть", "пливл", "плив!", "плила", "плили", "поплив", "поплис", "float", "sail", "swim")
# летить і пливе не герой: сніг, час, листя, сльози
_NOT_HERO = re.compile(r"(сніг\w*|сніжин\w*|час(у|и)?|рок(и|ів)|дн(і|ів)|хвилин\w*|листя|лист(ок|очк\w*)|хмар\w*|хмарин\w*|сл(ьоз|із)\w*|думк\w*|іскр\w*|пил|пісок|дим\w*|стріл\w*|ядр\w*|куля|кулі|камін\w*|камен\w*|пух|пелюст\w*|звук\w*|пісн\w*|чутк\w*|тріск\w*)")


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
    for sc in scenes:
        for part in re.split(r"[.,;:!?—–]| а | але ", str(sc.get("action") or "").lower()):
            words = part.split()
            at = next((i for i, w in enumerate(words) if any(w == s[:-1] if s.endswith("!") else w.startswith(s) for s in stems)), -1)
            if at < 0:
                continue
            who = words[max(0, at - 3):at] + words[at + 1:at + 2]       # хто летить — поруч із дієсловом
            if not any(_NOT_HERO.fullmatch(w) for w in who) or (stems is SWIM and any(w.startswith(("листок", "листоч")) for w in who)):
                return True
    return False


def rides(scenes: list[dict], objects: list[dict]) -> list[dict]:
    """Надворі: герой летить чи пливе за твором — додаємо ластівку або листок (з водою під ним)."""
    hero = next((o for o in objects if o.get("role") == "player"), None)
    goal = next((o for o in objects if o.get("role") == "goal"), None)
    from . import places
    if places.cave(scenes) or not hero or not goal or any(o.get("role") == "ride" for o in objects):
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
