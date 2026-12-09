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
        P("compiler", "Компілятор гри", Kind.COMPILER,
          "Експорт гри з Godot і збирання інсталятора для Windows з номером версії.",
          ["експорт .exe", "інсталятор"], icon="🏗", pricing=FREE, website="https://jrsoftware.org/isinfo.php"),
        P("ollama", "Ollama · локальні моделі", Kind.AI_MODEL,
          "Безкоштовні ШІ-моделі на вашому комп'ютері, без інтернету й оплати за токени.",
          ["план", "код"], icon="🦙", pricing=FREE, website="https://ollama.com"),
        P("meshy", "Meshy", Kind.MODELS_3D, "Генерація 3D-моделі з тексту або картинки.",
          ["текст → 3D", "картинка → 3D", "текстури"], icon="✨", pricing=FREEMIUM, website="https://www.meshy.ai"),
        P("tripo", "Tripo", Kind.MODELS_3D, "Генерація 3D-моделей і персонажів з тексту чи фото.",
          ["текст → 3D", "персонажі"], icon="🔺", pricing=FREEMIUM, website="https://www.tripo3d.ai"),
        P("blender", "Blender", Kind.MODELS_3D,
          "Безкоштовна програма на вашому ПК: доопрацювання й конвертація моделей автоматично.",
          ["конвертація", "оптимізація"], icon="🟠", pricing=FREE, website="https://www.blender.org"),
        P("openai_images", "OpenAI Images", Kind.GRAPHICS, "Генерація зображень: обкладинка, іконки, текстури, концепт-арт.",
          ["картинки", "текстури"], icon="🖼", pricing=PAID, website="https://platform.openai.com"),
        P("stability", "Stability AI", Kind.GRAPHICS, "Генерація зображень і безшовних текстур.",
          ["картинки", "текстури"], icon="🎨", pricing=PAID, website="https://stability.ai"),
        P("elevenlabs", "ElevenLabs", Kind.AUDIO, "Генерація звукових ефектів і голосів персонажів.",
          ["звукові ефекти", "голоси"], icon="🎙", pricing=FREEMIUM, website="https://elevenlabs.io"),
    ]

