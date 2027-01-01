"""«Характеристика гри» — біблія гри, яку розробник бачить і править ДО будівництва.

Після затвердження паспорта агент читає книгу (або, без книги, паспорт) і складає чернетку:
розділи гри, персонажі, об'єкти, місця, предмети. Для персонажів і об'єктів той самий ШІ, що й агент
(підписка Claude, ключ API чи Ollama), малює ескіз — векторний малюнок SVG. Розробник править опис →
новий ескіз → «Прийняти». Майстерня Blender будує модель за прийнятим ескізом і описом.
Розділи гри беруть усе звідси: агент не вигадує по-своєму те, що розробник уже описав.

Файл: design/characteristics.json (у теці гри).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

FILE = "design/characteristics.json"
SKETCH_DIR = "design/sketches"
DRAFT, APPROVED, SKIPPED = "draft", "approved", "skipped"

SECTIONS = [
    ("chapters", "📖 Розділи гри"),
    ("characters", "🧍 Персонажі"),
    ("objects", "🏠 Об'єкти"),
    ("places", "🌲 Місця"),
    ("items", "🧺 Предмети"),
]
SKETCHED = ("characters", "objects")           # тут ескіз і модель Майстерні
LIMITS = {"chapters": 12, "characters": 12, "objects": 16, "places": 8, "items": 10}
SCENES_MAX = 40            # сцени сценарію — послідовність подій казки
MOTIONS = ("людина", "чотирилапе", "птах", "котиться", "стрибає")
ROLES = ("герой", "друг", "ворог", "нейтральний")


# ---------------------------------------------------------------- файл
def path(root) -> Path:
    return Path(root) / FILE


def load(root) -> dict | None:
    p = path(root)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return normalize(data) if isinstance(data, dict) else None


def save(root, b: dict) -> None:
    p = path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")


def status(root) -> str:
    b = load(root)
    return b.get("status", DRAFT) if b else ""


def is_pending(root) -> bool:
    """Агент чекає, поки розробник перегляне й затвердить характеристику."""
    return status(root) == DRAFT


def scenario_pending(root) -> bool:
    """Характеристику затверджено, сцени є, але кольоровий сценарій ще не підтверджено."""
    b = load(root)
    if not b or b.get("status") != APPROVED:
        return False
    return bool(b.get("scenes")) and not b.get("scenario_confirmed")


def confirm_scenario(root) -> None:
    b = load(root)
    if b:
        b["scenario_confirmed"] = True
        save(root, b)


# ---------------------------------------------------------------- дані
def _s(v, n: int = 600) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _en(name: str, en: str) -> str:
    """Англійська назва для Майстерні й дизайну (латиниця); немає — транслітерація української."""
    en = re.sub(r"['’`]", "", str(en or ""))          # mother's house → mothers house, не «mother s house»
    en = re.sub(r"[^A-Za-z0-9 \-]+", " ", en).strip().lower()
    en = re.sub(r"\s+", " ", en)
    if en:
        return en[:40]
    table = str.maketrans({"а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e", "є": "ie", "ж": "zh",
                           "з": "z", "и": "y", "і": "i", "ї": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n",
                           "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts",
                           "ч": "ch", "ш": "sh", "щ": "shch", "ь": "", "ю": "iu", "я": "ia", "'": "", "’": ""})
    t = re.sub(r"[^a-z0-9 ]+", " ", str(name or "").lower().translate(table))
    return re.sub(r"\s+", " ", t).strip()[:40] or "thing"


def _chapters_of(v) -> list[int]:
    if isinstance(v, (list, tuple)):
        nums = v
    else:
        nums = re.findall(r"\d+", str(v or ""))
    out = []
    for x in nums:
        try:
            n = int(x)
        except (TypeError, ValueError):
            continue
        if 1 <= n <= 99 and n not in out:
            out.append(n)
    return out


def _motion(v) -> str:
    low = str(v or "").lower()
    for m in MOTIONS:
        if m[:6] in low:
            return m
    return ""


def _new_id() -> str:
    import uuid
    return uuid.uuid4().hex[:8]


def new_entry(section: str, name: str = "", desc: str = "") -> dict:
    e: dict = {"id": _new_id(), "name": _s(name, 80), "desc": _s(desc)}
    if section == "chapters":
        e.update({"title": e.pop("name"), "summary": e.pop("desc"), "mood": ""})
    else:
        e["chapters"] = []
    if section in ("characters", "objects", "items"):
        e["en"] = _en(name, "")
    if section == "characters":
        e.update({"alive": "людина", "role": "нейтральний"})
    if section in SKETCHED:
        e.update({"sketches": [], "pick": -1, "approved": False, "model": "", "model_note": "", "model_shot": ""})
    return e


def normalize(b: dict) -> dict:
    out = {"status": b.get("status", DRAFT) if b.get("status") in (DRAFT, APPROVED, SKIPPED) else DRAFT,
           "source": _s(b.get("source", ""), 20), "style": _s(b.get("style", ""), 200),
           "scenario_confirmed": bool(b.get("scenario_confirmed"))}   # підтвердження кольорового сценарію має жити між збереженнями
    for sec, _t in SECTIONS:
        rows = []
        for raw in (b.get(sec) or [])[:LIMITS[sec]]:
            if not isinstance(raw, dict):
                continue
            if sec == "chapters":
                title = _s(raw.get("title") or raw.get("name"), 80)
                if not title:
                    continue
                rows.append({"id": _s(raw.get("id"), 12) or _new_id(), "title": title,
                             "summary": _s(raw.get("summary") or raw.get("desc") or raw.get("goal")),
                             "mood": _s(raw.get("mood"), 120)})
                continue
            name = _s(raw.get("name"), 80)
            if not name:
                continue
            e = new_entry(sec, name, raw.get("desc") or raw.get("description") or "")
            e["id"] = _s(raw.get("id"), 12) or e["id"]
            e["chapters"] = _chapters_of(raw.get("chapters"))
            if "en" in e:
                e["en"] = _en(name, raw.get("en", ""))
            if sec == "characters":
                e["alive"] = _motion(raw.get("alive") or raw.get("moves")) or (
                    "" if str(raw.get("alive", "")).lower().startswith(("річ", "ні", "не")) else "людина")
                role = _s(raw.get("role"), 30).lower()
                e["role"] = next((r for r in ROLES if r[:4] in role), "нейтральний")
            if sec in SKETCHED:
                e["sketches"] = [{"svg": str(x.get("svg", "")), "desc": _s(x.get("desc"))}
                                 for x in (raw.get("sketches") or []) if isinstance(x, dict) and x.get("svg")][-8:]
                pick = raw.get("pick", len(e["sketches"]) - 1)
                e["pick"] = pick if isinstance(pick, int) and -1 <= pick < len(e["sketches"]) else len(e["sketches"]) - 1
                e["approved"] = bool(raw.get("approved")) and e["pick"] >= 0
                e["model"] = _s(raw.get("model"), 200)
                e["model_note"] = _s(raw.get("model_note"), 200)
                e["model_shot"] = _s(raw.get("model_shot"), 400)
            rows.append(e)
        out[sec] = rows
    out["scenes"] = [_norm_scene(x) for x in (b.get("scenes") or [])[:SCENES_MAX] if isinstance(x, dict)]
    out["scenes"] = [s for s in out["scenes"] if s]
    return out


def _norm_scene(raw: dict) -> dict | None:
    place = _s(raw.get("place"), 100)
    action = _s(raw.get("action") or raw.get("what"), 500)
    if not place and not action:
        return None
    try:
        ch = int(raw.get("chapter") or 1)
    except (TypeError, ValueError):
        ch = 1
    lines = []
    for ln in (raw.get("lines") or []):          # репліки з іменем мовця: {"who","text"}
        if isinstance(ln, dict):
            t = _s(ln.get("text") or ln.get("line"), 240)
            if t:
                lines.append({"who": _s(ln.get("who") or ln.get("speaker"), 60), "text": t})
    for q in (raw.get("quotes") or []):          # старий формат — рядки без мовця
        t = _s(q, 240)
        if t:
            lines.append({"who": "", "text": t})
    return {"id": _s(raw.get("id"), 12) or _new_id(), "chapter": max(1, min(ch, 99)),
            "place": place, "who": _s(raw.get("who"), 160), "action": action,
            "player": _s(raw.get("player") or raw.get("goal"), 300),
            "look": _s(raw.get("look") or raw.get("imagination"), 500),
            "lines": lines[:8], "cite": _s(raw.get("cite") or raw.get("quote"), 400)}


def new_scene(chapter: int = 1) -> dict:
    return {"id": _new_id(), "chapter": chapter, "place": "", "who": "", "action": "",
            "player": "", "look": "", "lines": [], "cite": ""}


def scenes_of(b: dict | None, chapter: int | None = None) -> list[dict]:
    sc = (b or {}).get("scenes") or []
    return [s for s in sc if chapter is None or s.get("chapter") == chapter]


# Кольори сценарію: синій — опис сцени, зелений — подія, червоний — діалог.
SCENARIO_SCENE = "#5aa9e6"
SCENARIO_EVENT = "#7ec46a"
SCENARIO_DIALOG = "#e07a7a"
SCENARIO_HEAD = "#e8b04b"


def _scene_desc(s: dict) -> str:
    return " — ".join(p for p in ((s.get("place") or "").strip(), (s.get("look") or "").strip()) if p)


def _scene_event(s: dict) -> str:
    return "  ".join(p for p in ((s.get("action") or "").strip(), (s.get("player") or "").strip()) if p)


def _chapters(b: dict | None) -> list[int]:
    return sorted({int(s.get("chapter", 1)) for s in ((b or {}).get("scenes") or [])})


def scenario_html(b: dict | None) -> str:
    """Сценарій як кольоровий текст по розділах: синій — опис, зелений — подія, червоний — діалог."""
    import html as _html
    scenes = (b or {}).get("scenes") or []
    if not scenes:
        return "<p style='color:#888'>Сценарію ще нема. Натисніть «Розписати сценарій з твору».</p>"
    out = ["<div style='font-size:15px; line-height:1.5'>"]
    for ch in _chapters(b):
        out.append(f"<h3 style='color:{SCENARIO_HEAD}'>Розділ {ch} (коло {ch})</h3>")
        for s in [x for x in scenes if int(x.get("chapter", 1)) == ch]:
            d = _scene_desc(s)
            if d:
                out.append(f"<p style='color:{SCENARIO_SCENE}; margin:2px 0'>{_html.escape(d)}</p>")
            e = _scene_event(s)
            if e:
                out.append(f"<p style='color:{SCENARIO_EVENT}; margin:2px 0'>{_html.escape(e)}</p>")
            for ln in s.get("lines") or []:
                who = (ln.get("who") or "").strip()
                t = (ln.get("text") or "").strip()
                if t:
                    out.append(f"<p style='color:{SCENARIO_DIALOG}; margin:2px 0'>"
                               f"{_html.escape((who + ': ' if who else '') + t)}</p>")
            out.append("<div style='height:8px'></div>")
    out.append("</div>")
    return "".join(out)


def scenario_text(b: dict | None) -> str:
    """Сценарій як редагований текст із мітками [опис]/[подія]/[діалог], по розділах."""
    scenes = (b or {}).get("scenes") or []
    out: list[str] = []
    for ch in _chapters(b):
        out.append(f"## Розділ {ch}")
        for s in [x for x in scenes if int(x.get("chapter", 1)) == ch]:
            out.append(f"[опис] {_scene_desc(s)}")
            e = _scene_event(s)
            if e:
                out.append(f"[подія] {e}")
            for ln in s.get("lines") or []:
                who = (ln.get("who") or "").strip()
                t = (ln.get("text") or "").strip()
                if t:
                    out.append(f"[діалог] {(who + ': ' if who else '')}{t}")
            out.append("")
    return "\n".join(out).strip()


def parse_scenario_text(text: str) -> list[dict]:
    """Редагований текст із мітками → сцени (для «Зберегти» без агента)."""
    scenes: list[dict] = []
    ch = 1
    cur: dict | None = None

    def blank(c: int) -> dict:
        return {"chapter": c, "place": "", "look": "", "action": "", "player": "", "who": "", "lines": [], "cite": ""}

    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        if low.startswith(("## розділ", "# розділ", "розділ")):
            m = re.search(r"розділ\s*(\d+)", low)
            if m:
                ch = max(1, min(int(m.group(1)), 99))
            continue
        if line.startswith("[опис]"):
            if cur:
                scenes.append(cur)
            cur = blank(ch)
            cur["place"] = line[6:].strip()
        elif line.startswith("[подія]"):
            cur = cur or blank(ch)
            a = line[7:].strip()
            cur["action"] = (cur["action"] + "  " + a).strip() if cur["action"] else a
        elif line.startswith("[діалог]"):
            cur = cur or blank(ch)
            who, sep, t = line[8:].strip().partition(":")
            if sep and t.strip():
                cur["lines"].append({"who": who.strip()[:60], "text": t.strip()[:240]})
            else:
                cur["lines"].append({"who": "", "text": line[8:].strip()[:240]})
        else:
            cur = cur or blank(ch)
            cur["place"] = (cur["place"] + " " + line).strip()
    if cur:
        scenes.append(cur)
    return [x for x in (_norm_scene(s) for s in scenes) if x]


def _key(name: str) -> str:
    return re.sub(r"[^0-9a-zа-яіїєґ]", "", str(name or "").lower())


ENV_WORDS = {
    "home": ["хат", "дім", "дом", "двір", "двор", "кухн", "піч", "печ", "осел", "горниц", "house", "home", "indoor", "кімнат"],
    "path": ["стежк", "дорог", "шлях", "стеж", "road", "path", "trail", "міст", "ворот"],
    "forest": ["ліс", "гай", "хащ", "дерев", "бір", "forest", "wood", "пуща", "кущ"],
    "water": ["річк", "озер", "ставок", "берег", "море", "вод", "river", "lake", "pond", "brook"],
    "clearing": ["галяв", "полян", "лук", "луг", "поле", "пол", "field", "meadow", "clearing", "гора", "пагорб"],
}


MENACE_WORDS = ["з'їм", "зʼїм", "з'їс", "зʼїс", "їсти", "спіймати", "спійма", "зловити", "злови",
                "догнати", "догон", "нажену", "напас", "вкуси", "ворог", "битися", "б'є", "вб'є",
                "схопити", "схоп", "переслід", "гониться", "женеться", "жене", "нападе", "з'їсть",
                "eat", "catch", "chase", "attack", "bite", "hunt", "fight", "devour"]


def scene_menace(sc: dict) -> bool:
    """Чи сцена ворожа: персонаж загрожує героєві (хоче з'їсти, спіймати, напасти…).
    Беремо дію, що робить гравець, і репліки — загальне для будь-якої казки."""
    parts = [str(sc.get("action") or ""), str(sc.get("player") or "")]
    for ln in sc.get("lines") or []:
        parts.append(str(ln.get("text") or ""))
    text = " ".join(parts).lower()
    return any(w in text for w in MENACE_WORDS)


def char_menace(b: dict | None, chapter: int, name: str) -> bool:
    """Чи персонаж ворожий у своїй сцені розділу (для позначки загрози в грі)."""
    key = _key(name)
    if not key or not b:
        return False
    for sc in scenes_of(b, chapter):
        if _match(name, {_key(w): w for w in people(sc)}):
            return scene_menace(sc)
    return False


def scene_env(sc: dict) -> str:
    """Тип середовища сцени за словами місця/опису: home|path|forest|water|clearing чи назва світу (look.py)."""
    text = (str(sc.get("place") or "") + " " + str(sc.get("look") or "") + " "
            + str(sc.get("action") or "")).lower()
    from .look import scene_world
    own = scene_world(str(sc.get("place") or "") + " " + str(sc.get("look") or ""))
    if own and own not in ("sea", "jungle"):         # місто, космос, печера, зима… — не «галявина»
        return own
    for env, words in ENV_WORDS.items():
        if any(w in text for w in words):
            return env
    return "clearing"


def people(sc: dict) -> list[str]:
    """Хто в сцені — окремими іменами. Сценарій пише їх одним рядком («Рейн Варр, Брок Реммер»), і доки він читався
    як одне ім'я, сцени з двома й більше учасниками губили і завдання, і розмови."""
    who = sc.get("who")
    raw = who if isinstance(who, list) else re.split(r"[,;/+]|\s(?:та|і|й|and)\s", str(who or ""))
    return [str(w).strip(" .«»\"") for w in raw if str(w or "").strip(" .«»\"")]


def _match(name: str, known: dict[str, str]) -> str:
    """Ім'я зі сцени → ім'я персонажа рівня («натовп глядачів» — це «Натовп», «Брока Реммера» — «Брок Реммер»)."""
    from .events import same
    k = _key(name)
    if k in known:
        return known[k]
    return next((v for v in known.values() if v and same(name, v)), "")


def _scene_lines(sc: dict) -> list[dict]:
    return [{"who": str(ln.get("who") or "").strip()[:40], "text": str(ln.get("text") or "").strip()[:240]}
            for ln in sc.get("lines") or [] if str(ln.get("text") or "").strip()][:8]


def quest_from_scenes(b: dict | None, chapter: int, player_name: str = "", npc_names: set[str] | dict[str, str] | None = None,
                      foes: dict[str, str] | None = None) -> list[dict]:
    """Кроки завдання = сцени розділу по порядку: гравець іде подіями твору, як читає.
    Крок — поговорити з персонажем сцени або перемогти суперника. Репліки сцени йдуть разом із кроком ("lines").
    Сцена без нікого, з ким можна щось зробити, не губиться: її репліки звучать перед наступним кроком ("before"),
    а після останнього — в полі "after"."""
    pk = _key(player_name)
    npcs = npc_names if isinstance(npc_names, dict) or npc_names is None else {k: "" for k in npc_names}
    out: list[dict] = []
    wait: list[dict] = []
    for sc in scenes_of(b, chapter):
        whos = [w for w in people(sc) if _key(w) and _key(w) != pk and not (player_name and _match(w, {pk: player_name}))]
        lines = _scene_lines(sc)
        speakers = {_key(ln["who"]) for ln in lines}
        kind, target = "", ""
        for w in whos:                               # суперник сцени — це бій
            if foes and _match(w, foes):
                kind, target = "defeat", _match(w, foes)
                break
        for first in ((True, False) if not target else ()):      # спершу — хто каже репліку
            for w in whos:
                name = w if npcs is None else (_match(w, npcs) or (w if _key(w) in npcs else ""))
                if name and (not first or _key(w) in speakers):
                    kind, target = "talk", name
                    break
            if target:
                break
        if not target or any(st.get("defeat") == target for st in out):       # уже переможений — його сцена звучить далі
            wait += lines
            continue
        if out and _key(out[-1].get(kind, "")) == _key(target):
            out[-1]["lines"] = (out[-1]["lines"] + lines)[:12]                # той самий персонаж поспіль — розмова триває
            continue
        txt = str(sc.get("action") or sc.get("place") or "").strip() or (("Перемогти: " if kind == "defeat" else "Зустріти: ") + target)
        out.append({"text": txt[:100], kind: target[:40], "env": scene_env(sc), "place": str(sc.get("place") or "").strip()[:40],
                    "lines": lines, **({"before": wait[:8]} if wait else {})})
        wait = []
    out = out[:6]
    if out and wait:
        out[-1]["after"] = wait[:8]
    return out


def story_steps(scenes: list[dict], objects: list[dict], agent_steps: list[dict]) -> tuple[list[dict], list[dict]]:
    """Сцени місця + персонажі рівня → (кроки для гри, ті самі кроки з місцями для розстановки)."""
    from .places import keep_steps
    named = lambda roles: {_key(o.get("name")): str(o["name"]) for o in objects if o.get("role") in roles and o.get("name") and not o.get("of")}  # noqa: E731
    hero = next((str(o.get("name") or "") for o in objects if o.get("role") == "player"), "")
    scen = quest_from_scenes({"scenes": scenes}, None, hero, named(("npc",)), named(("enemy", "boss")))
    if not scen:
        return [], []
    done = {st["defeat"] for st in scen if "defeat" in st}
    rest = [st for st in agent_steps if st.get("defeat") not in done]
    steps = [{k: v for k, v in st.items() if k in ("text", "talk", "defeat", "lines", "before", "after") and v} for st in scen]
    return keep_steps(steps, rest, objects), scen


def exchange_for(b: dict | None, chapter: int, name: str) -> list[dict]:
    """Уся розмова сцени, де бере участь цей персонаж: [{who, text}] по порядку —
    обмін репліками між персонажами (і героєм), дослівно з казки. Загальне для будь-якої гри."""
    key = _key(name)
    if not key or not b:
        return []
    for sc in scenes_of(b, chapter):
        if not _match(name, {_key(w): w for w in people(sc)}):
            continue
        out: list[dict] = []
        for ln in sc.get("lines") or []:
            w = (ln.get("who") or "").strip()
            t = (ln.get("text") or "").strip()
            if t:
                out.append({"who": w[:40], "text": t[:240]})
        if out:
            return out[:8]
    return []


def lines_for(b: dict | None, chapter: int, name: str) -> list[str]:
    """Дослівні репліки, які персонаж «name» каже у сценах розділу (для діалогу в грі)."""
    key = _key(name)
    if not key or not b:
        return []
    out: list[str] = []
    for sc in scenes_of(b, chapter):
        for ln in sc.get("lines") or []:
            w = _key(ln.get("who"))
            if w and (w == key or w in key or key in w):
                t = (ln.get("text") or "").strip()
                if t and t not in out:
                    out.append(t)
    return out[:8]


def sketch(e: dict) -> str:
    """Поточний (вибраний) ескіз запису."""
    sk = e.get("sketches") or []
    i = e.get("pick", -1)
    return sk[i]["svg"] if sk and 0 <= i < len(sk) else ""


# ---------------------------------------------------------------- запити до ШІ
JSON_SHAPE = (
    '{"chapters": [{"title": "коротка назва", "summary": "що відбувається, де, мета гравця", '
    '"mood": "настрій і музика: тривожно / весело / урочисто…"}], '
    '"characters": [{"name": "ім\'я українською", "en": "english name for 3D", "desc": "зовнішність: зріст, '
    'кольори, одяг, що в руках, характер", "role": "герой|друг|ворог|нейтральний", '
    '"alive": "людина|чотирилапе|птах|котиться|стрибає", "chapters": [1, 2]}], '
    '"objects": [{"name": "…", "en": "…", "desc": "вигляд, матеріал, кольори, розмір", "chapters": [1]}], '
    '"places": [{"name": "…", "desc": "земля, рослини, небо, пора дня, погода", "chapters": [1]}], '
    '"items": [{"name": "…", "en": "…", "desc": "що це й навіщо герою", "chapters": [1]}], '
    '"scenes": [{"chapter": 1, "place": "де відбувається (місце з твору)", '
    '"who": "хто в сцені", "action": "що відбувається за твором", '
    '"player": "що робить гравець у цій сцені", '
    '"look": "уяви й опиши, як сцена виглядає: обстановка, предмети, світло, настрій", '
    '"lines": [{"who": "хто каже (ім\'я персонажа)", "text": "ДОСЛІВНА репліка з тексту твору"}], '
    '"cite": "дослівна цитата з твору, на якій спирається ця сцена"}]}'
)


def draft_prompt(story_md: str, passport_md: str, chapters_rule: str, tale: str = "") -> str:
    src = ("Ось сюжет гри, складений з книги:\n" + story_md[:9000]) if story_md.strip() else \
        "Книги чи тексту немає — вигадай усе в дусі паспорта гри, не відходь від нього."
    if tale.strip():
        src += ("\n\nПОВНИЙ ТЕКСТ ТВОРУ (бери сцени й ДОСЛІВНІ репліки звідси):\n" + tale.strip()[:12000])
    return ("[[plan:characteristics]] Склади «Характеристику гри» — її побачить і поправить розробник ДО будівництва, "
            "а потім усі розділи гри братимуть персонажів, об'єкти й місця лише звідси.\n"
            f"{src}\n\nПаспорт гри:\n{passport_md[:5000]}\n\n"
            f"Розділи: {chapters_rule}. Персонажі: усі, хто діє (герой, друзі, вороги), до 10. Об'єкти: будівлі й "
            "великі речі світу саме цього твору (дім, міст, корабель, вежа, дерево…), до 12. Місця: де відбуваються рівні, до 6. Предмети: що "
            "герой збирає чи використовує, до 8. Опис зовнішності — конкретний (кольори, зріст, одяг, що в руках), "
            "щоб за ним можна було намалювати. «alive» — як рухається персонаж; якщо у творі річ, рослина чи їжа оживає й "
            "говорить — вона персонаж. «chapters» — номери розділів, де з'являється.\n"
            "НАЙГОЛОВНІШЕ — «scenes»: розпиши твір по сценах ПО ПОРЯДКУ, як режисер розкадровку. Кожна сцена — "
            "один епізод твору (подія, зустріч, зміна місця). Для кожної сцени: місце, "
            "хто там, що відбувається, що робить гравець, і «look» — уяви й опиши, як сцена виглядає. У «lines» — "
            "діалог сцени: кожна репліка з ІМЕНЕМ персонажа й ДОСЛІВНИМ текстом із твору. Бери лише ті репліки, що "
            "справді є в тексті; нових слів не вигадуй. Нема мови в сцені — лишай «lines» порожнім. У «cite» — "
            "дослівну цитату, на якій сцена спирається. Нічого не вигадуй поза твором.\n"
            "Відповідай ЛИШЕ JSON такого вигляду:\n" + JSON_SHAPE)


def scenario_prompt(story_md: str, passport_md: str, tale: str = "") -> str:
    """Запит лише сценарію (сцени) — для кнопки «Розписати сценарій» у вікні характеристики."""
    src = tale.strip()[:12000] if tale.strip() else story_md[:9000]
    body = re.search(r'"scenes": (\[.*\}\])\}', JSON_SHAPE)
    return ("[[plan:scenario]] Розпиши твір по сценах ПО ПОРЯДКУ, як режисер розкадровку. Кожна сцена — один епізод "
            "твору. Для кожної: місце, хто там, що відбувається, що робить гравець, і «look» — уяви й опиши, як "
            "сцена виглядає. У «lines» — діалог: кожна репліка з ІМЕНЕМ персонажа й ДОСЛІВНИМ текстом із твору (лише "
            "справжні репліки, нових не вигадуй; нема мови — порожньо). У «cite» — дослівну цитату, на якій сцена "
            "спирається. Нічого не вигадуй поза твором.\n\nТВІР:\n" + src + "\n\nПаспорт:\n" + passport_md[:3000]
            + "\n\nВідповідай ЛИШЕ JSON: {\"scenes\": " + (body.group(1) if body else "[]") + "}")


def scenario_review_prompt(edited: str, passport_md: str = "", tale: str = "") -> str:
    """«Перевірити»: розробник відредагував сценарій — агент виправляє помилки, зберігаючи його задум."""
    body = re.search(r'"scenes": (\[.*\}\])\}', JSON_SHAPE)
    return ("[[plan:scenario_review]] Розробник відредагував сценарій гри. Виправ помилки (орфографія, "
            "узгодженість, порядок сцен), але ЗБЕРЕЖИ його задум і всі зміни — нічого не викидай без потреби й "
            "не додавай подій, яких він не писав. Діалоги лиши дослівними. Поверни ЧИСТИЙ сценарій у форматі сцен.\n\n"
            "ВІДРЕДАГОВАНИЙ СЦЕНАРІЙ:\n" + edited.strip()[:12000]
            + ("\n\nОРИГІНАЛ ТВОРУ (лише для звірки):\n" + tale.strip()[:6000] if tale.strip() else "")
            + ("\n\nПаспорт:\n" + passport_md[:2000] if passport_md.strip() else "")
            + "\n\nВідповідай ЛИШЕ JSON: {\"scenes\": " + (body.group(1) if body else "[]") + "}")


def parse_scenes(text: str) -> list[dict]:
    data = _json(text)
    if not isinstance(data, dict):
        return []
    return normalize({"scenes": data.get("scenes") or []}).get("scenes", [])


def propose_prompt(b: dict, section: str) -> str:
    title = dict(SECTIONS).get(section, section)
    have = ", ".join(e.get("name") or e.get("title", "") for e in b.get(section) or []) or "нічого"
    shape = re.search(r'"' + section + r'": (\[.*?\}\])', JSON_SHAPE)
    return (f"[[plan:characteristics_more]] Запропонуй ще 2–4 записи для розділу «{title}» Характеристики гри, "
            f"щоб пасували до сюжету й паспорта. Уже є: {have} — їх не повторюй.\n"
            f"Відповідай ЛИШЕ JSON: {{\"{section}\": {shape.group(1) if shape else '[]'}}}")


def parse_draft(text: str) -> dict | None:
    data = _json(text)
    if not isinstance(data, dict) or not (any(data.get(s) for s, _t in SECTIONS) or data.get("scenes")):
        return None
    return normalize(data)


def parse_more(text: str, section: str) -> list[dict]:
    data = _json(text)
    if not isinstance(data, dict):
        return []
    return normalize({section: data.get(section) or []}).get(section, [])


def _json(text: str):
    t = str(text or "")
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", t, re.S)
    raw = m.group(1) if m else t[t.find("{"): t.rfind("}") + 1] if "{" in t else ""
    try:
        return json.loads(raw)
    except ValueError:
        return None


SKETCH_SYSTEM = ("Ти — художник концепт-артів для 3D-ігор. Малюєш ескізи у форматі SVG простими фігурами "
                 "(кола, еліпси, прямокутники, многокутники, контури) з пласкими кольорами — так, щоб за ескізом "
                 "3D-художник міг зібрати низькополігональну модель із простих форм.")


def sketch_prompt(section: str, e: dict, style: str = "", prev_svg: str = "", change: str = "") -> str:
    kind = "персонажа" if section == "characters" else "об'єкта"
    motion = f" Рухається: {e['alive']}." if section == "characters" and e.get("alive") else ""
    p = (f"Намалюй ескіз {kind} гри «{e.get('name', '')}»: {e.get('desc', '')}.{motion}\n"
         f"Стиль гри: {style or 'казковий низькополігональний, м’які кольори, як у мультфільмі'}.\n"
         "Вимоги: SVG viewBox=\"0 0 512 512\"; увесь " + ("персонаж на повний зріст, спереду, трохи збоку"
                                                        if section == "characters" else "об'єкт цілком, спереду-збоку")
         + "; світлий однотонний фон; 15–60 фігур; характерні деталі й кольори з опису; без тексту й підписів; "
           "кольори — атрибутом fill (без <style> і <use>); без зображень, шрифтів, скриптів і посилань.")
    if prev_svg and change:
        p += f"\nПопередній ескіз:\n```svg\n{prev_svg[:6000]}\n```\nРозробник просить: {change}. Зміни ескіз відповідно."
    p += "\nВідповідай ЛИШЕ кодом SVG у блоці ```svg … ```."
    return p


_SVG_BAD = re.compile(r"<\s*(script|foreignObject|iframe|object|embed|image|use|style)\b.*?(</\s*\1\s*>|/>)",
                      re.I | re.S)


def extract_svg(text: str) -> str:
    """SVG з відповіді ШІ, очищений: без скриптів, подій, зовнішніх посилань і вбудованих картинок."""
    t = str(text or "")
    m = re.search(r"<svg\b.*?</svg\s*>", t, re.S | re.I)
    if not m:
        return ""
    svg = m.group(0)
    for _ in range(3):
        svg = _SVG_BAD.sub("", svg)
    svg = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", svg, flags=re.I)
    svg = re.sub(r"\s(?:xlink:)?href\s*=\s*(\"[^\"#][^\"]*\"|'[^'#][^']*')", "", svg, flags=re.I)
    svg = re.sub(r"<!DOCTYPE[^>]*>|<!ENTITY[^>]*>", "", svg, flags=re.I)
    if "xmlns=" not in svg[:200]:
        svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    if "viewBox" not in svg[:300]:
        svg = svg.replace("<svg", '<svg viewBox="0 0 512 512"', 1)
    return svg if len(re.findall(r"<(rect|circle|ellipse|polygon|path|line|polyline)\b", svg, re.I)) >= 3 else ""


# ---------------------------------------------------------------- зв'язок із розділами й агентом
def approve(root, b: dict | None = None) -> dict | None:
    """Розробник затвердив: розділи → design/story.md (саме їх гра й будуватиме)."""
    b = b or load(root)
    if not b:
        return None
    b["status"] = APPROVED
    save(root, b)
    write_story(root, b)
    return b


def skip(root, why: str = "") -> None:
    save(root, {"status": SKIPPED, "source": why})


def write_story(root, b: dict) -> None:
    if not b.get("chapters"):
        return
    from . import story as story_mod
    block = "## Розділи\n" + "\n".join(
        f"{i}. **{c['title']}** — {c.get('summary', '')}" + (f" (настрій: {c['mood']})" if c.get("mood") else "")
        for i, c in enumerate(b["chapters"], 1))
    p = Path(root) / story_mod.STORY_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    old = p.read_text(encoding="utf-8") if p.exists() else "# Сюжет гри\n"
    old = re.sub(r"^#{2,3}\s*Розділи[^\n]*\n.*?(?=^#{1,3}\s|\Z)", "", old, flags=re.M | re.S).rstrip()
    p.write_text(old + "\n\n" + block + "\n", encoding="utf-8")


def _in_chapter(e: dict, n: int) -> bool:
    ch = e.get("chapters") or []
    return not ch or n in ch


def design_context(b: dict | None, n: int) -> str:
    """Для дизайну розділу n: кого й що розробник затвердив — брати саме це, з цими англійськими назвами."""
    if not b or b.get("status") != APPROVED:
        return ""
    lines = []
    people = []            # люди без власної моделі — вбудований охайний персонаж (shape character)
    for e in b.get("characters") or []:
        if not _in_chapter(e, n):
            continue
        mv = f"живий: {e['alive']}" if e.get("alive") else "річ"
        if e.get("alive") == "людина" and not e.get("model"):
            people.append(f"- {e['name']} — {e.get('role', '')}: {e.get('desc', '')[:160]}")
        else:
            lines.append(f"- {e['en']} | {e['name']} — {e.get('role', '')}: {e.get('desc', '')[:160]} | {mv}")
    for e in b.get("objects") or []:
        if _in_chapter(e, n):
            lines.append(f"- {e['en']} | {e['name']}: {e.get('desc', '')[:160]} | річ")
    for e in b.get("items") or []:
        if _in_chapter(e, n):
            lines.append(f"- {e['en']} | {e['name']} — предмет: {e.get('desc', '')[:120]} | річ")
    places = [f"- {e['name']}: {e.get('desc', '')[:200]}" for e in b.get("places") or [] if _in_chapter(e, n)]
    if not lines and not places and not people:
        return ""
    out = "\n\nХАРАКТЕРИСТИКА ГРИ (затвердив розробник — це головне джерело)."
    if people:
        out += ("\nЛюдей зі списку малюй shape character (вбудований охайний персонаж з анімацією ходьби), "
                "а «color» бери під опис їхнього одягу — НЕ замовляй для них окремих моделей:\n" + "\n".join(people))
    if lines:
        out += ("\nУ «## Моделі» використай ці рядки саме з цими англійськими назвами (можна додати дрібні "
                "речі, яких тут немає):\n" + "\n".join(lines))
    if places:
        out += "\nМісця розділу (земля, рослини, небо, пора дня — бери звідси для «## Текстури» й «## Небо»):\n" + \
               "\n".join(places)
    ch = (b.get("chapters") or [])[n - 1:n]
    if ch and ch[0].get("mood"):
        out += f"\nНастрій розділу: {ch[0]['mood']} — під нього музика й небо."
    return out


def find_entry(b: dict | None, query: str) -> tuple[str, dict] | None:
    """Запис характеристики для моделі з дизайну («grey wolf» → вовк)."""
    if not b or b.get("status") != APPROVED:
        return None
    q = re.sub(r"[^a-z0-9 ]+", " ", str(query or "").lower()).split()
    if not q:
        return None
    best = None
    for sec in ("characters", "objects", "items"):
        for e in b.get(sec) or []:
            en = e.get("en", "").split()
            if en == q:
                return sec, e
            if en and (set(en) <= set(q) or set(q) <= set(en)):
                best = best or (sec, e)
    return best


def entry_by_id(b: dict, eid: str) -> tuple[str, dict] | None:
    for sec, _t in SECTIONS:
        for e in b.get(sec) or []:
            if e.get("id") == eid:
                return sec, e
    return None


def sketch_file(root, e: dict, ext: str = "png") -> Path:
    return Path(root) / SKETCH_DIR / f"{e.get('en', 'x').replace(' ', '_')}.{ext}"


def workshop_why(e: dict) -> str:
    return (f"{e.get('name', '')}: {e.get('desc', '')}").strip()[:400]


def sketch_png(root, e: dict) -> str:
    """Знімок прийнятого ескізу (PNG поруч з SVG), якщо станція його зберегла."""
    p = sketch_file(root, e)
    return str(p) if p.is_file() else ""


def summary(b: dict | None) -> str:
    if not b:
        return ""
    parts = []
    ns = len(b.get("scenes") or [])
    if ns:
        parts.append(f"сцени: {ns}")
    for sec, title in SECTIONS:
        n = len(b.get(sec) or [])
        if n:
            parts.append(f"{title.split(' ', 1)[1].lower()}: {n}")
    return ", ".join(parts)
