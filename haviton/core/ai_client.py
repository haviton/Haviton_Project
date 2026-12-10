"""Звернення до ШІ-моделі користувача через його API-ключ (Anthropic або OpenAI).

Без сторонніх бібліотек: звичайний HTTPS-запит. Повертає текст відповіді й кількість токенів.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
OPENAI_URL = "https://api.openai.com/v1/chat/completions"


OLLAMA_SETTINGS: dict = {}   # адреса й модель Ollama з роз'єму (заповнює оркестратор)


@dataclass
class AIReply:
    ok: bool
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


def _post(url: str, headers: dict, body: dict, timeout: int) -> dict:
    req = Request(url, data=json.dumps(body).encode("utf-8"),
                  headers={"content-type": "application/json", **headers}, method="POST")
    with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — адреса фіксована
        return json.loads(resp.read().decode("utf-8"))


def _readable_error(exc: Exception) -> str:
    if isinstance(exc, HTTPError):
        try:
            detail = json.loads(exc.read().decode("utf-8"))
            msg = detail.get("error", {}).get("message") or str(detail)
        except Exception:  # noqa: BLE001
            msg = exc.reason
        if exc.code == 401:
            return "Ключ API не прийнято (401). Перевірте ключ у роз'ємі «ШІ-модель»."
        if exc.code == 429:
            return "Забагато запитів або вичерпано ліміт (429). Спробуйте трохи згодом."
        return f"Сервіс ШІ відповів помилкою {exc.code}: {msg}"
    if isinstance(exc, URLError):
        return f"Немає зв'язку із сервісом ШІ: {exc.reason}"
    return f"Помилка запиту: {exc}"


def ask(provider: str, model: str, api_key: str, system: str, messages: list[dict],
        max_tokens: int = 2048, timeout: int = 120) -> AIReply:
    """messages: [{"role": "user"|"assistant", "content": "..."}]"""
    if provider.startswith("Тест"):
        from .fake_model import answer
        last = messages[-1]["content"] if messages else ""
        return AIReply(True, answer(system, last))
    if provider.startswith("Ollama"):
        from ..connectors.generators import OllamaConnector
        oc = OllamaConnector()
        oc.values.update(OLLAMA_SETTINGS)
        try:
            text, tin, tout = oc.chat(system, messages)
            return AIReply(True, text, tin, tout)
        except Exception as exc:  # noqa: BLE001
            return AIReply(False, f"Ollama недоступна: {exc}. Запустіть Ollama й завантажте модель.")
    if not api_key:
        return AIReply(False, "Вставте API-ключ у роз'єм «ШІ-модель (мозок)» — панель «Проєкт» → «Роз'єми».")
    try:
        if provider.startswith("OpenAI"):
            data = _post(OPENAI_URL, {"authorization": f"Bearer {api_key}"},
                         {"model": model, "max_tokens": max_tokens,
                          "messages": [{"role": "system", "content": system}, *messages]}, timeout)
            usage = data.get("usage", {})
            return AIReply(True, data["choices"][0]["message"]["content"],
                           usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
        data = _post(ANTHROPIC_URL, {"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                     {"model": model, "max_tokens": max_tokens, "system": system, "messages": messages}, timeout)
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        usage = data.get("usage", {})
        return AIReply(True, text, usage.get("input_tokens", 0), usage.get("output_tokens", 0))
    except Exception as exc:  # noqa: BLE001
        return AIReply(False, _readable_error(exc))
