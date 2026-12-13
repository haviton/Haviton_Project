"""itch.io: публікація зібраної гри однією кнопкою (Windows-версія й веб-версія для браузера).

Працює через офіційну програму itch.io «butler»: Haviton сам її завантажує при першій публікації. Потрібні ключ API
(itch.io → Settings → API keys) і сторінка гри, створена на itch.io (адреса «користувач/гра»).
"""

from __future__ import annotations

import io
import os
import sys
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from ..core.connector import FREE, CheckResult, Connector, Kind, Setting, Status

BUTLER_URL = "https://broth.itch.zone/butler/{platform}/LATEST/archive/default"


def _platform() -> str:
    if sys.platform == "win32":
        return "windows-amd64"
    if sys.platform == "darwin":
        return "darwin-amd64"
    return "linux-amd64"


def butler_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "Haviton" / "butler"


@dataclass
class ItchConnector(Connector):
    id: str = "itch"
    name: str = "itch.io"
    kind: Kind = Kind.COMPILER
    description: str = ("Публікація гри на itch.io: Windows-версія для завантаження й веб-версія, у яку грають просто "
                        "в браузері. Безкоштовно; ключ API — itch.io → Settings → API keys.")
    capabilities: list[str] = field(default_factory=lambda: ["публікація гри", "веб-версія", "оновлення гри"])
    icon: str = "🚀"
    pricing: str = FREE
    website: str = "https://itch.io"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("api_key", "Ключ API itch.io", secret=True),
        Setting("target", "Сторінка гри: користувач/гра (спершу створіть її на itch.io)", default=""),
    ])

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        if not self.value("api_key"):
            return CheckResult(Status.NOT_CONFIGURED, "Вставте ключ API itch.io (Settings → API keys)")
        if "/" not in self.value("target"):
            return CheckResult(Status.NOT_CONFIGURED, "Вкажіть сторінку гри у форматі користувач/гра")
        return CheckResult(Status.READY, f"Публікуватиму на {self.value('target')}")

    def butler(self, progress=lambda _t: None) -> str:
        """Шлях до butler; якщо ще немає — завантажує (~20 МБ) з офіційного сервера itch.io."""
        exe = butler_dir() / ("butler.exe" if sys.platform == "win32" else "butler")
        if exe.is_file():
            return str(exe)
        progress("Завантажую butler — програму itch.io для публікації…")
        req = urllib.request.Request(BUTLER_URL.format(platform=_platform()), headers={"User-Agent": "Haviton"})
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
        exe.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.extractall(exe.parent)
        if sys.platform != "win32":
            exe.chmod(0o755)
        return str(exe)

    def commands(self, exe_dir: str = "", web_dir: str = "", version: str = "") -> list[list[str]]:
        """Команди butler push: Windows-версія → канал windows, веб-версія → канал html5."""
        target = self.value("target").strip().strip("/")
        out = []
        for folder, channel in ((exe_dir, "windows"), (web_dir, "html5")):
            if folder and Path(folder).is_dir():
                cmd = ["push", str(folder), f"{target}:{channel}"]
                if version:
                    cmd += ["--userversion", version]
                out.append(cmd)
        return out

    def publish(self, exe_dir: str = "", web_dir: str = "", version: str = "", progress=lambda _t: None,
                run=None) -> str:
        from ..core import proc
        cmds = self.commands(exe_dir, web_dir, version)
        if not cmds:
            return "Немає що публікувати — спершу «Зібрати гру»"
        butler = self.butler(progress)
        env_key = self.value("api_key")
        done = []
        for cmd in cmds:
            progress(f"Публікую на itch.io: канал {cmd[2].split(':')[-1]}…")
            if run:
                code, out = run([butler, *cmd], env_key)
            else:
                code, out = proc.run([butler, *cmd], timeout=1800, env={**os.environ, "BUTLER_API_KEY": env_key})
            if code != 0:
                tail = " ".join(out.strip().splitlines()[-3:])[:300]
                return f"itch.io не прийняв гру ({cmd[2]}): {tail}"
            done.append(cmd[2].split(":")[-1])
        url = "https://" + self.value("target").split("/")[0] + ".itch.io/" + self.value("target").split("/")[1]
        return f"Опубліковано на itch.io ({', '.join(done)}): {url}"
