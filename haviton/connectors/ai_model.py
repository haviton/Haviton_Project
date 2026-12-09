"""Роз'єм ШІ-моделі — «мозок» станції. Користувач обирає модель і вставляє свій API-ключ."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..core.connector import CheckResult, Connector, Kind, Setting, Status

PROVIDERS = ["Anthropic (Claude)", "OpenAI (GPT)", "Тест (без ШІ)"]


@dataclass
class AIModelConnector(Connector):
    id: str = "ai_model"
    name: str = "ШІ-модель (мозок)"
    kind: Kind = Kind.AI_MODEL
    description: str = "Думає, пише код і приймає творчі рішення. Оплата — за токени через ваш API-ключ."
    capabilities: list[str] = field(default_factory=lambda: ["план", "код", "сюжет", "виправлення"])
    icon: str = "🧠"
    pricing: str = "Платно (свій API-ключ)"
    core: bool = True
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("provider", "Постачальник", default=PROVIDERS[0]),
        Setting("model", "Модель", default="claude-opus-5-5"),
        Setting("api_key", "API-ключ", secret=True),
        Setting("budget_usd", "Бюджет на одну гру, $", default="20"),
    ])

    def check(self) -> CheckResult:
        if self.value("provider").startswith("Тест"):
            return CheckResult(Status.READY, "Тестовий режим: готові відповіді без ШІ й без витрат")
        key = self.value("api_key")
        if not key:
            return CheckResult(Status.NOT_CONFIGURED, "Вставте API-ключ")
        try:
            float(self.value("budget_usd"))
        except ValueError:
            return CheckResult(Status.ERROR, "Бюджет має бути числом")
        # Справжній запит до моделі додамо в розділі 4 («Роз'єм ШІ-моделі»).
        return CheckResult(Status.READY, "Ключ збережено (перевірку зв'язку додамо в розділі 4)")
