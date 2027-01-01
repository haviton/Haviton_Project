"""Палітра прийомів — графічні команди рушія Haviton.

Агент не пише «зроби реалістично»: він вибирає прийоми з цього списку й задає їхню силу, а рушій їх виконує.
Команди лежать у рівні (level.look.fx) і не прив'язані до Godot: інший рушій (Unity) прочитає ті самі назви.
Порядок: типова палітра світу → вибір агента за твором → погляд на знімок і поправка → слово людини (найстарше).
"""
from __future__ import annotations

import json
from pathlib import Path

LIGHTS = {"day": "ясний день", "morning": "м'який ранок", "dawn": "світанок", "sunset": "захід", "overcast": "хмарно", "storm": "перед бурею", "moon": "місячна ніч"}
GRADES = {"natural": "природно", "vivid": "соковито", "fairy": "казково", "warm": "тепло", "cold": "холодно", "gloomy": "похмуро"}
AIRS = {"none": "чисте повітря", "dust": "порошинки у світлі", "leaves": "летить листя", "petals": "летять пелюстки", "fireflies": "світлячки", "embers": "іскри", "bubbles": "бульбашки", "magic": "чарівні іскорки"}
# що означає «прийом вимкнено»
OFF = {"light": "day", "haze": 0.0, "clouds": 0.0, "rays": 0.0, "waves": 0.0, "erosion": 0.0, "moss": 0.0, "peaks": 0.0, "wet": 0.0, "wind": 0.0, "air": "none", "grade": "natural", "city": "plain"}
CITIES = {"mixed": "різні", "old": "старе місто", "modern": "сучасне місто"}

OPEN = ("village", "meadow", "forest", "castle", "city", "sea", "desert", "jungle", "mountain", "swamp", "winter")
GREEN = ("village", "meadow", "forest", "castle", "jungle", "mountain", "swamp")
ALL = OPEN + ("cave", "underwater", "space")

# ключ: (назва для людини, термін, що робить, де доречно, вага для відеокарти 0–3, вибір або None — тоді це сила 0..1)
TECHNIQUES: dict[str, tuple[str, str, str, tuple[str, ...], int, dict | None]] = {
    "light": ("Світло й пора дня", "Atmospheric Scattering", "колір неба, висота сонця, довгі тіні", OPEN, 0, LIGHTS),
    "haze": ("Серпанок", "Aerial Perspective", "далечінь тане в повітрі, з'являється глибина", ALL, 0, None),
    "clouds": ("Хмари", "Cloud Layer", "скільки хмар на небі", OPEN, 0, None),
    "rays": ("Промені світла", "Volumetric Light", "видимі промені крізь дерева, вікна, воду", ALL, 3, None),
    "waves": ("Хвилі", "Gerstner Waves", "вода справді здіймається хвилями", ALL, 1, None),
    "erosion": ("Яри й гребені", "Erosion (ridges and gullies)", "далекі пагорби порізані водою, скелясті", OPEN + ("space", "underwater", "cave"), 0, None),
    "moss": ("Мох і трава на камені", "Texture Splatting", "зелені латки на скелях і схилах", GREEN + ("cave",), 0, None),
    "peaks": ("Сніг на вершинах", "Height Splatting", "що вище, то більше снігу", ("village", "meadow", "forest", "castle", "mountain", "winter"), 0, None),
    "wet": ("Мокра земля", "Wetness / Puddles", "калюжі й блиск після дощу", GREEN + ("city", "cave"), 1, None),
    "wind": ("Вітер", "Wind Animation", "гойдає траву й листя", OPEN + ("underwater",), 0, None),
    "air": ("Що літає в повітрі", "Ambient Particles", "дрібне життя в повітрі", ALL, 1, AIRS),
    "grade": ("Настрій кольору", "Color Grading", "загальний тон картинки", ALL, 0, GRADES),
    "city": ("Будинки", "Shape Grammar", "різні будинки за правилами: поверхи, вікна, балкони, дахи", ("city",), 1, CITIES),
}

_BASE = {"light": "day", "haze": 0.25, "clouds": 0.5, "rays": 0.0, "waves": 0.35, "erosion": 0.3, "moss": 0.3, "peaks": 0.0, "wet": 0.0, "wind": 0.35, "air": "none", "grade": "natural", "city": "mixed"}
WORLD = {
    "forest": {"haze": 0.4, "rays": 0.35, "moss": 0.5, "air": "dust"},
    "sea": {"waves": 0.6, "wind": 0.55, "clouds": 0.6},
    "mountain": {"erosion": 0.85, "peaks": 0.6, "moss": 0.5, "haze": 0.45},
    "desert": {"haze": 0.4, "erosion": 0.35, "clouds": 0.1, "air": "dust"},
    "jungle": {"haze": 0.45, "rays": 0.4, "moss": 0.7},
    "swamp": {"haze": 0.6, "wet": 0.5, "waves": 0.1, "light": "overcast", "air": "fireflies", "clouds": 0.8},
    "winter": {"peaks": 0.8, "erosion": 0.45, "moss": 0.0, "light": "morning"},
    "city": {"haze": 0.35, "erosion": 0.0, "waves": 0.25},
    "castle": {"erosion": 0.45, "grade": "fairy"},
    "cave": {"rays": 0.4, "moss": 0.25, "wet": 0.4, "waves": 0.1, "air": "dust", "erosion": 0.4},
    "underwater": {"rays": 0.5, "air": "bubbles", "wind": 0.5},
    "space": {"haze": 0.0, "erosion": 0.5, "waves": 0.1},
}


def _num(v) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        return None
    try:
        x = float(v)
    except ValueError:
        return None
    return round(min(max(x, 0.0), 1.0), 2) if x == x else None


def fits(world: str) -> list[str]:
    """Прийоми, що мають сенс у цьому світі."""
    return [k for k, t in TECHNIQUES.items() if world in t[3]]


def default(world: str, sky: str = "") -> dict:
    """Типова палітра світу; sky — давніше поле рівня «evening / night / fog»."""
    fx = {**_BASE, **WORLD.get(world, {})}
    low = str(sky or "").lower()
    if "night" in low or "moon" in low:
        fx["light"] = "moon"
    elif any(w in low for w in ("evening", "sunset", "dusk")):
        fx["light"] = "sunset"
    elif low == "fog":
        fx["haze"], fx["light"] = 0.9, "overcast"
    return {k: fx[k] for k in fits(world)}


def clean(fx, world: str, base: dict | None = None) -> dict:
    """Лише відомі команди з допустимими значеннями; решта — з base (типова палітра)."""
    out = dict(base if base is not None else default(world))
    for k in fits(world):
        v = fx.get(k) if isinstance(fx, dict) else None
        if v is None:
            continue
        options = TECHNIQUES[k][5]
        if options is not None:
            v = str(v).strip().lower()
            if v in options:
                out[k] = v
        else:
            n = _num(v)
            if n is not None:
                out[k] = n
    return balance({k: v for k, v in out.items() if k in fits(world)})


def balance(fx: dict) -> dict:
    """Щоб прийоми не билися між собою: у густому серпанку промені слабші, у бурю нема ясного неба."""
    fx = dict(fx)
    if fx.get("light") == "storm":
        for k, v in (("clouds", 0.85), ("wind", 0.6)):
            if k in fx:
                fx[k] = max(fx[k], v)
    if fx.get("light") in ("overcast", "storm") and "rays" in fx:
        fx["rays"] = min(fx["rays"], 0.3)
    if fx.get("haze", 0) > 0.75 and "rays" in fx:
        fx["rays"] = min(fx["rays"], 0.4)
    return fx


def mask(view: dict, allowed: dict | None) -> bool:
    """Лишає тільки дозволені людиною прийоми. Повний вибір агента зберігаємо у fx_want: галочку повернули — повернувся й прийом."""
    fx = view.get("fx")
    if not isinstance(fx, dict):
        return False
    want = view.get("fx_want") if isinstance(view.get("fx_want"), dict) else dict(fx)
    new = {k: (v if (allowed or {}).get(k, True) else OFF[k]) for k, v in want.items() if k in TECHNIQUES}
    if new == want:
        view.pop("fx_want", None)
    else:
        view["fx_want"] = want
    view["fx"] = new
    return new != fx


def choose(view: dict, fx: dict, allowed: dict | None) -> None:
    """Новий вибір (агента чи людини) — з урахуванням дозволів."""
    view.pop("fx_want", None)
    view["fx"] = dict(fx)
    mask(view, allowed)


def allowed_for(root: Path) -> dict:
    from . import agent_settings
    return agent_settings.graphics(root)


def ensure(level: dict) -> bool:
    """Кожен рівень (і давніше зроблений) має палітру. True — додано."""
    view = level.get("look")
    if not isinstance(view, dict) or not view.get("world"):
        return False
    if isinstance(view.get("fx"), dict):
        return False
    view["fx"] = default(view["world"], level.get("sky", ""))
    return True


def menu(world: str, allowed: dict | None = None) -> str:
    """Список команд для ШІ (лише дозволені людиною)."""
    cost = ("", "", " (трохи важче для комп'ютера)", " (важке: лише коли справді прикрасить)")
    rows = []
    for k in [k for k in fits(world) if (allowed or {}).get(k, True)]:
        name, term, what, _w, c, options = TECHNIQUES[k]
        val = " | ".join(f"{o} ({t})" for o, t in options.items()) if options else "число 0..1"
        rows.append(f'- "{k}" — {name} [{term}]: {what}{cost[c]}. Значення: {val}')
    return "\n".join(rows)


RULES = (
    "ПРАВИЛА ХУДОЖНИКА:\n"
    "1. Один настрій на рівень: спершу назви почуття сцени (затишок, тривога, диво), тоді добирай прийоми під нього.\n"
    "2. Два-три головні прийоми сильні (0.6–0.9), решта тихі (0–0.3). Усе на максимум — каша.\n"
    "3. Світло розповідає історію: початок подорожі — ранок, пригода — день, небезпека — хмарно чи буря, розв'язка — захід. Сусідні рівні різняться.\n"
    "4. Героя й дорогу завжди добре видно: ніч і густий серпанок лише тоді, коли так у творі.\n"
    "5. Твір важливіший за красу: немає вітру чи снігу в сцені — не додавай.\n"
)


def prompt(title: str, desc: str, world: str, base: dict, place: str = "", used: list[str] | None = None, notes: str = "",
           allowed: dict | None = None) -> str:
    base = {k: v for k, v in base.items() if (allowed or {}).get(k, True)}
    return ("[[stage:palette]] Ти — художник світу гри «" + title + "». Рівень уже збудовано, тепер вибери прийоми рушія й їхню силу.\n" + RULES
            + "\nСвіт рівня: " + world + "\nРівень: " + desc[:1200]
            + ("\nЯкий вигляд має місце дії: " + place[:700] if place else "")
            + ("\nУ попередніх рівнях уже було: " + "; ".join(used[-4:]) if used else "")
            + ("\nПобажання людини й зауваження: " + notes[:600] if notes else "")
            + "\n\nКОМАНДИ (інших не використовуй):\n" + menu(world, allowed)
            + "\n\nТипова палітра цього світу: " + json.dumps(base, ensure_ascii=False)
            + '\nВідповідай ЛИШЕ JSON: {"mood": "почуття сцени кількома словами", "fx": {"команда": значення, …}}')


def keep_hour(level: dict) -> bool:
    """Пору доби вирішує твір: ніч у сцені лишається ніччю, хоч би що вибрав художник."""
    view = level.get("look") if isinstance(level.get("look"), dict) else {}
    fx, want = view.get("fx"), view.get("fx_want")
    sky = str(level.get("sky", "")).lower()
    if not level.get("sky_set") or view.get("fx_human") or not isinstance(fx, dict) or "light" not in fx:
        return False
    ok = {"night": ("moon",), "evening": ("sunset",)}.get(sky, tuple(k for k in LIGHTS if k not in ("moon", "sunset")))
    if fx["light"] in ok:
        return False
    fx["light"] = ok[0]
    if isinstance(want, dict):
        want["light"] = ok[0]
    return True


def direct(level: dict, title: str, desc: str, ask, place: str = "", used: list[str] | None = None, notes: str = "",
           allowed: dict | None = None) -> str:
    """Агент вибирає палітру рівня. ask(запит) → (ok, текст). Повертає, що сказати в журналі; без відповіді лишається типова."""
    view = level.get("look") if isinstance(level.get("look"), dict) else {}
    world = str(view.get("world", ""))
    if not world:
        return ""
    ensure(level)
    if view.get("fx_human"):                               # людина вже налаштувала сама
        return ""
    base = default(world, level.get("sky", ""))
    choose(view, base, allowed)
    keep_hour(level)
    hour = {"night": "ніч", "evening": "вечір"}.get(str(level.get("sky", "")).lower()) if level.get("sky_set") else None
    if hour:
        notes = (f"У творі тут {hour} — light не змінюй. " + notes).strip()
    if allowed and not any(allowed.get(k, True) for k in fits(world)):
        return ""                                          # усе вимкнено — питати нема про що
    ok, text = ask(prompt(title, desc, world, base, place, used, notes, allowed))
    data = parse(text) if ok else {}
    if not isinstance(data.get("fx"), dict):
        return ""
    choose(view, clean(data["fx"], world, base), allowed)
    keep_hour(level)
    view["mood"] = str(data.get("mood") or "")[:80]
    return say(view)


def parse(text: str) -> dict:
    from .agent import _json_from
    try:
        d = _json_from(text)
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def say(view: dict) -> str:
    """Палітра людською мовою: «захід, серпанок 60%, хвилі 80%»."""
    out = []
    for k, v in (view.get("fx") or {}).items():
        if k not in TECHNIQUES:
            continue
        name, _t, _d, _w, _c, options = TECHNIQUES[k]
        if options:
            if v not in ("none", "natural", "mixed"):
                out.append(options.get(v, str(v)))
        elif isinstance(v, (int, float)) and v >= 0.3:
            out.append(f"{name.lower()} {round(v * 100)}%")
    return (view.get("mood", "") + ": " if view.get("mood") else "") + ", ".join(out)


def review_rule(level: dict, allowed: dict | None = None) -> str:
    """Додаток до погляду на знімок: чи не треба підкрутити прийоми."""
    view = level.get("look") if isinstance(level.get("look"), dict) else {}
    if not isinstance(view.get("fx"), dict) or view.get("fx_human"):
        return ""
    return ("\nПрийоми картинки зараз: " + json.dumps(view["fx"], ensure_ascii=False) + ". Якщо знімок надто темний, вибілений, сірий, каламутний або "
            'нудний — додай у відповідь "fx" лише з тими командами, які треба змінити (не більше трьох). Команди:\n' + menu(str(view.get("world", "")), allowed))


def adjust(level: dict, fx, allowed: dict | None = None) -> str:
    """Поправка після знімка: не більше трьох команд і не ривком (сила змінюється щонайбільше на 0.4)."""
    view = level.get("look") if isinstance(level.get("look"), dict) else {}
    old = view.get("fx")
    if not isinstance(old, dict) or view.get("fx_human") or not isinstance(fx, dict):
        return ""
    want = clean(fx, str(view.get("world", "")), old)
    done = []
    for k in [k for k in fx if k in want and want[k] != old.get(k) and (allowed or {}).get(k, True)][:3]:
        v = want[k]
        if isinstance(v, float) and isinstance(old.get(k), (int, float)):
            v = round(min(max(v, old[k] - 0.4), old[k] + 0.4), 2)
        old[k] = v
        if isinstance(view.get("fx_want"), dict):
            view["fx_want"][k] = v
        done.append(TECHNIQUES[k][0].lower())
    view["fx"] = {**balance(old), **{k: OFF[k] for k in old if not (allowed or {}).get(k, True)}}
    return ", ".join(done)


# ------------------------------------------------------------------ рівні на диску й слово людини
MANUAL = "design/manual_palette.json"            # {"номер рівня": fx} — вибір людини, агент його не змінює


def human_choice(root: Path, number: int) -> dict:
    from . import sculptor
    v = sculptor.load(root, MANUAL).get(str(number))
    return v if isinstance(v, dict) else {}


def _level(godot_dir: Path, number: int) -> tuple[dict, dict]:
    from . import sculptor
    doc = sculptor.load(Path(godot_dir), "haviton/level.json")
    levels = [x for x in (doc.get("levels") or []) if isinstance(x, dict) and isinstance(x.get("objects"), list)] or ([doc] if doc else [])
    return doc, levels[number - 1] if 0 < number <= len(levels) else {}


def _store(godot_dir: Path, doc: dict) -> None:
    from . import safe_io
    safe_io.write_text(Path(godot_dir) / "haviton" / "level.json", json.dumps(doc, ensure_ascii=False, indent=1))


def mask_file(godot_dir: Path, allowed: dict) -> int:
    """Застосувати дозволи до готових рівнів гри."""
    from . import sculptor
    doc = sculptor.load(Path(godot_dir), "haviton/level.json")
    levels = [x for x in (doc.get("levels") or [doc]) if isinstance(x, dict) and isinstance(x.get("look"), dict)]
    n = sum(mask(x["look"], allowed) for x in levels)
    if n:
        _store(godot_dir, doc)
    return n


def adjust_file(godot_dir: Path, number: int, fx) -> str:
    doc, lv = _level(godot_dir, number)
    told = adjust(lv, fx, allowed_for(Path(godot_dir).parent)) if lv else ""
    if told:
        keep_hour(lv)
    if told:
        _store(godot_dir, doc)
    return told


def set_human(root: Path, number: int, fx: dict | None) -> bool:
    """Людина зберегла палітру рівня (None — віддати вибір агентові й повернути типову)."""
    from . import sculptor
    root = Path(root)
    doc, lv = _level(root / "godot", number)
    view = lv.get("look") if lv else None
    if not isinstance(view, dict) or not view.get("world"):
        return False
    base = default(view["world"], lv.get("sky", ""))
    kept = sculptor.load(root, MANUAL)
    if fx is None:
        kept.pop(str(number), None)
        view.pop("fx_human", None)
        choose(view, base, allowed_for(root))
    else:
        full = {**(view.get("fx_want") or {}), **fx}          # вимкнені прийоми не губимо
        choose(view, clean(full, view["world"], base), allowed_for(root))
        view["fx_human"] = 1
        kept[str(number)] = view.get("fx_want") or view["fx"]
    view["mood"] = ""
    sculptor.save(root, MANUAL, kept)
    _store(root / "godot", doc)
    return True
