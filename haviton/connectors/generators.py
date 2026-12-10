"""Генерація з тексту: Meshy (3D-моделі), ElevenLabs (звукові ефекти), Ollama (локальні ШІ-моделі).

Ключі — власні ключі користувача; оплата — напряму сервісу (у Meshy й ElevenLabs є безкоштовні ліміти,
Ollama безкоштовна й працює на вашому ПК).
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from ..core.connector import FREE, FREEMIUM, CheckResult, Connector, Kind, Setting, Status
from .library import USER_AGENT, add_credit


def _slug(text: str, n: int = 40) -> str:
    s = re.sub(r"[^\w\-]+", "_", text.strip(), flags=re.UNICODE).strip("_")
    return (s[:n] or "item").lower()


def _http(url: str, data: dict | None = None, headers: dict | None = None, timeout: int = 60, raw: bool = False):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    h = {"User-Agent": USER_AGENT, **(headers or {})}
    if body is not None:
        h["Content-Type"] = "application/json"
    req = Request(url, data=body, headers=h, method="POST" if body is not None else "GET")
    try:
        with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — фіксовані адреси сервісів
            out = resp.read()
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        if exc.code in (401, 403):
            raise RuntimeError("ключ не прийнято — перевірте його в налаштуваннях роз'єму") from exc
        if exc.code == 402:
            raise RuntimeError("недостатньо кредитів на рахунку сервісу") from exc
        raise RuntimeError(f"сервіс відповів помилкою {exc.code}: {detail}") from exc
    return out if raw else json.loads(out.decode("utf-8"))


# ------------------------------------------------------------------ Meshy: текст → 3D
@dataclass
class MeshyConnector(Connector):
    id: str = "meshy"
    name: str = "Meshy"
    kind: Kind = Kind.MODELS_3D
    description: str = "Генерація 3D-моделі з тексту: опишіть предмет — отримайте модель .glb з текстурами."
    capabilities: list[str] = field(default_factory=lambda: ["текст → 3D", "текстури"])
    icon: str = "✨"
    pricing: str = FREEMIUM
    website: str = "https://www.meshy.ai"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("api_key", "Ключ API Meshy", secret=True),
        Setting("ai_model", "Модель геометрії", default="meshy-6-lite"),
        Setting("texture_model", "Модель текстур", default="meshy-6-lite"),
    ])
    GENERATES = "models"

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        if not self.value("api_key"):
            return CheckResult(Status.NOT_CONFIGURED, "Вставте ключ Meshy (meshy.ai → API)")
        return CheckResult(Status.READY, "Ключ є")

    def generate(self, prompt: str, project_root: Path, progress=lambda _t: None, **_kw) -> list[Path]:
        key = self.value("api_key")
        if not key:
            raise RuntimeError("вставте ключ Meshy у налаштуваннях роз'єму")
        auth = {"Authorization": f"Bearer {key}"}
        task = _http("https://api.meshy.ai/openapi/v2/text-to-3d", {
            "prompt": prompt[:800], "ai_model": self.value("ai_model") or "meshy-6-lite",
            "texture_model": self.value("texture_model") or "meshy-6-lite", "target_formats": ["glb"],
        }, auth)
        tid = task.get("id") or task.get("result")
        progress(f"Meshy прийняв завдання {tid}, генерую…")
        started = time.monotonic()
        while True:
            time.sleep(6)
            t = _http(f"https://api.meshy.ai/openapi/v2/tasks/{tid}", headers=auth)
            st = t.get("status", "")
            pct = t.get("progress")
            progress(f"Meshy: {st}" + (f" {pct}%" if pct is not None else ""))
            if st == "SUCCEEDED":
                break
            if st in ("FAILED", "CANCELED", "EXPIRED"):
                raise RuntimeError(f"Meshy не зміг згенерувати модель ({st})")
            if time.monotonic() - started > 900:
                raise RuntimeError("Meshy генерує надто довго (понад 15 хв)")
        url = ((t.get("output") or {}).get("model_urls") or t.get("model_urls") or {}).get("glb")
        if not url:
            raise RuntimeError("Meshy не повернув файл .glb")
        name = _slug(prompt)
        dest = Path(project_root) / "assets" / "models" / name / f"{name}.glb"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(_http(url, timeout=300, raw=True))
        add_credit(project_root, {"file": str(dest.relative_to(project_root)).replace("\\", "/"), "name": prompt[:80],
                                  "source": "Meshy (згенеровано)", "url": "https://www.meshy.ai", "author": "haviton",
                                  "license": "згенеровано — див. умови Meshy"})
        return [dest]


# ------------------------------------------------------------------ ElevenLabs: текст → звук
@dataclass
class ElevenLabsConnector(Connector):
    id: str = "elevenlabs"
    name: str = "ElevenLabs"
    kind: Kind = Kind.AUDIO
    description: str = "Генерація звукових ефектів з тексту: «скрип старих дверей», «шум хвиль» — до 30 секунд."
    capabilities: list[str] = field(default_factory=lambda: ["звукові ефекти", "атмосфера"])
    icon: str = "🎙"
    pricing: str = FREEMIUM
    website: str = "https://elevenlabs.io"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("api_key", "Ключ API ElevenLabs", secret=True),
    ])
    GENERATES = "sounds"

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        if not self.value("api_key"):
            return CheckResult(Status.NOT_CONFIGURED, "Вставте ключ ElevenLabs (профіль → API keys)")
        return CheckResult(Status.READY, "Ключ є")

    def generate(self, prompt: str, project_root: Path, progress=lambda _t: None, duration: float | None = None,
                 **_kw) -> list[Path]:
        key = self.value("api_key")
        if not key:
            raise RuntimeError("вставте ключ ElevenLabs у налаштуваннях роз'єму")
        body = {"text": prompt}
        if duration:
            body["duration_seconds"] = max(0.5, min(30.0, float(duration)))
        progress("ElevenLabs генерує звук…")
        audio = _http("https://api.elevenlabs.io/v1/sound-generation", body, {"xi-api-key": key}, timeout=180, raw=True)
        name = _slug(prompt)
        dest = Path(project_root) / "assets" / "sounds" / f"{name}.mp3"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(audio)
        add_credit(project_root, {"file": str(dest.relative_to(project_root)).replace("\\", "/"), "name": prompt[:80],
                                  "source": "ElevenLabs (згенеровано)", "url": "https://elevenlabs.io",
                                  "author": "haviton", "license": "згенеровано — див. умови ElevenLabs"})
        return [dest]


# ------------------------------------------------------------------ Ollama: локальні ШІ-моделі
@dataclass
class OllamaConnector(Connector):
    id: str = "ollama"
    name: str = "Ollama · локальні моделі"
    kind: Kind = Kind.AI_MODEL
    description: str = ("Безкоштовні ШІ-моделі на вашому комп'ютері, без інтернету й оплати за токени. "
                        "Встановіть Ollama з ollama.com, завантажте модель (наприклад, «ollama pull qwen2.5:14b») "
                        "і виберіть постачальника «Ollama (локально)» у роз'ємі ШІ-моделі.")
    capabilities: list[str] = field(default_factory=lambda: ["план", "код", "без оплати"])
    icon: str = "🦙"
    pricing: str = FREE
    website: str = "https://ollama.com"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("url", "Адреса Ollama", default="http://localhost:11434"),
        Setting("model", "Модель", default="qwen2.5:14b"),
    ])

    _cache: dict = field(default_factory=dict, repr=False)

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        key = (self.value("url"), self.value("model"))
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < 15:
            return hit[1]
        res = self._probe()
        self._cache[key] = (time.monotonic(), res)
        return res

    def _probe(self) -> CheckResult:
        try:
            tags = _http(self.value("url").rstrip("/") + "/api/tags", timeout=4)
            names = [m.get("name", "") for m in tags.get("models", [])]
            if not names:
                return CheckResult(Status.NOT_CONFIGURED, "Ollama працює, але моделей немає — «ollama pull …»")
            have = self.value("model") in names
            return CheckResult(Status.READY if have else Status.NOT_CONFIGURED,
                               f"Ollama працює · моделі: {', '.join(names[:4])}"
                               + ("" if have else f" · немає «{self.value('model')}»"))
        except Exception:  # noqa: BLE001
            return CheckResult(Status.ERROR, "Ollama не запущена на цьому комп'ютері")

    def chat(self, system: str, messages: list[dict], timeout: int = 600) -> tuple[str, int, int]:
        data = _http(self.value("url").rstrip("/") + "/api/chat",
                     {"model": self.value("model"), "stream": False,
                      "messages": [{"role": "system", "content": system}, *messages]}, timeout=timeout)
        return data.get("message", {}).get("content", ""), data.get("prompt_eval_count", 0), data.get("eval_count", 0)
