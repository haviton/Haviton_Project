"""Множина й збірні слова: «Букмекери», «Натовп», «Троє вартових» — це від двох людей разом, а не одна фігура.

Твір називає гурт одним ім'ям, тож і персонаж у рівні один — з ним говорять. Решту гурту Haviton ставить поруч:
інші зачіски, зріст і відтінки одягу. Супутники мають поле "of" (чиї вони) і щоразу створюються наново,
тому йдуть за головним, якщо його пересунули чи перевдягли. Без ШІ й без витрат.
"""
from __future__ import annotations

import colorsys
import re

MAX = 8
_WORD = re.compile(r"[\w'ʼ’]+")
# збірні слова: одна форма однини, а людей багато
_MANY = re.compile(r"(натовп|юрб|публік|народ|військ|армі|орд|громад|зборищ|глядацтв|crowd|audience|army|mob)\w*")
_SOME = re.compile(r"(гурт|загін|загон|зграй|зграя|отар|табун|стад|команд(?!ир|ув)|екіпаж|варта$|варти$|банд(?!ит|ур)|ватаг|дружин(?=и$)|патрул(?!ьн)|дітвор|почет|рій$|"
                   r"родин|сім'[яї]|хор$|зала глядачів|gang|team|crew|group|family|squad|pack$)\w*")
_NUM = {"два": 2, "дві": 2, "двоє": 2, "обидва": 2, "обидві": 2, "обоє": 2, "пара": 2, "близнюки": 2, "близнята": 2, "three": 3, "two": 2, "four": 4, "five": 5,
        "три": 3, "троє": 3, "трійця": 3, "чотири": 4, "четверо": 4, "п'ять": 5, "п'ятеро": 5, "шість": 6, "шестеро": 6, "сім": 7, "семеро": 7,
        "вісім": 8, "восьмеро": 8, "дев'ять": 8, "дев'ятеро": 8, "десять": 8, "десятеро": 8, "кілька": 3, "кількоро": 3, "декілька": 3, "several": 3}
# -і буває й в іменах (Гаррі, Мауглі), тож множину на -і впізнаємо за суфіксом або словом
_PLURAL_I = re.compile(r".{2,}[цчжш]і|.{2,}(ар|яр|ир|тел)і|.{3,}(ові|ені|ані|тні)|"
                       r"(люд|діт|гост|кон|учн|гус|коз|друз|злоді|краді|воді|змі|олен|лебед|ведмед|журавл|корол|княз|ельф|тін|звір|бджол|дорослі|черговi)[іїи]|"
                       r"(люд|друз|сусід|селян|громадян|городян|полонен|поранен|присутн|чергов|доросл)і")
_PLURAL_EN = re.compile(r"people|children|men|women|guards|\w{3,}(ers|ors|ards|men|ians|ists)|(wol|el|dwar)ves|soldiers|kids|boys|girls|knights|pirates|monks")
_ADJ = re.compile(r".+(ий|ій|ые|их|ськ[аеі]|цьк[аеі]|[внрлтдкгхм]і|на|ва)")
_NAMES = {"марі", "наталі", "анрі", "вінчі", "наті", "софі", "марчі", "річі", "лючі"}


def count_of(name: str) -> int:
    """Скільки їх за назвою: 1 — одна особа, 2 і більше — гурт."""
    raw = [w.replace("ʼ", "'").replace("’", "'") for w in _WORD.findall(str(name or ""))]
    ws = [w.lower() for w in raw]
    if not ws:
        return 1
    if ws[0] in _NUM and (len(ws) > 1 or ws[0].endswith(("оє", "еро", "нюки", "нята", "йця"))):
        return _NUM[ws[0]]
    if len(raw) == 2 and all(w[:1].isupper() for w in raw) and not ws[1].endswith("и") \
            and not (_plural(ws[0]) or _MANY.fullmatch(ws[0]) or _SOME.fullmatch(ws[0])):
        return 1                                   # ім'я й прізвище: «Брок Реммер», «Стіві Ніксі»
    head = next((i for i, w in enumerate(ws) if i == len(ws) - 1 or not _ADJ.fullmatch(w) or _plural(w) and not _plural(ws[i + 1])), 0)
    w = ws[head]
    if _MANY.fullmatch(w):
        return MAX
    if _SOME.fullmatch(w):
        return 5
    return 3 if _plural(w) else 1


def _plural(w: str) -> bool:
    if len(w) < 4 or w in _NAMES:
        return False
    return bool(w.endswith("и") or _PLURAL_I.fullmatch(w) or _PLURAL_EN.fullmatch(w))


def _blocked(a: list[float], b: list[float], solids: list) -> bool:
    """Чи є між ними стіна, огорожа чи меблі (йдемо відрізком із кроком)."""
    for k in range(1, 9):
        x, z = a[0] + (b[0] - a[0]) * k / 8, a[1] + (b[1] - a[1]) * k / 8
        pad = 0.35 if k == 8 else 0.0
        if any(abs(x - q[0]) <= q[2] / 2 + pad and abs(z - q[1]) <= q[3] / 2 + pad for q in solids):
            return True
    return False


def _tint(color: str, i: int) -> str:
    """Той самий гурт, та не близнюки: трохи інший відтінок і світлість одягу."""
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color or ""):
        color = "#6b6258"
    r, g, b = (int(color[k:k + 2], 16) / 255 for k in (1, 3, 5))
    h, lt, s = colorsys.rgb_to_hls(r, g, b)
    h = (h + (0.06, -0.08, 0.14, 0.5, -0.16, 0.25, 0.4)[i % 7]) % 1.0
    lt = min(max(lt + (0.10, -0.05, 0.16, 0.04, 0.12, -0.03, 0.08)[i % 7], 0.16), 0.72)
    return "#" + "".join(f"{round(v * 255):02x}" for v in colorsys.hls_to_rgb(h, lt, s))


_HAIR = ("#2b1d14", "#6a4526", "#b98a4a", "#1c1a1a", "#8a3f20", "#4a3526", "#cfcac2")


def _member(lead: dict, i: int, total: int, mixed: bool) -> dict:
    size = [float(v) for v in lead["size"]]
    k = (0.95, 1.04, 0.98, 1.06, 0.93, 1.02, 0.97)[i % 7]
    o = {kk: v for kk, v in lead.items() if kk in ("shape", "kind", "asset", "fit", "speed", "range", "move")}
    o.update(id=f"{lead['id']}_g{i + 2}", of=str(lead["id"]), role="enemy" if lead.get("role") == "enemy" else "decor", size=[round(v * k, 3) for v in size])
    if lead.get("role") == "enemy":
        o["name"], o["hp"] = f"{lead.get('name', '')} {i + 2}", 1
    if lead.get("shape") == "character":
        o["color"] = _tint(str(lead.get("color", "")), i)
        feat = {kk: v for kk, v in (lead.get("human") or {}).items()}
        if feat.get("age") != "old":
            feat["hair"] = _HAIR[(i + len(str(lead["id"]))) % len(_HAIR)]
        if mixed and i % 3 == 1:                    # у натовпі є й жінки
            feat = {kk: v for kk, v in feat.items() if kk not in ("beard", "moustache")} | {"sex": "f"}
        elif feat.get("sex") != "f" and feat.get("age") != "child" and i % 4 == 2:
            feat["beard"] = True
        o["human"] = feat
    elif lead.get("color"):
        o["color"] = lead["color"]
    return o


def spread(level: dict, moved: set[str] | None = None) -> int:
    """Ставить поруч із кожним гуртом решту його людей. Повторний виклик дає те саме."""
    objs = level.get("objects")
    if not isinstance(objs, list):
        return 0
    kept = {str(o.get("id")): o.get("position") for o in objs if isinstance(o, dict) and o.get("of") and str(o.get("id")) in (moved or set())}
    objs[:] = [o for o in objs if not (isinstance(o, dict) and o.get("of"))]
    from .casting import _support
    good = lambda v: isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)  # noqa: E731
    real = [o for o in objs if isinstance(o, dict) and good(o.get("position")) and good(o.get("size"))]
    solids = [(o["position"][0], o["position"][2], o["size"][0], o["size"][2]) for o in real
              if (o.get("role") == "obstacle" or o.get("role") == "water" or (o.get("role") == "decor" and o.get("shape") not in ("character", "animal", "path", "hidden")))
              and o.get("shape") != "hidden" and o["position"][1] - o["size"][1] / 2 < 1.5 and o["size"][1] > 0.35]
    taken = [(o["position"][0], o["position"][2], 1.5 if o.get("role") in ("player", "goal") else 0.75) for o in real
             if o.get("role") in ("player", "npc", "enemy", "boss", "goal", "item", "pickup", "checkpoint") or o.get("shape") in ("character", "animal")]
    room = level.get("room") if isinstance(level.get("room"), list) and len(level.get("room") or []) == 4 else None
    hero = next((o["position"] for o in real if o.get("role") == "player"), [0, 0, 0])
    made = 0
    for lead in [o for o in real if o.get("role") in ("npc", "enemy") and o.get("shape") in ("character", "animal") and o.get("id")]:
        want = count_of(str(lead.get("name") or ""))
        same = sum(1 for o in real if o.get("name") == lead.get("name") and o.get("role") == lead.get("role"))
        if want < 2 or same > 1:                    # агент сам поставив кількох
            continue
        mixed = want >= 5 and "sex" not in (lead.get("human") or {})
        if lead.get("role") == "enemy":
            want = 2                               # «Бандити» — двоє: гурт, але бій посильний
        p, gap = lead["position"], max(0.85, max(lead["size"][0], lead["size"][2]) * 1.25)
        away = (p[0] - hero[0], p[2] - hero[2])
        norm = (away[0] ** 2 + away[1] ** 2) ** 0.5 or 1.0
        bx, bz = away[0] / norm, away[1] / norm     # «позаду» — від героя: гурт не стоїть у нього на шляху
        spots = []
        for row in range(-1, 5):
            for col in range(-4, 5):
                if not row and not col:
                    continue
                side, back = (col + (0.5 if row % 2 else 0.0)) * gap, row * gap * 0.95
                spots.append((abs(side) * 0.8 + abs(back) + (2.0 if row < 0 else 0.0), side, back))
        i = 0
        for _d, side, back in sorted(spots):
            if i >= want - 1:
                break
            x, z = p[0] - bz * side + bx * back, p[2] + bx * side + bz * back
            if room and not (room[0] + 0.6 <= x <= room[2] - 0.6 and room[1] + 0.6 <= z <= room[3] - 0.6):
                continue
            if any((x - t[0]) ** 2 + (z - t[1]) ** 2 < t[2] ** 2 for t in taken) or _blocked([p[0], p[2]], [x, z], solids):
                continue
            m = _member(lead, i, want, mixed)
            m["position"] = [round(x, 2), p[1], round(z, 2)]
            m["position"][1] = round(_support(m, objs) + m["size"][1] / 2, 3) if abs(p[1] - lead["size"][1] / 2) < 1.3 else p[1]
            if good(kept.get(m["id"])):
                m["position"] = list(kept[m["id"]])
            taken.append((m["position"][0], m["position"][2], 0.75))
            objs.append(m)
            i += 1
            made += 1
    return made


def members(level: dict, oid: str) -> list[dict]:
    return [o for o in level.get("objects", []) if isinstance(o, dict) and str(o.get("of", "")) == oid]
