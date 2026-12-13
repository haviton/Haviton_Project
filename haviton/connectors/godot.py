"""Роз'єм рушія Godot."""

from __future__ import annotations

import os
import sys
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
        Setting("godot_path", "Шлях до Godot (.exe; на Mac — Godot.app)", is_path=True,
                default=("/Applications/Godot.app/Contents/MacOS/Godot" if sys.platform == "darwin"
                         else r"C:\Tools\Godot\Godot_v4.7.2-stable_win64_console.exe")),
        Setting("hide_window", "Ховати вікно Godot (картинка у вкладці «Сцена»): так/ні", default="так"),
        Setting("render_driver", "Драйвер графіки (порожньо — автоматично)", default=""),
    ])
    _cache: dict = field(default_factory=dict, repr=False)

    def is_configured(self) -> bool:
        return bool(self.value("godot_path"))

    def check(self) -> CheckResult:
        path = self.value("godot_path")
        if path.endswith(".app") and os.path.isdir(path):      # на Mac вибрали саму програму Godot.app
            path = os.path.join(path, "Contents", "MacOS", "Godot")
            self.values["godot_path"] = path
        if not path:
            return CheckResult(Status.NOT_CONFIGURED, "Вкажіть шлях до Godot")
        if not os.path.isfile(path):
            return CheckResult(Status.ERROR, "Файл Godot не знайдено")
        key = (path, os.path.getmtime(path))
        if key in self._cache:
            return self._cache[key]
        self._cache[key] = self._probe(path)
        return self._cache[key]

    def _probe(self, path: str) -> CheckResult:
        from ..core import proc
        code, out = proc.run([path, "--version"], timeout=30)
        if code in (124, 127):
            return CheckResult(Status.ERROR, f"Не вдалося запустити: {out.strip()[:200]}")
        version = out.strip().splitlines()
        return CheckResult(Status.READY, f"Godot {version[0] if version else ''}".strip())
