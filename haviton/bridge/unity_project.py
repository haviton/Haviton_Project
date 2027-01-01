"""Тунель Unity: переносить гру Haviton у звичайний проєкт Unity.

Godot для цього не потрібен. Вхід спільний для обох тунелів — godot/haviton/level.json. Світ будує той самий генератор
(bridge/*.gd), але виконує його сама станція (haviton/worldgen), а форми, кольори й світло йдуть у world.json + world.bytes. Проєкт Unity складає з них сцени сам, коли його відкрити.
Гру в папці godot цей модуль не змінює. Наявний проєкт Unity ніколи не переписується: щоразу — нова папка.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import tempfile
from pathlib import Path

from ..core import safe_io
from .godot_files import HERE

TEMPLATE = Path(__file__).resolve().parent.parent / "unity"
DATA = Path("Assets") / "Haviton" / "Data"
MODULES = ("animation", "assetbundle", "audio", "imageconversion", "imgui", "jsonserialize", "particlesystem",
           "physics", "screencapture", "ui", "uielements", "xr")
_LAT = dict(zip("абвгґдеєжзиіїйклмнопрстуфхцчшщьюя",
                ("a b v h g d e ie zh z y i i i k l m n o p r s t u f kh ts ch sh shch _ iu ia").split(), strict=True))


def latin(title: str) -> str:
    """Назва папки латинкою: з нею Unity і її пакети працюють найнадійніше."""
    t = "".join(_LAT.get(c, c) for c in title.lower()).replace("_", "")
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:32].strip("_") or "game"


def projects(root: Path) -> list[Path]:
    """Проєкти Unity, які вже створено з цієї гри (новіші — першими) і які досі є на диску."""
    meta, _n = safe_io.read_json(Path(root) / "haviton.json", default=None)
    found = [Path(str(p)) for p in ((meta or {}).get("unity_projects") or [])]
    return [p for p in reversed(found) if (p / "Assets").is_dir()]


def _remember(root: Path, folder: Path) -> None:
    path = Path(root) / "haviton.json"
    meta, _n = safe_io.read_json(path, default=None)
    meta = meta if isinstance(meta, dict) else {}
    meta["unity_projects"] = [*[p for p in meta.get("unity_projects") or [] if p != str(folder)], str(folder)]
    safe_io.write_json(path, meta, backup=True)


def _free(base: Path, name: str) -> Path:
    n, folder = 1, base / name
    while folder.exists():
        n += 1
        folder = base / f"{name}_{n}"
    return folder


def _manifest() -> str:
    deps = {"com.unity.postprocessing": "3.4.0", **{f"com.unity.modules.{m}": "1.0.0" for m in MODULES}}
    return json.dumps({"dependencies": deps}, indent=2)


def create(root: Path, title: str, base: Path, version: str, log=lambda _t: None) -> dict:
    """Створює проєкт Unity з гри. Повертає {"ok", "folder", "report", "levels"}."""
    from .. import worldgen
    from ..core import casting
    root, base = Path(root), Path(base)
    godot_dir = root / "godot"
    src = godot_dir / "haviton" / "level.json"
    doc, _n = safe_io.read_json(src, default=None)
    levels = (doc or {}).get("levels") or []
    if not levels:
        return {"ok": False, "report": "Рівня ще немає — спершу агент має збудувати гру"}
    if not (TEMPLATE / "Assets").is_dir():
        return {"ok": False, "report": "У Haviton бракує файлів для Unity — перевстановіть програму"}
    casting.recast_file(godot_dir)                     # постаті й довкілля — за твором, як і перед показом у Godot
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"ok": False, "report": f"Не вдалося створити папку {base}: {exc}"}

    with tempfile.TemporaryDirectory(prefix="hv_unity_", dir=str(base)) as tmp_name:    # доки не готове — папки гри немає
        tmp = Path(tmp_name) / "p"
        data = tmp / DATA
        shutil.copytree(TEMPLATE / "Assets", tmp / "Assets")
        data.mkdir(parents=True, exist_ok=True)
        for i in range(1, len(levels) + 1):
            log(f"◧ Unity: будую рівень {i} з {len(levels)}…")
            r = worldgen.build(godot_dir, i, data / f"level_{i}")
            if not r["ok"]:
                return {"ok": False, "report": f"Рівень {i} не склався для Unity: {r['why']}"}
        for name in ("noise", "leaf", "needle", "clouds", "stars"):
            shutil.copyfile(HERE / "kit" / f"{name}.bin", data / f"{name}.png")
        shutil.copyfile(src, data / "level.json")
        stamp = f"{dt.datetime.now():%Y%m%d%H%M%S}"
        safe_io.write_json(data / "game.json", {"title": title, "levels": len(levels), "stamp": stamp})
        for rel, text in (("Packages/manifest.json", _manifest()),
                          ("ProjectSettings/ProjectVersion.txt", f"m_EditorVersion: {version or '2022.3.61f1'}\n")):
            (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            (tmp / rel).write_text(text, encoding="utf-8")
        folder = _free(base, latin(title))
        shutil.move(str(tmp), str(folder))
    _remember(root, folder)
    return {"ok": True, "folder": str(folder), "levels": len(levels),
            "report": f"Проєкт Unity готовий: рівнів {len(levels)} · {folder}"}
