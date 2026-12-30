"""Claude через підписку користувача (Pro/Max) — без API-ключа.

Haviton викликає встановлений Claude Code у режимі «одна відповідь» (`claude -p`).
Користувач один раз входить у свій акаунт Claude командою `claude`; витрачаються ліміти підписки.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HINT = ("Встановіть Claude Code і увійдіть у свій акаунт Claude: "
        + ("Термінал → curl -fsSL https://claude.ai/install.sh | bash" if sys.platform == "darwin"
           else "PowerShell → irm https://claude.ai/install.ps1 | iex")
        + " → потім команда claude → вхід через браузер.")


def find_claude() -> str | None:
    """Шлях до claude(.exe): з PATH або зі стандартних місць інсталятора."""
    found = shutil.which("claude")
    if found:
        return found
    home = Path.home()
    for p in (home / ".local" / "bin" / "claude.exe", home / ".local" / "bin" / "claude",
              home / ".claude" / "local" / "claude.exe", home / ".claude" / "local" / "claude",
              Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd"):
        if p.is_file():
            return str(p)
    return None


def _env() -> dict:
    env = dict(os.environ)
    # Ключ API в середовищі змусив би Claude Code платити з балансу API замість підписки
    env.pop("ANTHROPIC_API_KEY", None)
    env.pop("ANTHROPIC_AUTH_TOKEN", None)
    return env


def _flags() -> dict:
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


_VER: dict = {}      # кеш: шлях → (час, версія), щоб не запускати claude щоразу при оновленні вікна


def version() -> str | None:
    import time
    exe = find_claude()
    if not exe:
        return None
    hit = _VER.get(exe)
    if hit and time.time() - hit[0] < 120:
        return hit[1]
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30,
                             env=_env(), **_flags())
        ver = (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr).strip() else None
    except Exception:  # noqa: BLE001
        ver = None
    _VER[exe] = (time.time(), ver)
    return ver


def build_prompt(system: str, messages: list[dict]) -> str:
    """Уся розмова одним текстом (Claude Code у режимі -p приймає один запит)."""
    parts = ["ІНСТРУКЦІЇ (виконуй їх точно, відповідай лише текстом, без інструментів):", system.strip(), ""]
    if len(messages) == 1:
        parts += ["ЗАПИТ:", str(messages[0].get("content", ""))]
    else:
        parts.append("РОЗМОВА (відповідай на останнє повідомлення користувача):")
        for m in messages:
            who = "КОРИСТУВАЧ" if m.get("role") == "user" else "ТИ"
            parts += [f"[{who}]", str(m.get("content", "")), ""]
    return "\n".join(parts)


def parse_output(raw: str) -> tuple[bool, str, int, int]:
    """Результат `claude -p --output-format json` → (ok, текст, токени вхід, вихід)."""
    raw = (raw or "").strip()
    try:
        data = json.loads(raw.splitlines()[-1] if raw and not raw.startswith("{") else raw)
    except (json.JSONDecodeError, IndexError):
        return False, "Claude Code відповів незрозуміло: " + raw[:300], 0, 0
    usage = data.get("usage") or {}
    tin = int(usage.get("input_tokens", 0)) + int(usage.get("cache_read_input_tokens", 0)) \
        + int(usage.get("cache_creation_input_tokens", 0))
    tout = int(usage.get("output_tokens", 0))
    text = str(data.get("result", ""))
    if data.get("is_error") or data.get("subtype", "success") != "success":
        low = text.lower()
        if "limit" in low or "ліміт" in low:
            return False, "Вичерпано ліміт підписки Claude — агент продовжить, коли ліміт відновиться. " + text[:200], tin, tout
        if "login" in low or "auth" in low or "/login" in low:
            return False, "Claude Code не увійшов у ваш акаунт: відкрийте PowerShell, наберіть claude і увійдіть. " + text[:200], tin, tout
        return False, "Claude Code: " + (text[:300] or "помилка"), tin, tout
    return True, text, tin, tout


def search(model: str, prompt: str, timeout: int = 300) -> tuple[bool, str, int, int]:
    """Запит із вебпошуком підписки: дозволено лише WebSearch — ні файлів, ні команд."""
    exe = find_claude()
    if not exe:
        return False, "Claude Code не знайдено", 0, 0
    cmd = [exe, "-p", "--output-format", "json", "--tools", "WebSearch", "--allowedTools", "WebSearch"]
    if model and model.startswith("claude"):
        cmd += ["--model", model]
    with tempfile.TemporaryDirectory(prefix="haviton_claude_") as work:
        try:
            run = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=timeout, cwd=work, env=_env(), **_flags())
        except Exception as exc:  # noqa: BLE001 — без пошуку агент вигадає сам
            return False, str(exc)[:200], 0, 0
    if run.returncode != 0 or not (run.stdout or "").strip():
        return False, (run.stderr or "")[:200], 0, 0
    return parse_output(run.stdout)


def ask(model: str, system: str, messages: list[dict], timeout: int = 900,
        images: list | None = None) -> tuple[bool, str, int, int]:
    """images — знімки гри: кладемо в робочу теку й дозволяємо Claude лише читати файли (Read), щоб він їх побачив."""
    exe = find_claude()
    if not exe:
        return False, "Claude Code не знайдено. " + HINT, 0, 0
    cmd = [exe, "-p", "--output-format", "json", "--tools", "Read" if images else ""]
    if model and model.startswith("claude"):
        cmd += ["--model", model]
    prompt = build_prompt(system, messages)
    with tempfile.TemporaryDirectory(prefix="haviton_claude_") as work:   # порожня тека: без файлів проєкту
        if images:
            names = []
            for i, img in enumerate(images, 1):
                dst = Path(work) / f"shot{i}{Path(img).suffix or '.png'}"
                shutil.copy2(img, dst)
                names.append(dst.name)
            prompt += ("\n\nЗНІМКИ ГРИ в поточній теці: " + ", ".join(names)
                       + ". Відкрий кожен інструментом Read і подивись уважно, перш ніж відповідати.")
        try:
            run = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                                 timeout=timeout, cwd=work, env=_env(), **_flags())
        except subprocess.TimeoutExpired:
            return False, "Claude Code не відповів вчасно. Спробуйте ще раз.", 0, 0
        except Exception as exc:  # noqa: BLE001
            return False, f"Не вдалося запустити Claude Code: {exc}", 0, 0
        if run.returncode != 0 and "--tools" in (run.stderr or "") and "unknown" in (run.stderr or "").lower():
            del cmd[cmd.index("--tools"):cmd.index("--tools") + 2]     # старіша версія без --tools
            run = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                                 timeout=timeout, cwd=work, env=_env(), **_flags())
    if not (run.stdout or "").strip():
        return False, "Claude Code: " + ((run.stderr or "").strip()[:300] or "порожня відповідь"), 0, 0
    return parse_output(run.stdout)
