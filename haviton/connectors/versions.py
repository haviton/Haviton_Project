"""Роз'єм версій: Git зберігає кожну версію гри, за бажанням — ще й на GitHub."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from ..core.connector import FREE, CheckResult, Connector, Kind, Setting, Status

GITIGNORE = """# Haviton: службові й тимчасові файли
.godot/
.import/
builds/
logs/
*.tmp
"""


def _run(args: list[str], cwd: Path, timeout: int = 60) -> tuple[int, str]:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    p = subprocess.run(args, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, creationflags=flags)
    return p.returncode, (p.stdout + p.stderr).strip()


@dataclass
class GitConnector(Connector):
    id: str = "git"
    name: str = "Git · версії гри"
    kind: Kind = Kind.VERSIONS
    description: str = ("Кожне «Зберегти версію» записує повний стан гри; до будь-якої версії можна повернутися. "
                        "За бажанням версії відправляються у ваш репозиторій GitHub.")
    capabilities: list[str] = field(default_factory=lambda: ["версії", "історія", "GitHub"])
    icon: str = "⎇"
    pricing: str = FREE
    website: str = "https://git-scm.com"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("git_path", "Програма git", default="git"),
        Setting("remote", "Адреса репозиторію GitHub (необов'язково)"),
        Setting("author", "Автор версій", default="haviton"),
    ])

    def is_configured(self) -> bool:
        return True

    def _git(self) -> str:
        return self.value("git_path") or "git"

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        exe = shutil.which(self._git()) or (self._git() if Path(self._git()).is_file() else None)
        if not exe:
            return CheckResult(Status.ERROR, "Git не знайдено — встановіть з git-scm.com")
        return CheckResult(Status.READY, "Git готовий" + (" · є GitHub" if self.value("remote") else ""))

    def ensure_repo(self, root: Path) -> None:
        root = Path(root)
        if not (root / ".git").exists():
            _run([self._git(), "init", "-b", "main"], root)
        gi = root / ".gitignore"
        if not gi.exists():
            gi.write_text(GITIGNORE, encoding="utf-8")
        remote = self.value("remote").strip()
        if remote:
            code, _ = _run([self._git(), "remote", "get-url", "origin"], root)
            _run([self._git(), "remote", "set-url" if code == 0 else "add", "origin", remote], root)

    def save_version(self, root: Path, message: str) -> str:
        """Записати версію. Повертає короткий звіт для журналу."""
        root = Path(root)
        self.ensure_repo(root)
        author = self.value("author") or "haviton"
        _run([self._git(), "add", "-A"], root)
        code, out = _run([self._git(), "-c", f"user.name={author}", "-c", f"user.email={author}@users.noreply.github.com",
                          "commit", "-m", message], root)
        if code != 0 and "nothing to commit" in out:
            return "Змін немає — нова версія не потрібна"
        if code != 0:
            return f"Не вдалося зберегти версію: {out[-300:]}"
        _, short = _run([self._git(), "rev-parse", "--short", "HEAD"], root)
        report = f"Версію збережено ({short}): {message}"
        if self.value("remote").strip():
            code, out = _run([self._git(), "push", "-u", "origin", "HEAD"], root, timeout=180)
            report += " · надіслано на GitHub" if code == 0 else f" · GitHub: {out[-200:]}"
        return report

    def history(self, root: Path, limit: int = 30) -> list[tuple[str, str, str]]:
        """[(хеш, дата, повідомлення)]"""
        if not (Path(root) / ".git").exists():
            return []
        code, out = _run([self._git(), "log", f"-{limit}", "--date=format:%d.%m.%Y %H:%M", "--pretty=%h|%ad|%s"], root)
        if code != 0:
            return []
        return [tuple(line.split("|", 2)) for line in out.splitlines() if line.count("|") >= 2]
