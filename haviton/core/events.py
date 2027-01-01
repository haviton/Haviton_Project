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
            if not w.startswith(stems) or "не" in words[max(0, i - 2):i]:     # «не прийшла» — не подія
                continue
            if act == "leave" and re.fullmatch(r"\w+ти", " ".join(words[i + 1:i + 2])):
                continue                                                       # «пішла спати» — лишається тут
            return act
    return ""


_HERO = re.compile(r"(його|її|геро\w*|дівч\w*|хлопч\w*|хлопц\w*|хлопе\w*|дит\w*|маля\w*|мал(ого|у)|юнак\w*|юнг\w*|принц\w*|принцес\w*|him|her|hero|boy|girl|child)")


def _after(text: str, act: str) -> list[str]:
    """Слова після дії — кого чи що схопили."""
    words = re.findall(r"[\w'ʼ’]+", str(text).lower().replace("ʼ", "'").replace("’", "'"))
    at = next((i for i, w in enumerate(words) if w.startswith(VERBS[act])), len(words))
    return words[at + 1:]


def takes_hero(sc: dict, actor: str, hero: str) -> bool:
    """Чи хапають саме героя: «Жаба хапає дівчинку» — так, «Дід тягне ріпку» чи «Іван забрав меч» — ні."""
    from . import casting
    text = str(sc.get("action") or "")
    near = _after(text, "grab")[:4]
    if hero and same(hero, actor):
        return False                                   # герой сам щось несе
    if hero and any(same(w, part) for w in near for part in str(hero).split() if len(part) > 2):
        return True
    for i, w in enumerate(near):
        # «її скарб» — ідеться про скарб; «схопила її й понесла» — про героїню
        if _HERO.fullmatch(w) and not (w in ("його", "її", "her") and i + 1 < len(near) and near[i + 1] not in ("й", "і", "та", "до", "в", "у", "на", "за", "геть", "з")):
            return True
    if hero:
        return False
    others = [n for n in _names(sc) if not same(n, actor)]
    proper = {w.lower() for w in re.findall(r"(?<=[а-яіїєґa-z,] )[А-ЯІЇЄҐA-Z][\w'ʼ’]+", text)}      # ім'я з великої літери: «схопила Колобка»
    if any(w in proper and same(w, n) for w in near for n in others):
        return True
    return any(any(same(w, n) for w in near) and (casting.is_person({"name": n}) or casting.animal_of({"name": n})) for n in others)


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
    if w.endswith(("нц", "чц")):
        w = w[:-1] + "к"
    # випадні й чергові голосні: колобок — колобка, заєць — зайця, кіт — кота
    w = re.sub(r"[оеє](?=[кцлнр]$)", "", w) if len(w) > 4 else w
    return re.sub(r"і(?=[^аеиоуіїєюя]+$)", "о", w.replace("йц", "ц").replace("єц", "ц"))


def same(a: str, b: str) -> bool:
    """«Жаба» і «стара жаба» — одна особа; «стара жаба» і «стара миша» — різні."""
    stems = lambda s: {_stem(w) for w in re.findall(r"\w{3,}", str(s).lower())}
    x, y = stems(a), stems(b)
    if len(x) > len(y):
        x, y = y, x
    return bool(x) and x <= y


def events(scenes: list[dict], objects: list[dict], quest_talk: list[str] | None = None) -> list[dict]:
    npcs = [str(o.get("name") or "") for o in objects if o.get("role") == "npc" and o.get("name")]
    hero = next((str(o.get("name") or "") for o in objects if o.get("role") == "player"), "")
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
        if act == "grab" and (all(any(same(w, n) for n in npcs) for w in _names(sc)) or not takes_hero(sc, actor, hero)):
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


_ADJ_WORD = re.compile(r".*(н|ов|ев|ськ|цьк)(ий|ій|а|я|е|є|і|их|ої)")


def _noun(name: str) -> str:
    """Головне слово назви латинкою: «Дерев'яні балки» → balk (у рівні це balka_1)."""
    ws = re.findall(r"[\w'ʼ’]{3,}", name.lower())
    while len(ws) > 1 and _ADJ_WORD.fullmatch(ws[0]):
        ws = ws[1:]
    return _latin(ws[0].replace("ʼ", "'").replace("’", "'"))[:4] if ws else ""


def missing_things(entries: list[dict], objects: list[dict]) -> list[str]:
    """Речі й предмети з характеристики розділу, яких нема в жодному його рівні."""
    have = [" ".join(str(o.get(k) or "") for k in ("name", "item", "id", "asset")).replace("_", " ").replace("/", " ")
            for o in objects]
    return [f"немає речі «{e['name']}»" for e in entries
            if e.get("name") and not any(same(e["name"], h) or (e.get("en") and same(e["en"], h))
                                               or _stem(_latin(e["name"]))[:6] in h.lower()
                                               or (len(_noun(e["name"])) > 3 and re.search(r"\b" + re.escape(_noun(e["name"])), h.lower())) for h in have)]
