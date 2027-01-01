"""Робочий простір: папка гри у сховищі з версіями, файлами й журналом."""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import safe_io

ENGINES = {"godot": "Godot", "unity": "Unity"}      # два тунелі; у гри завжди вибрано один
SUBFOLDERS = ["design", "godot", "assets/models", "assets/sounds", "assets/textures", "builds", "logs"]


# Імена, які Windows не дозволяє для папок (незалежно від регістру й розширення)
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
MAX_SLUG = 40


def slugify(name: str, limit: int | None = None) -> str:
    slug = re.sub(r"[^\w\-]+", "_", name.strip(), flags=re.UNICODE).strip("_.")
    if limit:
        slug = slug[:limit].rstrip("_-.")
    slug = slug or "game"
    if slug.split(".")[0].upper() in RESERVED:
        slug += "_gra"
    return slug


@dataclass
class GameProject:
    root: Path
    name: str

    @classmethod
    def create(cls, storage_folder: str, name: str) -> "GameProject":
        root = Path(storage_folder) / slugify(name)
        if not root.exists():      # нова гра — коротка назва папки (довгі шляхи Windows)
            root = Path(storage_folder) / slugify(name, MAX_SLUG)
        for sub in SUBFOLDERS:
            (root / sub).mkdir(parents=True, exist_ok=True)
        meta = root / "haviton.json"
        if not meta.exists():
            meta.write_text(json.dumps({
                "name": name,
                "created": dt.datetime.now().isoformat(timespec="seconds"),
                "versions": [],
            }, ensure_ascii=False, indent=2), encoding="utf-8")
        return cls(root, cls.display_name(str(storage_folder), root.name) if meta.exists() else name)

    @staticmethod
    def list_projects(storage_folder: str) -> list[str]:
        base = Path(storage_folder)
        if not base.is_dir():
            return []
        return sorted(p.name for p in base.iterdir() if (p / "haviton.json").exists())

    @staticmethod
    def display_name(storage_folder: str, folder_name: str) -> str:
        try:
            meta = json.loads((Path(storage_folder) / folder_name / "haviton.json").read_text(encoding="utf-8"))
            return meta.get("name") or folder_name
        except (OSError, ValueError):
            return folder_name

    @property
    def engine(self) -> str:
        """Рушій гри: godot або unity. Працює одне з двох; у старих ігор — godot."""
        meta, _n = safe_io.read_json(self.root / "haviton.json", default=None)
        value = (meta or {}).get("engine") if isinstance(meta, dict) else ""
        return value if value in ENGINES else "godot"

    def set_engine(self, engine: str) -> None:
        if engine not in ENGINES:
            raise ValueError(engine)
        path = self.root / "haviton.json"
        meta, _n = safe_io.read_json(path, default=None)
        meta = meta if isinstance(meta, dict) else {}
        meta["engine"] = engine
        safe_io.write_json(path, meta, backup=True)

    def log(self, text: str) -> None:
        stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(self.root / "logs" / "station.log", "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {text}\n")
