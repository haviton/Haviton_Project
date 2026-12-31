"""Оздоблення рівня: щоб картинка була насиченою, а не «кубики на порожній площині».

Що робить (детерміновано, без ШІ — за назвами об'єктів і словами дизайну):
- кожна фігура без текстури отримує матеріал за своєю назвою (стіна → побілка, лава → дошки, дах → солома…);
- біом гри (село, ліс, луг, замок, зима) → набір текстур, які варто завантажити заздалегідь;
- хата без даху: підлога лягає лише всередині стін, а довкола — трава чи земля;
- рівень отримує «розсип» (трава, квіти, камінці) і обрій (дерева, пагорби), які малює сама гра.
"""
from __future__ import annotations

import re
from pathlib import Path

# (початки слів у назві об'єкта: укр., транслітом, англ.) → запит текстури
MATERIALS: list[tuple[tuple[str, ...], str]] = [
    (("stin", "стін", "стіна", "wall", "perehorod", "перегород"), "plaster"),
    (("pich", "pech", "піч", "печ", "stove", "oven", "komyn", "комин", "dymar", "димар"), "plaster"),
    (("pryzb", "призьб"), "plaster"),
    (("dakh", "дах", "strikh", "стрих", "roof", "solom", "солом", "thatch"), "thatch"),
    (("pidlog", "pidloh", "підлог", "floor"), "wood floor"),
    (("tyn", "тин", "pliot", "пліт", "fence", "parkan", "паркан", "ograd", "огорож"), "wood"),
    (("stil", "стіл", "table", "lav", "лав", "bench", "skryn", "скрин", "chest", "polyc", "полиц", "shelf",
      "dver", "двер", "door", "vorit", "vorot", "ворот", "gate", "lizhk", "ліжк", "bed", "shaf", "шаф",
      "kolyb", "колис", "taburet", "табурет", "stilec", "stilets", "стіл", "diizh", "dizh", "діжк", "barrel",
      "doshk", "дошк", "plank", "mist", "міст", "bridge", "khliv", "хлів", "sarai", "сарай", "komor", "комор",
      "drova", "дров", "polin", "полін", "log"), "wood planks"),
    (("kamin", "камін", "камен", "stone", "rock", "skel", "скел", "valun", "валун", "bruk", "брук"), "rock"),
    (("kolodiaz", "kolodyaz", "колодяз", "krynyc", "kryny", "криниц", "well"), "stone wall"),
    (("tsehl", "cegl", "цегл", "brick", "zamok", "замок", "castle", "fortec", "фортец", "bashta", "башт", "tower"),
     "bricks"),
    (("stezhk", "стежк", "path", "doroh", "дорог", "road", "dvir", "двір", "yard"), "ground"),
    (("trav", "трав", "grass", "luh", "луг", "meadow", "galyav", "галяв"), "grass"),
    (("pisok", "pisk", "пісок", "піск", "sand", "bereh", "берег", "beach"), "sand"),
    (("snih", "сніг", "snow", "lid", "лід", "ice"), "snow"),
]

# біом гри за словами дизайну → (тип розсипу, текстури, які варто мати)
BIOMES: list[tuple[str, tuple[str, ...], list[tuple[str, str]]]] = [
    ("winter", ("зим", "сніг", "мороз", "winter", "snow"),
     [("snow", "сніг — земля"), ("wood planks", "дерево — хата, паркан"), ("rock", "камінь")]),
    ("castle", ("замок", "замк", "фортец", "палац", "castle", "fortress", "palace"),
     [("bricks", "цегла — стіни"), ("stone floor", "кам'яна підлога"), ("wood planks", "дерево — двері, меблі"),
      ("grass", "трава — земля")]),
    ("village", ("хат", "сел", "двір", "двор", "хутір", "village", "cottage", "farm", "ферм", "бабус", "дід"),
     [("plaster", "побілені стіни хати"), ("wood planks", "дерево — лави, стіл, ворота"),
      ("thatch", "солом'яний дах"), ("grass", "трава — двір"), ("ground", "земля — стежки")]),
    ("forest", ("ліс", "гай\\b", "гаю", "дібров", "forest", "woods", "grove"),
     [("forest ground", "лісова земля"), ("grass", "трава — галявина"), ("rock", "камінь"), ("bark", "кора дерев")]),
    ("meadow", ("луг", "пол[еяі]\\b", "полем", "галяв", "сад", "meadow", "field", "garden", "park"),
     [("grass", "трава — земля"), ("ground", "земля — стежки"), ("rock", "камінь")]),
]
INDOOR_FLOOR = re.compile(r"floor|tiles|parquet|plank|підлог|паркет|плитк", re.I)
OUTDOOR_GROUND = re.compile(r"grass|ground|dirt|soil|meadow|forest|sand|snow|трав|земл|ґрунт|пісок|сніг", re.I)
WALL_WORDS = ("stin", "стін", "wall")
NO_DRESS_ROLES = {"player", "npc", "enemy", "boss", "critter", "goal", "pickup", "item", "water", "terrain",
                  "checkpoint", "ride"}


def _tokens(o: dict) -> str:
    return " ".join(str(o.get(k, "")) for k in ("id", "name", "kind")).lower().replace("_", " ").replace("-", " ")


def material_query(o: dict) -> str:
    """Який матеріал пасує фігурі за її назвою («stina_liva» → «plaster»). Порожньо — невідомо."""
    words = re.split(r"[\s\d]+", _tokens(o))
    for keys, query in MATERIALS:
        if any(w.startswith(k) for w in words if w for k in keys):
            return query
    return ""


def biome(text: str) -> str:
    low = (text or "").lower()
    best, hits = "", 0
    for name, words, _kit in BIOMES:
        n = sum(len(re.findall(r"\b" + w, low)) for w in words)     # початок слова: «робота» ≠ «бор»
        if n > hits:
            best, hits = name, n
    return best


def kit(text: str) -> list[tuple[str, str]]:
    """Текстури, без яких біом виглядає бідно (село: побілка, дошки, солома, трава, земля)."""
    b = biome(text)
    return next((k for name, _w, k in BIOMES if name == b), [])


def floor_area(objects: list) -> list[float] | None:
    """Хата без даху: прямокутник, обмежений стінами, — там підлога, довкола вже двір."""
    xs, zs = [], []
    for o in objects:
        if not isinstance(o, dict) or o.get("role") in NO_DRESS_ROLES or o.get("asset"):
            continue
        if not any(w.startswith(k) for w in re.split(r"[\s\d]+", _tokens(o)) if w for k in WALL_WORDS):
            continue
        p, sz = o.get("position") or [0, 0, 0], o.get("size") or [1, 1, 1]
        try:
            x, z, sx, sz_ = float(p[0]), float(p[2]), float(sz[0]), float(sz[2])
        except (TypeError, ValueError, IndexError):
            continue
        xs += [x - sx / 2, x + sx / 2]
        zs += [z - sz_ / 2, z + sz_ / 2]
    if len(xs) < 4 or max(xs) - min(xs) < 2 or max(zs) - min(zs) < 2:
        return None
    return [round(min(xs), 2), round(min(zs), 2), round(max(xs), 2), round(max(zs), 2)]


def find_texture(s: dict, query: str) -> str:
    """Тека завантаженої текстури для запиту: за записом «для чого» або за назвою теки."""
    from .agent import have_texture, tex_folder
    notes = s.get("texture_notes") or {}
    folder = have_texture(s.get("textures", []), notes, query)
    if folder:
        return folder
    head = query.split()[0]
    return next((f for f, info in notes.items() if head in str(info.get("query", "")).lower()
                 and any(tex_folder(t) == f for t in s.get("textures", []))), "")


def dress_level(agent, s: dict, godot_dir: Path, lvl: dict, objects: list, text: str) -> list[str]:
    """Оздоблює зібраний рівень на місці. Повертає короткі нотатки для журналу."""
    notes: list[str] = []
    refs: dict[str, str] = {}

    def ref(query: str) -> str:
        if query not in refs:
            folder = find_texture(s, query)
            refs[query] = agent._texture_ref(s, godot_dir, folder) if folder else ""
        return refs[query]

    dressed = 0
    for o in objects:
        if not isinstance(o, dict) or o.get("texture") or o.get("asset") or o.get("role") in NO_DRESS_ROLES:
            continue
        if str(o.get("shape", "box")) not in ("box", "cylinder", ""):
            continue
        q = material_query(o)
        if q and ref(q):
            o["texture"] = ref(q)
            dressed += 1
    if dressed:
        notes.append(f"матеріали за назвами: {dressed} фігур")
    b = biome(text)
    area = floor_area(objects)
    order = ("snow", "ground") if b == "winter" else ("forest ground", "grass", "ground") if b == "forest" \
        else ("grass", "ground", "sand")
    outdoor = next((ref(q) for q in order if ref(q)), "")
    floor = str(lvl.get("floor", ""))
    if area:
        lvl["floor_area"] = area
        if outdoor:
            lvl["ground"] = outdoor
        notes.append("підлога лише в хаті, довкола двір")
    elif outdoor and (not floor or INDOOR_FLOOR.search(Path(floor).stem)) and b in ("village", "forest", "meadow",
                                                                                      "winter", "castle"):
        lvl["floor"] = outdoor
    if b:
        lvl["scatter"] = b
        notes.append(f"розсип і обрій: {b}")
    return notes
