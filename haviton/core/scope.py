"""Сигнали «зменш обсяг»: агент утретє переробляє те саме — просимо менші кроки й попереджаємо людину."""

from __future__ import annotations

import re

SHRINK = ("ЗМЕНШ ОБСЯГ: попередні спроби не вдалися. Зроби меншу й простішу версію: до 30 об'єктів на рівень, "
          "без нових механік (персонажів твору й кроки не прибирай — менше декору), скрипти лише там, де без них не можна, і найпростіші. Спершу — щоб працювало.")
LAP_HINT = ("ЗМЕНШ ОБСЯГ: це вже коло {lap} того самого розділу. Зміни лише те, про що просять побажання, "
            "решту рівня лиши як є.")
BIG_OBJECTS = 80             # на рівень
BIG_SCRIPTS = 12


def _sig(errors: list[str]) -> set[str]:
    """Помилка без чисел і шляхів — щоб помітити «ту саму» помилку в різних спробах."""
    return {re.sub(r"[\d\s:]+", " ", re.sub(r"res://\S+|scripts/\S+", "", e)).strip().lower()[:120] for e in errors}


def on_retry(run, prev_errors: list[str], errors: list[str]) -> str:
    """Після невдалої спроби (run.attempts уже збільшено). Повертає текст сигналу або ""."""
    same = bool(prev_errors) and bool(_sig(prev_errors) & _sig(errors))
    if run.attempts == 2:          # попереду третя спроба
        run.scope_hint = SHRINK
        stage = run.current().title if run.current() else "етап"
        why = "та сама помилка повторюється" if same else "дві спроби не вдалися"
        return f"Зменш обсяг: агент утретє береться за «{stage}» ({why}) — прошу його зробити меншу, простішу версію"
    if same:
        return "Та сама помилка вдруге — агент може ходити по колу; якщо повториться, попрошу зменшити обсяг"
    return ""


def on_new_lap(run) -> str:
    if run.lap >= 3:
        run.scope_hint = LAP_HINT.format(lap=run.lap)
        return (f"Зменш обсяг: це вже коло {run.lap} розділу {run.version + 1} — агент змінюватиме лише те, "
                "що в побажаннях. Можливо, варто прийняти розділ, а решту побажань перенести в наступний")
    run.scope_hint = ""
    return ""


def on_build(objects: int, scripts: int, levels: int) -> str:
    if objects > BIG_OBJECTS * max(levels, 1) or scripts > BIG_SCRIPTS:
        return (f"Великий обсяг: {objects} об'єктів і {scripts} скриптів — що більше, то довше перевірка й дорожче "
                "кожне коло. Якщо це не задумано, попросіть агента спростити")
    return ""


def review_tip(run) -> str:
    if run.lap >= 3:
        return (f"⚠ Уже коло {run.lap} розділу {run.version + 1}. Якщо головне готове — прийміть розділ, "
                "а дрібниці перенесіть у наступний.")
    return ""
