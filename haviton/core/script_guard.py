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
    (r"\bOS\b(?!\s*\.\s*(get_ticks_msec|get_ticks_usec|get_name|get_locale|get_locale_language|is_debug_build)\b)",
     "запуск програм чи зміна системи"),
    (r"\bEngine\s*\.\s*get_singleton\b|\b(instance_from_id|str_to_var|bytes_to_var_with_objects|ClassDB)\b",
     "обхід заборон"),
    (r"\b(ConfigFile|ZIPPacker|ZIPReader|PCKPacker)\b|\bsave_(png|jpg|webp|exr|to_wav|resource_pack)\b|"
     r"\bload_resource_pack\b", "запис чи читання файлів"),
    (r"\b(FileAccess|DirAccess)\b", "доступ до файлів"),
    (r"\b(HTTPRequest|HTTPClient|StreamPeerTCP|StreamPeerTLS|TCPServer|UDPServer|PacketPeerUDP|WebSocketPeer|"
     r"WebRTC\w*|ENetMultiplayerPeer|ENetConnection)\b", "мережа"),
    (r"\b(Expression|GDScript\s*\.\s*new|set_script|JavaScriptBridge|GDExtension\w*|ClassDB\s*\.\s*instantiate)\b",
     "виконання довільного коду"),
    (r"\b(ResourceSaver|ProjectSettings\s*\.\s*save\w*)\b", "запис ресурсів чи налаштувань"),
    (r"\buser://", "файли користувача"),
    (r"\b(load|preload)\b(?!\s*\(\s*([\"'])res://[^\"'\n]*\2\s*[,)])(?=\s*[\(\.\),\n]|\s*$)", "завантаження не з гри"),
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


_STR_OR_COMMENT = re.compile(r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\#[^\n]*""")


def _no_comments(code: str) -> str:
    """Прибирає коментарі, не чіпаючи «#» усередині рядків (інакше за ним можна сховати виклик)."""
    return _STR_OR_COMMENT.sub(lambda m: m.group(1) or "", code)


def problems(code: str) -> list[str]:
    """Перелік заборонених викликів у коді (без коментарів)."""
    text = _no_comments(str(code))
    found = []
    for pattern, why in FORBIDDEN:
        m = re.search(pattern, text)
        if m:
            found.append(f"{m.group(0).strip()} ({why})")
    if not re.search(r"^\s*extends\s+Node\s*$", text, re.M):
        found.append("скрипт має починатися з «extends Node» (об'єкт доступний як target)")
    return found
