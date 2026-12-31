"""Сцени твору → окремі місця гри: те, що відбувається в домі, і те, що надворі, — різні рівні.

Без цього всі сцени розділу будувалися в одному рівні: одна велика кімната з низькими стінами,
а ставок, поле й ліс — усередині неї."""
from __future__ import annotations

import re

MAX_PLACES = 3
_WORD = re.compile(r"[\w'ʼ’]+")
# початки слів (не будь-яке входження: «пол» є і в «тепло»)
_IN = ("хат", "дім", "дом", "кімнат", "кухн", "осел", "горниц", "світлиц", "нор", "палац", "покої", "стіл", "стол",
       "горщ", "колиск", "підвіконн", "house", "home", "room")
_OUT = ("двір", "двор", "подвір", "сад", "город", "вулиц", "стежк", "дорог", "ліс", "гай", "галяв", "поле", "полі", "полян",
        "луг", "лук", "річк", "рік", "став", "озер", "болот", "берег", "мор", "неб", "гор", "пагорб", "квітник")
_NOT_OUT = ("горщ", "горниц")


def _hits(text: str) -> tuple[bool, bool]:
    words = [w.lower() for w in _WORD.findall(text)]
    inside = any(w.startswith(_IN) and not w.startswith("норм") for w in words)
    outside = any(w.startswith(_OUT) and not w.startswith(_NOT_OUT) for w in words)
    return inside, outside


def indoor(scene: dict) -> bool:
    """Чи сцена в приміщенні: вирішує «місце», а коли з нього не ясно — опис вигляду."""
    for key in ("place", "look"):
        inside, outside = _hits(str(scene.get(key) or ""))
        if inside != outside:
            return inside
    return False


def places(scenes: list[dict], limit: int = 0) -> list[tuple[bool, list[dict]]]:
    """Сцени по порядку → [(у приміщенні?, сцени цього місця)], не більше limit (типово MAX_PLACES).
    limit — це «Масштаб» паспорта: що задала людина, те головніше за поділ на дім і надвір."""
    limit = min(limit or MAX_PLACES, MAX_PLACES)
    runs: list[list] = []
    for sc in scenes:
        kind = indoor(sc)
        if runs and runs[-1][0] == kind:
            runs[-1][1].append(sc)
        else:
            runs.append([kind, [sc]])
    while len(runs) > limit:               # найкоротший уривок приєднуємо до сусіда
        i = min(range(len(runs)), key=lambda k: len(runs[k][1]))
        j = i - 1 if i and (i == len(runs) - 1 or len(runs[i - 1][1]) <= len(runs[i + 1][1])) else i + 1
        a, b = sorted((i, j))
        runs[a] = [runs[j][0], runs[a][1] + runs[b][1]]      # вид місця — за довшим уривком
        del runs[b]
        k = 1
        while k < len(runs):                    # сусіди одного виду — одне місце
            if runs[k][0] == runs[k - 1][0]:
                runs[k - 1][1] += runs[k][1]
                del runs[k]
            else:
                k += 1
    return [(k, s) for k, s in runs]


ALL_CAST = ("ПОСЛІДОВНІСТЬ ТВОРУ: постав КОЖНОГО персонажа сцен цього розділу")
HERE_CAST = ("ПОСЛІДОВНІСТЬ ТВОРУ: постав КОЖНОГО персонажа сцен САМЕ ЦЬОГО РІВНЯ (список нижче)")


def keep_steps(scene_steps: list[dict], agent_steps: list[dict], objects: list[dict]) -> list[dict]:
    """Кроки зі сцен — головні; кроки агента «збери» й «переможи» їх доповнюють, а не губляться."""
    items = [str(o.get("item") or o.get("name") or "") for o in objects if o.get("role") == "item"]
    foes = [str(o.get("name") or "") for o in objects if o.get("role") in ("enemy", "boss")]
    extra = [s for s in agent_steps
             if ("item" in s and items.count(s["item"]) >= s.get("count", 1)) or s.get("defeat") in foes and s.get("defeat")]
    extra = extra[:max(0, 6 - len(scene_steps))]
    return (scene_steps[:-1] + extra + scene_steps[-1:])[:6]


def share(spots: list, levels: int) -> list:
    """Кілька рівнів в одному місці — кожному своя частина сцен по порядку, без повторів."""
    if len(spots) != 1 or levels < 2 or len(spots[0][1]) < levels:
        return []
    inside, scenes = spots[0]
    cut = [round(i * len(scenes) / levels) for i in range(levels + 1)]
    return [(inside, scenes[cut[i]:cut[i + 1]]) for i in range(levels)]


_TIMES = (("night", ("ніч", "ночі", "вночі", "уночі", "місяц", "місяч", "зорі", "зірк", "темряв", "night")),
          ("evening", ("вечір", "вечор", "увечер", "ввечер", "присмерк", "сутін", "захід", "evening", "sunset")),
          ("day", ("ранок", "ранк", "вранці", "зранку", "вдень", "удень", "полуд", "сонячн", "morning", "noon")))


def time_of(scenes: list[dict]) -> str:
    """Пора доби рівня за твором: темна — коли нею починається рівень або вона в половині сцен і більше."""
    marks = []
    for s in scenes:
        words = [w.lower() for k in ("place", "action", "look") for w in _WORD.findall(str(s.get(k) or ""))]
        marks.append(next((t for t, stems in _TIMES if any(w.startswith(stems) for w in words)), ""))
    dark = [m for m in marks if m in ("night", "evening")]
    if dark and (marks[0] in ("night", "evening") or len(dark) * 2 >= len(marks)):
        return marks[0] if marks[0] in ("night", "evening") else dark[0]
    return "day" if marks else ""


def describe(inside: bool, scenes: list[dict]) -> str:
    """Рядок плану рівня."""
    names = [str(s.get("place") or "").strip() for s in scenes]
    names = list(dict.fromkeys(n for n in names if n))
    head = names[0] if names else ("У домі" if inside else "Надворі")
    return f"**{head[:40]}** — " + ("у приміщенні" if inside else "надворі") + (": " + ", ".join(names[:6]) if names else "")


def brief(inside: bool, scenes: list[dict]) -> str:
    """Що саме будувати в цьому місці — додається до запиту рівня."""
    rows = []
    for i, s in enumerate(scenes, 1):
        rows.append(f"{i}. " + " · ".join(str(s.get(k) or "").strip() for k in ("place", "who", "action", "look") if s.get(k)))
    where = ("Це ПРИМІЩЕННЯ: стіни \"stina_…\" заввишки 2.6–3 м довкола, речі лише з цих сцен."
             if inside else
             "Це НАДВОРІ: жодних стін, кімнат і підлоги з дощок — земля, рослини, вода й небо за цими сценами.")
    return ("\n\nСЦЕНИ САМЕ ЦЬОГО РІВНЯ (персонажів і речі інших сцен тут НЕ став — це важливіше за вказівки вище "
            "про всіх персонажів розділу):\n" + "\n".join(rows) + "\n" + where
            + "\nВеликі речі — лише названі в цих сценах, збоку від шляху героя, а не посередині. Ворог — лише там, "
              "де сцена справді загрозлива: не більше двох, повільний, осторонь шляху.")


def walls(objects: list[dict], inside: bool) -> list[dict]:
    """Надворі стіни прибираємо; у приміщенні стіни не нижчі за людину (а не «по пояс»)."""
    out = []
    for o in objects:
        ident = str(o.get("id", "")).lower()
        s, p = o.get("size"), o.get("position")
        wall = (re.match(r"(stina|stiny|wall|стін)", ident) and isinstance(s, list) and len(s) == 3
                and str(o.get("role", "obstacle")) in ("obstacle", "decor", "ground"))
        if wall:
            if not inside:
                continue
            if s[1] < 2.6 and min(s[0], s[2]) <= 0.8 and max(s[0], s[2]) >= 2 and isinstance(p, list) and len(p) == 3:
                o = dict(o, size=[s[0], 2.6, s[2]], position=[p[0], 1.3, p[2]])
        out.append(o)
    return out


def clear_spots(objects: list[dict], manual: set[str] = frozenset()) -> int:
    """Відсуває тверді речі з місць героя, персонажів, цілі й предметів. Стіни, ворота, великі споруди
    й те, що людина поставила сама, не чіпає. Повертає, скільки відсунуто."""
    def box(o):
        p, s = o.get("position"), o.get("size")
        ok = isinstance(p, list) and isinstance(s, list) and len(p) == 3 and len(s) == 3
        return (p, s) if ok else None

    targets = [o for o in objects if o.get("role") in ("player", "npc", "goal", "item", "pickup")
               and isinstance(o.get("position"), list) and len(o["position"]) == 3]
    moved = set()
    for _pass in range(3):
        for o in objects:
            b = box(o)
            ident = str(o.get("id", "")).lower()
            if (not b or o.get("role") != "obstacle" or o.get("requires") or o.get("id") in manual
                    or o.get("shape") in ("gate", "fence", "path") or re.match(r"(stina|stiny|wall|стін)", ident)):
                continue
            p, s = b
            if s[1] < 0.4 or max(s[0], s[2]) > 6:
                continue
            for t in targets:
                tp = t["position"]
                if t.get("role") in ("item", "pickup") and tp[1] >= p[1] + s[1] / 2 - 0.05:
                    continue                       # лежить на речі (на столі) — так і треба
                dx, dz = p[0] - tp[0], p[2] - tp[2]
                ox, oz = s[0] / 2 + 0.6 - abs(dx), s[2] / 2 + 0.6 - abs(dz)
                if ox > 0.01 and oz > 0.01:
                    if ox <= oz:
                        p = [round(p[0] + (ox if dx >= 0 else -ox), 2), p[1], p[2]]
                    else:
                        p = [p[0], p[1], round(p[2] + (oz if dz >= 0 else -oz), 2)]
                    o["position"] = p
                    moved.add(o.get("id"))
    return len(moved)
