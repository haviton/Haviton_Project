"""«Перевірити наживо»: роз'єм показує справжній результат — модель, текстуру, звук, кадр, відповідь ШІ.

Зелена крапка каже лише «налаштовано». Тут роз'єм робить маленьку справжню роботу, і людина бачить чи чує її.
Платні генератори витрачають кредити — вікно питає згоди перед такою перевіркою (costs_credits).
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

MODEL_LIBS = ("polypizza", "sketchfab", "polyhaven")
TEXTURE_LIBS = ("ambientcg",)
SOUND_LIBS = ("freesound", "openverse")
PAID = {"elevenlabs": "звук ~1 с", "openai_images": "картинку", "stability": "картинку",
        "tripo": "3D-модель", "meshy": "3D-модель"}


@dataclass
class LiveResult:
    ok: bool
    text: str
    image: bytes = b""            # картинка, яку показати (мініатюра, кадр, згенероване)
    audio: str = ""               # що прослухати: URL чи шлях до файлу
    details: list[str] = field(default_factory=list)


def costs_credits(connector) -> str:
    """Що саме створить платна перевірка (порожньо — перевірка безкоштовна)."""
    return PAID.get(getattr(connector, "id", ""), "")


def _thumb(url: str) -> bytes:
    from ..connectors.library import _get
    try:
        return _get(url, timeout=20, raw=True) if url else b""
    except Exception:  # noqa: BLE001
        return b""


def _lib(c, query: str, kind: str) -> LiveResult:
    found = c.search(query, kind, 5)
    if not found:
        return LiveResult(False, f"{c.name}: за словом «{query}» нічого не знайшлося — можливо, ключ не той "
                                 "чи сервіс недоступний")
    from . import taxonomy
    qw = taxonomy.words(query)
    a = next((x for x in found if qw & taxonomy.words(x.name)), found[0])   # що назвою пасує — показати першим
    lines = [f"«{x.name}» · {x.author or '—'} · {x.license or 'ліцензія не вказана'}" for x in found[:3]]
    text = f"✓ {c.name} працює: знайдено «{a.name}» (шукали «{query}»)"
    return LiveResult(True, text, image=_thumb(a.thumb_url), audio=a.preview_url if kind == "sounds" else "",
                      details=lines)


def run(orc, c) -> LiveResult:
    """Справжня перевірка роз'єму. Викликати у фоні: мережа, Godot чи ШІ можуть думати кілька секунд."""
    cid = getattr(c, "id", "")
    try:
        if cid in MODEL_LIBS:
            return _lib(c, "chair", "models")
        if cid in TEXTURE_LIBS:
            return _lib(c, "grass", "textures")
        if cid in SOUND_LIBS:
            return _lib(c, "bird chirp", "sounds")
        if cid == "godot":
            return _godot(orc, c)
        if cid == "ai_model":
            from .ai_client import ask
            r = ask(c.value("provider"), c.value("model"), c.value("api_key"), "Ти ШІ-асистент Haviton.",
                    [{"role": "user", "content": "Одним коротким реченням українською: ти на зв'язку і яка ти модель?"}],
                    max_tokens=80, timeout=120)
            return LiveResult(r.ok, ("✓ ШІ відповів: " if r.ok else "✗ ШІ не відповів: ") + r.text.strip()[:300])
        if cid == "elevenlabs":
            files = c.generate("short bird chirp", Path(tempfile.mkdtemp(prefix="hv_live_")), duration=1.0)
            f = next((Path(x) for x in files if Path(x).is_file()), None)
            return LiveResult(bool(f), "✓ ElevenLabs створив звук — послухайте" if f else "✗ ElevenLabs не повернув звук",
                              audio=str(f or ""))
        if cid in ("openai_images", "stability"):
            files = c.generate("green grass, seamless tileable texture", Path(tempfile.mkdtemp(prefix="hv_live_")))
            f = next((Path(x) for x in files if Path(x).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
            return LiveResult(bool(f), f"✓ {c.name} створив текстуру" if f else f"✗ {c.name} не повернув картинку",
                              image=f.read_bytes() if f else b"")
        if cid in ("tripo", "meshy"):
            files = c.generate("small wooden chair, low poly game asset", Path(tempfile.mkdtemp(prefix="hv_live_")))
            f = next((Path(x) for x in files if Path(x).suffix.lower() in (".glb", ".gltf")), None)
            return LiveResult(bool(f), (f"✓ {c.name} створив модель: {f.name} ({f.stat().st_size // 1024} КБ)"
                                        if f else f"✗ {c.name} не повернув модель"))
    except Exception as exc:  # noqa: BLE001
        return LiveResult(False, f"✗ {getattr(c, 'name', cid)}: {exc}"[:400])
    r = c.check()
    return LiveResult(r.status.name == "READY", f"{getattr(c, 'name', cid)}: {r.message}")


def _godot(orc, c) -> LiveResult:
    """Godot знімає пробну сцену: земля, герой, кілька фігур і дерево."""
    from . import world_preview as wp
    exe = wp.godot_binary(c.value("godot_path"))
    if not exe or not Path(exe).exists():
        return LiveResult(False, "✗ Godot не знайдено — вкажіть шлях до програми Godot")
    tmp = Path(tempfile.mkdtemp(prefix="hv_live_godot_"))
    level = {"title": "Перевірка", "sky": "day", "objects": [
        {"id": "player", "role": "player", "shape": "capsule", "size": [0.6, 1.6, 0.6], "position": [0, 0.8, 3],
         "color": "#f08a2c", "label": "Godot працює"},
        {"id": "tree", "role": "decor", "shape": "tree", "size": [2, 4, 2], "position": [-3, 2, -4]},
        {"id": "rock", "role": "decor", "shape": "rock", "size": [1.2, 0.8, 1.2], "position": [2.5, 0.4, -2]},
        {"id": "box", "role": "obstacle", "shape": "box", "size": [1, 1, 1], "position": [0, 0.5, -5],
         "color": "#3f7fd9"}]}
    wp.write_project(tmp / "godot", "Перевірка Godot", level)
    shots = wp.shoot(exe, tmp / "godot", tmp / "shot", timeout=90)
    if not shots:
        return LiveResult(False, "✗ Godot запустився, але кадр не зняв (немає відеокарти чи вікна?)")
    return LiveResult(True, "✓ Godot працює: ось кадр, знятий щойно", image=shots[0].read_bytes())
