"""Роз'єм ШІ-моделі — «мозок» станції. Користувач обирає модель і вставляє свій API-ключ."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..core.connector import CheckResult, Connector, Kind, Setting, Status

PROVIDERS = ["Anthropic (Claude)", "Claude (моя підписка)", "OpenAI (GPT)", "Ollama (локально)", "Тест (без ШІ)"]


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
        Setting("model", "Сильна модель (думання: сюжет, дизайн, ескізи)", default="claude-opus-5-5"),
        Setting("model_eco", "Економна модель (рутинне будування; порожньо — та сама сильна)", default=""),
        Setting("api_key", "API-ключ", secret=True),
        Setting("budget_usd", "Бюджет на одну гру, $", default="20"),
        Setting("price_in", "Ціна вхідних токенів, $ за 1 млн (див. сайт постачальника)", default="5"),
        Setting("price_out", "Ціна вихідних токенів, $ за 1 млн", default="25"),
    ])

    def number(self, key: str) -> float | None:
        """Число з поля налаштувань: приймає «2,5», «2.5», «$ 20», «1 000»; None — якщо це не число."""
        raw = str(self.value(key) or "").replace("$", "").replace("\u00a0", "").replace(" ", "").replace(",", ".")
        try:
            v = float(raw)
        except ValueError:
            return None
        return v if v >= 0 else None

    # розумна економна модель за замовчуванням для кожного постачальника (якщо поле порожнє)
    _ECO_DEFAULT = {
        "Anthropic (Claude)": "claude-haiku-5-5",
        "Claude (моя підписка)": "claude-haiku-5-5",
        "OpenAI (GPT)": "gpt-5-mini",
    }

    def eco_model(self) -> str:
        """Модель для рутинного будування: задана користувачем, або розумний дешевший варіант, або сильна."""
        chosen = str(self.value("model_eco") or "").strip()
        if chosen:
            return chosen
        prov = str(self.value("provider") or "")
        for key, eco in self._ECO_DEFAULT.items():
            if prov.startswith(key):
                return eco
        return str(self.value("model") or "")      # Ollama/Тест чи невідоме — та сама модель

    def is_free(self) -> bool:
        return self.value("provider").startswith(("Тест", "Ollama", "Claude (моя"))

    def prices(self) -> tuple[float, float]:
        """Ціни $ за 1 млн токенів (вхід, вихід). Незрозуміле значення — типова ціна, а не нуль:
        інакше бюджет мовчки перестав би діяти."""
        if self.is_free():
            return 0.0, 0.0
        pin, pout = self.number("price_in"), self.number("price_out")
        return (5.0 if pin is None else pin), (25.0 if pout is None else pout)

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        """Орієнтовна вартість у $ за цінами з налаштувань (тестовий режим і Ollama — безкоштовно)."""
        pin, pout = self.prices()
        return tokens_in / 1e6 * pin + tokens_out / 1e6 * pout

    def budget(self) -> float:
        v = self.number("budget_usd")
        return 20.0 if v is None else v

    def check(self) -> CheckResult:
        if self.value("provider").startswith("Тест"):
            return CheckResult(Status.READY, "Тестовий режим: готові відповіді без ШІ й без витрат")
        if self.value("provider").startswith("Ollama"):
            return CheckResult(Status.READY, "Локальна модель Ollama — безкоштовно (налаштування в роз'ємі Ollama)")
        if self.value("provider").startswith("Claude (моя"):
            from ..core import claude_cli
            ver = claude_cli.version()
            if not ver:
                return CheckResult(Status.NOT_CONFIGURED, "Claude Code не встановлено. " + claude_cli.HINT)
            return CheckResult(Status.READY, f"Через вашу підписку Claude, без ключа (Claude Code {ver}). "
                                             "Витрачаються ліміти підписки")
        key = self.value("api_key")
        if not key:
            return CheckResult(Status.NOT_CONFIGURED, "Вставте API-ключ")
        try:
            float(self.value("budget_usd"))
        except ValueError:
            return CheckResult(Status.ERROR, "Бюджет має бути числом")
        # Справжній запит до моделі додамо в розділі 4 («Роз'єм ШІ-моделі»).
        return CheckResult(Status.READY, "Ключ збережено (перевірку зв'язку додамо в розділі 4)")
