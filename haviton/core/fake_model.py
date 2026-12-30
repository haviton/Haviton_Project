"""Тестовий режим моделі «Тест (без ШІ)»: готові відповіді для перевірки станції без ключа й витрат.

Відповідає на запити агента за мітками [[stage:…]], [[attempt:…]], [[lap:…]], [[version:…]] у тексті.
На першому колі перша спроба будівництва містить навмисну помилку в коді — щоб було видно малий цикл.
"""

from __future__ import annotations

import json
import re


def _tag(text: str, name: str, default: str = "") -> str:
    m = re.search(r"\[\[" + name + r":([^\]]*)\]\]", text)
    return m.group(1) if m else default


SPIN_OK = """extends Node
## Монета обертається й легенько підстрибує.

var target: Node3D
var game: Node
var t := 0.0


func _process(delta: float) -> void:
	if target == null:
		return
	t += delta
	target.rotate_y(delta * 2.5)
	target.position.y += sin(t * 3.0) * delta * 0.15
"""

SPIN_BROKEN = SPIN_OK.replace("func _process(delta: float) -> void:",
                              "func _process(delta: float) -> void")   # бракує двокрапки


def answer(system: str, prompt: str) -> str:
    text = system + "\n" + prompt
    stage = _tag(text, "stage")
    attempt = int(_tag(text, "attempt", "1") or 1)
    lap = int(_tag(text, "lap", "1") or 1)
    version = _tag(text, "version", "v1")
    title = _tag(text, "title", "Гра")
    chapter = int(_tag(text, "chapter", "1") or 1)

    if "[[stage:passport_source]]" in prompt:   # перенести з джерела в паспорт
        return json.dumps({"idea": "Юнга шукає скарб на острові", "hero": "Джим Гокінс, сміливий юнга", "setting": "Острів у південному морі",
                           "enemies": "Пірати Сільвера", "_missing": ["кінець"]}, ensure_ascii=False)
    if "[[stage:palette]]" in prompt:      # художник світу
        return json.dumps({"mood": "ранок пригоди", "fx": {"light": "morning", "haze": 0.5, "wind": 0.6}}, ensure_ascii=False)
    if "[[stage:sculpt_know]]" in prompt:   # довідник: усе знаю, незнайомих імен не чіпаю
        keys = re.findall(r'^- "([^"]+)" —.*?(людина)?\]?$', prompt, re.M)
        return json.dumps({"things": {k: {"know": True, "human": bool(h), "look": "", "search": []} for k, h in keys}}, ensure_ascii=False)
    if "[[stage:sculpt]]" in prompt:        # скульптор: проста фігура на кожну назву зі списку
        keys = re.findall(r'^- "([^"]+)" —', prompt.split("Що зліпити:")[-1], re.M)
        one = {"colors": {"a": "#8a6a45", "b": "#e0b23c"}, "parts": [
            {"s": "cylinder", "at": [0, 0.1, 0], "size": [0.8, 0.2, 0.8], "color": "a"},
            {"s": "ball", "at": [0.3, 0.7, 0], "size": [0.3, 0.3, 0.3], "color": "a", "repeat": {"n": 8, "ring": True}},
            {"s": "ball", "at": [0, 0.6, 0], "size": [0.7, 0.8, 0.7], "color": "b"}]}
        return json.dumps({"recipes": {k: one for k in keys}}, ensure_ascii=False)
    if "[[images:" in text:                  # агент дивиться на знімки гри
        return '{"ok": true, "problems": [], "good": "Героя, ціль і шлях до неї добре видно"}'
    if _tag(text, "plan") == "chapters":
        return ('{"chapters": [{"title": "Нора", "goal": "Зайчик вчиться бігати й стрибати біля нори"}, '
                '{"title": "Поле", "goal": "Збирає моркву, ховаючись від лисиці"}, '
                '{"title": "Ліс", "goal": "Знаходить дорогу додому крізь темний ліс"}]}')
    if stage == "story_map":
        return ("- **Джим Гокінс** — юнга, головний герой\n- **Джон Сільвер** — одноногий кок, ватажок піратів\n"
                "- Місця: трактир «Адмірал Бенбоу», шхуна «Іспаньйола», Острів скарбів, частокіл\n"
                "- Події: карта Білі Бонса, змова піратів у бочці з яблуками, бій за частокіл\n"
                "- Предмети: карта острова, скриня зі скарбом")
    if stage == "story_reduce":
        return """# Сюжет гри

## Коротко
Юнга Джим знаходить карту скарбів і пливе на Острів скарбів, де мусить перехитрити піратів Сільвера.

## Персонажі
- **Джим Гокінс** — герой, яким керує гравець.
- **Джон Сільвер** — головний супротивник, ватажок піратів.
- **Пірати** — патрульні на острові.

## Місця
- Трактир «Адмірал Бенбоу», шхуна «Іспаньйола», джунглі острова, частокіл, печера зі скарбом.

## Ключові події
1. Джим отримує карту.
2. На шхуні він підслуховує змову піратів.
3. На острові герої тримають оборону в частоколі.
4. Джим знаходить скарб.

## Розділи
1. **Берег острова** — вступ: Джим висаджується на острів і пробирається до маяка повз піратів.
2. **Маяк** — уночі біля маяка Джим шукає скриню, а Сільвер патрулює скелю.
3. **Печера** — у печері зі скарбом треба випередити піратів.

## Предмети
- Карта острова, монети, ключ від скрині.
"""

    if stage == "idea":
        return json.dumps({
            "title": title,
            "setting": "Тропічний острів з джунглями, скелями й старим маяком",
            "levels": "1. Берег — навчання\n2. Джунглі — пастки й погоня\n3. Маяк — фінал і скарб",
            "enemies": "Пірати-патрульні ходять маршрутом і помічають героя в променях ліхтаря",
            "items": "Ключі від воріт, монети, карта острова",
            "music": "Спокійна морська мелодія, у погоні — барабани",
            "atmosphere": "Тепле світло, шум хвиль, туман уранці",
        }, ensure_ascii=False)

    if stage == "design":
        extra = "\n## Що змінено в цьому колі\n- Додано більше ящиків-укриттів на шляху до маяка за вашим побажанням.\n" \
            if lap > 1 else ""
        levels = {1: "1. **Берег** — герой вчиться ходити й стрибати між ящиками.\n"
                     "2. **Стежка до маяка** — треба оминути патрульних.",
                  2: "1. **Маяк** — нічна скеля, Сільвер патрулює, скриня біля маяка.",
                  3: "1. **Печера** — пройти печерою до скарбу."}.get(chapter, "1. **Рівень** — дійти до цілі.")
        return f"""# Дизайн-документ · розділ {chapter} · коло {lap}

## Рівні
{levels}

## Механіки
- Біг і стрибок; ящики — укриття від патрульних.
- Патрульні ходять по прямій і бачать героя на відстані 4 м.

## Перемога
Дійти до маяка (золота вежа) й торкнутися скрині.

## Поразка
Патрульний торкнувся героя — рівень починається спочатку.

## Керування
Стрілки — рух, пробіл — стрибок.

## Моделі
- rabbit | кролик на березі — декор
- treasure chest | скриня — ціль

## Текстури
- sand | пісок — земля біля маяка
- wood | дерево — ящики

## Звук і музика
- music | calm sea adventure music loop | спокійна музика моря
- splash | water splash | вода

## Небо
- sunset | захід сонця над морем
{extra}"""

    level = _tag(text, "level", "1")
    if stage == "build" and chapter == 1 and level == "2" and "ПОТОЧНА ВЕРСІЯ ЦЬОГО РІВНЯ" in text:
        return json.dumps({"keep": True})          # нове коло: другий рівень лишаємо як є
    if stage == "build" and chapter == 1 and level == "2":
        return json.dumps(_level_path(), ensure_ascii=False)
    if stage == "build" and chapter == 2:
        return json.dumps(_level_lighthouse(), ensure_ascii=False)
    if stage == "build" and chapter >= 3:
        return json.dumps(dict(_level_path(), title="Печера", sky="fog", music="mystery"), ensure_ascii=False)
    if stage == "build":
        crates = [[-1.5, 0.4, -3], [1.6, 0.4, -6], [-1.2, 0.4, -9]]
        if lap > 1:
            crates += [[1.4, 0.4, -2], [-1.7, 0.4, -5.5], [1.5, 0.4, -10.5]]
        objects = [
            {"id": "path", "role": "ground", "shape": "box", "size": [4, 0.06, 18], "color": "#c9b38a", "position": [0, 0.03, -6]},
            {"id": "start", "role": "decor", "shape": "cylinder", "size": [1.2, 0.04, 1.2], "color": "#3ecf8e", "position": [0, 0.08, 2]},
            {"id": "player", "role": "player", "shape": "capsule", "size": [0.6, 1.6, 0.6], "color": "#f08a2c", "position": [0, 0.8, 2]},
            {"id": "guard_1", "role": "enemy", "shape": "character", "size": [0.6, 1.5, 0.6], "color": "#e5484d",
             "position": [1.4, 0.76, -4.5], "patrol": [-2.8, 0, 0], "speed": 0.3},
            {"id": "guard_2", "role": "enemy", "shape": "sphere", "size": [0.8, 0.8, 0.8], "color": "#e5484d",
             "position": [-1.4, 0.45, -8], "patrol": [2.8, 0, 0], "speed": 0.25},
            {"id": "palm_1", "role": "obstacle", "shape": "tree", "size": [1.6, 3.2, 1.6], "position": [-3.2, 1.62, -2]},
            {"id": "palm_2", "role": "obstacle", "shape": "tree", "size": [1.4, 2.8, 1.4], "position": [3.3, 1.42, -7]},
            {"id": "rock_1", "role": "obstacle", "shape": "rock", "size": [1.2, 0.7, 1.0], "position": [3.0, 0.36, -1]},
            {"id": "lighthouse", "role": "obstacle", "shape": "cylinder", "size": [1.6, 4.5, 1.6], "color": "#f2c14e", "position": [0, 2.25, -14]},
            {"id": "chest", "role": "goal", "shape": "box", "size": [0.9, 0.6, 0.6], "color": "#8b5a2b",
             "position": [1.4, 0.36, -12.2]},
        ]
        for i, p in enumerate(crates):
            objects.append({"id": f"crate_{i + 1}", "role": "obstacle", "shape": "box", "size": [0.8, 0.8, 0.8],
                            "color": "#a0703c", "position": p})
        for i, z in enumerate((-1.5, -6.5, -10.5)):
            objects.append({"id": f"coin_{i + 1}", "role": "pickup", "shape": "cylinder", "size": [0.5, 0.08, 0.5],
                            "color": "#ffd23f", "position": [0, 0.6, z], "script": "scripts/coin_spin.gd"})
        objects += [
            {"id": "captain", "role": "npc", "shape": "character", "size": [0.6, 1.7, 0.6], "color": "#3f7fd9",
             "position": [-1.6, 0.86, 1.2], "name": "Капітан Смолетт",
             "dialog": ["Джиме, скриня біля маяка замкнена.", "Ключ загубили на стежці — знайди його!"]},
            {"id": "key", "role": "item", "item": "Ключ", "shape": "box", "size": [0.35, 0.2, 0.15], "color": "#ffcc33",
             "position": [0, 0.5, -4.5]},
            {"id": "bunny", "role": "critter", "shape": "заєць", "size": [0.5, 0.45, 0.7], "position": [1.8, 0.23, 0.8],
             "radius": 3},
            {"id": "gull", "role": "decor", "shape": "animal", "kind": "bird", "size": [0.4, 0.4, 0.5],
             "position": [-2.6, 0.2, -2.0]},
            {"id": "camp", "role": "checkpoint", "shape": "box", "size": [0.4, 1.8, 0.4], "position": [0, 0.9, -7.5]},
            {"id": "gate", "role": "obstacle", "shape": "box", "size": [3.6, 1.6, 0.3], "color": "#6b4a2b",
             "position": [0, 0.8, -11], "requires": "Ключ"},
        ]
        if version not in ("v1", "ch1"):
            objects.append({"id": "barrel", "role": "obstacle", "asset": "Barrel_01", "position": [-1.4, 0, 1]})
        broken = lap == 1 and attempt == 1 and version in ("v1", "ch1")
        return json.dumps({
            "title": "Берег", "sky": "day", "music": "calm", "quest": "Знайди ключ і відчини браму до скрині",
            "cutscene": ["Шхуна кинула якір біля Острова скарбів.", "Джим першим ступає на берег."],
            "day_cycle": 120,
            "quest_steps": [{"text": "Поговори з капітаном", "talk": "Капітан Смолетт"},
                            {"text": "Знайди ключ від брами", "item": "Ключ", "count": 1}],
            "notes": "Прототип рівня: стежка, герой, патрульні, ящики-укриття, маяк і скриня.",
            "objects": objects,
            "scripts": [{"path": "scripts/coin_spin.gd", "code": SPIN_BROKEN if broken else SPIN_OK}],
        }, ensure_ascii=False)

    return "Тестовий режим: я готовий допомогти. (Це відповідь без справжньої ШІ-моделі.)"


def _level_path() -> dict:
    """Рівень 2: пагорби, ставок, ліс і живі пірати — увечері, під напружену музику."""
    objects = [
        {"id": "hills", "role": "terrain", "size": [48, 0, 48], "position": [0, 0, -8], "height": 3.5, "seed": 11,
         "color": "#5e8f3e"},
        {"id": "pond", "role": "water", "size": [7, 1.2, 5], "position": [-6, 0.35, -6], "color": "#2f7fbf"},
        {"id": "player", "role": "player", "shape": "capsule", "size": [0.6, 1.6, 0.6], "color": "#f08a2c",
         "position": [0, 0.8, 2]},
        {"id": "pirate_1", "role": "enemy", "shape": "character", "size": [0.6, 1.7, 0.6], "color": "#b3343a",
         "position": [2.2, 0.86, -5], "patrol": [-4.4, 0, 0], "speed": 0.22},
        {"id": "pirate_2", "role": "enemy", "shape": "character", "size": [0.6, 1.7, 0.6], "color": "#7a2a8c",
         "position": [-2.2, 0.86, -10], "patrol": [4.4, 0, 0], "speed": 0.18, "behavior": "chase", "sight": 6},
        {"id": "gate", "role": "goal", "shape": "box", "size": [1.4, 1.8, 0.3], "color": "#f2c14e",
         "position": [0, 0.92, -15]},
    ]
    for i, (x, z) in enumerate([(-4, -1), (4.5, -3), (-5, -12), (5, -11), (-3, -17), (3.5, -18), (7, -6)]):
        objects.append({"id": f"pine_{i + 1}", "role": "obstacle", "shape": "pine", "size": [1.6, 3.6, 1.6],
                        "position": [x, 1.82, z]})
    for i, (x, z) in enumerate([(2.6, -8), (-2.8, -3.5)]):
        objects.append({"id": f"bush_{i + 1}", "role": "decor", "shape": "bush", "size": [1.2, 0.8, 1.2],
                        "position": [x, 0.4, z]})
    objects.append({"id": "boulder", "role": "obstacle", "shape": "rock", "size": [1.6, 1.0, 1.3],
                    "position": [-2.6, 0.5, -13.5], "color": "#8a857c"})
    for i, z in enumerate((-2.5, -7.5, -12.5)):
        objects.append({"id": f"coin2_{i + 1}", "role": "pickup", "shape": "cylinder", "size": [0.5, 0.08, 0.5],
                        "color": "#ffd23f", "position": [0, 0.6, z], "script": "scripts/coin_spin.gd"})
    return {"title": "Стежка до маяка", "sky": "evening", "music": "tense", "quest": "Прослизни повз піратів до воріт маяка",
            "weather": "rain",
            "outro": "Джим дістався маяка — попереду найважче.",
            "notes": "Пагорби й ліс, ставок збоку, два пірати-патрульні, ворота маяка — ціль.", "objects": objects}


def _level_lighthouse() -> dict:
    """Рівень 3: ніч біля маяка, скриня зі скарбом на скелі."""
    objects = [
        {"id": "cliffs", "role": "terrain", "size": [40, 0, 40], "position": [0, 0, -8], "height": 5, "seed": 3,
         "color": "#6b7d4a"},
        {"id": "sea", "role": "water", "size": [40, 3, 12], "position": [0, 0.25, -26], "deep": True},
        {"id": "player", "role": "player", "shape": "capsule", "size": [0.6, 1.6, 0.6], "position": [0, 0.8, 2]},
        {"id": "silver", "role": "enemy", "shape": "character", "size": [0.7, 1.9, 0.7], "color": "#3b3f8f",
         "position": [-2.5, 0.96, -7], "patrol": [5, 0, 0], "speed": 0.2},
        {"id": "lighthouse", "role": "obstacle", "shape": "cylinder", "size": [2.2, 7, 2.2], "color": "#e9e4da",
         "position": [3.5, 3.5, -14]},
        {"id": "lamp", "role": "decor", "shape": "sphere", "size": [1.2, 1.2, 1.2], "color": "#ffe27a",
         "position": [3.5, 7.4, -14]},
        {"id": "chest", "role": "goal", "shape": "box", "size": [0.9, 0.6, 0.6], "color": "#8b5a2b",
         "position": [0, 0.36, -13]},
    ]
    for i, (x, z) in enumerate([(-4, -3), (4, -4), (-5, -11)]):
        objects.append({"id": f"rock3_{i + 1}", "role": "obstacle", "shape": "rock", "size": [1.4, 0.9, 1.2],
                        "position": [x, 0.45, z], "color": "#6f6a63"})
    objects.append({"id": "silver_boss", "role": "boss", "shape": "character", "name": "Джон Сільвер", "hp": 3,
                    "size": [0.8, 2.2, 0.8], "color": "#5a2d82", "position": [2.5, 1.1, -10.5], "patrol": [-5, 0, 0],
                    "speed": 0.15})
    return {"title": "Маяк", "sky": "night", "music": "mystery",
            "cutscene": ["Ніч. Маяк світить над скелями.", "Сільвер уже чекає біля скрині."],
            "outro": "Скарб у Джима, а Сільвер утік у темряву.",
            "notes": "Нічна скеля з маяком, Сільвер патрулює, скриня — ціль.", "objects": objects}
