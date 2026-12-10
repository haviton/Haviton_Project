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


PLAYER_OK = """extends CharacterBody3D
## Герой прототипу: ходить і стрибає.

@export var speed: float = 5.0
@export var jump_velocity: float = 4.5
var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= gravity * delta
	if Input.is_action_just_pressed("ui_accept") and is_on_floor():
		velocity.y = jump_velocity
	var input_dir := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	var direction := (transform.basis * Vector3(input_dir.x, 0, input_dir.y)).normalized()
	velocity.x = direction.x * speed
	velocity.z = direction.z * speed
	move_and_slide()
"""

PLAYER_BROKEN = PLAYER_OK.replace("func _physics_process(delta: float) -> void:",
                                  "func _physics_process(delta: float) -> void")   # бракує двокрапки


def answer(system: str, prompt: str) -> str:
    text = system + "\n" + prompt
    stage = _tag(text, "stage")
    attempt = int(_tag(text, "attempt", "1") or 1)
    lap = int(_tag(text, "lap", "1") or 1)
    version = _tag(text, "version", "v1")
    title = _tag(text, "title", "Гра")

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

## Рівні гри
1. **Трактир** — навчання; мета: забрати карту; перешкоди: сліпий П'ю.
2. **Шхуна** — тихо пройти палубою; перешкоди: пірати-вартові.
3. **Джунглі** — дійти до частоколу; перешкоди: патрулі, ями.
4. **Печера** — знайти скриню; перешкоди: Сільвер.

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
        return f"""# Дизайн-документ · {version} · коло {lap}

## Рівні
1. **Берег** — герой вчиться ходити й стрибати між ящиками.
2. **Стежка до маяка** — треба оминути патрульних.
3. **Маяк** — фінальна точка, де лежить скарб.

## Механіки
- Біг і стрибок; ящики — укриття від патрульних.
- Патрульні ходять по прямій і бачать героя на відстані 4 м.

## Перемога
Дійти до маяка (золота вежа) й торкнутися скрині.

## Поразка
Патрульний торкнувся героя — рівень починається спочатку.

## Керування
Стрілки — рух, пробіл — стрибок.
{extra}"""

    if stage == "build":
        crates = [[-1.5, 0.4, -3], [1.6, 0.4, -6], [-1.2, 0.4, -9]]
        if lap > 1:
            crates += [[1.4, 0.4, -2], [-1.7, 0.4, -5.5], [1.5, 0.4, -10.5]]
        objects = [
            {"id": "path", "role": "ground", "shape": "box", "size": [4, 0.06, 18], "color": "#c9b38a", "position": [0, 0.03, -6]},
            {"id": "start", "role": "decor", "shape": "cylinder", "size": [1.2, 0.04, 1.2], "color": "#3ecf8e", "position": [0, 0.08, 2]},
            {"id": "player", "role": "player", "shape": "capsule", "size": [0.6, 1.6, 0.6], "color": "#f08a2c", "position": [0, 0.8, 2]},
            {"id": "guard_1", "role": "enemy", "shape": "sphere", "size": [0.8, 0.8, 0.8], "color": "#e5484d",
             "position": [1.4, 0.45, -4.5], "patrol": [-2.8, 0, 0], "speed": 0.3},
            {"id": "guard_2", "role": "enemy", "shape": "sphere", "size": [0.8, 0.8, 0.8], "color": "#e5484d",
             "position": [-1.4, 0.45, -8], "patrol": [2.8, 0, 0], "speed": 0.25},
            {"id": "lighthouse", "role": "obstacle", "shape": "cylinder", "size": [1.6, 4.5, 1.6], "color": "#f2c14e", "position": [0, 2.25, -14]},
            {"id": "chest", "role": "goal", "shape": "box", "size": [0.9, 0.6, 0.6], "color": "#8b5a2b",
             "position": [1.4, 0.36, -12.2]},
        ]
        for i, p in enumerate(crates):
            objects.append({"id": f"crate_{i + 1}", "role": "obstacle", "shape": "box", "size": [0.8, 0.8, 0.8],
                            "color": "#a0703c", "position": p})
        for i, z in enumerate((-1.5, -6.5, -10.5)):
            objects.append({"id": f"coin_{i + 1}", "role": "pickup", "shape": "cylinder", "size": [0.5, 0.08, 0.5],
                            "color": "#ffd23f", "position": [0, 0.6, z]})
        if version != "v1":
            objects.append({"id": "barrel", "role": "obstacle", "asset": "Barrel_01", "position": [-1.4, 0, 1]})
        broken = lap == 1 and attempt == 1 and version == "v1"
        return json.dumps({
            "notes": "Прототип рівня: стежка, герой, патрульні, ящики-укриття, маяк і скриня.",
            "objects": objects,
            "scripts": [{"path": "scripts/player.gd", "code": PLAYER_BROKEN if broken else PLAYER_OK}],
        }, ensure_ascii=False)

    return "Тестовий режим: я готовий допомогти. (Це відповідь без справжньої ШІ-моделі.)"
