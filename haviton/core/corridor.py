"""«Коридор» — етапи, якими станція веде агента від задуму до готової гри.

Агент не переходить на наступний етап, поки поточний не пройшов перевірку.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class StageState(str, Enum):
    WAITING = "очікує"
    ACTIVE = "в роботі"
    CHECKING = "перевірка"
    DONE = "готово"
    FAILED = "не пройшов перевірку"


@dataclass
class Stage:
    id: str
    title: str
    goal: str
    check: str          # що має бути правдою, щоб етап вважався пройденим
    needs: list[str]    # які роз'єми потрібні
    state: StageState = StageState.WAITING


def default_stages() -> list[Stage]:
    return [
        Stage("idea", "Задум", "Тема або книга перетворюється на короткий опис гри",
              "Є опис: жанр, герой, мета, світ", ["game_input", "ai_model"]),
        Stage("design", "Дизайн-документ", "Рівні, механіки, перемога й поразка",
              "Документ має всі обов'язкові розділи", ["ai_model"]),
        Stage("scene", "3D-сцена", "Проєкт Godot з першою сценою й керуванням героєм",
              "Проєкт відкривається й запускається без помилок", ["ai_model", "godot"]),
        Stage("content", "Вміст", "Моделі, звуки, рівні",
              "Усі файли на місці, гра запускається", ["ai_model", "godot"]),
        Stage("game", "Ігровий цикл", "Меню, перемога, поразка, рівні проходяться",
              "Автотест проходить гру від меню до кінця", ["ai_model", "godot"]),
        Stage("build", "Збірка", "Експорт для Windows та інсталятор з номером версії",
              "Інсталятор створено й збережено у сховищі", ["godot", "storage"]),
    ]


@dataclass
class Corridor:
    stages: list[Stage] = field(default_factory=default_stages)

    def current(self) -> Stage | None:
        for s in self.stages:
            if s.state != StageState.DONE:
                return s
        return None

    def progress(self) -> tuple[int, int]:
        done = sum(1 for s in self.stages if s.state == StageState.DONE)
        return done, len(self.stages)
