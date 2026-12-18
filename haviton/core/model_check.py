"""Чи модель із бібліотеки повна: усі картинки-текстури, на які вона посилається, справді лежать поруч.

Модель без частини текстур у грі має білі плями (голова «без верху»), тож таку агент відкидає й бере іншу.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path
from urllib.parse import unquote

GAME_IMAGES = (".png", ".jpg", ".jpeg", ".webp")


def _gltf_json(path: Path) -> dict | None:
    try:
        if path.suffix.lower() == ".glb":
            raw = path.read_bytes()
            if raw[:4] != b"glTF" or len(raw) < 20:
                return None
            n, kind = struct.unpack_from("<II", raw, 12)
            if kind != 0x4E4F534A:          # «JSON»
                return None
            return json.loads(raw[20:20 + n].decode("utf-8"))
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, struct.error, UnicodeDecodeError):
        return None


def gaps(model: Path | str) -> list[str]:
    """Чого бракує моделі: назви відсутніх картинок (порожньо — модель повна). Непрочитаний файл — [«файл»]."""
    path = Path(model)
    data = _gltf_json(path)
    if data is None:
        return [path.name]
    missing: list[str] = []
    for i, img in enumerate(data.get("images") or []):
        uri = str(img.get("uri") or "")
        if not uri:
            if "bufferView" not in img:
                missing.append(f"картинка {i}")
            continue
        if uri.startswith("data:"):
            continue
        name = unquote(uri)
        if Path(name).suffix.lower() not in GAME_IMAGES:
            missing.append(f"{name} (формат, який гра не читає)")
        elif not (path.parent / name).is_file():
            missing.append(name)
    for i, tex in enumerate(data.get("textures") or []):
        if "source" not in tex:            # лише стиснута картинка (KTX2/Basis) — гра її не відкриє
            missing.append(f"текстура {i} без звичайної картинки")
    for b in data.get("buffers") or []:
        uri = str(b.get("uri") or "")
        if uri and not uri.startswith("data:") and not (path.parent / unquote(uri)).is_file():
            missing.append(unquote(uri))
    return missing
