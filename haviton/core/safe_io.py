"""Безпечний запис файлів стану: спершу тимчасовий файл поруч, потім миттєва заміна.

Якщо Haviton чи ПК вимкнеться посеред запису, на диску лишиться або старий, або новий файл —
але ніколи не наполовину записаний. Для важливих файлів зберігається ще й попередня копія (.bak).
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path


def write_text(path: Path | str, text: str, backup: bool = False) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if backup and path.exists():
            try:
                bak = path.with_name(path.name + ".bak")
                if bak.exists():
                    bak.unlink()
                os.replace(path, bak)          # попередня робоча копія
            except OSError:
                pass
        for i in range(5):                    # на Windows файл буває на мить зайнятий антивірусом
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if i == 4:
                    raise
                time.sleep(0.1 * (i + 1))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_json(path: Path | str, data, backup: bool = False) -> None:
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2), backup=backup)


def read_json(path: Path | str, default=None):
    """Читає JSON; якщо файл пошкоджено — бере копію .bak, а зіпсований файл відкладає збоку.
    Повертає (дані, повідомлення_або_None)."""
    path = Path(path)
    if not path.exists():
        bak = path.with_name(path.name + ".bak")
        if bak.exists():
            try:
                return json.loads(bak.read_text(encoding="utf-8")), f"{path.name} не знайдено — відновлено з копії"
            except (OSError, ValueError):
                pass
        return default, None
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, ValueError):
        broken = path.with_name(f"{path.stem}.broken-{time.strftime('%Y%m%d-%H%M%S')}{path.suffix}")
        try:
            os.replace(path, broken)
        except OSError:
            broken = path
        bak = path.with_name(path.name + ".bak")
        if bak.exists():
            try:
                return (json.loads(bak.read_text(encoding="utf-8")),
                        f"{path.name} був пошкоджений — відновлено з резервної копії (зіпсований: {broken.name})")
            except (OSError, ValueError):
                pass
        return default, f"{path.name} був пошкоджений і копії немає — почато з чистого (зіпсований: {broken.name})"
