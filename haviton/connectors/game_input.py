"""Роз'єм вхідних даних: тема гри і (необов'язково) книга, з якої будується сюжет."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from ..core.connector import CheckResult, Connector, Kind, Setting, Status


@dataclass
class GameInputConnector(Connector):
    id: str = "game_input"
    name: str = "Вхідні дані гри"
    kind: Kind = Kind.INPUT
    description: str = "Тема гри або книга, за якою станція складе сюжет."
    capabilities: list[str] = field(default_factory=lambda: ["тема", "книга"])
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("theme", "Тема гри"),
        Setting("book_path", "Книга (необов'язково)", is_path=True),
    ])

    def is_configured(self) -> bool:
        return bool(self.value("theme"))

    def check(self) -> CheckResult:
        if not self.value("theme"):
            return CheckResult(Status.NOT_CONFIGURED, "Опишіть тему гри")
        book = self.value("book_path")
        if book and not os.path.isfile(book):
            return CheckResult(Status.ERROR, "Файл книги не знайдено")
        return CheckResult(Status.READY, "Тема є" + (", книга підключена" if book else ""))
