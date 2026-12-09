"""Роз'єм рушія Godot."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field

from ..core.connector import CheckResult, Connector, Kind, Setting, Status


@dataclass
class GodotConnector(Connector):
    id: str = "godot"
    name: str = "Рушій Godot"
    kind: Kind = Kind.ENGINE
    description: str = "Будує 3D-сцени, запускає гру й експортує її для Windows."
    capabilities: list[str] = field(default_factory=lambda: ["3D-сцена", "запуск", "експорт"])
    icon: str = "🎮"
    website: str = "https://godotengine.org"
    core: bool = True
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("godot_path", "Шлях до Godot (.exe)", is_path=True,
                default=r"C:\Tools\Godot\Godot_v4.7.2-stable_win64_console.exe"),
    ])

    def check(self) -> CheckResult:
        path = self.value("godot_path")
        if not path:
            return CheckResult(Status.NOT_CONFIGURED, "Вкажіть шлях до Godot")
        if not os.path.isfile(path):
            return CheckResult(Status.ERROR, "Файл Godot не знайдено")
        try:
            out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=20)
            version = (out.stdout or out.stderr).strip().splitlines()
            return CheckResult(Status.READY, f"Godot {version[0] if version else ''}".strip())
        except Exception as exc:  # noqa: BLE001
            return CheckResult(Status.ERROR, f"Не вдалося запустити: {exc}")
