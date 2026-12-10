"""Роз'єми, які вже є в каталозі, але ще в розробці (позначені «Незабаром»)."""

from __future__ import annotations

from dataclasses import dataclass

from ..core.connector import FREE, FREEMIUM, PAID, CheckResult, Connector, Kind, Status


@dataclass
class PlannedConnector(Connector):
    ready_in_station: bool = False

    def check(self) -> CheckResult:
        return CheckResult(Status.OFF, "Незабаром у Haviton")


def planned_connectors() -> list[Connector]:
    P = PlannedConnector
    return [
        P("tripo", "Tripo", Kind.MODELS_3D, "Генерація 3D-моделей і персонажів з тексту чи фото.",
          ["текст → 3D", "персонажі"], icon="🔺", pricing=FREEMIUM, website="https://www.tripo3d.ai"),
        P("blender", "Blender", Kind.MODELS_3D,
          "Безкоштовна програма на вашому ПК: доопрацювання й конвертація моделей автоматично.",
          ["конвертація", "оптимізація"], icon="🟠", pricing=FREE, website="https://www.blender.org"),
        P("openai_images", "OpenAI Images", Kind.GRAPHICS, "Генерація зображень: обкладинка, іконки, текстури, концепт-арт.",
          ["картинки", "текстури"], icon="🖼", pricing=PAID, website="https://platform.openai.com"),
        P("stability", "Stability AI", Kind.GRAPHICS, "Генерація зображень і безшовних текстур.",
          ["картинки", "текстури"], icon="🎨", pricing=PAID, website="https://stability.ai"),
    ]

