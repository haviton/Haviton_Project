"""Події за сценарієм: те, що в творі СТАЄТЬСЯ (схопив і поніс, з'явився, пішов геть, підійшов), гра розігрує сама."""
from __future__ import annotations

import re

# порядок важливий: «прилетіла й забрала» — це передусім «забрала»
VERBS = {
    "grab": ("крад", "викрад", "хапа", "схопи", "забира", "забрав", "забрала", "тягне", "тягну", "відносить", "віднесл", "несе", "понес"),
    "leave": ("тікає", "втік", "втеч", "зника", "зникл", "відліта", "відлеті", "пішов", "пішла", "покида", "відпливає"),
    "appear": ("приліта", "прилеті", "прибіга", "прибіг", "з'явля", "з'явив", "з'явил", "приход", "прийшов", "прийшла",
               "припливає", "вилаз", "вискочи"),
    "approach": ("підход", "підійш", "підпов", "наближа", "підліт", "підплив", "кличе", "покликав"),
}


def act_of(text: str) -> str:
    words = re.findall(r"[\w'ʼ’]+", str(text).lower().replace("ʼ", "'").replace("’", "'"))
    for act, stems in VERBS.items():
        for i, w in enumerate(words):
            if w.startswith(stems) and "не" not in words[max(0, i - 2):i]:     # «не прийшла» — не подія
                return act
    return ""


def _names(sc: dict) -> list[str]:
    who = sc.get("who")
    who = who if isinstance(who, list) else re.split(r"[,;]| та | і | й ", str(who or ""))
    return [str(w).strip() for w in who if str(w).strip()]


_ENDS = ("ами", "ями", "ові", "еві", "єві", "ою", "ею", "єю", "ах", "ях", "ам", "ям", "ом", "ем", "єм",
         "ий", "ій", "ої", "а", "я", "у", "ю", "и", "і", "ї", "е", "є", "о", "ь")


def _stem(w: str) -> str:
    for end in _ENDS:
        if w.endswith(end) and len(w) - len(end) >= 3:
            w = w[:-len(end)]
            break
    return w[:-1] + "к" if w.endswith(("нц", "чц")) else w


def same(a: str, b: str) -> bool:
    """«Жаба» і «стара жаба» — одна особа; «стара жаба» і «стара миша» — різні."""
    stems = lambda s: {_stem(w) for w in re.findall(r"\w{3,}", str(s).lower())}
    x, y = stems(a), stems(b)
    if len(x) > len(y):
        x, y = y, x
    return bool(x) and x <= y


def events(scenes: list[dict], objects: list[dict], quest_talk: list[str] | None = None) -> list[dict]:
    npcs = [str(o.get("name") or "") for o in objects if o.get("role") == "npc" and o.get("name")]
    out, used = [], set()
    for sc in scenes:
        text = str(sc.get("action") or "").strip()
        act = act_of(text)
        if not act:
            continue
        actor = next((n for w in _names(sc) for n in npcs if same(w, n) and n not in used), "")
        if not actor:
            continue
        # «схопити» грається над героєм: потрібен іще хтось, крім персонажів рівня, — інакше несуть річ
        if act == "grab" and all(any(same(w, n) for n in npcs) for w in _names(sc)):
            continue
        used.add(actor)
        # хто йде геть, а з ним ще треба поговорити — піде після розмови
        when = "talk" if act == "leave" else "near"
        step = next((i for i, n in enumerate(quest_talk or []) if same(n, actor)), 0)
        out.append({"who": actor, "act": act, "when": when, "step": step, "text": text[:140]})
    return out[:4]


def missing(scenes: list[dict], objects: list[dict], made: list[dict], hero: str = "") -> list[str]:
    """Чого зі сцен у рівні нема — без ШІ й без витрат."""
    here = [str(o.get("name") or "") for o in objects if o.get("name")]
    out = []
    for i, sc in enumerate(scenes, 1):
        for who in _names(sc):
            if not (hero and same(who, hero)) and not any(same(who, n) for n in here):
                out.append(f"сцена {i}: немає персонажа «{who}»")
        text = str(sc.get("action") or "")
        if act_of(text) and not any(e.get("text") == text[:140] for e in made):
            out.append(f"сцена {i}: дію «{text[:60]}» гра не розіграє")
    return list(dict.fromkeys(out))[:12]


_LATIN = dict(zip("абвгґдезиіклмнопрстуфй", "abvhgdezyiklmnoprstufi"))
_LATIN.update({"є": "ie", "ж": "zh", "ї": "i", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ю": "iu", "я": "ia",
               "ь": "", "'": ""})


def _latin(name: str) -> str:
    return "".join(_LATIN.get(c, c) for c in name.lower())


def missing_things(entries: list[dict], objects: list[dict]) -> list[str]:
    """Речі й предмети з характеристики розділу, яких нема в жодному його рівні."""
    have = [" ".join(str(o.get(k) or "") for k in ("name", "item", "id", "asset")).replace("_", " ").replace("/", " ")
            for o in objects]
    return [f"немає речі «{e['name']}»" for e in entries
            if e.get("name") and not any(same(e["name"], h) or (e.get("en") and same(e["en"], h))
                                               or _stem(_latin(e["name"]))[:6] in h.lower() for h in have)]
