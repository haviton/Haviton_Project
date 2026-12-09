"""Оркестратор — «кабіна й маршрут» станції.

Тримає роз'єми, коридор етапів, бюджет і журнал. У цій версії він уміє
перевіряти роз'єми, створювати робочий простір гри й показувати, чого
бракує для старту. Виконання етапів агентом додається в розділі 3.
"""

from __future__ import annotations

from typing import Callable

from ..connectors import default_connectors
from . import config
from .connector import Connector, Status
from .corridor import Corridor
from .workspace import GameProject


class Orchestrator:
    def __init__(self, log: Callable[[str], None] | None = None):
        self.connectors: list[Connector] = default_connectors()
        self.corridor = Corridor()
        self.project: GameProject | None = None
        self._log_cb = log or (lambda _t: None)
        self.load_settings()

    # --- журнал -------------------------------------------------------
    def log(self, text: str) -> None:
        self._log_cb(text)
        if self.project:
            self.project.log(text)

    # --- налаштування ---------------------------------------------------
    def connector(self, cid: str) -> Connector:
        return next(c for c in self.connectors if c.id == cid)

    def load_settings(self) -> None:
        data = config.load().get("connectors", {})
        for c in self.connectors:
            c.values.update(data.get(c.id, {}))

    def save_settings(self) -> None:
        data = config.load()
        data["connectors"] = {c.id: dict(c.values) for c in self.connectors}
        config.save(data)

    # --- перевірки ------------------------------------------------------
    def check_all(self) -> dict[str, Status]:
        result = {}
        for c in self.connectors:
            r = c.check()
            result[c.id] = r.status
            self.log(f"Роз'єм «{c.name}»: {r.status.value} — {r.message}")
        return result

    def missing_for_current_stage(self) -> list[str]:
        stage = self.corridor.current()
        if not stage:
            return []
        return [self.connector(cid).name for cid in stage.needs
                if self.connector(cid).check().status != Status.READY]

    # --- проєкт гри -----------------------------------------------------
    def open_project(self, name: str) -> GameProject:
        folder = self.connector("storage").value("folder")
        self.project = GameProject.create(folder, name)
        self.log(f"Відкрито проєкт гри «{name}» у {self.project.root}")
        return self.project

    def start(self) -> bool:
        stage = self.corridor.current()
        if stage is None:
            self.log("Усі етапи пройдено.")
            return False
        missing = self.missing_for_current_stage()
        if missing:
            self.log(f"Етап «{stage.title}» не може стартувати. Бракує: {', '.join(missing)}")
            return False
        self.log(f"Етап «{stage.title}» готовий до старту. Виконання агентом з'явиться в наступній версії.")
        return True
