"""Роз'єм сховища: папка, де лежить уся робота над іграми (наприклад, диск ORICO)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from ..core.connector import CheckResult, Connector, Kind, Setting, Status


def _default_folder() -> str:
    return str(Path.home() / "Haviton")


@dataclass
class StorageConnector(Connector):
    id: str = "storage"
    name: str = "Сховище"
    kind: Kind = Kind.STORAGE
    description: str = "Папка для проєктів ігор, версій і файлів. Може бути мережевий диск (ORICO)."
    capabilities: list[str] = field(default_factory=lambda: ["версії", "файли", "резервні копії"])
    icon: str = "🗄"
    core: bool = True
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("folder", "Папка сховища", is_folder=True, default=_default_folder()),
    ])

    def check(self) -> CheckResult:
        folder = self.value("folder")
        if not folder:
            return CheckResult(Status.NOT_CONFIGURED, "Вкажіть папку")
        try:
            os.makedirs(folder, exist_ok=True)
            probe = os.path.join(folder, ".haviton_probe")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            return CheckResult(Status.READY, "Папка доступна для запису")
        except OSError as exc:
            return CheckResult(Status.ERROR, f"Немає доступу: {exc}")
