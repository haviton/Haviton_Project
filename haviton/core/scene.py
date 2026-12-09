"""Що стоїть у сцені Haviton Viewer (godot/haviton/scene.json): команди spawn_model і spawn_shape."""

from __future__ import annotations

import json
from pathlib import Path


class SceneState:
    def __init__(self, project_root: Path | None):
        self.root = Path(project_root) if project_root else None
        self.items: list[dict] = []   # готові команди для Godot: {"cmd": "spawn_model"|"spawn_shape", "id", …}
        self.load()

    @property
    def file(self) -> Path | None:
        return self.root / "godot" / "haviton" / "scene.json" if self.root else None

    def load(self):
        if not self.file:
            return
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self.items = []
        for it in data.get("items", []):
            if it.get("cmd") == "spawn_shape":
                self.items.append(it)
            elif "rel" in it:
                p = self.root / it["rel"]
                if p.exists():
                    self.items.append({"cmd": "spawn_model", "id": it["id"], "path": str(p),
                                       "position": it.get("position", [0, 0, 0])})

    def save(self):
        if not self.file:
            return
        self.file.parent.mkdir(parents=True, exist_ok=True)
        out = []
        for i in self.items:
            if i.get("cmd") == "spawn_model":
                out.append({"id": i["id"], "rel": str(Path(i["path"]).relative_to(self.root)).replace("\\", "/"),
                            "position": i["position"]})
            else:
                out.append(i)
        self.file.write_text(json.dumps({"items": out}, ensure_ascii=False, indent=2), encoding="utf-8")

    def add(self, path: Path) -> dict:
        path = Path(path)
        base = path.parent.name if path.parent.name not in ("models", "") else path.stem
        n = sum(1 for i in self.items if i["id"].split("#")[0] == base)
        item = {"cmd": "spawn_model", "id": f"{base}#{n + 1}" if n else base, "path": str(path),
                "position": [round(len(self.items) * 1.6, 2), 0, 0]}
        self.items.append(item)
        self.save()
        return item

    def replace(self, commands: list[dict]):
        """Агент перебудував рівень: зберігаємо лише команди створення об'єктів."""
        self.items = [c for c in commands if c.get("cmd") in ("spawn_model", "spawn_shape")]
        self.save()

    def clear(self):
        self.items = []
        self.save()

    def names(self) -> list[str]:
        return [i["id"] for i in self.items]
