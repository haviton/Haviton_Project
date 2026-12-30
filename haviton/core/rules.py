"""Правила проєкту для агента: стиль GDScript і рецепти, які людина може правити сама.

Файл design/rules.md створюється з шаблону під час першого використання; агент додає його до кожного запиту.
"""

from __future__ import annotations

from pathlib import Path

RULES_FILE = "design/rules.md"
MAX_CHARS = 6000

DEFAULT = """# Правила проєкту для агента

Агент читає цей файл перед кожним запитом. Пишіть тут, як ви хочете, щоб він будував гру.
Розділ «Мої правила» — для ваших побажань, що діють завжди (а не лише одне коло).

## Мої правила
- (наприклад: «Вороги ніколи не швидші за героя», «Не більше трьох монет на рівень», «Яскраві кольори»)

## Стиль GDScript
- Godot 4, кожен скрипт починається з `extends Node`, поля `var target: Node3D` і `var game: Node`.
- Типи скрізь: `var speed := 2.0`, `func _process(delta: float) -> void:`.
- Перевіряй `if target == null: return` на початку `_process`.
- Відступи — табуляцією; один скрипт — одна поведінка; назви файлів латиницею: `scripts/door_open.gd`.
- Жодних FileAccess, OS, мережі, Expression, set_script — такі скрипти відхиляються.

## Рецепти
### Рухома платформа (obstacle + script)
```
extends Node
var target: Node3D
var game: Node
var t := 0.0
var start := Vector3.ZERO

func _ready() -> void:
	start = target.position

func _process(delta: float) -> void:
	t += delta
	target.position = start + Vector3(sin(t) * 2.0, 0, 0)
```
### Ворог переслідує героя, коли той близько (enemy + script)
```
func _process(delta: float) -> void:
	if target == null or game.player == null:
		return
	var to := game.player.global_position - target.global_position
	if to.length() < 5.0:
		target.position += to.normalized() * 1.5 * delta
```
### Пастка, що вмикається раз на 2 секунди (hazard + script)
```
var t := 0.0
func _process(delta: float) -> void:
	t += delta
	target.visible = fmod(t, 2.0) < 1.0
	if target.visible and game.player and target.global_position.distance_to(game.player.global_position) < 0.8:
		game.lose("Пастка спрацювала!")
```
### Звук події
`game.play_sound("coin")` — звуки: step, jump, coin, win, lose, click, hit, splash.

## Розміри (метри)
- Герой ≈ 1.6 заввишки, стрибок ≈ 1 м угору, швидкість 5.5 м/с.
- Рівень 20–40 м завдовжки; 20–60 об'єктів на рівень.
"""


def path(root: Path) -> Path:
    return Path(root) / RULES_FILE


def ensure(root: Path) -> Path:
    p = path(root)
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(DEFAULT, encoding="utf-8")
    return p


def text(root: Path | None) -> str:
    if not root:
        return ""
    try:
        return ensure(root).read_text(encoding="utf-8")[:MAX_CHARS]
    except OSError:
        return ""


def own_rules(body: str) -> list[str]:
    """Правила людини з розділу «Мої правила» (без прикладу-заглушки)."""
    out, inside = [], False
    for line in body.splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## Мої правила"
            continue
        if inside and line.strip().startswith("-") and "(наприклад" not in line:
            out.append(line.strip()[1:].strip())
    return out


def set_own(root: Path, rows: list[str]) -> None:
    """Замінює лише розділ «Мої правила»; решта файлу лишається як є."""
    p = ensure(root)
    body = p.read_text(encoding="utf-8")
    new = [f"- {t}" for t in (r.strip().lstrip("-•").strip() for r in rows) if t] or ["- (наприклад: «Вороги ніколи не швидші за героя»)"]
    out, inside, done = [], False, False
    for line in body.splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## Мої правила"
            out.append(line)
            if inside:
                out += [*new, ""]
                done = True
            continue
        if not inside:
            out.append(line)
    if not done:
        out += ["", "## Мої правила", *new]
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
