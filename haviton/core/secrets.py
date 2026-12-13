"""Захищене зберігання ключів API: сховище паролів системи (Windows — Диспетчер облікових даних,
macOS — Связка ключів) через бібліотеку keyring. У файлі налаштувань лишається тільки позначка.

Якщо keyring недоступна (рідкісні системи) — ключі лишаються у файлі налаштувань, як раніше, і Haviton про це
пише в журналі.
"""

from __future__ import annotations

SERVICE = "Haviton"
MARK = "🔒"            # у config.json замість ключа: справжнє значення — у сховищі системи

try:
    import keyring as _keyring
    from keyring.errors import KeyringError as _KeyringError
except Exception:  # noqa: BLE001
    _keyring = None
    _KeyringError = Exception


def available() -> bool:
    """Чи є справжнє сховище паролів системи (а не «заглушка» keyring без сховища)."""
    if _keyring is None:
        return False
    try:
        backend = _keyring.get_keyring()
        name = type(backend).__name__.lower()
        return float(getattr(backend, "priority", 0) or 0) > 0 and "fail" not in name and "null" not in name
    except Exception:  # noqa: BLE001
        return False


def put(name: str, value: str) -> bool:
    """Зберегти ключ у сховищі системи. False — не вдалося (тоді лишаємо у файлі)."""
    if not available():
        return False
    try:
        if value:
            _keyring.set_password(SERVICE, name, value)
        else:
            try:
                _keyring.delete_password(SERVICE, name)
            except Exception:  # noqa: BLE001
                pass
        return True
    except (_KeyringError, Exception):  # noqa: BLE001
        return False


def get(name: str) -> str:
    if not available():
        return ""
    try:
        return _keyring.get_password(SERVICE, name) or ""
    except (_KeyringError, Exception):  # noqa: BLE001
        return ""


def protect(values: dict, secret_keys: list[str], prefix: str) -> dict:
    """Копія налаштувань для запису у файл: секрети — у сховище системи, у файлі — позначка."""
    out = dict(values)
    for k in secret_keys:
        v = str(values.get(k, "") or "")
        if not v or v == MARK:
            continue
        if put(f"{prefix}.{k}", v):
            out[k] = MARK
    return out


def reveal(values: dict, secret_keys: list[str], prefix: str) -> dict:
    """Після читання файлу: позначки замінюються справжніми ключами зі сховища системи."""
    for k in secret_keys:
        if values.get(k) == MARK:
            values[k] = get(f"{prefix}.{k}")
    return values
