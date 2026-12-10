"""Надійний запуск зовнішніх програм (Godot, Inno Setup) з обмеженням часу.

Вивід іде в тимчасовий файл, а не в канал: якщо програма зависне або залишить дочірні процеси,
Haviton не чекатиме вічно — після тайм-ауту дерево процесів завершується примусово.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile


def kill_tree(pid: int) -> None:
    try:
        if sys.platform.startswith("win"):
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            os.kill(pid, 9)
    except Exception:  # noqa: BLE001
        pass


def run(args: list[str], cwd: str | None = None, timeout: float = 600, env: dict | None = None) -> tuple[int, str]:
    """Повертає (код, вивід). Код 124 — час вичерпано, 127 — програму не запущено."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with tempfile.TemporaryFile(mode="w+b") as out:
        try:
            p = subprocess.Popen(args, cwd=cwd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 creationflags=flags, env=env)
        except OSError as exc:
            return 127, str(exc)
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            kill_tree(p.pid)
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                pass
            code = 124
        out.seek(0)
        text = out.read().decode("utf-8", "replace")
    if code == 124:
        text += f"\n(час вичерпано: {timeout:g} с)"
    return code, text
