"""Який світ у творі: село, місто, море, замок, пустеля, космос, підземелля, дно моря, джунглі, болото, гори, зима.

Світ визначаємо за словами твору й рівня (або його прямо називає ШІ в полі "look"), а гра (world.gd) за назвою світу
будує землю, рослини, небо, дорогу й те, що видно довкола. Нічого не прив'язано до однієї казки.
"""
from __future__ import annotations

import re

# світ → слова, за якими його видно (початки слів; «!» — слово цілком)
WORDS: dict[str, tuple[str, ...]] = {
    "space": ("космос", "космічн", "ракет", "планет", "астронавт", "космонавт", "зорел", "марс!", "марсі", "місяць!", "на місяці", "галактик", "невагом", "орбіт", "інопланет", "прибулець", "space", "planet", "rocket", "astronaut", "alien", "moon", "galaxy"),
    "underwater": ("під водою", "підводн", "дно моря", "дні моря", "морське дно", "морському дні", "русалк", "водорост", "корал", "акваланг", "underwater", "mermaid", "seabed", "coral", "reef"),
    "sea": ("море", "моря!", "морі", "морськ", "океан", "острів", "остров", "корабел", "корабл", "пірат", "шхун", "гаван", "пристан", "пляж", "матрос", "капітан", "якір", "вітрил", "берег моря", "sea!", "ocean", "island", "ship", "pirate", "beach", "sailor", "harbor", "treasure island"),
    "desert": ("пустел", "пісках", "пісків", "бархан", "оаза", "оазис", "верблюд", "пірамід", "єгип", "фараон", "караван", "султан", "аладд", "desert", "oasis", "camel", "pyramid", "egypt", "sahara", "dune"),
    "jungle": ("джунгл", "тропічн", "тропік", "ліан", "мауглі", "мавп", "тигр", "папуг", "африк", "савана", "jungle", "tropic", "rainforest", "mowgli", "africa", "safari"),
    "cave": ("печер", "підземел", "підземн", "шахт", "лабіринт", "катакомб", "гном", "темниц", "cave", "dungeon", "underground", "mine!", "labyrinth"),
    "city": ("місто!", "міста!", "місті", "міськ", "вулиц", "автобус", "трамва", "метро", "хмарочос", "школ", "магазин", "машин", "світлофор", "тротуар", "квартир", "під'їзд", "детектив", "поліц", "таксі", "супергеро", "city", "street", "school", "traffic", "downtown", "police", "apartment"),
    "castle": ("замок!", "замк", "палац", "лицар", "корол", "принц", "принцес", "дракон", "фортец", "трон", "рицар", "середньовіч", "маг!", "чарівник", "castle", "knight", "king", "queen", "princess", "dragon", "medieval", "wizard"),
    "winter": ("зима", "зим", "сніг", "снігов", "мороз", "крижан", "хуртовин", "заметіл", "лижі", "санчат", "полярн", "різдв", "новий рік", "winter", "snow", "frost", "ice!", "christmas", "arctic"),
    "swamp": ("болот", "трясовин", "багно", "твань", "swamp", "marsh", "bog!"),
    "mountain": ("гори!", "горах", "гірськ", "карпат", "скел", "вершин", "альп", "перевал", "полонин", "вулкан", "mountain", "peak", "cliff", "volcano"),
    "forest": ("ліс!", "ліс", "гай!", "хащ", "діброва", "пуща", "дерев", "гриб", "лісов", "forest", "woods"),
    "village": ("село!", "селі!", "сільськ", "хат", "хутір", "двір!", "подвір", "ферм", "дід!", "діда", "баба!", "баби!", "тин!", "криниц", "город!", "городі", "village", "farm", "cottage"),
}
WEIGHT = {"space": 1.6, "underwater": 2.6, "sea": 1.3, "desert": 1.6, "jungle": 1.5, "cave": 1.3, "city": 1.25, "castle": 1.05, "winter": 1.2, "swamp": 1.3, "mountain": 1.0, "forest": 0.45, "village": 0.8}
WORLDS = tuple(WORDS) + ("meadow",)
GREEN = {"village", "forest", "meadow", "castle", "mountain", "swamp", "jungle"}      # де ліс, галявина й стежка — справжні зелені
ALIAS = {"clearing": "meadow", "home": "village", "path": "meadow", "beach": "sea", "island": "sea", "ocean": "sea", "town": "city", "street": "city", "school": "city", "dungeon": "cave", "moon": "space", "snow": "winter", "tropics": "jungle"}
# українське село: хата під стріхою, вишиванки, плетений тин; інакше — звичайна європейська казка
UA = ("хат", "дід!", "дідусь", "баба!", "бабус", "козак", "вишиван", "борщ", "вареник", "колоб", "україн", "тин!", "призьб", "стріх", "рушник", "пан!", "отаман", "чумак", "мавк", "телесик", "кирило", "коза-дереза", "рукавичк", "ріпк", "лисичк", "вовчик", "сіл")


def _hits(low: str, words: tuple[str, ...]) -> int:
    n = 0
    for w in words:
        if w.endswith("!"):
            n += len(re.findall(r"\b" + re.escape(w[:-1]) + r"\b", low))
        else:
            n += len(re.findall(r"\b" + re.escape(w), low))
    return n


def world_of(text: str, default: str = "village") -> str:
    """Світ за текстом: перемагає той, чиїх слів більше (з вагою: «космос» важить більше, ніж «дерево»)."""
    low = (text or "").lower()
    best, score = default, 0.0
    for name, words in WORDS.items():
        v = min(_hits(low, words), 12) * WEIGHT[name]
        if v > score + 1e-6:
            best, score = name, v
    return best


def scene_world(text: str) -> str:
    """Світ окремої сцени за її місцем («Каюта корабля» → sea); порожньо — нічого особливого не сказано."""
    low = (text or "").lower()
    got = {n: _hits(low, w) * WEIGHT[n] for n, w in WORDS.items() if n not in ("village", "forest", "castle", "mountain")}
    best = max(got, key=got.get)
    return best if got[best] > 0 else ""


def culture_of(text: str) -> str:
    return "ua" if _hits((text or "").lower(), UA) >= 2 else ""


def level_text(level: dict) -> str:
    """Слова самого рівня — для ігор, збудованих раніше, де світ ще не названо."""
    out = [str(level.get(k, "")) for k in ("title", "chapter_title", "quest", "outro")]
    out += [str(x) for x in level.get("cutscene") or []] if isinstance(level.get("cutscene"), list) else []
    for o in level.get("objects", []):
        if isinstance(o, dict):
            out += [str(o.get("name", "")), str(o.get("id", "")).replace("_", " ")]
    return " ".join(out)


def _hex(v) -> str:
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else ""


def settle(level: dict, text: str = "") -> dict:
    """Записує в рівень "scatter" (назва світу) і "look" (що уточнив ШІ чи культура). Уже визначене не міняє."""
    look = level.get("look") if isinstance(level.get("look"), dict) else {}
    if look.get("done"):
        return look
    clean = {k: _hex(look.get(k)) for k in ("ground", "ground2", "path", "sky", "horizon", "fog") if _hex(look.get(k))}
    want = str(look.get("world", "")).lower().strip()
    want = ALIAS.get(want, want)
    own = level_text(level)
    if want not in WORLDS:
        old = ALIAS.get(str(level.get("scatter", "")), str(level.get("scatter", "")))
        # назва й об'єкти рівня важать більше, ніж увесь твір: у морській казці може бути розділ у місті
        want = world_of(own * 2 + " " + (text or "")[:6000], old if old in WORLDS else "village")
    clean["world"] = want
    if isinstance(look.get("fx"), dict):
        from . import palette
        clean["fx"] = palette.clean(look["fx"], want, palette.default(want, level.get("sky", "")))
        clean.update({k: look[k] for k in ("fx_want", "fx_human", "mood") if k in look})
    clean["culture"] = culture_of(own + " " + (text or "")[:6000]) if want in ("village", "forest", "meadow", "winter", "mountain", "swamp") else ""
    clean["done"] = 1
    level["look"], level["scatter"] = clean, want
    for z in level.get("zones") or []:
        if isinstance(z, dict):
            z["env"] = zone_env(str(z.get("env", "")), str(z.get("label", "")), want)
    return clean


def zone_env(env: str, label: str, world: str) -> str:
    """Середовище сцени в межах світу: «ліс» у селі — ліс, «дім» у космосі — теж космос, «на вулиці» — місто."""
    if env in WORLDS and env not in ("forest", "meadow"):
        return env
    own = scene_world(label)
    if own:
        return own
    if world in GREEN or (world == "winter" and env == "winter"):
        return env if env in ("home", "path", "forest", "water", "clearing", "meadow") else world
    return world
