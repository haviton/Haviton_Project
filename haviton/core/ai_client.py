"""Звернення до ШІ-моделі користувача через його API-ключ (Anthropic або OpenAI).

Без сторонніх бібліотек: звичайний HTTPS-запит. Повертає текст відповіді й кількість токенів.
"""

from __future__ import annotations

import json
import socket
import time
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
    truncated: bool = False      # модель уперлася в ліміт токенів — відповідь обрізана


# Тимчасові збої, після яких варто почекати й повторити: перевантаження, ліміт швидкості, збій сервера, мережа.
RETRY_CODES = {408, 409, 429, 500, 502, 503, 504, 529}
RETRY_DELAYS = (3, 8, 20, 45)      # секунди між спробами (до 5 спроб разом)


def _retry_after(exc: Exception) -> float | None:
    try:
        v = exc.headers.get("retry-after") if isinstance(exc, HTTPError) and exc.headers else None
        return min(90.0, float(v)) if v else None
    except (TypeError, ValueError):
        return None


def _post_with_retry(url: str, headers: dict, body: dict, timeout: int, sleep=time.sleep) -> dict:
    last: Exception | None = None
    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            return _post(url, headers, body, timeout)
        except HTTPError as exc:
            if exc.code not in RETRY_CODES:
                raise
            last = exc
            wait = _retry_after(exc)
        except (URLError, socket.timeout, TimeoutError, ConnectionError) as exc:
            last = exc
            wait = None
        if attempt < len(RETRY_DELAYS):
            sleep(wait if wait is not None else RETRY_DELAYS[attempt])
    raise last  # type: ignore[misc]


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
            return "Забагато запитів або вичерпано ліміт (429): кілька повторів не допомогли. Спробуйте трохи згодом."
        if exc.code in (529, 503):
            return f"Сервіс ШІ перевантажений ({exc.code}): кілька повторів не допомогли. Спробуйте трохи згодом."
        return f"Сервіс ШІ відповів помилкою {exc.code}: {msg}"
    if isinstance(exc, URLError):
        return f"Немає зв'язку із сервісом ШІ: {exc.reason}"
    return f"Помилка запиту: {exc}"


VISION_PROVIDERS = ("Anthropic", "Claude (моя", "OpenAI", "Тест")


def sees_images(provider: str) -> bool:
    """Чи вміє ця ШІ-модель дивитися на знімки гри."""
    return provider.startswith(VISION_PROVIDERS)


def ask_images(provider: str, model: str, api_key: str, system: str, prompt: str, images: list,
               max_tokens: int = 1500, timeout: int = 300) -> AIReply:
    """Запит зі знімками гри (png). Ollama й інші моделі без зору — відмова з поясненням."""
    import base64
    from pathlib import Path as _P
    if not sees_images(provider):
        return AIReply(False, "Ця ШІ-модель не бачить картинок")
    if provider.startswith("Тест"):
        from .fake_model import answer
        return AIReply(True, answer(system, prompt + f"\n[[images:{len(images)}]]"))
    if provider.startswith("Claude (моя"):
        from . import claude_cli
        ok, text, tin, tout = claude_cli.ask(model, system, [{"role": "user", "content": prompt}], images=images)
        return AIReply(ok, text, tin, tout)
    blocks = []
    for img in images:
        raw = _P(img).read_bytes()
        mime = ("image/jpeg" if raw[:3] == b"\xff\xd8\xff" else "image/webp" if raw[8:12] == b"WEBP"
                else "image/gif" if raw[:4] == b"GIF8" else "image/png")      # мініатюри бібліотек бувають різні
        data = base64.b64encode(raw).decode("ascii")
        if provider.startswith("OpenAI"):
            blocks.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}})
        else:
            blocks.append({"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}})
    blocks.append({"type": "text", "text": prompt})
    return ask(provider, model, api_key, system, [{"role": "user", "content": blocks}], max_tokens, timeout)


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
    if provider.startswith("Claude (моя"):
        from . import claude_cli
        ok, text, tin, tout = claude_cli.ask(model, system, messages)
        return AIReply(ok, text, tin, tout)
    if not api_key:
        return AIReply(False, "Вставте API-ключ у роз'єм «ШІ-модель (мозок)» — панель «Проєкт» → «Роз'єми».")
    try:
        if provider.startswith("OpenAI"):
            data = _post_with_retry(OPENAI_URL, {"authorization": f"Bearer {api_key}"},
                                    {"model": model, "max_completion_tokens": max_tokens,
                                     "messages": [{"role": "system", "content": system}, *messages]}, timeout)
            usage = data.get("usage", {})
            choice = data["choices"][0]
            return AIReply(True, choice["message"].get("content") or "",
                           usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                           truncated=choice.get("finish_reason") == "length")
        data = _post_with_retry(ANTHROPIC_URL, {"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                                {"model": model, "max_tokens": max_tokens, "system": system, "messages": messages},
                                timeout)
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        usage = data.get("usage", {})
        return AIReply(True, text, usage.get("input_tokens", 0), usage.get("output_tokens", 0),
                       truncated=data.get("stop_reason") == "max_tokens")
    except Exception as exc:  # noqa: BLE001
        return AIReply(False, _readable_error(exc))
