"""Рівень за твором: упізнаємо, ЩО це за об'єкт (хата, тин, криниця, стежка, дід, вовк, Колобок), і даємо йому
власну гарну фігуру гри замість коробки чи випадкової моделі з бібліотеки.

Детерміновано, без ШІ: за назвами (укр, трансліт, англ) і розмірами. Працює і для нових рівнів, і для ігор,
зроблених раніше, — тому старий рівень гарнішає одразу після оновлення програми. Повторний запуск нічого не змінює.
Що людина змінила руками (design/manual_appearance.json), не чіпаємо.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from . import human, look, palette, recipes, sculpt

VERSION = 2

_LAT = {"kolobok": "колобок", "did": "дід", "didus": "дідусь", "dido": "дід", "baba": "баба", "babusia": "бабуся", "babusya": "бабуся",
        "maty": "мати", "mama": "мама", "tato": "тато", "batko": "батько", "divchynka": "дівчинка", "divchyna": "дівчина",
        "khlopchyk": "хлопчик", "hlopchyk": "хлопчик", "myslyvets": "мисливець", "lisorub": "лісоруб", "korol": "король",
        "tsar": "цар", "koroleva": "королева", "pryntsesa": "принцеса", "vidma": "відьма", "selianyn": "селянин",
        "pastukh": "пастух", "shapochka": "червона шапочка", "zaiets": "заєць", "zaiats": "заєць", "zaichyk": "зайчик", "zayets": "заєць",
        "vovk": "вовк", "vovchyk": "вовчик", "vedmid": "ведмідь", "vedmedyk": "ведмедик", "lys": "лис", "lysytsia": "лисиця",
        "lysychka": "лисичка", "kit": "кіт", "kotyk": "котик", "sobaka": "собака", "pes": "пес", "kin": "кінь", "korova": "корова",
        "svynia": "свиня", "vivtsia": "вівця", "koza": "коза", "mysha": "миша", "myshka": "мишка", "bilka": "білка", "yizhak": "їжак",
        "izhak": "їжак", "zhaba": "жаба", "zhabka": "жабка", "ptashka": "пташка", "ptakh": "птах", "horobets": "горобець",
        "kachka": "качка", "kurka": "курка", "piven": "півень", "huska": "гуска", "olen": "олень", "kaban": "кабан", "porosia": "порося"}
# точні форми слів → вид тварини. Не початки: «коз» ловив козака, «гус» — гусара, «кон» — конюха, «кот» — котляра
ANIMALS = [(re.compile(rx), kind) for rx, kind in (
    (r"заєць|зайц\w*|зайч\w*|заєч\w*|зайк\w*|крол(ик\w*|иц\w*|ен\w*|і|я|ю|ем|ь)|rabbits?|hares?|bunny", "rabbit"),
    (r"вовк(а|у|и|ом|ів|ові|ами|ах|ику?|ика|ики)?|вовч(ик\w*|иц\w*|ен\w*|ищ\w*|е)|wolf|wolves", "wolf"),
    (r"ведмід\w*|ведмед(я|і|ю|ем|ів|ик\w*|иц\w*)|ведмеж(а|ат(а|ам\w*|ах|к\w*)?)|bears?", "bear"),
    (r"лис(а|и|у|ом|ів|ові)?|лисиц\w*|лисич(к\w*|ок)|лисен(я|ят\w*)|лисик\w*|fox(es)?", "fox"),
    (r"кіт|кот(а|у|и|ом|ів|ові|ик\w*|ищ\w*|ен\w*)|кішк\w*|кицьк\w*|кошен\w*|cats?|kittens?", "cat"),
    (r"собак\w*|собац\w*|собач(к\w*|ок)|пес|песик\w*|пс(а|и|у|ом|ів|ові)|цуцен\w*|щен(я|ят\w*)|dogs?|pupp(y|ies)", "dog"),
    (r"олен(ь|я|ю|ем|і|ів|ят\w*|иц\w*|их\w*)|козул(я|і|ю|ею|ь)|deer", "deer"),
    (r"кін|кінь|кон(я|і|ю|ем|ей|ик\w*|ям\w*|ях)|лоша\w*|кобил\w*|жереб(ець|ц\w*|ч\w*)|horses?|pony", "horse"),
    (r"коров(а|и|у|ою|і|к\w*)|корів(к\w*)?|теля|телят(а|к\w*|ко)|бик(а|у|ом|и)?|бичок|бичк\w*|cows?|bulls?", "cow"),
    (r"свин(я|і|ю|ею|к(а|и|у|ою))|порос(я|ят\w*)|кабан(а|у|ом|и|ів|ч\w*)?|pigs?|boars?", "pig"),
    (r"вівц\w*|овеч(к\w*|ок)|баран(а|у|ом|и|ів|чик\w*|ець|ц\w*)?|ягн\w*|sheep|lambs?", "sheep"),
    (r"коз(а|и|у|ою|і|оньк\w*|очк\w*|ен\w*|лик\w*|лят\w*|ел)|козл(а|и|у|ом|ик\w*)|цап(а|у|ом|и|к\w*)?|goats?", "goat"),
    (r"миш(а|і|у|ею|ей|ка|ки|ку|кою|ці|ок|ен\w*)|мишенят\w*|mouse|mice|rats?|щур(а|у|ом|и|ик\w*)?|пацюк\w*", "mouse"),
    (r"білк(а|и|у|ою)|білц(і)|білоч(к\w*|ок)|squirrels?", "squirrel"),
    (r"їжа(к\w*|ч\w*)|hedgehogs?", "hedgehog"), (r"жаб(а|и|у|ою|і|к\w*|ен\w*)|ропух\w*|frogs?|toads?", "frog"),
    (r"качк(а|и|у|ою)|качур(а|у|ом|и|ик\w*)?|качен(я|ят\w*)|каченят\w*|гус(ак\w*|к(а|и|у|ою)|и|ей|ен(я|ят\w*)|очк\w*)|ducks?|goose|geese", "duck"),
    (r"курк(а|и|у|ою)|куроч(к\w*|ок)|курч(а|ат\w*)|квочк\w*|півен\w*|півн(я|і|ю|ем|ик\w*)|chickens?|roosters?|hens?", "chicken"),
    (r"птах(а|у|ом|и|ів)?|пташ(к\w*|ок|ен\w*|ин\w*)|птиц(я|і|ю|ею)|горобц\w*|горобе(ць|й)|горобч\w*|ворон(а|и|у|ою|ом|ен\w*)?|сорок(а|и|у|ою)|birds?|sparrows?|crows?", "bird"))]
# слова, поруч із якими тварина — лише ознака іншої речі («вовча нора», «собача будка»)
NOT_ANIMAL = ("нора", "лігво", "барліг", "будк", "гнізд", "cage", "house", "coop", "kennel", "nest")
PEOPLE = ("дід", "баб", "мати", "мама", "матір", "матус", "тато", "батьк", "дівч", "хлопч", "хлопе", "хлопц", "жінк", "чолов", "мислив", "лісоруб", "дроворуб",
          "корол", "цар", "принц", "князь", "княз", "відьм", "селян", "пастух", "шапочк", "онук", "онуч", "внук", "внуч", "син", "дочк", "доньк",
          "сестр", "брат", "дядьк", "тітк", "капітан", "коваль", "мельник", "козак", "козач", "богатир", "стражник", "солдат", "вчител", "грандма",
          "людин", "гусар", "конюх", "котляр", "кобзар", "чумак", "рибалк", "рибак", "матрос", "моряк", "пірат", "воєвод", "отаман", "гетьман", "лицар", "воїн", "вояк",
          "чарівник", "чарівниц", "чаклун", "учен", "студент", "лікар", "доктор", "детектив", "барон", "генерал", "офіцер", "кухар", "швець", "гончар", "бджоляр",
          "тесляр", "боєць", "бійц", "гладіатор", "рефері", "чемпіон", "суперник", "супротивник", "охорон", "тренер", "найман", "глядач", "бармен", "букмек", "натовп", "юрб", "публік", "ведуч", "командир", "сержант",
          "космонавт", "астронавт", "пілот", "інопланет", "прибул", "андроїд", "кіборг", "fighter", "gladiator", "referee", "champion", "soldier", "pilot", "alien",
          "сторож", "слуга", "служниц", "розбійник", "злодій", "лісник", "пекар", "купець", "астроном", "вершник", "свинар", "ведмежатник", "музик", "бандурист",
          "man", "woman", "boy", "girl", "grandm", "grandp", "granny", "king", "queen", "prince", "witch", "hunter", "farmer", "mother", "father")
HOUSE = ("хат", "будин", "будиноч", "khat", "hata", "hatk", "khyzh", "хиж", "cottage", "house", "izba", "cabin", "hut", "budyn", "дім", "dim")
SHED = ("курник", "kurnyk", "хлів", "khliv", "hliv", "сара", "sarai", "saraj", "комор", "komor", "стайн", "stain", "barn", "shed", "coop")
HOUSE_PART = ("dakh", "дах", "strikh", "стріх", "strikha", "roof", "vikn", "вікн", "window", "dver", "двер", "door", "ram", "komyn", "комин",
              "dymar", "димар", "chimney", "vikon", "лазівк", "lazivk", "stavn", "ставн", "віконн")
PATH = ("stezh", "стеж", "dorizh", "доріж", "doroh", "дорог", "дорозі", "shliakh", "шлях", "path", "road", "trail", "alley", "алея", "aleia")
FENCE = ("tyn", "тин", "plit", "pliot", "пліт", "плот", "parkan", "паркан", "ohorozh", "ogorozh", "огорож", "fence", "zahorozh", "загорож", "horozh")
WELL = ("krynyts", "krynyc", "kryntsia", "kryn", "криниц", "kolodiaz", "kolodyaz", "kolodaz", "колодяз", "well")
ARROW = ("strilk", "стрілк", "vistria", "вістр", "arrow", "pokazhch", "покажч")
GATE = ("vorot", "ворот", "vorit", "воріт", "brama", "брам", "gate", "arka", "арк", "hvirtk", "хвіртк", "khvirtk")
GOAL = ("goal", "tsil", "ціль", "цілі", "fin", "фініш", "vykhid", "вихід", "vyhid", "exit", "kinets", "кінець", "край", "krai", "kraj")
TREES = [(("верб", "verb", "willow"), "willow"), (("берез", "berez", "birch"), "birch"), (("топол", "topol", "poplar"), "poplar"),
         (("яблун", "yablun", "apple", "вишн", "vyshn", "cherry", "груш", "hrush", "pear"), "apple"),
         (("ялин", "yalyn", "ялиц", "yalyts", "сосн", "sosn", "pine", "spruce", "fir"), "pine"),
         (("дуб", "dub", "oak", "дерев", "derev", "tree", "липа", "lypa", "клен", "klen"), "tree")]
HATS = [(("червон", "шапочк", "каптур", "riding", "hood"), "hood"), (("корол", "цар", "принц", "княз", "king", "queen", "prince"), "crown"),
        (("бриль", "капелюх", "пастух", "селян", "farmer", "фермер"), "straw_hat"), (("вінок", "вінк", "wreath"), "wreath")]


# «лава біля колодязя» — це лава: усе після прийменника каже, ДЕ, а не ЩО
_WHERE = {"біля", "bilia", "bilya", "під", "pid", "над", "nad", "на", "na", "за", "za", "коло", "у", "в", "v", "u", "до", "do", "з", "z", "із", "зі", "зо",
          "перед", "pered", "near", "at", "on", "in", "by", "behind", "of", "for", "to"}


def words(o: dict) -> list[str]:
    out: list[str] = []
    for k in ("id", "name"):
        for i, w in enumerate(x for x in re.split(r"[\s_\-\d.,:;«»\"'()№/]+", str(o.get(k, "")).lower()) if x):
            if i and w in _WHERE:
                break
            out.append(w)
    return out + [w for x in out for w in _LAT.get(x, "").split()]


def has(ws: list[str], keys: tuple[str, ...]) -> bool:
    return any(w.startswith(k) for w in ws for k in keys)


def _nums(v, default):
    try:
        out = [float(x) for x in v][:3]
        return out if len(out) == 3 else list(default)
    except (TypeError, ValueError):
        return list(default)


_ADJ_M = re.compile(r".*(ий|ій)$")
_ADJ = re.compile(r".*(ий|ій|ої|ого|а|я|е|є|і|ї)$")
# перед назвою звіра це звертання, а не ім'я: «Пан Кріт», «Братик Вовк», «Король Лев»
_TITLE = ("пан", "дід", "братик", "брат", "кум", "дядечк", "дядьк", "цар", "корол", "містер", "принц", "доктор", "капітан", "сер", "пес")
_SURNAME = re.compile(r".*(ой|енко|евич|ович|ський|цький|ський|чук|щук|юк|ук|ова|ський)$")


def human_name(o: dict) -> bool:
    """«Тугар Вовк», «Джек Горобець», «Лев Толстой» — люди зі звіриним прізвищем чи іменем, а не звірі."""
    raw = [w for w in re.split(r"[\s«»\"'’,.]+", str(o.get("name", ""))) if w]
    if len(raw) != 2 or not all(w[:1].isupper() for w in raw):
        return False
    first, last = raw[0].lower(), raw[1].lower()
    beast = any(rx.fullmatch(last) for rx, _k in ANIMALS) or last in ("лев", "кріт", "орел", "сокіл", "беркут")
    if beast:                                      # ім'я на приголосний, не прикметник і не звертання
        adj = _ADJ if last[-1] in "ая" else _ADJ_M      # «Стара Миша» — звір, «Марта Вовк» — людина
        return not (adj.fullmatch(first) or first.startswith(_TITLE) or any(rx.fullmatch(first) for rx, _k in ANIMALS))
    return first in ("лев", "сокіл", "орел") and bool(_SURNAME.fullmatch(last))


def animal_of(o: dict) -> str:
    ws = words(o)
    if has(ws, NOT_ANIMAL) or human_name(o):
        return ""
    for w in ws:                                   # перше слово головне: «Кіт у чоботях», «Миша й жаба»
        for rx, kind in ANIMALS:
            if rx.fullmatch(w):
                return kind
    return ""


# зріст (висота спини) тварин у метрах — коли ШІ дав розміри людини чи коробки
TALL = {"rabbit": .5, "wolf": .95, "bear": 1.25, "fox": .65, "cat": .42, "dog": .65, "deer": 1.15, "horse": 1.45, "cow": 1.25, "pig": .7, "sheep": .8, "goat": .8,
        "mouse": .3, "squirrel": .4, "hedgehog": .35, "frog": .3, "duck": .45, "chicken": .5, "bird": .35}


def animal_leads(o: dict) -> bool:
    """«Вовчик-братик», «Лисичка-сестричка» — звір (перше слово головне); «Мисливець на вовків» — людина."""
    if human_name(o):
        return False
    ws = words({"name": o.get("name", "")})
    if len(ws) == 2 and ws[0].startswith(_TITLE) and animal_of({"id": ws[1]}):
        return True                                 # «Король Вовк», «Пан Цап»
    for key in ("name", "id"):
        for w in words({key: o.get(key, "")}):
            if animal_of({"id": w}):
                return True
            if is_person({"id": w}):
                return False
    return False


def _animal_size(o: dict, kind: str) -> None:
    z, want = _nums(o.get("size"), (1, 1, 1)), TALL.get(kind, .8)
    if not 0.55 * want <= z[1] <= 1.6 * want and o.get("role") != "boss":
        p = _nums(o.get("position"), (0, 0, 0))
        o["size"] = [round(want * .6, 2), want, round(want * 1.4, 2)]
        o["position"] = [p[0], round(max(p[1] - z[1] / 2, 0) + want / 2, 3), p[2]]


def is_person(o: dict) -> bool:
    ws = words(o)
    if len(ws) > 1:                                # «піратський корабель», «королівська печатка» — не людина
        ws = [w for w in ws if not re.fullmatch(r".*(ськ|цьк|зьк)(ий|а|е|і|ого|ої|ому|ій|им|ою|у)", w)]
    return human_name(o) or any(w == k or (len(k) >= 3 and w.startswith(k)) for w in ws for k in PEOPLE)


MALE_A = {"микола", "ілля", "кузьма", "сава", "лука", "хома", "фома", "слуга", "суддя", "воєвода", "дядя", "юнга", "староста", "нікіта", "микита", "данила", "гаврила", "кирила", "пилипа", "саша", "женя", "ваня", "петя", "вітя", "міша", "коля", "льова", "діма", "тьома"}
# вбрання за словами: (слова) → риси
COSTUMES = [(("пірат", "корсар", "розбійник", "pirat", "сільвер", "silver"), {"outfit": "pirate", "hat": "tricorne"}), (("капітан", "адмірал", "kapitan", "captain"), {"outfit": "pirate", "hat": "tricorne", "beard": True}),
            (("матрос", "моряк", "юнга", "sailor"), {"outfit": "sailor", "hat": "cap"}), (("лицар", "рицар", "стражник", "охорон", "вартов", "воїн", "knight", "guard", "lytsar"), {"outfit": "knight", "hat": "helmet"}),
            (("чарівник", "чаклун", "маг", "мерлін", "wizard", "charivnyk", "chaklun"), {"outfit": "wizard", "hat": "wizard_hat", "beard": True, "hair": "#e6e6e6"}), (("відьм", "чаклунк", "яга", "witch", "vidma", "yaha"), {"outfit": "wizard", "hat": "wizard_hat", "sex": "f"}),
            (("астронавт", "космонавт", "пілот", "astronaut", "kosmonavt"), {"outfit": "space", "hat": "space_helmet"}), (("поліц", "полісмен", "водій", "шофер", "police", "driver"), {"outfit": "modern", "hat": "cap"}),
            (("джентльмен", "детектив", "сищик", "пан", "граф", "барон", "gentleman", "detective"), {"outfit": "gentleman", "hat": "top_hat"}), (("султан", "шейх", "падишах", "аладд", "sultan"), {"outfit": "east", "hat": "turban"}),
            (("корол", "цар", "цариц", "принц", "князь", "княз", "king", "queen", "prince", "korol", "prynts", "tsar"), {"outfit": "royal"}),
            (("гном", "ельф", "gnome", "elf", "dwarf"), {"outfit": "gnome", "hat": "wizard_hat"})]


# у космосі й сучасному місті капітан — не пірат, а охоронець — не лицар у латах
_NOW = {"space": {"outfit": "space"}, "city": {"outfit": "modern"}}


def people_features(o: dict, extra: str = "", world: str = "village", culture: str = "ua", indoors: bool = False) -> dict:
    ws = words(o)
    text = " ".join(ws)
    feat = human.features(text, extra, str(o.get("role", "")))
    own = o.get("human")
    if isinstance(own, dict):
        feat.update(own)
    for keys, add in COSTUMES:
        if any(w == k or (len(k) >= 4 and w.startswith(k)) for w in ws for k in keys):
            if world in _NOW and add["outfit"] in ("pirate", "knight") and not has(ws, ("пірат", "pirat", "лицар", "рицар", "knight", "lytsar")):
                add = _NOW[world]
            feat = {**feat, **{k: v for k, v in add.items() if not (k == "beard" and feat.get("sex") == "f")}, **(own if isinstance(own, dict) else {})}
            feat["outfit"] = add["outfit"]
            if feat.get("hat") != "kerchief":
                feat.pop("kerchief", None)
            break
    if "outfit" not in feat:
        feat["outfit"] = "folk" if culture == "ua" else {"city": "modern", "space": "space", "castle": "royal" if has(ws, ("корол", "цар", "принц", "king", "queen", "prince")) else "plain",
                                                         "sea": "sailor", "desert": "east"}.get(world, "plain")
        if feat["outfit"] == "space" and not indoors:      # у приміщенні шолом ні до чого: видно обличчя
            feat.setdefault("hat", "space_helmet")
        if feat["outfit"] in ("modern", "space"):
            feat.pop("kerchief", None)
    if "hat" not in feat and not feat.get("kerchief"):
        for keys, hat in HATS:
            if has(ws, keys):
                feat["hat"] = hat
                break
    if "sex" not in feat:                          # ім'я на -а/-я — зазвичай дівчина чи жінка (Герда, Оля), крім винятків
        first = next((w for w in re.split(r"\W+", str(o.get("name", "")).lower()) if w), "")
        if re.search(r"[а-яіїєґ](а|я)$", first) and first not in MALE_A:
            feat["sex"] = "f"
    if feat.get("sex") == "f":
        feat.pop("beard", None)
    if feat.get("hat") == "hood":
        feat.setdefault("sex", "f")
        feat.setdefault("age", "child")
    return feat


def _use(o: dict, **new) -> None:
    """Нова фігура; що було — лишається в «was», щоб нічого не губити."""
    if "was" not in o:
        o["was"] = {k: o[k] for k in ("shape", "asset", "fit", "size", "position") if k in o}
    o.pop("asset", None)
    o.pop("fit", None)
    o.update(new)


def _support(o: dict, objs: list[dict]) -> float:
    """Висота того, на чому стоїть персонаж (лава, призьба); 0 — земля."""
    p, z = _nums(o.get("position"), (0, 0, 0)), _nums(o.get("size"), (1, 1, 1))
    top = 0.0
    for q in objs:
        if q is o or q.get("role") not in ("obstacle", "ground") or q.get("shape") in ("house", "hidden", "fence", "well", "tree", "pine"):
            continue
        a, b = _nums(q.get("position"), (0, 0, 0)), _nums(q.get("size"), (1, 1, 1))
        t = a[1] + b[1] / 2
        if abs(p[0] - a[0]) <= b[0] / 2 and abs(p[2] - a[2]) <= b[2] / 2 and top < t <= 1.3 and t <= p[1] + z[1] / 2:
            top = t
    return top


def _on_ground(o: dict) -> None:
    """Об'єкт, що наполовину «втонув» у землі (центр замість низу), ставимо на землю."""
    p, z = _nums(o.get("position"), (0, 0, 0)), _nums(o.get("size"), (1, 1, 1))
    if o.get("role") in ("water", "terrain", "ground", "checkpoint") or z[1] <= 0.12:
        return
    if -0.05 <= p[1] < z[1] * 0.5 - 0.12 and p[1] < 0.35:
        o["position"] = [p[0], round(z[1] * 0.5 + max(p[1], 0) * 0.2, 3), p[2]]


def recast(level: dict, manual: set[str] | None = None, moved: set[str] | None = None, godot_dir: Path | None = None,
           text: str = "", own: dict | None = None, allowed: dict | None = None) -> int:
    """Переосмислює об'єкти рівня на місці. Повертає, скільком дано власну фігуру.

    godot_dir — куди скульптор кладе виліплені речі; own — рецепти, які для цієї гри написав ШІ ({назва: рецепт}).
    """
    manual = manual or set()
    if str(level.get("room_kind", "")) in ("house", "") and (level.get("room_kind") or level.get("room")):
        from . import places                       # ігри версій до 133: «Підпільна арена» була хатою з вікнами
        kind = places.room_kind([{"place": str(level.get(k) or "")} for k in ("title", "chapter_title")])
        if kind not in ("house", "cave"):
            level["room_kind"] = kind
    view = look.settle(level, text)
    if palette.ensure(level) and allowed:        # прийоми картинки є в кожного рівня, і в давніше зробленого
        palette.mask(level["look"], allowed)
    world, culture = view["world"], view.get("culture", "")
    carve = _Carver(godot_dir, own or {}, world)
    objs = [o for o in level.get("objects", []) if isinstance(o, dict)]
    room = _room(objs)
    hand = {str(o.get("id")): list(o["position"]) for o in objs if str(o.get("id", "")) in (moved or set()) and isinstance(o.get("position"), list)}
    n = 0
    hero = next((o for o in objs if o.get("role") == "player"), None)
    hero_p = _nums((hero or {}).get("position"), (0, 0, 2))
    houses: list[tuple[dict, list[float]]] = []
    for o in objs:
        if str(o.get("id", "")) in manual:
            continue
        ws, role = words(o), str(o.get("role", "obstacle"))
        z, p = _nums(o.get("size"), (1, 1, 1)), _nums(o.get("position"), (0, 0, 0))
        shape = str(o.get("shape", ""))
        if role not in ("terrain", "water") and carve.take(o, ws, role, z, room):
            n += 1
            continue
        if shape == "sculpt" and o.get("file"):      # уже виліплено — лишаємо
            continue
        if role in ("terrain", "water", "pickup", "item", "goal", "hazard", "checkpoint"):
            if role == "goal" and shape not in ("gate", "house") and not room and z[1] < 4 and (has(ws, GATE) or (not o.get("asset") and has(ws, GOAL))):
                _use(o, shape="gate", size=[max(z[0], 2.4), 2.6, max(z[2], .8)] if z[0] * 1.3 >= z[2] else [max(z[0], .8), 2.6, max(z[2], 2.4)])
                o["position"] = [p[0], 1.3, p[2]]
                n += 1
            elif role == "item" and shape != "basket" and has(ws, ("кошик", "koshyk", "basket")):
                _use(o, shape="basket")
                n += 1
            if role in ("item", "goal"):
                _on_ground(o)
            continue
        living = role in ("player", "npc", "enemy", "boss", "critter") or (role == "decor" and (o.get("asset") or shape in ("character", "animal")))
        if living and max(z) <= 6:
            if has(ws, ("колоб", "kolob")):
                if shape != "kolobok":
                    _use(o, shape="kolobok")
                    n += 1
                continue
            kind = animal_of(o)
            if kind and (not is_person(o) or shape == "animal" or animal_leads(o)):
                if shape != "animal" or o.get("kind") != kind or o.get("asset"):
                    _use(o, shape="animal", kind=kind)
                    o.pop("human", None)
                    _animal_size(o, kind)
                    _on_ground(o)
                    n += 1
                continue
            if (is_person(o) and not (kind and animal_leads(o))) or (shape in ("character", "capsule") and role != "decor"):
                feat = people_features(o, "", world, culture, room)
                if shape != "character" or o.get("human") != feat or o.get("asset"):
                    _use(o, shape="character", human=feat)
                    n += 1
                top = _support(o, objs)              # по пояс у підлозі не стоїть ніхто, і герой теж
                if -z[1] * 0.5 <= p[1] and p[1] - z[1] * 0.5 < top - 0.12:
                    o["position"] = [p[0], round(top + z[1] / 2, 3), p[2]]
                continue
        if role not in ("obstacle", "decor", "ground") or shape in ("hidden", "sculpt"):
            continue
        flat = z[1] <= 0.13 and p[1] < 0.4
        if flat and has(ws, ARROW) and not room:
            _use(o, shape="hidden")
            n += 1
            continue
        if flat and max(z[0], z[2]) >= 3 and (has(ws, PATH) or (role == "ground" and max(z[0], z[2]) > 2.2 * min(z[0], z[2]))) and not room:
            _use(o, shape="path")
            n += 1
            continue
        if shape in ("path", "hidden", "fence", "well"):
            continue
        if has(ws, FENCE) and max(z[0], z[2]) >= 1.2 and min(z[0], z[2]) <= 0.9 and not room:
            _use(o, shape="fence", size=[z[0], max(0.8, min(z[1], 1.5)), z[2]])
            _on_ground(o)
            n += 1
            continue
        if has(ws, WELL) and not has(ws, ("stovp", "стовп", "dash", "дашо", "korb", "vidro", "відро", "дах", "лав", "bench")) and max(z[0], z[2]) >= 0.7:
            _use(o, shape="well", size=[max(1.3, z[0]), max(2.4, z[1]), max(1.3, z[2])])
            o["position"] = [p[0], o["size"][1] / 2, p[2]]
            for q in objs:                       # стовпчики, дашок і відро з коробок уже є у фігурі криниці
                if q is not o and str(q.get("role")) in ("decor", "obstacle") and str(q.get("id", "")) not in manual and has(words(q), WELL + ("korets", "корець", "vidro", "відро")) \
                        and _near(q, p, 1.6) and q.get("shape") != "well" and not has(words(q), ("лав", "bench", "lav")):
                    _use(q, shape="hidden")
            n += 1
            continue
        is_shed = has(ws, SHED)
        if (has(ws, HOUSE) or is_shed or shape == "house") and not has(ws, HOUSE_PART + FENCE + ("лав", "bench")) and not room:
            wide, thin = max(z[0], z[2]), min(z[0], z[2])
            wall = has(ws, ("stin", "стін", "wall", "fasad", "фасад"))
            if thin >= 2 and z[1] >= 1.6 and not wall:
                box = [p[0], p[2], z[0], z[2]]
                hgt = z[1] if o.get("was") else max(z[1], 2.2 if is_shed else min(wide * .72, 4.6))
                if not is_shed and culture != "ua" and _style(ws) != "wood" and carve.house(o, z, world):
                    houses.append((o, box))
                    n += 1
                    continue
                if shape != "house" or o.get("asset"):
                    _use(o, shape="house", style="shed" if is_shed else str(o.get("style") or _style(ws)), size=[z[0], round(hgt, 2), z[2]])
                    n += 1
                o["position"] = [p[0], round(o["size"][1] / 2, 3), p[2]]
                houses.append((o, box))
            elif thin < 0.9 and wide >= 5 and z[1] >= 2 and wall:      # сама лише стіна-декорація → ціла хата за нею
                deep = min(6.0, wide * 0.6)
                ax = 2 if z[0] >= z[2] else 0
                sgn = 1.0 if p[ax] >= hero_p[ax] else -1.0
                size = [z[0], round(z[1] * 1.6, 2), deep] if ax == 2 else [deep, round(z[1] * 1.6, 2), z[2]]
                q = list(p)
                q[ax] = round(p[ax] + sgn * (deep - thin) / 2, 3)
                q[1] = size[1] / 2
                _use(o, shape="house", style="khata", size=size, position=q)
                houses.append((o, [q[0], q[2], size[0] + .8, size[2] + .8]))
                n += 1
            continue
        for keys, kind in TREES:
            if has(ws, keys) and (shape in ("tree", "pine", "box", "cylinder", "") or o.get("asset")) and z[1] >= 1.5:
                want = "pine" if kind == "pine" else "tree"
                if o.get("species") != kind:
                    _use(o, shape=want, species=kind)
                    n += 1
                break
        if o.get("shape") in ("tree", "pine", "bush", "rock"):
            _on_ground(o)
        elif role == "obstacle" and o.get("asset"):
            _on_ground(o)
    for h, (cx, cz, w, d) in houses:              # дах, вікна й двері з коробок уже є у фігурі хати
        for q in objs:
            if q is h or str(q.get("role")) not in ("decor", "obstacle") or str(q.get("id", "")) in manual or not has(words(q), HOUSE_PART):
                continue
            qp = _nums(q.get("position"), (0, 0, 0))
            if abs(qp[0] - cx) <= w / 2 + 1.0 and abs(qp[2] - cz) <= d / 2 + 1.0 and q.get("shape") != "hidden":
                _use(q, shape="hidden")
    if not room:
        n += _road(level, objs, hero_p, moved or set())
        n += _open_fences(objs, hero_p)
        _clear_water(objs)
    for o in objs:                                # матеріал за назвою: стіна — побілка, лава — дерево, камінь — камінь
        if str(o.get("shape", "box")) in ("box", "cylinder", "") and not o.get("asset") and o.get("role") in ("obstacle", "decor", "ground") \
                and str(o.get("id", "")) not in manual:
            mat = _material(o)
            if not mat and not o.get("texture") and structural(words(o)) and max(_nums(o.get("size"), (1, 1, 1))) <= 16:
                mat = "stone" if world in ("castle", "city", "space", "cave", "desert", "mountain", "underwater") else "planks"
            if mat:
                o["mat"] = mat
    if room:                                      # дія в хаті: підлога — в стінах, а довкола справжній двір
        level["room"] = _walls(objs, hero_p)
        n += _furnish(objs, manual)
    if world == "sea":                            # корабель — на воді біля берега, а не посеред піску
        land = [_nums(o.get("position"), (0, 0, 0))[0] for o in objs if "/ship_" not in str(o.get("file", "")) and o.get("role") != "terrain"] or [0.0]
        for o in objs:
            if "/ship_" in str(o.get("file", "")) and o.get("role") in ("decor", "obstacle") and not o.get("afloat"):
                q, z = _nums(o.get("position"), (0, 0, 0)), _nums(o.get("size"), (1, 1, 1))
                q[0] = round((max(land) + 34.0) if q[0] > 0 else (min(land) - 34.0), 2)
                o.update(afloat=True, role="decor", position=[q[0], round(z[1] / 2 - 1.5, 2), q[2]])
    for o in objs:                                # куди людина поставила руками — там і стоїть
        if str(o.get("id")) in hand:
            o["position"] = hand[str(o.get("id"))]
    _ceiling_back(objs, moved or set(), hero_p)
    from . import groups                          # «Букмекери», «Натовп» — множина: поруч стає решта гурту
    groups.spread(level, moved)
    objs = [o for o in objs if not o.get("of")]
    carve.around(level, view)
    known = {id(q) for q in level.get("objects", [])}
    level.get("objects", []).extend(q for q in objs if id(q) not in known)
    level["cast"] = VERSION
    return n


def _wall_objs(objs: list[dict], p: list[float]) -> list[tuple[list[float], list[float]]]:
    out = []
    for o in objs:
        z, q = _nums(o.get("size"), (1, 1, 1)), _nums(o.get("position"), (0, 0, 0))
        if z[1] >= 2.2 and min(z[0], z[2]) <= 0.8 and max(z[0], z[2]) >= 1 and has(words(o), ("stin", "стін", "wall")) \
                and abs(q[0] - p[0]) < 16 and abs(q[2] - p[2]) < 20:
            out.append((q, z))
    return out


def _walls(objs: list[dict], p: list[float]) -> list[float]:
    w = _wall_objs(objs, p)
    return [round(v, 2) for v in (min(q[0] - z[0] / 2 for q, z in w), min(q[2] - z[2] / 2 for q, z in w),
                                  max(q[0] + z[0] / 2 for q, z in w), max(q[2] + z[2] / 2 for q, z in w))]


FURNITURE = [(("pich", "pech", "піч", "печ", "stove", "oven"), "stove"), (("stil", "стіл", "table"), "table"),
             (("lav", "лав", "bench", "oslin", "ослін", "taburet", "табурет", "stilets", "стілец"), "bench"),
             (("hlech", "глеч", "glech", "horsh", "горщ", "jug", "pot", "makitr", "макітр", "myska", "миск"), "jug"),
             (("skryn", "скрин", "zasik", "засік", "chest", "sunduk", "сундук"), "chest"),
             (("vikn", "вікн", "window"), "window"), (("rushn", "рушн", "towel"), "towel"),
             (("mish", "міш", "torb", "торб", "sack"), "sack"), (("lizh", "ліж", "bed", "pil", "піл"), "bed")]


def _furnish(objs: list[dict], manual: set[str]) -> int:
    """Піч, стіл, лави, глечики, скриня й вікно хати — справжніми фігурами, а не коробками."""
    n = 0
    big: list[tuple[dict, str]] = []
    for o in objs:
        if o.get("asset") or str(o.get("id", "")) in manual or o.get("role") not in ("obstacle", "decor", "item") \
                or str(o.get("shape", "box")) not in ("box", "cylinder", "sphere", "capsule"):
            continue
        ws, z = words(o), _nums(o.get("size"), (1, 1, 1))
        for keys, kind in FURNITURE:
            if ws and any(ws[0].startswith(k) for k in keys):
                part = len(ws) > 1 and has(ws[1:2], ("viz", "віз", "vika", "вік", "boro", "боро", "ram", "рам", "vohn", "vogn", "вогн", "kryshk", "криш"))
                small = min(z) < 0.12 and kind not in ("towel", "window")
                if part or (small and kind != "jug"):
                    if kind in ("stove", "chest", "window"):
                        _use(o, shape="hidden")   # візерунок, віко, рама — уже частина фігури
                    break
                if kind == "window" and z[1] < 0.5:
                    _use(o, shape="hidden")
                    break
                _use(o, shape=kind)
                big.append((o, kind))
                n += 1
                break
    return n


def road_x(z: float, z1: float) -> float:
    """Лагідний вигин дороги: прямо біля хати й біля цілі, хвилею посередині."""
    t = min(max(z / z1, 0.0), 1.0) if z1 else 0.0
    return round(3.4 * math.sin(z * 0.085) * min(1.0, t * 6, (1 - t) * 6), 2)


def _road(level: dict, objs: list[dict], hero: list[float], moved: set[str]) -> int:
    """Дорога казки: крізь усі сцени по порядку. Персонажі стоять обабіч неї, решта — не заважає пройти.

    Старі версії клали сцени в бік +z, а будували світ у бік −z: персонажі й ціль опинялися за краєм землі,
    в порожнечі. Такий рівень розвертаємо, щоб сцени й світ були в одному місці.
    """
    zones = [z for z in level.get("zones") or [] if isinstance(z, dict) and isinstance(z.get("c"), list) and len(z["c"]) >= 2]
    if not zones or any(o.get("points") for o in objs if o.get("shape") == "path"):
        return 0
    acting = ("npc", "goal", "enemy", "boss")
    still = [o for o in objs if o.get("role") not in (*acting, "player", "terrain")]
    behind = sum(1 for o in still if _nums(o.get("position"), (0, 0, 0))[2] < -2)
    if all(float(z["c"][1]) > 0 for z in zones) and behind * 2 >= len(still):
        for z in zones:
            z["c"] = [z["c"][0], -float(z["c"][1])]
        for o in objs:
            p = _nums(o.get("position"), (0, 0, 0))
            if o.get("role") in acting and p[2] > 3 and str(o.get("id", "")) not in moved:
                o["position"] = [p[0], p[1], -p[2]]
    goal = next((o for o in objs if o.get("role") == "goal"), None)
    gp = _nums((goal or {}).get("position"), (0, 0, float(zones[-1]["c"][1]) - 24))
    way = -1.0 if gp[2] < hero[2] else 1.0
    end = abs(gp[2])
    if end < 12:
        return 0
    far = max((way * _nums(o.get("position"), (0, 0, 0))[2] for o in still), default=0.0)
    k = min(max(end / far, 1.0), 4.0) if far > 8 else 1.0       # декорації, що збились біля старту, — уздовж усієї дороги
    pts = [[hero[0], hero[2]]]
    z = 6.0
    while z < end - 3:
        pts.append([road_x(z, end), round(way * z, 2)])
        z += 6.0 if end < 80 else end / 13
    pts += [[gp[0], gp[2]], [gp[0], round(gp[2] + way * 16, 2)]]
    for o in still:
        p = _nums(o.get("position"), (0, 0, 0))
        if str(o.get("id", "")) in moved:
            continue
        if o.get("shape") == "path":
            _use(o, shape="hidden")
            continue
        if k > 1.05 and way * p[2] > 9 and o.get("shape") not in ("house", "fence", "well"):
            p[2] = round(p[2] * k, 2)
        o["position"] = p
    side = 1.0
    for o in objs:
        role, p, sz = str(o.get("role")), _nums(o.get("position"), (0, 0, 0)), _nums(o.get("size"), (1, 1, 1))
        if str(o.get("id", "")) in moved or role in ("player", "goal", "terrain", "pickup", "checkpoint", "hazard", "ground") or o.get("shape") in ("path", "hidden"):
            continue
        if not -4 < way * p[2] < end + 14:
            continue
        cx = road_x(way * p[2], end)
        half = sz[0] / 2
        if role == "npc":
            side = 1.0 if p[0] > cx else -1.0
            off = max(2.3, half + 1.7)                # дракон чи восьминіг не перегороджує дороги
            if abs(p[0] - cx) > off + 0.9 or abs(p[0] - cx) < min(1.6, off) or half > 0.7:
                o["position"] = [round(cx + side * off, 2), p[1], p[2]]
        elif o.get("shape") == "fence" and sz[0] > sz[2]:
            continue                              # поперечний тин розступиться сам (_open_fences)
        elif role in ("obstacle", "decor", "water", "item", "critter"):
            need = half + (1.9 if role != "item" else 0.0)
            if sz[2] > 2.5:                           # довга річ (автобус) поруч із вигином — дорога може вигнутись у неї
                need += max(abs(road_x(way * p[2] + e * sz[2] / 2, end) - cx) for e in (-1, 1))
            if abs(p[0] - cx) < need:
                s = 1.0 if p[0] > cx else (-1.0 if p[0] < cx else side)
                o["position"] = [round(cx + s * (need + (0.6 if role != "item" else 1.2)), 2), p[1], p[2]]
    if str(zones[0].get("env")) == "home" and (level.get("look") or {}).get("culture") == "ua" and not any(o.get("shape") == "house" and abs(_nums(o.get("position"), (0, 0, 0))[2]) < 30 for o in objs):
        objs.append({"id": "khata_kazky", "name": "Хата", "role": "obstacle", "shape": "house", "style": "khata", "size": [7.0, 4.6, 5.0],
                     "position": [round(hero[0] - 7.4, 2), 2.3, round(hero[2] + way * 4.0, 2)]})      # казка починається вдома — дім має бути
    objs.append({"id": "doroha_kazky", "role": "decor", "shape": "path", "points": pts, "size": [2.2, 0.02, 2.2], "position": [hero[0], 0.02, hero[2]]})
    return 1


def _ceiling_back(objs: list[dict], moved: set[str], near: list[float]) -> None:
    """Стелю на «Карті» легко було зачепити мишею: якщо її зсунули, повертаємо над стіни кімнати."""
    wall = [o for o in objs if re.match(r"(stin|wall|стін)", str(o.get("id", "")).lower())]
    if len(wall) < 3:
        return
    xs, zs = [], []
    for o in wall:
        p, z = _nums(o.get("position"), (0, 0, 0)), _nums(o.get("size"), (1, 1, 1))
        xs += [p[0] - z[0] / 2, p[0] + z[0] / 2]
        zs += [p[2] - z[2] / 2, p[2] + z[2] / 2]
    w, d = max(xs) - min(xs), max(zs) - min(zs)
    for o in objs:
        z = _nums(o.get("size"), (1, 1, 1))
        if str(o.get("id", "")) in moved and re.match(r"(stel|ceil|стел)", str(o.get("id", "")).lower()) and z[0] >= w * .7 and z[2] >= d * .7:
            o["position"] = [round((min(xs) + max(xs)) / 2, 2), _nums(o.get("position"), (0, 0, 0))[1], round((min(zs) + max(zs)) / 2, 2)]


def _clear_water(objs: list[dict]) -> None:
    """Дерево посеред ставка — на берег."""
    ponds = [(_nums(o.get("position"), (0, 0, 0)), _nums(o.get("size"), (1, 1, 1))) for o in objs if o.get("role") == "water"]
    for o in objs:
        if o.get("shape") not in ("tree", "pine", "bush", "house", "well", "fence", "rock") or o.get("role") == "water" or o.get("shape") == "rock":
            continue
        p = _nums(o.get("position"), (0, 0, 0))
        for q, z in ponds:
            dx, dz = p[0] - q[0], p[2] - q[2]
            if abs(dx) < z[0] / 2 + 0.8 and abs(dz) < z[2] / 2 + 0.8:
                if z[0] - 2 * abs(dx) < z[2] - 2 * abs(dz):
                    p[0] = round(q[0] + (1 if dx >= 0 else -1) * (z[0] / 2 + 1.4), 2)
                else:
                    p[2] = round(q[2] + (1 if dz >= 0 else -1) * (z[2] / 2 + 1.4), 2)
                o["position"] = p


def _open_fences(objs: list[dict], hero: list[float]) -> int:
    """Тин, що перегороджує стежку, розступається: лишаємо прохід, щоб дорога вела крізь село, а не в паркан."""
    roads = []
    for o in objs:
        if o.get("shape") == "path":
            p, z = _nums(o.get("position"), (0, 0, 0)), _nums(o.get("size"), (1, 1, 1))
            if o.get("points"):
                for (ax, az), (bx, bz) in zip(o["points"], o["points"][1:], strict=False):
                    roads.append((min(ax, bx) - 1.1, max(ax, bx) + 1.1, min(az, bz), max(az, bz)))
                continue
            roads.append((p[0] - z[0] / 2, p[0] + z[0] / 2, p[2] - z[2] / 2, p[2] + z[2] / 2))
    n = 0
    for o in [q for q in objs if q.get("shape") == "fence" and not q.get("requires") and not q.get("gap")]:
        p, z = _nums(o.get("position"), (0, 0, 0)), _nums(o.get("size"), (1, 1, 1))
        a = 0 if z[0] >= z[2] else 2                 # вздовж якої осі тягнеться тин
        b = 2 - a
        lo, hi = p[a] - z[a] / 2, p[a] + z[a] / 2
        for x0, x1, z0, z1 in roads:
            r = {0: (x0, x1), 2: (z0, z1)}
            if not (r[b][0] <= p[b] <= r[b][1]) or r[a][1] - r[a][0] > 5:
                continue
            g0, g1 = (r[a][0] + r[a][1]) / 2 - 1.4, (r[a][0] + r[a][1]) / 2 + 1.4
            if g1 <= lo or g0 >= hi:
                continue
            left, right = max(0.0, g0 - lo), max(0.0, hi - g1)
            o["gap"] = True
            o.setdefault("was", {k: o[k] for k in ("shape", "size", "position") if k in o})
            parts = [(lo, left), (g1, right)]
            parts.sort(key=lambda q: -q[1])
            for i, (start, ln) in enumerate(parts):
                t = o if i == 0 else dict(o, id=f"{o.get('id', 'tyn')}_2")
                sz, ps = list(z), list(p)
                sz[a], ps[a] = round(ln, 3), round(start + ln / 2, 3)
                t["size"], t["position"] = sz, ps
                if i and ln >= 0.7 and not any(q.get("id") == t["id"] for q in objs):
                    objs.append(t)
            n += 1
            break
    return n


def _material(o: dict) -> str:
    from .dressing import material_query
    if has(words(o), ("pryzb", "призьб", "glyn", "глин")):
        return "clay"
    q = material_query(o)
    return {"plaster": "plaster", "thatch": "thatch", "wood floor": "planks", "wood": "wood", "wood planks": "planks", "rock": "stone",
            "stone wall": "stone", "bricks": "brick"}.get(q, "")


def _style(ws: list[str]) -> str:
    return "wood" if has(ws, ("izba", "cabin", "лісник", "мислив", "зруб", "дерев", "wood", "hunter")) else "khata"


def _near(o: dict, p: list[float], r: float) -> bool:
    q = _nums(o.get("position"), (0, 0, 0))
    return (q[0] - p[0]) ** 2 + (q[2] - p[2]) ** 2 <= r * r


def _room(objs: list[dict]) -> bool:
    """Дія всередині хати: герой оточений стінами з трьох і більше боків."""
    hero = next((o for o in objs if o.get("role") == "player"), None)
    if hero is None:
        return False
    p = _nums(hero.get("position"), (0, 0, 0))
    sides = set()
    for o in objs:
        z, q = _nums(o.get("size"), (1, 1, 1)), _nums(o.get("position"), (0, 0, 0))
        if o.get("was"):
            z, q = _nums(o["was"].get("size"), z), _nums(o["was"].get("position"), q)
        if z[1] < 2.2 or min(z[0], z[2]) > 0.8 or max(z[0], z[2]) < 2 or not has(words(o), ("stin", "стін", "wall")):
            continue
        ax = 0 if z[0] < z[2] else 2
        if abs(q[ax] - p[ax]) < 14:
            sides.add((ax, q[ax] > p[ax]))
    return len(sides) >= 3


def manual_ids(root: Path) -> set[str]:
    """Об'єкти, вигляд яких людина задала сама (модель чи фігуру), — їх не переосмислюємо."""
    try:
        data = json.loads((Path(root) / "design" / "manual_appearance.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {k.split("|", 1)[-1] for k, v in data.items() if isinstance(v, dict) and ({"asset", "shape", "kind"} & set(v))} \
        if isinstance(data, dict) else set()


# «рибалка» — не риба, «книгар» — не книга, «ключник» — не ключ
NOT_THING = ("рибал", "рибак", "рибач", "книгар", "ключник", "автор", "літакар", "замковий", "машиніст", "мостов", "корабельник", "мечник", "квіткар", "зміїн", "левко", "слонова", "ведмеж", "містер", "місто", "міста", "місті", "міськ")
WALK = ("ship", "bridge", "dock")                 # на це герой сходить ногами


class _Carver:
    """Дає об'єктам фігури скульптора: з бібліотеки рецептів або з рецептів, які ШІ написав для цієї гри."""

    def __init__(self, godot_dir: Path | None, own: dict, world: str):
        self.dir, self.own, self.world = Path(godot_dir) if godot_dir else None, own, world

    def _put(self, o: dict, name: str, recipe: dict, z: list[float], living: bool) -> bool:
        got = sculpt.store(self.dir, name, recipe) if self.dir else None
        if got is None:
            return False
        path, dim = got
        given = o.get("size") if not o.get("was") else (o["was"].get("size") or o.get("size"))
        z = _nums(given, z)
        plain = given is None or z == [1.0, 1.0, 1.0]
        if living:
            k = 1.0 if plain else min(max(z[1] / dim[1], 0.35), 4.0)
        else:                                      # річ — за найбільшим розміром, який назвав ШІ, але в межах здорового
            k = 1.0 if plain else min(max(max(z) / max(dim), 0.4), 3.0)
        size = [round(d * k, 3) for d in dim]
        p = _nums(o.get("position"), (0, 0, 0))
        low = p[1] - z[1] / 2
        base = 0.0 if low < 0.35 or size[1] > 1.6 else low          # на столі — на столі, на землі — на землі
        _use(o, shape="sculpt", file=path, size=size)
        if o.get("role") != "player":
            o["position"] = [p[0], round(base + size[1] / 2, 3), p[2]]
        o.pop("turn", None)
        o.pop("lib", None)
        if name in SIMPLE:
            o["lib"] = name
        if name in WALK:
            o["walk"] = True
        elif not living:                           # обличчям до гравця, що йде дорогою, а не спиною
            o["turn"] = 2 if max(size) > 4 or abs(p[0]) < 1 else (1.7 if p[0] > 0 else 2.3)
        return True

    def take(self, o: dict, ws: list[str], role: str, z: list[float], room: bool) -> bool:
        if o.get("shape") in ("sculpt", "hidden", "path") or self.dir is None or not ws:
            return False
        flat = z[1] <= 0.13 and max(z) > 1.5
        if flat and role == "ground":
            return False
        for key in (str(o.get("name", "")).lower().strip(), str(o.get("id", "")).lower().strip()):
            if key and self.own.get(key):            # рецепт, написаний саме для цієї гри, — найточніший
                return self._put(o, key, self.own[key], z, role in ("player", "npc", "enemy", "boss", "critter"))
        if flat or has(ws, NOT_THING) or (role == "ground" and not has(ws, ("міст", "mist", "bridge", "причал", "dock", "палуб", "корабл", "korabl", "ship"))):
            return False
        living = role in ("player", "npc", "enemy", "boss", "critter")
        if living and has(ws, ("русал", "rusal", "mermaid")):
            return self._put(o, "mermaid", recipes.mermaid(), z, True)
        if living and (has(ws, ("колоб", "kolob")) or animal_leads(o) or (is_person(o) and not recipes.find(ws[:1], True))):
            return False
        if has(ws, ("ніжках", "nizhkakh", "курячих", "kuriachykh")):
            return self._put(o, "chicken_hut", recipes.chicken_hut(), z, False)
        if has(ws, ("машин", "mashyn", "machine")):
            if has(ws, ("часу", "chasu", "time")):
                return self._put(o, "time_machine", recipes.time_machine(), z, False)
            if has(ws, ("швейн", "прал", "друк", "парова", "дивн", "чарівн", "sewing", "washing")):
                return False                           # це не авто — хай зліпить скульптор
        first = ws if living else ws[:1] + [w for w in ws if w in ws[1:2]]
        got = recipes.find(first, living)
        if got is None and not living and role == "decor":
            got = recipes.find(first, True)
        if got is None or (living and animal_of(o) and has(ws, ("зайч", "вовч", "лисич"))):
            return False
        fn = got[0]
        name = getattr(fn, "__name__", "rich")
        if name == "<lambda>":
            name = "budivlia"
        if name == "treasure" and room and role == "obstacle":
            return False                           # скриня в хаті — меблі, а не скарб
        if name == "dome" and self.world not in ("space", "underwater"):
            return False
        if name in ("castle", "lighthouse", "budivlia", "windmill", "pyramid", "ship") and max(z) < 3:
            z = [1.0, 1.0, 1.0]                    # замок завбільшки з табурет — ШІ просто не подумав про розмір
            o["size"] = z
        return self._put(o, name, fn(), z, living)

    def house(self, o: dict, z: list[float], world: str) -> bool:
        """Будинок за стилем світу: у місті — кам'яниця, у казці — фахверк, на іншій планеті — купол."""
        style = {"city": ("city1", "city2", "city3")[abs(int(z[0] * 10 + _nums(o.get("position"), (0, 0, 0))[2])) % 3], "space": "dome", "underwater": "dome", "desert": "tent"}.get(world, "cottage")
        if not self._put(o, style, recipes.STYLES[style](), z, False):
            return False
        x = _nums(o.get("position"), (0, 0, 0))[0]
        if abs(x) > 3 and style not in ("dome", "tent"):      # двері — до дороги, а не в поле
            s = o["size"]
            o["turn"], o["size"] = (1 if x > 0 else -1), [s[2], s[1], s[0]]
        return True

    def around(self, level: dict, view: dict) -> None:
        """Що видно довкола й на обрії: вулиця, корабель у морі, замок на пагорбі, планета в небі."""
        if self.dir is None:
            return
        want = str((view.get("fx") or {}).get("city", "")) if self.world == "city" else ""
        if "around" in view and view.get("around_city", want) == want:
            return
        if want:
            view["around_city"] = want
        sets = {"city": [*recipes.CITY.get(str((view.get("fx") or {}).get("city", "mixed")), recipes.CITY["mixed"]), "lamp"], "sea": ["ship"], "castle": ["cottage", "castle"], "space": ["dome", "rocket", "planet"], "desert": ["tent", "pyramid"], "underwater": []}
        names = sets.get(self.world, ["cottage"] if self.world in ("village", "meadow", "mountain", "winter") and view.get("culture") != "ua" else [])
        out = []
        for nm in names:
            got = sculpt.store(self.dir, "st_" + nm, recipes.STYLES[nm]())
            if got:
                out.append({"kind": nm, "file": got[0], "dim": got[1]})
        view["around"] = out


# з чого складено саму місцину: це справді прямокутне, йому досить матеріалу
STRUCT = ("stin", "стін", "wall", "mur!", "мур", "pidloh", "підлог", "floor", "platf", "платф", "stelia", "стеля", "ceil", "skhod", "сход", "stup", "ступ", "step",
          "stair", "porih", "поріг", "pryzb", "призьб", "terasa", "терас", "pomist", "поміст", "ustup", "уступ", "blok", "блок", "block", "balk", "балк",
          "doshk", "дошк", "plyt", "плит", "nastyl", "настил", "kylym", "килим", "carpet", "rug", "stovp", "стовп", "stulk", "стулк", "odvir", "одвір", "pidvik", "підвік",
          "peretynk", "перетинк", "pidkazk", "підказк", "hint")


def structural(ws: list[str]) -> bool:
    return has(ws, STRUCT)


def missing(level: dict) -> list[dict]:
    """Іменовані об'єкти, для яких гарної фігури досі немає (коробка чи куля «Телескоп») — їх ліпить агент-скульптор."""
    out, seen = [], set()
    for o in level.get("objects", []):
        role = str(o.get("role", ""))
        if not isinstance(o, dict) or role in ("terrain", "water", "ground", "checkpoint") or o.get("asset") \
                or str(o.get("shape", "box")) not in ("box", "sphere", "cylinder", "capsule", "plane", ""):
            continue
        z = _nums(o.get("size"), (1, 1, 1))
        ws = words(o)
        name = str(o.get("name") or o.get("item") or "").strip() or str(o.get("id", "")).replace("_", " ").strip()
        key = str(o.get("name", "") or o.get("id", "")).lower().strip()
        flat = z[1] <= 0.13 and max(z) > 1.5
        if not ws or flat or structural(ws) or min(z) < 0.03 or (role == "pickup" and has(ws, ("coin", "monet", "монет"))) or key in seen or has(ws, HOUSE_PART + PATH + ARROW + ("stin", "стін", "wall")):
            continue
        seen.add(key)
        out.append({"key": key, "name": name, "role": role, "size": z})
    return out


# готові фігури, зроблені нашвидку (3–7 частин): агент ліпить кращі, а ці — лише про запас, якщо не вийде
SIMPLE = ("anchor", "statue", "lamp", "desk", "planet", "snake", "tent", "barrel", "crystal", "gravestone", "sword", "key", "book")


def simple(level: dict) -> list[dict]:
    """Речі рівня, для яких є тільки простенька готова фігура."""
    out, seen = [], set()
    for o in level.get("objects", []):
        if not isinstance(o, dict) or o.get("shape") != "sculpt" or o.get("lib") not in SIMPLE:
            continue
        key = str(o.get("name", "") or o.get("id", "")).lower().strip()
        if key and key not in seen:
            seen.add(key)
            out.append({"key": key, "name": str(o.get("name") or o.get("item") or o.get("id", "")).replace("_", " "), "role": str(o.get("role", "decor")), "size": _nums(o.get("size"), (1, 1, 1))})
    return out


def strangers(level: dict) -> list[dict]:
    """Герої, які стоять людьми лише тому, що ШІ так написав («Чугайстер», «Марко»): люди це чи ні — скаже довідник."""
    out, seen = [], set()
    for o in level.get("objects", []):
        if not isinstance(o, dict) or o.get("role") not in ("player", "npc", "enemy", "boss") or o.get("shape") != "character" or o.get("asset"):
            continue
        key = str(o.get("name", "") or o.get("id", "")).lower().strip()
        if not key or key in seen or is_person(o) or animal_of(o):
            continue
        seen.add(key)
        out.append({"key": key, "name": str(o.get("name") or o.get("id")), "role": str(o["role"]), "size": _nums(o.get("size"), (.6, 1.7, .6)), "maybe": True})
    return out


def own_recipes(root: Path) -> dict:
    """Рецепти, які ШІ вже написав для цієї гри (design/sculpt.json): удруге за них не платимо."""
    try:
        data = json.loads((Path(root) / "design" / "sculpt.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def moved_ids(root: Path) -> set[str]:
    """Об'єкти, які людина сама пересунула на «Карті», — їхнє місце не міняємо."""
    try:
        data = json.loads((Path(root) / "design" / "manual_edits.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {k.split("|", 1)[-1] for k in data} if isinstance(data, dict) else set()


def _retell(doc: dict, root: Path) -> None:
    """Ігри версій до 138: сцени з кількома учасниками губилися — повертаємо їхні завдання й розмови.
    Лише коли рівень у розділі один: тоді всі сцени розділу — його."""
    from . import bible
    levels = [lv for lv in doc.get("levels") or [] if isinstance(lv, dict)]
    chapters = [int(lv.get("chapter", 1) or 1) for lv in levels]
    for lv, ch in zip(levels, chapters, strict=True):
        if lv.get("story") or chapters.count(ch) != 1:
            continue
        steps, _s = bible.story_steps(bible.scenes_of(bible.load(root), ch), lv.get("objects") or [], lv.get("quest_steps") or [])
        if steps:
            lv["quest_steps"] = steps
            lv["story"] = 2


def recast_file(godot_dir: Path) -> int:
    """Оновлює level.json уже зробленої гри (викликаємо, коли готуємо гру чи сцену до показу)."""
    path = Path(godot_dir) / "haviton" / "level.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    if not isinstance(doc, dict):
        return 0
    before = json.dumps(doc, ensure_ascii=False, sort_keys=True)
    _retell(doc, Path(godot_dir).parent)
    manual = manual_ids(Path(godot_dir).parent)
    moved = moved_ids(Path(godot_dir).parent)
    own = own_recipes(Path(godot_dir).parent)
    n = sum(recast(lv, manual, moved, Path(godot_dir), "", own, palette.allowed_for(Path(godot_dir).parent)) for lv in (doc.get("levels") or [doc]) if isinstance(lv, dict) and isinstance(lv.get("objects"), list))
    if json.dumps(doc, ensure_ascii=False, sort_keys=True) != before:
        keep = Path(godot_dir).parent / "design" / "level_before_v113.json"     # рівень до переосмислення — про всяк випадок
        if not keep.exists():
            keep.parent.mkdir(parents=True, exist_ok=True)
            keep.write_text(before, encoding="utf-8")
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)
    return n
