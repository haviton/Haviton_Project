"""Книга → сюжет: агент читає джерела частинами й складає design/story.md.

Велику книгу не можна віддати моделі цілком, тому працюємо в два кроки:
1) «карта» — кожну частину тексту модель стискає в нотатки (герої, місця, події, предмети);
2) «зведення» — з усіх нотаток модель складає один сюжет гри з розбивкою на рівні.
Довгі книги проріджуємо рівномірно, щоб не перевищити ліміт частин (і бюджет).
"""

from __future__ import annotations

from pathlib import Path

STORY_FILE = "design/story.md"
STORY_SECTIONS = ["Коротко", "Персонажі", "Місця", "Ключові події", "Рівні гри", "Предмети"]
CHUNK_CHARS = 12000
MAX_CHUNKS = 10
MIN_CHARS = 400          # коротші джерела (нотатки) йдуть у паспорт як є, сюжет не потрібен


def collect_text(sources: list[tuple[str, str]]) -> str:
    """sources — [(назва, шлях до витягнутого тексту)]; повертає об'єднаний текст з позначками джерел."""
    parts = []
    for title, path in sources:
        p = Path(path)
        if p.exists():
            t = p.read_text(encoding="utf-8", errors="replace").strip()
            if t:
                parts.append(f"=== Джерело: {title} ===\n{t}")
    return "\n\n".join(parts)


def chunks(text: str, size: int = CHUNK_CHARS, limit: int = MAX_CHUNKS) -> list[str]:
    pieces = []
    i = 0
    while i < len(text):
        end = min(len(text), i + size)
        if end < len(text):                      # ріжемо по абзацу, якщо можна
            cut = text.rfind("\n", i + size // 2, end)
            end = cut if cut > 0 else end
        pieces.append(text[i:end])
        i = end
    if len(pieces) > limit:                      # проріджуємо рівномірно: початок, середина, кінець
        step = (len(pieces) - 1) / (limit - 1)
        pieces = [pieces[round(k * step)] for k in range(limit)]
    return pieces


def needed(root: Path, text: str) -> bool:
    return len(text) >= MIN_CHARS and not (Path(root) / STORY_FILE).exists()


def map_prompt(idx: int, total: int, chunk: str) -> str:
    return (f"Ось частина {idx} з {total} книги чи джерела задуму гри. Випиши стисло українською (до 200 слів) "
            "лише те, що знадобиться для гри: персонажі (хто це, яка роль), місця, ключові події, важливі предмети. "
            "Маркованим списком, без вступу.\n\n" + chunk)


def reduce_prompt(notes: list[str]) -> str:
    joined = "\n\n".join(f"### Частина {i + 1}\n{n}" for i, n in enumerate(notes))
    return ("З нотаток до частин книги склади сюжет 3D-гри у форматі Markdown. Перший рядок — «# Сюжет гри». "
            "Обов'язкові розділи другого рівня: " + ", ".join(f"## {s}" for s in STORY_SECTIONS) +
            ". У «Рівні гри» — 3–6 рівнів, кожен: назва, місце з книги, мета гравця, перешкоди. "
            "Пиши стисло й конкретно — за цим документом будуватимуть сцени.\n\n" + joined)
