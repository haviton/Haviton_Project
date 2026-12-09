"""Що стоїть у сцені Haviton Viewer: список моделей і їхні позиції (godot/haviton/scene.json)."""

from __future__ import annotations

import json
from pathlib import Path


class SceneState:
    def __init__(self, project_root: Path | None):
        self.root = Path(project_root) if project_root else None
        self.items: list[dict] = []   # {"id", "path" (абсолютний), "position": [x, y, z]}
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
            p = self.root / it["rel"]
            if p.exists():
                self.items.append({"id": it["id"], "path": str(p), "position": it.get("position", [0, 0, 0])})

    def save(self):
        if not self.file:
            return
        self.file.parent.mkdir(parents=True, exist_ok=True)
        data = {"items": [{"id": i["id"], "rel": str(Path(i["path"]).relative_to(self.root)).replace("\\", "/"),
                           "position": i["position"]} for i in self.items]}
        self.file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def add(self, path: Path) -> dict:
        path = Path(path)
        base = path.parent.name if path.parent.name not in ("models", "") else path.stem
        n = sum(1 for i in self.items if i["id"].split("#")[0] == base)
        item = {"id": f"{base}#{n + 1}" if n else base, "path": str(path),
                "position": [round(len(self.items) * 1.6, 2), 0, 0]}
        self.items.append(item)
        self.save()
        return item

    def clear(self):
        self.items = []
        self.save()

    def names(self) -> list[str]:
        return [i["id"] for i in self.items]
