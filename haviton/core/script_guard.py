"""Охорона скриптів, які пише ШІ: куди їх можна записати й чого в них не можна робити.

Це не повна пісочниця (GDScript у Godot має доступ до всього ПК), а фільтр явних небезпечних викликів:
запуск програм, файли поза грою, мережа, виконання довільного коду. Скрипт із таким викликом не потрапляє
в гру — агент отримує помилку й переписує його.
"""

from __future__ import annotations

import re
from pathlib import Path

SCRIPT_DIR = "scripts"
_PATH_RE = re.compile(r"^scripts/[A-Za-z0-9_\-/]{1,80}\.gd$")

FORBIDDEN: list[tuple[str, str]] = [
    (r"\bOS\s*\.\s*(execute\w*|create_process|create_instance|shell_open|shell_show_in_file_manager|kill|"
     r"move_to_trash|set_environment|unset_environment|set_restart_on_exit)\b", "запуск програм чи зміна системи"),
    (r"\b(FileAccess|DirAccess)\b", "доступ до файлів"),
    (r"\b(HTTPRequest|HTTPClient|StreamPeerTCP|StreamPeerTLS|TCPServer|UDPServer|PacketPeerUDP|WebSocketPeer|"
     r"WebRTC\w*|ENetMultiplayerPeer|ENetConnection)\b", "мережа"),
    (r"\b(Expression|GDScript\s*\.\s*new|set_script|JavaScriptBridge|GDExtension\w*|ClassDB\s*\.\s*instantiate)\b",
     "виконання довільного коду"),
    (r"\b(ResourceSaver|ProjectSettings\s*\.\s*save\w*)\b", "запис ресурсів чи налаштувань"),
    (r"\buser://", "файли користувача"),
    (r"\b(load|preload|ResourceLoader\s*\.\s*load)\s*\(\s*[\"'](?!res://)", "завантаження не з гри"),
]


def safe_path(godot_dir: Path, rel: str) -> Path | None:
    """Повертає шлях усередині godot/scripts або None, якщо шлях підозрілий."""
    rel = str(rel).replace("\\", "/").strip()
    if rel.startswith("res://"):
        rel = rel[len("res://"):]
    if not _PATH_RE.match(rel) or ".." in rel or "//" in rel:
        return None
    base = (Path(godot_dir) / SCRIPT_DIR).resolve()
    target = (Path(godot_dir) / rel).resolve()
    try:
        target.relative_to(base)
    except ValueError:
        return None
    return target


def problems(code: str) -> list[str]:
    """Перелік заборонених викликів у коді (без коментарів)."""
    text = "\n".join(ln.split("#", 1)[0] for ln in str(code).splitlines())
    found = []
    for pattern, why in FORBIDDEN:
        m = re.search(pattern, text)
        if m:
            found.append(f"{m.group(0).strip()} ({why})")
    if not re.search(r"^\s*extends\s+Node\s*$", text, re.M):
        found.append("скрипт має починатися з «extends Node» (об'єкт доступний як target)")
    return found
