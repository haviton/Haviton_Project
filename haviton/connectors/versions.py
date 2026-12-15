"""Роз'єм версій: Git зберігає кожну версію гри, за бажанням — ще й на GitHub."""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from ..core.connector import FREE, CheckResult, Connector, Kind, Setting, Status

GITIGNORE = """# Haviton: службові й тимчасові файли
.godot/
.import/
builds/
logs/
*.tmp
*.bak
*.broken-*
"""


QUIET = ["-c", "commit.gpgsign=false", "-c", "core.hooksPath=", "-c", "gc.auto=0",
         "-c", "core.fsmonitor=false", "-c", "credential.interactive=never"]


def _run(args: list[str], cwd: Path, timeout: int = 60) -> tuple[int, str]:
    """Git без жодних запитань: без вводу, редактора, підпису й фонового прибирання."""
    env = {**os.environ, "LC_ALL": "C", "LANGUAGE": "C", "GIT_TERMINAL_PROMPT": "0", "GIT_EDITOR": "true", "GCM_INTERACTIVE": "never",
           "GIT_ASKPASS": "", "SSH_ASKPASS": ""}
    if args and args[0] and len(args) > 1:
        args = [args[0], *QUIET, *args[1:]]
    from ..core import proc
    code, out = proc.run(args, cwd=str(cwd), timeout=timeout, env=env)
    if code == 124:
        return 124, f"Git не відповів за {timeout} с"
    if code == 127:
        return 127, f"Не вдалося запустити Git: {out}"
    return code, out.strip()


def _git_places() -> list[Path]:
    out = []
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            sub = Path(base) / ("Programs/Git" if env == "LOCALAPPDATA" else "Git")
            out += [sub / "cmd" / "git.exe", sub / "bin" / "git.exe"]
    out += [Path("/usr/bin/git"), Path("/opt/homebrew/bin/git"), Path("/usr/local/bin/git")]
    return out


_GIT_PLACES = _git_places()


@dataclass
class GitConnector(Connector):
    id: str = "git"
    name: str = "Git · версії гри"
    kind: Kind = Kind.VERSIONS
    description: str = ("Кожне «Зберегти версію» записує повний стан гри; до будь-якої версії можна повернутися. "
                        "За бажанням версії відправляються у ваш репозиторій GitHub.")
    capabilities: list[str] = field(default_factory=lambda: ["версії", "історія", "GitHub"])
    icon: str = "💾"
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
        val = (self.value("git_path") or "git").strip().strip('"')
        if shutil.which(val) or Path(val).is_file():
            return val
        # Git щойно встановили, а PATH цього процесу ще старий — шукаємо у стандартних місцях
        for cand in _GIT_PLACES:
            if cand.is_file():
                return str(cand)
        return val

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        g = self._git()
        exe = shutil.which(g) or (g if Path(g).is_file() else None)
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
        else:   # старі проєкти: дописуємо нові правила (резервні копії не потрапляють у версії)
            have = gi.read_text(encoding="utf-8", errors="replace")
            missing = [ln for ln in GITIGNORE.splitlines() if ln and not ln.startswith("#") and ln not in have.split()]
            if missing:
                gi.write_text(have.rstrip("\n") + "\n" + "\n".join(missing) + "\n", encoding="utf-8")
                _run([self._git(), "rm", "-r", "-q", "--cached", "--ignore-unmatch", *missing], root)
        remote = self.value("remote").strip()
        if remote:
            code, _ = _run([self._git(), "remote", "get-url", "origin"], root)
            _run([self._git(), "remote", "set-url" if code == 0 else "add", "origin", remote], root)

    def _identity(self) -> list[str]:
        author = (self.value("author") or "haviton").strip() or "haviton"
        login = re.sub(r"[^A-Za-z0-9._-]+", "-", author).strip("-.") or "haviton"
        return ["-c", f"user.name={author}", "-c", f"user.email={login}@users.noreply.github.com"]

    def save_version(self, root: Path, message: str, push: bool = True) -> str:
        """Записати версію. Повертає короткий звіт для журналу. push=False — без надсилання на GitHub
        (його робить push() у фоні, щоб вікно не завмирало)."""
        root = Path(root)
        self.ensure_repo(root)
        _run([self._git(), "add", "-A"], root)
        code, out = _run([self._git(), *self._identity(), "commit", "--no-verify", "-m", message], root, timeout=45)
        if code != 0 and "nothing to commit" in out:
            return "Змін немає — нова версія не потрібна"
        if code != 0:
            return f"Не вдалося зберегти версію: {out[-300:]}"
        _, short = _run([self._git(), "rev-parse", "--short", "HEAD"], root)
        report = f"Версію збережено ({short}): {message}"
        if push and self.value("remote").strip():
            report += " · " + self.push(root)
        return report

    def push(self, root: Path) -> str:
        code, out = _run([self._git(), "push", "-u", "origin", "HEAD"], Path(root), timeout=180)
        return "надіслано на GitHub" if code == 0 else f"GitHub: {out[-200:]}"

    def restore(self, root: Path, commit: str) -> str:
        """Повернути гру до версії commit. Поточний стан спершу зберігається окремою версією,
        тож повернення теж можна скасувати. Історія не переписується."""
        root = Path(root)
        if not re.fullmatch(r"[0-9a-f]{4,40}", commit or ""):
            return "Невідома версія"
        code, _ = _run([self._git(), "cat-file", "-e", f"{commit}^{{commit}}"], root)
        if code != 0:
            return f"Версію {commit} не знайдено"
        before = self.save_version(root, f"Стан перед поверненням до {commit}", push=False)
        if before.startswith("Не вдалося"):
            return before
        code, out = _run([self._git(), "restore", f"--source={commit}", "--staged", "--worktree", "--", "."], root,
                         timeout=60)
        if code != 0:
            return f"Не вдалося повернути версію: {out[-300:]}"
        _run([self._git(), "clean", "-fdq"], root)       # файли, яких у тій версії ще не було (крім ігнорованих)
        _run([self._git(), "add", "-A"], root)
        code, out = _run([self._git(), *self._identity(), "commit", "--no-verify", "-m",
                          f"Повернуто версію {commit}"], root, timeout=45)
        if code != 0 and "nothing to commit" not in out:
            return f"Файли повернуто, але не записано версію: {out[-200:]}"
        return f"Гру повернуто до версії {commit}"

    def compare(self, root: Path, commit: str) -> str:
        """Що змінилося від версії commit до поточного стану: рівні, об'єкти, файли — людською мовою."""
        import json as _json
        root = Path(root)

        def summary(doc: dict) -> dict:
            levels = doc.get("levels") or [{"title": doc.get("title", ""), "objects": doc.get("objects", [])}]
            out = {}
            for i, lv in enumerate(levels, 1):
                roles: dict[str, int] = {}
                for o in lv.get("objects") or []:
                    roles[o.get("role", "?")] = roles.get(o.get("role", "?"), 0) + 1
                out[f"{i}. {lv.get('title', '')}".strip()] = roles
            return out

        code, old_txt = _run([self._git(), "show", f"{commit}:godot/haviton/level.json"], root)
        try:
            old = summary(_json.loads(old_txt)) if code == 0 else {}
        except ValueError:
            old = {}
        try:
            new = summary(_json.loads((root / "godot" / "haviton" / "level.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            new = {}
        lines = [f"Тоді рівнів: {len(old)} · зараз: {len(new)}"]
        for name in new:
            if name not in old:
                lines.append(f"＋ новий рівень {name}")
            elif new[name] != old[name]:
                diff = []
                for role in sorted(set(new[name]) | set(old[name])):
                    a, b = old[name].get(role, 0), new[name].get(role, 0)
                    if a != b:
                        diff.append(f"{role} {a}→{b}")
                lines.append(f"✎ {name}: " + ", ".join(diff))
        for name in old:
            if name not in new:
                lines.append(f"－ рівня більше немає: {name}")
        code, stat = _run([self._git(), "diff", "--stat", "--stat-width=70", commit, "--", "."], root)
        files = [ln.strip() for ln in stat.splitlines() if "|" in ln]
        if files:
            lines.append(f"\nЗмінених файлів: {len(files)}")
            lines += files[:15]
        if len(lines) == 1 and not files:
            lines.append("Відтоді нічого не змінилося.")
        return "\n".join(lines)

    def history(self, root: Path, limit: int = 30) -> list[tuple[str, str, str]]:
        """[(хеш, дата, повідомлення)]"""
        if not (Path(root) / ".git").exists():
            return []
        code, out = _run([self._git(), "log", f"-{limit}", "--date=format:%d.%m.%Y %H:%M", "--pretty=%h|%ad|%s"], root)
        if code != 0:
            return []
        return [tuple(line.split("|", 2)) for line in out.splitlines() if line.count("|") >= 2]
