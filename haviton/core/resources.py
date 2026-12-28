"""Вибір ресурсів гри людиною: текстури, моделі, музика, звуки й небо.

Режими (agent/resources.json → «mode»):
  agent — агент вибирає сам (як раніше, повний автомат);
  me    — перед будівництвом агент показує 3–4 варіанти на кожну потребу, людина вибирає;
  main  — людина вибирає лише головне (земля, герой, музика, небо), решту — агент.

Вибір запам'ятовується («choices»: ключ потреби → вибраний ресурс) і не змінюється на нових колах,
поки людина сама не скине його («Вибрати ресурси заново»).
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path

from . import safe_io

FILE = "agent/resources.json"
CANDIDATES = "agent/resource_candidates.json"
MODES = {"agent": "вибирає агент (повний автомат)", "me": "вибираю я", "main": "я вибираю лише головне"}
AUTO = "auto"          # вибір «хай вибере агент»
SKIP = "skip"          # вибір «обійтися без цього» — гра поставить просту фігуру / синтезує звук
LOCAL = "local"        # «бібліотека» власних і згенерованих файлів людини
OWN_DIR = "agent/own"  # тут чекають свої файли, поки будівництво не перенесе їх у гру
LIB_KIND = {"texture": "textures", "model": "models", "music": "sounds", "sound": "sounds", "sky": "hdris"}
FILE_TYPES = {"model": (".glb", ".gltf", ".fbx", ".obj"), "texture": (".png", ".jpg", ".jpeg", ".webp"),
              "music": (".mp3", ".ogg", ".wav"), "sound": (".mp3", ".ogg", ".wav"), "sky": (".hdr", ".exr")}
PER_NEED = 3           # скільки варіантів показувати на одну потребу (три найкращі)
KIND_TITLE = {"texture": "🧱 Текстура", "model": "🧊 Модель", "music": "🎵 Музика", "sound": "🔊 Звук",
              "sky": "🌅 Небо"}


# ------------------------------------------------------------------ збереження
def load(root: Path) -> dict:
    data, _note = safe_io.read_json(Path(root) / FILE, default=None)
    if not isinstance(data, dict):
        data = {}
    if data.get("mode") not in MODES:
        data["mode"] = "agent"
    if not isinstance(data.get("choices"), dict):
        data["choices"] = {}
    return data


def save(root: Path, data: dict) -> None:
    path = Path(root) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def mode(root: Path | None) -> str:
    return load(root)["mode"] if root else "agent"


def set_mode(root: Path, value: str) -> None:
    data = load(root)
    data["mode"] = value if value in MODES else "agent"
    save(root, data)


def reset_choices(root: Path) -> None:
    data = load(root)
    data["choices"] = {}
    save(root, data)
    (Path(root) / CANDIDATES).unlink(missing_ok=True)


# ------------------------------------------------------------------ потреби гри
def needs(design_text: str) -> list[dict]:
    """Що потрібно грі за дизайн-документом. key — постійний ключ потреби (для запам'ятовування вибору)."""
    from .agent import wanted_models, wanted_sky, wanted_sounds, wanted_textures
    out: list[dict] = []
    for i, (q, why) in enumerate(wanted_textures(design_text)):
        main = bool(re.search(r"підлог|земл|ґрунт|floor|ground|grass|трав", f"{why} {q}", re.I)) or i == 0
        out.append({"key": f"texture:{q}", "kind": "texture", "query": q, "why": why, "main": main})
    for q, why in wanted_models(design_text):
        main = bool(re.search(r"геро|player|гравц", why, re.I))
        out.append({"key": f"model:{q}", "kind": "model", "query": q, "why": why, "main": main})
    for ev, q, why in wanted_sounds(design_text):
        kind = "music" if ev == "music" else "sound"
        out.append({"key": f"sound:{ev}", "kind": kind, "event": ev, "query": q, "why": why or ev,
                    "main": kind == "music"})
    q, why = wanted_sky(design_text)
    if q:
        out.append({"key": "sky", "kind": "sky", "query": q, "why": why or "небо", "main": True})
    if not any(n["main"] for n in out if n["kind"] == "model"):
        first = next((n for n in out if n["kind"] == "model"), None)
        if first:
            first["main"] = True
    return out


def pending(root: Path, design_text: str) -> list[dict]:
    """Потреби, для яких людина ще не вибрала (з урахуванням режиму). Режим agent — нічого не питаємо."""
    data = load(root)
    if data["mode"] == "agent":
        return []
    return [n for n in needs(design_text) if n["key"] not in data["choices"]
            and (data["mode"] == "me" or n["main"])]


# ------------------------------------------------------------------ варіанти
def asset_to_dict(lib_id: str, a) -> dict:
    d = asdict(a) if hasattr(a, "__dataclass_fields__") else dict(vars(a))
    for extra in ("landing", "ftype"):
        if hasattr(a, extra):
            d[extra] = getattr(a, extra)
    d["lib"] = lib_id
    return d


def dict_to_asset(d: dict):
    from ..connectors.library import Asset
    fields = {k: d[k] for k in Asset.__dataclass_fields__ if k in d}
    a = Asset(**fields)
    for extra in ("landing", "ftype"):
        if d.get(extra):
            setattr(a, extra, d[extra])
    return a


def save_candidates(root: Path, rows: list[dict]) -> None:
    path = Path(root) / CANDIDATES
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def load_candidates(root: Path) -> list[dict]:
    data, _note = safe_io.read_json(Path(root) / CANDIDATES, default=None)
    return data if isinstance(data, list) else []


def choose(root: Path, picks: dict, new_mode: str | None = None) -> None:
    """picks: ключ потреби → словник ресурсу (з «lib») або AUTO. Зберігає разом із попереднім вибором."""
    data = load(root)
    for key, val in picks.items():
        data["choices"][key] = val if isinstance(val, dict) else (SKIP if val == SKIP else AUTO)
    if new_mode in MODES:
        data["mode"] = new_mode
    save(root, data)


def accept_suggestions(root: Path) -> int:
    """«Хай вибере агент усе»: для кожної потреби — варіант із ★ (якщо є), інакше вибирає агент під час будівництва."""
    picks = {}
    already = load(root)["choices"]
    for row in load_candidates(root):
        if row["key"] in already:
            continue
        star = row.get("star")
        opts = row.get("options") or []
        picks[row["key"]] = opts[star] if isinstance(star, int) and 0 <= star < len(opts) else AUTO
    choose(root, picks)
    return len(picks)


def skipped(root: Path | None, key: str) -> bool:
    """Людина вирішила обійтися без цього ресурсу."""
    return bool(root) and load(root)["choices"].get(key) == SKIP


def _slug(text: str) -> str:
    return re.sub(r"[^\w\-]+", "_", text, flags=re.UNICODE).strip("_")[:50] or "file"


def stage_files(root: Path, kind: str, files: list, name: str, source: str, author: str = "",
                license_: str = "") -> dict:
    """Кладе свої чи згенеровані файли в agent/own/<id>/ і повертає варіант для вибору (lib = local).

    Файли переносяться в гру лише під час будівництва — так агент обробляє їх так само, як завантажені."""
    import shutil
    root = Path(root)
    files = [Path(f) for f in files if Path(f).is_file()]
    if not files:
        raise ValueError("немає файлу")
    base = _slug(Path(name).stem if Path(name).suffix else name)
    oid, n = base, 1
    while (root / OWN_DIR / oid).exists():
        n += 1
        oid = f"{base}_{n}"
    dest = root / OWN_DIR / oid
    dest.mkdir(parents=True)
    for f in files:
        if dest in f.resolve().parents:
            continue
        shutil.copy2(f, dest / f.name)
    return {"id": oid, "name": name, "kind": LIB_KIND.get(kind, kind), "author": author or "ви",
            "license": license_ or "ваш файл", "info": source, "lib": LOCAL, "source": source}


def own_file(root: Path, kind: str, src: Path) -> dict:
    """«📂 Свій файл»: перевіряє тип і готує варіант. Для .gltf бере й сусідні файли (.bin, текстури)."""
    src = Path(src)
    if src.suffix.lower() not in FILE_TYPES.get(kind, ()):
        raise ValueError("для цього потрібен файл " + ", ".join(FILE_TYPES.get(kind, ())))
    files = [src]
    if src.suffix.lower() == ".gltf":
        files += [p for p in src.parent.iterdir() if p.is_file() and p != src
                  and p.suffix.lower() in (".bin", ".png", ".jpg", ".jpeg", ".webp", ".ktx2")]
    return stage_files(root, kind, files, src.name, "ваш файл")


class LocalFiles:
    """Псевдо-бібліотека: свої й згенеровані у вікні вибору файли (agent/own/<id>/)."""

    id = LOCAL
    name = "ваш файл"

    def search(self, *_a, **_kw) -> list:
        return []

    def download(self, asset, project_root: Path) -> list[Path]:
        import shutil
        from ..connectors.library import add_credit
        root = Path(project_root)
        src = root / OWN_DIR / asset.id
        if not src.is_dir():
            raise FileNotFoundError(f"файл «{asset.name}» уже прибрано з {OWN_DIR}")
        kind = asset.kind
        if kind == "sounds":
            dest = root / "assets" / "sounds"
        elif kind == "hdris":
            dest = root / "assets" / "textures" / "sky" / asset.id
        else:
            dest = root / "assets" / kind / asset.id
        dest.mkdir(parents=True, exist_ok=True)
        out = []
        for f in sorted(src.iterdir()):
            if f.is_file():
                target = dest / (f"{asset.id}{f.suffix.lower()}" if kind == "sounds" else f.name)
                shutil.copy2(f, target)
                out.append(target)
        main = next((p for p in out if p.suffix.lower() in (".glb", ".gltf", ".fbx", ".obj", ".hdr", ".exr",
                                                              ".mp3", ".ogg", ".wav")), out[0] if out else None)
        if main:
            add_credit(root, {"file": main.relative_to(root).as_posix(), "name": asset.name,
                              "source": getattr(asset, "info", "") or "ваш файл", "author": asset.author or "ви",
                              "license": asset.license or "ваш файл"})
        return out


def chosen(root: Path | None, key: str) -> dict | None:
    """Вибраний людиною ресурс для потреби (None — вибирає агент)."""
    if not root:
        return None
    val = load(root)["choices"].get(key)
    return val if isinstance(val, dict) and val.get("lib") else None


# ------------------------------------------------------------------ що вже є в грі
CONNECTOR_USE = {
    "ai_model": "🤖 мозок агента", "ollama": "🤖 мозок агента (якщо вибрано в «ШІ-модель»)",
    "godot": "✅ працює сам", "storage": "✅ працює сам", "git": "✅ сам: версії гри при «Прийняти»",
    "compiler": "🔘 кнопкою: «Зібрати гру» (Ctrl+B)",
    "polyhaven": "✅ сам: моделі, текстури, небо", "ambientcg": "✅ сам: текстури",
    "polypizza": "✅ сам: моделі й анімовані персонажі", "sketchfab": "✅ сам: моделі",
    "freesound": "✅ сам: звуки й музика", "openverse": "✅ сам: музика й звуки (картинки — вручну)",
    "elevenlabs": "✅ сам: звуки, яких немає в бібліотеках · озвучка реплік — меню «Гра»",
    "tripo": "✅ сам: моделі, яких немає в бібліотеках", "meshy": "✅ сам: моделі, яких немає в бібліотеках",
    "openai_images": "✅ сам: текстури, яких немає в бібліотеках",
    "stability": "✅ сам: текстури, яких немає в бібліотеках",
    "blender": "✅ сам: спрощує важкі моделі, FBX/OBJ → .glb",
    "itch": "🔘 кнопкою: «Гра → Опублікувати гру на itch.io»",
}


def game_items(root: Path) -> list[dict]:
    """Усі ресурси гри з титрів (assets/credits.json) з поясненням, для чого кожен і який ключ потреби."""
    from .agent import MODEL_NOTES, SKY_NOTES, SOUND_NOTES, TEXTURE_NOTES
    root = Path(root)
    credit_rows, _n = safe_io.read_json(root / "assets" / "credits.json", default=None)
    credit_rows = credit_rows if isinstance(credit_rows, list) else []

    def jl(rel):
        d, _x = safe_io.read_json(root / rel, default=None)
        return d if isinstance(d, dict) else {}

    tex, snd, sky, mdl = jl(TEXTURE_NOTES), jl(SOUND_NOTES), jl(SKY_NOTES), jl(MODEL_NOTES)
    picked = {v.get("applied"): k for k, v in load(root)["choices"].items() if isinstance(v, dict) and v.get("applied")}
    out = []
    for c in credit_rows:
        f = str(c.get("file", ""))
        if not f or not (root / f).exists():
            continue
        parts = Path(f).parts
        item = {"file": f, "name": c.get("name", ""), "source": c.get("source", ""), "author": c.get("author", ""),
                "license": c.get("license", ""), "url": c.get("url", ""), "why": "", "key": "", "kind": ""}
        if "sky" in parts:
            item.update(kind="sky", why=sky.get("why") or "небо", key="sky")
        elif "textures" in parts:
            folder = parts[parts.index("textures") + 1] if len(parts) > parts.index("textures") + 1 else ""
            info = tex.get(folder) or {}
            item.update(kind="texture", why=info.get("why", "текстура"),
                        key=f"texture:{info['query']}" if info.get("query") else "")
        elif "sounds" in parts:
            ev = next((e for e, v in snd.items() if isinstance(v, dict) and v.get("file") == f), "")
            item.update(kind="music" if ev == "music" else "sound",
                        why=(snd.get(ev) or {}).get("why") or ev or "звук", key=f"sound:{ev}" if ev else "")
        elif "models" in parts:
            folder = parts[parts.index("models") + 1] if len(parts) > parts.index("models") + 1 else ""
            info = mdl.get(folder) or {}
            key = next((k for a, k in picked.items() if a and Path(a).parent == Path(f).parent), "") \
                or (f"model:{info['query']}" if info.get("query") else "")
            item.update(kind="model", why=info.get("why") or (key.split(":", 1)[1] if key else "модель"), key=key)
        if picked.get(f) or any(a and Path(a).parent == Path(f).parent for a in picked if item["kind"] != "sound"):
            item["by_person"] = True
        out.append(item)
    order = {"texture": 0, "model": 1, "music": 2, "sound": 3, "sky": 4}
    return sorted(out, key=lambda x: (order.get(x["kind"], 9), x["why"]))


def replace_later(root: Path, item: dict) -> str:
    """«Замінити»: забути вибір для цієї потреби й попросити варіанти на наступному будівництві."""
    data = load(root)
    if item.get("key"):
        data["choices"].pop(item["key"], None)
    if data["mode"] == "agent":
        data["mode"] = "main" if item.get("kind") in ("music", "sky") else "me"
    save(root, data)
    _forget_note(root, item)
    return data["mode"]


def remove(root: Path, item: dict) -> None:
    """«Прибрати»: файл іде в agent/removed (можна повернути), гра на його місці візьме фігуру чи синтез."""
    import shutil
    root = Path(root)
    src = root / item["file"]
    target = src.parent if src.parent.name not in ("sounds", "textures", "models", "sky") else src
    rel = src.relative_to(root).parts if src.is_relative_to(root) else ()
    if len(rel) > 3 and rel[0] == "assets" and rel[1] in ("textures", "models"):
        target = root.joinpath(*rel[:3])          # уся тека ресурсу, навіть коли файл глибше (<назва>/textures/…)
    dest = root / "agent" / "removed" / target.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True) if dest.is_dir() else dest.unlink()
    shutil.move(str(target), str(dest))
    _forget_note(root, item)
    data = load(root)
    if item.get("key") in data["choices"]:
        data["choices"][item["key"]] = AUTO
        save(root, data)


def _forget_note(root: Path, item: dict) -> None:
    from .agent import MODEL_NOTES, SKY_NOTES, SOUND_NOTES, TEXTURE_NOTES
    root = Path(root)
    for rel in (TEXTURE_NOTES, SOUND_NOTES, SKY_NOTES, MODEL_NOTES):
        d, _x = safe_io.read_json(root / rel, default=None)
        if not isinstance(d, dict):
            continue
        if rel == SKY_NOTES:
            if item.get("kind") == "sky":
                (root / rel).unlink(missing_ok=True)
            continue
        new = {k: v for k, v in d.items()
               if not (isinstance(v, dict) and (v.get("file") == item["file"]
                                                or (rel in (TEXTURE_NOTES, MODEL_NOTES)
                                                    and k in Path(item["file"]).parts)))}
        if new != d:
            (root / rel).write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
