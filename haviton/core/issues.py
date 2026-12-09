"""Помилки, попередження й підказки станції, агента та Godot — для вкладки «Помилки»."""

from __future__ import annotations

from dataclasses import dataclass

ERROR = "error"
WARNING = "warning"
INFO = "info"

LEVEL_LABEL = {ERROR: "Помилка", WARNING: "Попередження", INFO: "Підказка"}


@dataclass(frozen=True)
class Issue:
    level: str
    source: str          # «Станція», «Godot», «Агент»
    message: str
    file: str = ""       # шлях відносно папки гри
    line: int = 0
