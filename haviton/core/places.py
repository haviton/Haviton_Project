"""Сцени твору → окремі місця гри: те, що відбувається в домі, і те, що надворі, — різні рівні.

Без цього всі сцени розділу будувалися в одному рівні: одна велика кімната з низькими стінами,
а ставок, поле й ліс — усередині неї."""
from __future__ import annotations

import re

MAX_PLACES = 3
_WORD = re.compile(r"[\w'ʼ’]+")
# цілі форми слів: короткі корені ловили «став» у «ставить», «гор» у «горить», «мор» у «морква»
# будівлі й споруди: «біля замку», «перед школою» — це вже надворі
_BUILD = re.compile(
    r"хат(а|и|і|у|ою|ин\w*|к\w*)?|дім|дом(у|і|ом|ик\w*)?|осел(я|і|ю|ею)|палац\w*|зам(ок|к(у|ом|ах|и|ів))|фортец\w*|веж(а|і|у|ею)|башт\w*|"
    r"школ(а|и|і|у|ою)|клас(і|у)?|гімназі\w*|ліцеї?|академі\w*|університет\w*|бібліотек\w*|бібліотец\w*|музе(й|ю|ї|єм)|театр\w*|церк(ва|ви|ві|ву|вою)|церков|храм\w*|"
    r"собор\w*|монастир\w*|крамниц\w*|магазин\w*|аптек\w*|аптец\w*|лікарн\w*|готел\w*|ресторан\w*|кав'ярн\w*|трактир\w*|корчм\w*|шинк?(у|ом)?|шинок|таверн\w*|"
    r"кузн(я|і|ю|ею)|млин(а|і|у|ом)?|майстерн\w*|фабри[кц]\w*|завод(і|у|ом)?|вокзал\w*|комор(а|и|і|у|ою)|хлів|хлів(і|у|ом)|стайн\w*|курник\w*|сара(й|ю|ї|єм)|"
    r"арен(а|и|і|у|ою)|клуб(у|і|ом|и|ах)?|бар(і|у|ом)?|казино|цирк(у|ом|и)?|ангар\w*|склад(і|у|ом)?|гараж\w*|казарм\w*|барак\w*|спортзал\w*|хмарочос\w*|зорел(іт|ьот\w*)|arena|"
    r"в'язниц\w*|тюрм\w*|темниц\w*|квартир\w*|станці(я|ї|ю|єю)|шатр\w*|намет\w*|юрт\w*|бункер\w*|бліндаж\w*|землянк\w*|землянц\w*|колиб\w*|"
    r"house|home|castle|tower|school|church|palace|library|shop|museum|hotel")
# усередині й без будівлі: кімнати, відсіки й хатні речі
_IN = re.compile(
    r"кімнат\w*|кухн\w*|горниц\w*|світлиц\w*|спальн\w*|вітальн\w*|їдальн\w*|передпок\w*|коридор\w*|покої\w*|покоях|зал(а|и|і|у|ою)?|кабінет\w*|контор\w*|офіс\w*|"
    r"ринг(у|ом|и)?|октагон\w*|трибун\w*|роздягальн\w*|камер(а|и|і|у|ою)|ліфт(а|у|і|ом)?|шлюз\w*|метро|каналізаці\w*|"
    r"підвал\w*|горищ\w*|льох\w*|погріб|погреб\w*|лабораторі\w*|кают(а|и|і|у|ою)|трюм\w*|рубк(а|и|у|ою)|рубц\w*|відсік\w*|кабін(а|и|і|у|ою)|вагон\w*|потя(г|зі|гу|гом)|поїзд(і|у|ом)?|"
    r"нор(а|и|і|у|ою|ц\w*|онц\w*)|всередині|приміщенн\w*|стіл|стол(і|у|ом|а|ик\w*)|печ(і|і|ею)|піч|ліжк\w*|горщ\w*|колиск\w*|підвіконн\w*|room|kitchen|hall|cabin|cellar|office|indoors|inside")
_CAVE = re.compile(r"печер\w*|підземел\w*|підземн\w*|грот(у|і|ом)?|шахт(а|и|і|у|ою)|катакомб\w*|тунел\w*|cave|cavern|dungeon|mine|tunnel")
_OUT = re.compile(
    r"двір|двор(і|у|ом|а)|подвір\w*|сад(у|і|ом|ок|ку|ка|очк\w*)?|город(і|у|ом|а)?|вулиц\w*|площ(а|і|у|ею)|майдан\w*|ринок|ринк\w*|базар\w*|ярмар\w*|стеж(к|ц)\w*|"
    r"дорог(а|у|ою|и)|дороз\w*|доріж\w*|шлях\w*|ліс(і|у|ом|а|и|ок|ов\w*)?|гай|гаю|гаєм|дібров\w*|хащ\w*|джунгл\w*|галяв\w*|пол(е|і|я|ем|ю)|степ(у|і|ом|ах)?|"
    r"полян\w*|луг(у|а|ом|и)?|лук(и|ах|ами)|лу[цз]і|річ(к|ц)\w*|рік(а|и|у|ою)|ставок|ставк\w*|ставу|озер\w*|болот\w*|берег\w*|березі|мор(е|я|і|ю|ем)|океан\w*|"
    r"остр(ів|ов\w*)|пляж\w*|гаван\w*|порт(у|і|ом)?|пристан\w*|причал\w*|палуб\w*|корабел\w*|корабл\w*|пустел\w*|неб(о|а|і|ом|у)|гор(а|и|і|у|ою|ах)|горб\w*|пагорб\w*|скел\w*|"
    r"полонин\w*|урвищ\w*|ущелин\w*|квітник\w*|поріг|порозі|порогу|ґан(ок|к\w*)|дах(у|ом)?|даху|ворот\w*|брам\w*|міст|мост(у|і|ом)|село|сел(а|і|у|ом)|міст(о|а|і|ом)|табір|табор\w*|"
    r"стадіон\w*|колізе\w*|космопорт\w*|планет(а|и|і|у|ою)|кратер\w*|руїн\w*|пустир\w*|"
    r"криниц\w*|надвор\w*|зовні|дно|дні|forest|garden|street|yard|field|river|sea|beach|road|island|outside|desert")
_BESIDE = {"біля", "коло", "перед", "поруч", "поряд", "навколо", "довкола", "поблизу", "неподалік", "за", "під", "поза", "near", "outside"}


def _first(text: str) -> bool | None:
    """Про що йдеться спершу: «Ліс біля хати» — надворі, «Кухня в замку» — у приміщенні. None — не зрозуміло."""
    words = [w.lower().replace("ʼ", "'").replace("’", "'") for w in _WORD.findall(text)]
    for i, w in enumerate(words):
        if w.startswith("арен") and any(x.startswith(("колізе", "стадіон")) for x in words):
            continue                               # «Арена Колізею» — просто неба
        if w.startswith("підземн") and any(_BUILD.fullmatch(x) or _IN.fullmatch(x) for x in words[i + 1:]):
            continue                               # «Підземна арена», «підземна станція» — приміщення, а не печера
        if w.startswith("палуб") and any(x.startswith("зорел") for x in words):
            return True                            # палуба зорельота — всередині, а не під дощем
        if _BUILD.fullmatch(w):
            return not (set(words[max(0, i - 2):i]) & _BESIDE)
        if _IN.fullmatch(w):
            return True
        if _OUT.fullmatch(w) or _CAVE.fullmatch(w):
            return False
    return None


def _votes(text: str) -> bool | None:
    """Довший опис: чого більше — хатнього чи надвірного."""
    words = [w.lower().replace("ʼ", "'").replace("’", "'") for w in _WORD.findall(text)]
    a = sum(bool(_BUILD.fullmatch(w) or _IN.fullmatch(w)) for w in words)
    b = sum(bool(_OUT.fullmatch(w) or _CAVE.fullmatch(w)) for w in words)
    return None if a == b else a > b


def where(scene: dict) -> bool | None:
    """Чи сцена в приміщенні: вирішує «місце», далі — опис вигляду й дія. None — у творі не сказано."""
    got = _first(str(scene.get("place") or ""))
    for key in ("look", "action"):
        if got is None:
            got = _votes(str(scene.get(key) or ""))
    return got


def indoor(scene: dict) -> bool:
    return bool(where(scene))


def cave(scenes: list[dict]) -> bool:
    """Печера, підземелля, шахта: стіни є, але це не хата."""
    n = sum(any(_CAVE.fullmatch(w.lower()) for w in _WORD.findall(str(s.get("place") or ""))) and not indoor(s) for s in scenes)
    return n * 2 > len(scenes)


_ROOMS = (("castle", r"зам(ок|к\w*)|палац\w*|фортец\w*|веж\w*|башт\w*|трон\w*|корол\w*|лицар\w*|церк\w*|церков|храм\w*|собор\w*|монастир\w*|темниц\w*|в'язниц\w*|castle|palace|tower|church"),
          ("ship", r"кают\w*|трюм\w*|корабел\w*|корабл\w*|рубк\w*|рубц\w*|шхун\w*|cabin|ship"),
          ("space", r"станці\w*|відсік\w*|космічн\w*|зорел\w*|ракет\w*|бункер\w*|лабораторі\w*|модул\w*|підводн\w*"),
          ("modern", r"школ\w*|клас(і|у)?|офіс\w*|контор\w*|кабінет\w*|квартир\w*|магазин\w*|лікарн\w*|аптек\w*|бібліоте\w*|готел\w*|університет\w*|музе\w*|театр\w*|вокзал\w*|ресторан\w*|клуб\w*|бар(і|у|ом)?|казино|цирк\w*|ангар\w*|склад(і|у|ом)?|гараж\w*|казарм\w*|барак\w*|спортзал\w*|хмарочос\w*|роздягальн\w*|камер\w*|ліфт\w*|метро|каналізаці\w*|завод\w*|фабри\w*|вагон\w*|потя\w*|поїзд\w*|school|office|hotel|library"),
          ("arena", r"арен\w*|ринг\w*|октагон\w*|трибун\w*|бійцівськ\w*|arena|ring"))


def room_kind(scenes: list[dict]) -> str:
    """Яке це приміщення — від цього стіни, стеля й дах: cave, castle, ship, space, modern, arena або house."""
    if cave(scenes):
        return "cave"
    text = " ".join(str(s.get("place") or "") for s in scenes) or " "
    words = [w.lower().replace("ʼ", "'") for w in _WORD.findall(text)]
    best = max(_ROOMS, key=lambda r: sum(bool(re.fullmatch(r[1], w)) for w in words))
    return best[0] if any(re.fullmatch(best[1], w) for w in words) else "house"


def places(scenes: list[dict], limit: int = 0) -> list[tuple[bool, list[dict]]]:
    """Сцени по порядку → [(у приміщенні?, сцени цього місця)], не більше limit (типово MAX_PLACES).
    limit — це «Масштаб» паспорта: що задала людина, те головніше за поділ на дім і надвір."""
    limit = min(limit or MAX_PLACES, MAX_PLACES)
    runs: list[list] = []
    kinds = [where(sc) for sc in scenes]
    last = next((k for k in kinds if k is not None), False)      # місця не названо — там само, де й попередня сцена
    for sc, kind in zip(scenes, kinds, strict=True):
        if kind is not None:                     # ліс і печера — теж різні місця
            last = "печера" if cave([sc]) else kind
        kind = last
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
    return [(k is True, s) for k, s in runs]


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


_TIMES = (("night", ("ніч", "ночі", "вночі", "уночі", "місячн", "місяцем", "зорі", "зірк", "темряв", "опівноч", "півночі", "поноч", "стемніл", "темніє", "темніл", "смеркл", "night", "midnight")),
          ("evening", ("вечір", "вечор", "увечер", "ввечер", "присмерк", "сутін", "смерка", "надвечір", "evening", "sunset")),
          ("day", ("ранок", "ранк", "вранці", "зранку", "вдень", "удень", "полуд", "опівдні", "світан", "світає", "світало", "удосвіта", "вдосвіта", "сонячн", "morning", "noon")))


def _time_words(text: str) -> str:
    low = text.lower()
    words = _WORD.findall(low)
    for i, w in enumerate(words):              # «місяць» — світило, а не «через місяць»
        if w == "місяць" and (not i or words[i - 1] not in ("через", "за", "цілий", "один", "кожен", "той", "минув", "цей", "минулий", "наступний")):
            return "night"
    if re.search(r"(зайшло|сіло|сховалося|закотилося) сонце|сонце (вже )?(зайшло|сіло|сховалося|закотилося)|(було|стало|зовсім) темно\b|^темно\b", low):
        return "night" if "темно" in low else "evening"
    if re.search(r"(сходить|зійшло|встало|піднялося) сонце|сонце (сходить|зійшло|встало|піднялося)|схід сонця", low):
        return "day"
    if re.search(r"захо(ді|ду|дить)?\w* сонц|захід сонц|сонце (сідає|заходить)", low):
        return "evening"
    return next((t for t, stems in _TIMES if any(w.startswith(stems) for w in words)), "")


def time_of(scenes: list[dict]) -> str:
    """Пора доби рівня за твором: темна — коли нею починається рівень або вона в половині сцен і більше."""
    marks = [_time_words(" ".join(str(s.get(k) or "") for k in ("place", "action", "look"))) for s in scenes]
    dark = [m for m in marks if m in ("night", "evening")]
    if dark and (marks[0] in ("night", "evening") or len(dark) * 2 >= len(marks)):
        return marks[0] if marks[0] in ("night", "evening") else dark[0]
    return "day" if marks else ""


def describe(inside: bool, scenes: list[dict]) -> str:
    """Рядок плану рівня."""
    names = [str(s.get("place") or "").strip() for s in scenes]
    names = list(dict.fromkeys(n for n in names if n))
    if cave(scenes):
        return f"**{names[0][:40]}** — у печері чи підземеллі: " + ", ".join(names[:6])
    head = names[0] if names else ("У домі" if inside else "Надворі")
    return f"**{head[:40]}** — " + ("у приміщенні" if inside else "надворі") + (": " + ", ".join(names[:6]) if names else "")


ROOM_NAMES = {"castle": "замок, палац чи храм: камінь, високо", "ship": "корабель: дощані стіни", "space": "станція чи бункер: метал",
              "modern": "міське приміщення: рівні фарбовані стіни", "house": "хата чи будинок", "cave": "печера",
              "arena": "бійцівська арена: темний бетон і метал, посередині вільний майданчик для бою, глядачі по краях"}

_DUEL = re.compile(r"арен\w*|ринг\w*|октагон\w*|гладіатор\w*|поєдин\w*|двоб\w*|дуел\w*|б'ю?ться|битися|бійц\w*|бій|бо(ю|єм|ї|їв)|чемпіон\w*|"
                   r"суперни(к|ц)\w*|супротивни\w*|arena|duel|fight\w*")


def duel(scenes: list[dict]) -> bool:
    """Чи є в сценах поєдинок: тоді суперник — суть сцени, а не випадковий ворог осторонь шляху."""
    text = " ".join(str(s.get(k) or "") for s in scenes for k in ("place", "action")).lower().replace("ʼ", "'").replace("’", "'")
    return len({w for w in _WORD.findall(text) if _DUEL.fullmatch(w)}) >= 2


def brief(inside: bool, scenes: list[dict]) -> str:
    """Що саме будувати в цьому місці — додається до запиту рівня."""
    rows = []
    for i, s in enumerate(scenes, 1):
        rows.append(f"{i}. " + " · ".join(str(s.get(k) or "").strip() for k in ("place", "who", "action", "look") if s.get(k)))
    spot = ("Це ПЕЧЕРА або ПІДЗЕМЕЛЛЯ: look.world = \"cave\", кам'яні стіни \"stina_…\" 3–5 м уздовж ходу, темно, світло — від смолоскипів чи кристалів. "
            "Ні хати, ні вікон, ні трави."
            if cave(scenes) else
            f"Це ПРИМІЩЕННЯ ({ROOM_NAMES[room_kind(scenes)]}): стіни \"stina_…\" заввишки 2.6–3 м довкола; речі — з цих сцен і з довідки про місце, що пасують саме сюди."
             if inside else
             "Це НАДВОРІ: жодних стін, кімнат і підлоги з дощок — земля, рослини, вода й небо за цими сценами.")
    return ("\n\nСЦЕНИ САМЕ ЦЬОГО РІВНЯ (персонажів і речі інших сцен тут НЕ став — це важливіше за вказівки вище "
            "про всіх персонажів розділу):\n" + "\n".join(rows) + "\n" + spot
            + "\nНазва в множині чи збірна («Букмекери», «Натовп», «Троє вартових») — це гурт: постав ОДНОГО npc з цією назвою, а решту людей "
              "Haviton додасть поруч сам; лиши довкола нього 2–3 м вільного місця, збоку від шляху."
            + "\nВеликі речі — названі в цих сценах або в довідці про місце, збоку від шляху героя, а не посередині. "
            + ("У цих сценах Є ПОЄДИНОК: суперника з твору постав навпроти героя на вільному майданчику — role \"enemy\" (головний — "
               "\"boss\"), shape \"character\", \"hp\" 3–5, ім'я точно як у сцені; у quest_steps — крок defeat з цим ім'ям. Б'ється лише той, "
               "з ким герой б'ється у творі; решта людей — npc по краях, на майданчику нічого не став."
               if duel(scenes) else
               "Ворог — лише там, де сцена справді загрозлива: не більше двох, повільний, осторонь шляху."))


def walls(objects: list[dict], inside: bool, keep: bool = False) -> list[dict]:
    """Надворі стіни прибираємо; у приміщенні стіни не нижчі за людину (а не «по пояс»)."""
    out = []
    for o in objects:
        ident = str(o.get("id", "")).lower()
        s, p = o.get("size"), o.get("position")
        wall = (re.match(r"(stina|stiny|wall|стін)", ident) and isinstance(s, list) and len(s) == 3
                and str(o.get("role", "obstacle")) in ("obstacle", "decor", "ground"))
        if wall:
            if not inside and not keep:          # keep — печера чи руїни: стіни там доречні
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
            if s[1] < 0.4 or max(s[0], s[2]) > 6 or (s[1] <= 0.7 and max(s[0], s[2]) >= 2):
                continue                           # низьке й широке — сходи, міст, поміст, ліжко: на ньому стоять
            if re.search(r"skhod|shod|mist_|^mist|міст|сход|platform|платформ|lizhk|ліжк|lava|лава|krisl|крісл",
                         ident + " " + str(o.get("name", "")).lower()):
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
