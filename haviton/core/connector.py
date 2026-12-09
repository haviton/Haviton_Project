"""Стандарт роз'єму: кожен інструмент підключається до станції однаково."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Kind(str, Enum):
    """Вид роз'єму — яку роль інструмент виконує на станції."""

    AI_MODEL = "ШІ-модель"
    ENGINE = "Рушій"
    GENERATOR = "Генератор"
    INPUT = "Вхідні дані"
    STORAGE = "Сховище"
    COMPILER = "Компілятор"
    MODELS_3D = "3D-моделі"
    GRAPHICS = "Графіка й текстури"
    AUDIO = "Звук і музика"
    VERSIONS = "Версії"


class Status(str, Enum):
    NOT_CONFIGURED = "не налаштовано"
    READY = "готовий"
    ERROR = "помилка"
    OFF = "вимкнено"


FREE = "Безкоштовно"
FREEMIUM = "Є безкоштовний ліміт"
PAID = "Платно"


@dataclass
class Setting:
    """Одне поле налаштування роз'єму (ключ API, шлях до програми тощо)."""

    key: str
    label: str
    secret: bool = False
    is_path: bool = False
    is_folder: bool = False
    default: str = ""


@dataclass
class CheckResult:
    status: Status
    message: str


@dataclass
class Connector:
    """Базовий роз'єм. Конкретні інструменти успадковують цей клас.

    Кожен роз'єм описує:
      * що він уміє (capabilities) — оркестратор за цим вирішує, кому дати задачу;
      * які налаштування йому потрібні (settings);
      * як перевірити, що він працює (check).
    """

    id: str
    name: str
    kind: Kind
    description: str
    capabilities: list[str] = field(default_factory=list)
    settings: list[Setting] = field(default_factory=list)
    values: dict[str, str] = field(default_factory=dict)
    icon: str = "🔌"
    pricing: str = FREE
    website: str = ""
    ready_in_station: bool = True      # False — є в каталозі, але ще в розробці
    core: bool = False                 # обов'язковий роз'єм, не вимикається
    default_on: bool = False

    @property
    def enabled(self) -> bool:
        if self.core:
            return True
        return self.values.get("enabled", "1" if self.default_on else "0") == "1"

    def set_enabled(self, on: bool) -> None:
        if not self.core:
            self.values["enabled"] = "1" if on else "0"

    def value(self, key: str) -> str:
        for s in self.settings:
            if s.key == key:
                return self.values.get(key, s.default)
        return self.values.get(key, "")

    def is_configured(self) -> bool:
        return all(self.value(s.key) for s in self.settings)

    def check(self) -> CheckResult:
        if not self.is_configured():
            return CheckResult(Status.NOT_CONFIGURED, "Заповніть налаштування")
        return CheckResult(Status.READY, "Налаштування заповнені")
