"""Збереження налаштувань станції у папці користувача."""

from __future__ import annotations

import json
import os
from pathlib import Path
from . import safe_io


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    path = Path(base) / "Haviton"
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_file() -> Path:
    return config_dir() / "settings.json"


RECOVERY_NOTES: list[str] = []      # що довелося відновити при читанні (показує головне вікно)


def load() -> dict:
    data, note = safe_io.read_json(config_file(), default={})
    if note and note not in RECOVERY_NOTES:
        RECOVERY_NOTES.append("Налаштування: " + note)
        if isinstance(data, dict) and data:
            safe_io.write_json(config_file(), data)   # відновлену копію знову робимо основною
    return data if isinstance(data, dict) else {}


def save(data: dict) -> None:
    safe_io.write_json(config_file(), data, backup=True)
