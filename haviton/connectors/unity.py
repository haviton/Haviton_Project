"""Роз'єм рушія Unity — другий тунель поруч із Godot. Unity ставить і активує сам користувач (Unity Hub)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from ..core.connector import FREEMIUM, CheckResult, Connector, Kind, Setting, Status

VERSION_RE = re.compile(r"(\d{4}\.\d+\.\d+[abfp]\d+)")
OLDEST = (2022, 3)


def version_of(path: str) -> str:
    """Версія редактора — з назви папки Unity Hub (…/Editor/2022.3.61f1/Editor/Unity.exe)."""
    found = VERSION_RE.findall(str(path))
    return found[-1] if found else ""


def _key(path: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", version_of(path))) or (0,)


def hub_folders() -> list[Path]:
    if sys.platform == "darwin":
        out = [Path("/Applications/Unity/Hub/Editor")]
        conf = Path.home() / "Library" / "Application Support" / "UnityHub"
    else:
        out = [Path(os.environ.get(k, "")) / "Unity" / "Hub" / "Editor" for k in ("ProgramFiles", "ProgramW6432") if os.environ.get(k)]
        conf = Path(os.environ.get("APPDATA", "")) / "UnityHub"
    try:                                       # власна тека для редакторів, якщо її змінили в Unity Hub
        own = json.loads((conf / "secondaryInstallPath.json").read_text(encoding="utf-8"))
        if isinstance(own, str) and own:
            out.append(Path(own))
    except (OSError, ValueError):
        pass
    return list(dict.fromkeys(out))


def editors(folders: list[Path] | None = None) -> list[str]:
    """Установлені редактори Unity, найновіший — перший."""
    rel = Path("Unity.app/Contents/MacOS/Unity") if sys.platform == "darwin" else Path("Editor/Unity.exe")
    found = []
    for base in folders if folders is not None else hub_folders():
        try:
            found += [str(d / rel) for d in base.iterdir() if (d / rel).is_file()]
        except OSError:
            continue
    return sorted(found, key=_key, reverse=True)


@dataclass
class UnityConnector(Connector):
    id: str = "unity"
    name: str = "Рушій Unity"
    kind: Kind = Kind.ENGINE
    description: str = ("Другий рушій, працює без Godot: готує з вашої гри проєкт Unity, де її можна відкрити, побачити "
                        "й доробити руками. Unity встановіть через Unity Hub і ввійдіть там у свій акаунт.")
    capabilities: list[str] = field(default_factory=lambda: ["3D-сцена", "проєкт для доробки"])
    icon: str = "◧"
    pricing: str = FREEMIUM
    website: str = "https://unity.com/download"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("unity_path", "Шлях до редактора Unity (порожньо — знайти автоматично)", is_path=True),
        Setting("projects_dir", "Папка для проєктів Unity (порожньо — HavitonUnity у вашій домашній папці)", is_folder=True),
    ])

    def editor(self) -> str:
        path = str(self.value("unity_path") or "").strip()
        if path.endswith(".app"):
            path = os.path.join(path, "Contents", "MacOS", "Unity")
        return path or next(iter(editors()), "")

    def version(self) -> str:
        return version_of(self.editor())

    def projects_dir(self) -> Path:
        own = str(self.value("projects_dir") or "").strip()
        return Path(own).expanduser() if own else Path.home() / "HavitonUnity"

    def is_configured(self) -> bool:
        return bool(self.editor())

    def check(self) -> CheckResult:
        path = self.editor()
        if not path:
            return CheckResult(Status.NOT_CONFIGURED, "Unity не знайдено. Встановіть через Unity Hub або вкажіть шлях до Unity")
        if not os.path.isfile(path):
            return CheckResult(Status.ERROR, "Файл Unity не знайдено")
        ver = version_of(path)
        if ver and _key(path)[:2] < OLDEST:
            return CheckResult(Status.ERROR, f"Unity {ver} застара — потрібна 2022.3 або новіша")
        return CheckResult(Status.READY, f"Unity {ver}".strip())

    def launch(self, folder: str) -> None:
        """Відкриває проєкт у редакторі; Haviton його не чекає."""
        flags = {"creationflags": getattr(subprocess, "DETACHED_PROCESS", 0)} if sys.platform.startswith("win") \
            else {"start_new_session": True}
        subprocess.Popen([self.editor(), "-projectPath", str(folder)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags)
