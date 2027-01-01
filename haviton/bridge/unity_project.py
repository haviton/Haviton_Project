"""Тунель Unity: переносить гру Haviton у звичайний проєкт Unity.

Вхід спільний з Godot — godot/haviton/level.json. Світ будує той самий генератор (Godot), а форми,
кольори й світло йдуть у файл world.json + world.bytes. Проєкт Unity складає з них сцени сам, коли його відкрити.
Гру в папці godot цей модуль не змінює. Наявний проєкт Unity ніколи не переписується: щоразу — нова папка.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import tempfile
from pathlib import Path

from ..core import proc, safe_io
from .godot_files import HERE, VIEWER_TSCN, ensure_viewer

TEMPLATE = Path(__file__).resolve().parent.parent / "unity"
DATA = Path("Assets") / "Haviton" / "Data"
SCENE = "res://haviton/export_unity.tscn"
LIMIT = 240                       # секунд на один рівень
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


def _level(exe: str, godot_dir: Path, number: int, out: Path) -> str:
    """Переносить один рівень. Повертає причину невдачі або порожній рядок.

    Вікно Godot потрібне (ховаємо за краєм екрана): у режимі --headless місця дерев і трави не зчитуються.
    """
    out.mkdir(parents=True, exist_ok=True)
    code, text = proc.run([exe, "--path", str(godot_dir), "--resolution", "320x180", "--position", "-4000,-4000", SCENE, "--", f"--haviton-level={number}",
                           "--haviton-weak=0", f"--haviton-out={out.as_posix()}"], timeout=LIMIT)
    if "HAVITON_EXPORT_OK" in text and (out / "world.json").is_file() and (out / "world.bytes").is_file():
        return ""
    bad = next((ln for ln in text.splitlines() if "HAVITON_EXPORT_FAIL" in ln or "SCRIPT ERROR" in ln), "")
    return (bad or ("час вичерпано" if code == 124 else " ".join(text.split()[-25:]) or f"код {code}"))[:300]


def create(root: Path, title: str, godot_exe: str, base: Path, version: str, log=lambda _t: None) -> dict:
    """Створює проєкт Unity з гри. Повертає {"ok", "folder", "report", "levels"}."""
    from ..core.world_preview import godot_binary
    root, base = Path(root), Path(base)
    godot_dir, exe = root / "godot", godot_binary(godot_exe)
    src = godot_dir / "haviton" / "level.json"
    doc, _n = safe_io.read_json(src, default=None)
    levels = (doc or {}).get("levels") or []
    if not levels:
        return {"ok": False, "report": "Рівня ще немає — спершу агент має збудувати гру"}
    if not exe or not Path(exe).is_file():
        return {"ok": False, "report": "Світ будує генератор на Godot — вкажіть шлях у роз'ємі «Рушій Godot»"}
    if not (TEMPLATE / "Assets").is_dir():
        return {"ok": False, "report": "У Haviton бракує файлів для Unity — перевстановіть програму"}
    ensure_viewer(godot_dir, title)
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"ok": False, "report": f"Не вдалося створити папку {base}: {exc}"}

    helper = [godot_dir / "haviton" / "export_unity.gd", godot_dir / "haviton" / "export_unity.tscn"]
    with tempfile.TemporaryDirectory(prefix="hv_unity_", dir=str(base)) as tmp_name:    # доки не готове — папки гри немає
        tmp = Path(tmp_name) / "p"
        data = tmp / DATA
        shutil.copytree(TEMPLATE / "Assets", tmp / "Assets")
        data.mkdir(parents=True, exist_ok=True)
        try:
            helper[0].write_text((TEMPLATE / "export_unity.gd").read_text(encoding="utf-8"), encoding="utf-8")
            helper[1].write_text(VIEWER_TSCN.replace("viewer.gd", "export_unity.gd").replace("1_viewer", "1_export")
                                 .replace("HavitonViewer", "HavitonExport"), encoding="utf-8")
            for i in range(1, len(levels) + 1):
                log(f"◧ Unity: переношу рівень {i} з {len(levels)}…")
                why = _level(exe, godot_dir, i, data / f"level_{i}")
                if why:
                    return {"ok": False, "report": f"Рівень {i} не перенісся в Unity: {why}"}
        finally:
            for f in helper:
                f.unlink(missing_ok=True)
                Path(str(f) + ".uid").unlink(missing_ok=True)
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
