"""Налаштування агента: що йому дозволено, а що ні. Крок 3 нової гри і будь-коли потім.

Галочка стоїть — агент може взяти прийом і сам вирішує, де й наскільки сильно. Знята — не бере ніколи.
Тут лише те, що справді виконується: прийоми картинки (рушій) і способи роботи агента. Свої правила словами — rules.py.
"""
from __future__ import annotations

from pathlib import Path

from . import config, palette, safe_io

FILE = "design/agent_settings.json"
HEAVY = ("rays", "waves", "wet", "air")                       # що вимикає «Для слабкого комп'ютера»

# способи роботи — спільні для всіх ігор (config): ключ → (назва, пояснення, типово)
WORK: dict[str, tuple[str, str, bool]] = {
    "stop_at_stages": ("Зупинятися на етапах", "Показує вам сценарій, персонажів і карту й чекає на «так»", True),
    "web_lookup": ("Дізнаватися в інтернеті", "Шукає, який вигляд має незнайома річ чи місце; світлини в гру не йдуть", True),
    "use_model_libs": ("Брати готові моделі з бібліотек", "Вимкнено — усі фігури агент ліпить сам", False),
    "look_at_game": ("Дивитися на знімок рівня", "Після будівництва дивиться на гру й підкручує картинку; витрачає трохи більше ліміту", True),
}


def recommended() -> dict[str, bool]:
    return dict.fromkeys(palette.TECHNIQUES, True)


def light() -> dict[str, bool]:
    return {k: k not in HEAVY for k in palette.TECHNIQUES}


def _read(root: Path) -> dict:
    d, _n = safe_io.read_json(Path(root) / FILE, default=None)
    return d if isinstance(d, dict) else {}


def graphics(root: Path) -> dict[str, bool]:
    """Дозволені прийоми цієї гри; нова гра починає з того, що людина зберегла востаннє."""
    own = _read(root).get("graphics")
    if not isinstance(own, dict):
        own = config.load().get("agent_graphics")
    own = own if isinstance(own, dict) else {}
    return {k: bool(own.get(k, v)) for k, v in recommended().items()}


def confirmed(root: Path) -> bool:
    return bool(_read(root).get("confirmed"))


def needed(orc) -> bool:
    """Крок 3 нової гри: паспорт затверджено, а налаштувань людина ще не бачила."""
    if not orc.project or not orc.passport or not orc.passport.approved or confirmed(orc.project.root):
        return False
    cur = orc.corridor.current()
    return not ((cur and cur.id != "idea") or orc.corridor.version or orc.corridor.lap > 1)


def work() -> dict[str, bool]:
    data = config.load()
    return {k: bool(data.get(k, d)) for k, (_n, _w, d) in WORK.items()}


def save(root: Path, allowed: dict[str, bool], ways: dict[str, bool] | None = None) -> int:
    """Зберігає вибір і одразу застосовує до вже зроблених рівнів. Повертає, скільки рівнів змінилося."""
    allowed = {k: bool(allowed.get(k, True)) for k in palette.TECHNIQUES}
    path = Path(root) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    safe_io.write_json(path, {**_read(root), "graphics": allowed, "confirmed": True})
    data = config.load()
    data["agent_graphics"] = allowed
    data.update({k: bool(v) for k, v in (ways or {}).items() if k in WORK})
    config.save(data)
    return palette.mask_file(Path(root) / "godot", allowed)
