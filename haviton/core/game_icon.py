"""Значок гри: рисується без сторонніх програм (PNG і ICO), колір — від назви гри.

Якщо людина поклала власний godot/icon.png, Haviton його не чіпає.
"""

from __future__ import annotations

import colorsys
import hashlib
import struct
import zlib
from pathlib import Path

AUTO_MARK = "haviton/icon_auto.txt"      # позначка: icon.png намалював Haviton, його можна оновлювати


def _png(width: int, height: int, rows: list[bytes]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + r for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def _ico(png: bytes, size: int = 256) -> bytes:
    """ICO з PNG усередині (так уміє Windows Vista і новіші)."""
    dim = 0 if size >= 256 else size
    return struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), 22) + png


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw(title: str, size: int = 256) -> bytes:
    hue = int(hashlib.md5(title.encode("utf-8")).hexdigest()[:4], 16) / 65535.0
    top = tuple(int(c * 255) for c in colorsys.hsv_to_rgb(hue, 0.55, 0.95))
    bottom = tuple(int(c * 255) for c in colorsys.hsv_to_rgb((hue + 0.08) % 1.0, 0.75, 0.45))
    sun = (255, 236, 170)
    hill_far = _mix(bottom, (20, 24, 32), 0.35)
    hill_near = _mix(bottom, (10, 12, 18), 0.65)
    r = size * 0.2                      # заокруглення кутів
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            # прозорі заокруглені кути
            cx = min(max(x, r), size - 1 - r)
            cy = min(max(y, r), size - 1 - r)
            inside = (x - cx) ** 2 + (y - cy) ** 2 <= r * r
            if not inside:
                row += b"\x00\x00\x00\x00"
                continue
            col = _mix(top, bottom, y / size)
            # сонце
            if (x - size * 0.66) ** 2 + (y - size * 0.36) ** 2 <= (size * 0.14) ** 2:
                col = sun
            # далекі й ближні пагорби
            if y > size * 0.62 - size * 0.12 * (1 - abs((x / size) * 2 - 0.7)):
                col = hill_far
            if y > size * 0.74 - size * 0.10 * (1 - abs((x / size) * 2 - 1.35)):
                col = hill_near
            row += bytes(col) + b"\xff"
        rows.append(bytes(row))
    return _png(size, size, rows)


def ensure(godot_dir: Path, title: str, ico_path: Path | None = None) -> Path:
    """Готує godot/icon.png (якщо власного немає) і, за потреби, .ico для Windows. Повертає шлях до PNG."""
    godot_dir = Path(godot_dir)
    png_path = godot_dir / "icon.png"
    mark = godot_dir / AUTO_MARK
    if not png_path.exists() or mark.exists():
        png_path.write_bytes(draw(title))
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(title, encoding="utf-8")
    if ico_path:
        Path(ico_path).write_bytes(_ico(png_path.read_bytes()))
    return png_path


def project_settings(text: str) -> str:
    """Значок вікна гри й заставка запуску без логотипа Godot — у project.godot."""
    lines = []
    if "config/icon=" not in text:
        lines.append('config/icon="res://icon.png"')
    if "boot_splash/show_image=" not in text:
        lines.append("boot_splash/show_image=false")
        lines.append("boot_splash/bg_color=Color(0.07, 0.07, 0.09, 1)")
    if not lines:
        return text
    if "[application]\n" in text:
        return text.replace("[application]\n", "[application]\n\n" + "\n".join(lines) + "\n", 1)
    return text + "\n[application]\n\n" + "\n".join(lines) + "\n"
