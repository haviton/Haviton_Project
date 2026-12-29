"""Зупинки на етапах: процес складання спиняється наприкінці «Будівництва», щоб людина
переглянула й поправила — спершу персонажів (моделі), потім карту (розміщення об'єктів).

Працює як «Пробний кадр»: агент повертає StepResult("wait"), а стан зупинки лежить у файлі
agent/stages/state.json. Людина підтверджує у вікні — прапорець стає "approved" — і агент іде далі.
Дві зупинки по черзі: доки не підтверджено «персонажів», карту не питаємо.
"""

from __future__ import annotations

from pathlib import Path

from . import safe_io

STATE = "agent/stages/state.json"
KINDS = ("characters", "map")          # порядок зупинок наприкінці «Будівництва»
TITLES = {"characters": "Персонажі", "map": "Карта"}


def state(root: Path) -> dict:
    data, _n = safe_io.read_json(Path(root) / STATE, default=None)
    return data if isinstance(data, dict) else {}


def save(root: Path, st: dict) -> None:
    path = Path(root) / STATE
    path.parent.mkdir(parents=True, exist_ok=True)
    safe_io.write_json(path, st)


def open_gate(root: Path, stamp: str, kinds=KINDS) -> dict:
    """Відкрити зупинки для цього будівництва. Якщо мітка та сама (те саме коло) — лишаємо вже
    зроблені підтвердження; нове будівництво (інша мітка) — усі зупинки знову чекають."""
    st = state(root)
    if st.get("stamp") != stamp:
        st = {"stamp": stamp}
    for k in KINDS:
        if k in kinds:
            st.setdefault(k, "pending")
        else:
            st[k] = "approved"       # зупинку вимкнено перемикачем — вважаємо пройденою
    st["open"] = True
    save(root, st)
    return st


def pending_kind(root: Path, stamp: str = "") -> str:
    """Яку зупинку зараз показувати (перша непідтверджена за порядком), або "" якщо жодної."""
    st = state(root)
    if not st.get("open"):
        return ""
    if stamp and st.get("stamp") != stamp:
        return ""
    for k in KINDS:
        if st.get(k) == "pending":
            return k
    return ""


def approve(root: Path, kind: str) -> None:
    st = state(root)
    if kind in KINDS:
        st[kind] = "approved"
        save(root, st)


def all_approved(root: Path, stamp: str = "") -> bool:
    st = state(root)
    if not st.get("open"):
        return False
    if stamp and st.get("stamp") != stamp:
        return False
    return all(st.get(k) == "approved" for k in KINDS)


def close(root: Path) -> None:
    st = state(root)
    st["open"] = False
    save(root, st)
