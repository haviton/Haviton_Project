"""Агент Haviton: виконує етапи коридору-спіралі.

work(snapshot) — важка частина (запит до ШІ, перевірка коду Godot) — йде у фоновому потоці.
apply(result)  — застосування результату (стан коридору, паспорт, команди Godot) — у головному потоці.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import proc, resources, rules, safe_io, scope, script_guard, story
from .ai_client import ask, ask_images, sees_images
from .corridor import BUDGET, MAX_ATTEMPTS, STUCK, WAITING, Corridor
from .passport import AUTO, FILE, SOURCE, all_fields

DESIGN_SECTIONS = ["Рівні", "Механіки", "Перемога", "Поразка", "Керування"]
IDEA_EXTRA = ["title", "setting", "levels", "enemies", "items", "atmosphere", "music", "audience", "emotion"]
class BudgetStop(Exception):
    """Ліміт витрат вичерпано посеред етапу — наступний запит до моделі не робимо."""


MAX_TOKENS = 6000          # перший запит
MAX_TOKENS_CAP = 16000     # якщо відповідь обрізано — повторюємо з більшим лімітом, але не вище цього

SHAPES = {"box", "sphere", "cylinder", "capsule", "plane", "tree", "pine", "rock", "bush", "character", "animal", "house",
          "kolobok", "fence", "well", "gate", "basket", "path", "hidden", "stove", "table", "bench", "jug", "chest", "window", "towel", "sack", "bed", "sculpt"}
# Тварини, яких гра малює сама (props.gd); українські й англійські назви → вид
ANIMALS = {"rabbit", "fox", "wolf", "dog", "cat", "bear", "deer", "horse", "cow", "pig", "sheep", "mouse", "squirrel",
           "hedgehog", "frog", "bird", "duck", "chicken"}
ANIMAL_ALIASES = {
    "hare": "rabbit", "bunny": "rabbit", "заєць": "rabbit", "зайчик": "rabbit", "зайчиха": "rabbit", "кролик": "rabbit",
    "лисиця": "fox", "лис": "fox", "лисичка": "fox", "вовк": "wolf", "собака": "dog", "пес": "dog", "puppy": "dog",
    "кіт": "cat", "кішка": "cat", "котик": "cat", "kitten": "cat", "ведмідь": "bear", "ведмедик": "bear",
    "олень": "deer", "кінь": "horse", "корова": "cow", "свиня": "pig", "порося": "pig", "вівця": "sheep",
    "баран": "sheep", "миша": "mouse", "мишка": "mouse", "rat": "mouse", "щур": "mouse", "білка": "squirrel",
    "їжак": "hedgehog", "жаба": "frog", "жабка": "frog", "птах": "bird", "пташка": "bird", "горобець": "bird",
    "сова": "bird", "owl": "bird", "ворона": "bird", "crow": "bird", "качка": "duck", "гуска": "duck", "goose": "duck",
    "курка": "chicken", "півень": "chicken", "hen": "chicken", "rooster": "chicken",
}


def animal_kind(name: str) -> str:
    """«заєць», «Hare», «rabbit» → «rabbit»; невідома тварина → ""."""
    k = str(name or "").strip().lower()
    return k if k in ANIMALS else ANIMAL_ALIASES.get(k, "")


MAX_FETCH = 14       # скільки моделей Haviton сам шукає й завантажує за одне будівництво
MAX_FACES = 150_000  # важчі моделі гальмуватимуть гру на звичайному комп'ютері
MODEL_LIBS = ("polypizza", "sketchfab", "polyhaven")   # у такому порядку: спершу низькополігональні
MODEL_MAKERS = ("tripo", "meshy")       # платні генератори 3D-моделей — коли в бібліотеках не знайшлося
TEXTURE_LIBS = ("ambientcg", "polyhaven")   # безкоштовні текстури (CC0): спершу ambientCG — у нього більше матеріалів
TEXTURE_MAKERS = ("openai_images", "stability")   # генерують текстуру з опису, коли в бібліотеках немає
MAX_TEX_GENERATE = 2     # скільки текстур можна згенерувати за одне будівництво (кредити сервісу)
MAX_TEX_FETCH = 8    # скільки текстур Haviton сам шукає й завантажує за одне будівництво
MODEL_NOTES = "design/models.json"          # тека моделі → для чого: «Rabbit_low» → «rabbit · заєць — герой»
SKY_NOTES = "design/sky.json"              # небо з бібліотеки: запит → тека HDRI
SOUND_LIBS = ("freesound", "openverse")     # звуки: спершу Freesound (CC0), для музики — спершу Openverse (Jamendo)
SOUND_MAKERS = ("elevenlabs",)              # генерує звук з опису, коли в бібліотеках не знайшлося (не музику)
MAX_SOUND_FETCH = 8      # скільки звуків і музики Haviton сам шукає за одне будівництво
MAX_SOUND_GENERATE = 3   # скільки звуків можна згенерувати в ElevenLabs за одне будівництво (кредити сервісу)
SOUND_NOTES = "design/sounds.json"          # подія → файл: «step» → assets/sounds/footsteps_grass_123.mp3
SOUND_TIME = {"music": (25, 420), "win": (0.3, 8), "lose": (0.3, 8)}    # секунди; решта — (0.05, 4)
MUSIC_MAX_BYTES = 9_000_000
TEXTURE_NOTES = "design/textures.json"    # що є що: «Tiles074» → «tiles · підлога кухні»
# Якщо в дизайні немає «## Текстури» (старі ігри) — підбираємо за словами з опису рівнів.
TEXTURE_HINTS = [
    (("кухн", "ванн", "плитк", "kitchen", "tiles"), "tiles", "плитка — підлога"),
    (("кімнат", "будин", "хат", "підлог", "паркет", "room", "house", "floor"), "wood floor", "дерев'яна підлога"),
    (("стін", "кімнат", "будин", "wall"), "plaster", "стіни"),
    (("трав", "луг", "луз", "поле", "полі", "галяв", "сад", "парк", "grass", "meadow"), "grass", "трава — земля"),
    (("ліс", "стежк", "forest", "path"), "ground", "лісова земля"),
    (("камін", "скел", "гор", "печер", "rock", "cave", "mountain"), "rock", "камінь"),
    (("пісок", "пляж", "пустел", "берег", "sand", "beach", "desert"), "sand", "пісок"),
    (("сніг", "зим", "snow", "winter"), "snow", "сніг"),
    (("цегл", "замок", "фортец", "brick", "castle"), "bricks", "цегла — стіни"),
    (("міст", "вулиц", "дорог", "асфальт", "city", "street", "road"), "asphalt", "дорога"),
    (("ящик", "скрин", "дерев'ян", "дошк", "crate", "chest", "wood"), "wood", "дерево — ящики, меблі"),
    (("метал", "завод", "космос", "корабл", "metal", "factory", "space"), "metal", "метал"),
]
MAX_GENERATE = 2                        # не більше стількох згенерованих моделей за одне будівництво (кредити)
ROLES = {"player", "enemy", "goal", "pickup", "hazard", "ground", "obstacle", "decor", "terrain", "water", "npc",
         "item", "checkpoint", "boss", "critter"}
SKIES = {"day", "evening", "night", "fog"}
MOODS = {"calm", "happy", "tense", "mystery", "epic"}
SFX = ["step", "jump", "coin", "win", "lose", "click", "hit", "splash"]
SOUND_EXT = (".mp3", ".ogg", ".wav")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")


def tex_folder(t: str | Path) -> str:
    """Тека текстури: assets/textures/<назва>/… — назва, навіть коли картинка лежить глибше
    (Poly Haven кладе її в <назва>/textures/, і тоді всі текстури звалися б «textures» й затирали одна одну)."""
    parts = Path(t).parts
    for i in range(len(parts) - 2):
        if parts[i] == "assets" and parts[i + 1] == "textures":
            return parts[i + 2]
    return Path(t).parent.name


def texture_files(root: Path) -> list[str]:
    """Одна картинка-основа на кожну текстуру з бібліотеки (assets/textures/<назва>/…)."""
    base = Path(root) / "assets" / "textures"
    if not base.exists():
        return []
    out = []
    for folder in sorted(p for p in base.iterdir() if p.is_dir() and p.name != "sky"):
        imgs = [p for p in sorted(folder.rglob("*")) if p.suffix.lower() in IMAGE_EXT]
        best = next((p for p in imgs if any(k in p.stem.lower() for k in ("diff", "albedo", "basecolor", "color"))),
                    imgs[0] if imgs else None)
        if best:
            out.append(best.relative_to(root).as_posix())
    return out
def _img_ext(data: bytes) -> str:
    """Розширення за вмістом: Claude Code (підписка) відкриває картинку лише з правильним .png/.jpg/.webp."""
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[8:12] == b"WEBP":
        return ".webp"
    if data[:4] == b"GIF8":
        return ".gif"
    return ".png"


def model_notes(root: Path) -> dict:
    """design/models.json: тека моделі → для чого вона й за яким запитом знайдена."""
    try:
        data = json.loads((Path(root) / MODEL_NOTES).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


MODELS_REPORT = "agent/models_report.json"


def models_report(root: Path, design_text: str, levels: list[dict]) -> dict:
    """Звіт «моделі: потрібно / завантажено / у грі» — щоб було видно, чи дійшли ресурси з роз'ємів до гри."""
    root = Path(root)
    notes = model_notes(root)
    wanted = wanted_models(design_text)
    have = {f: info for f, info in notes.items() if isinstance(info, dict) and (root / "assets").exists()
            and any((root / "assets").rglob(f"{f}/*"))}
    used = set()
    for lvl in levels:
        for o in lvl.get("objects") or []:
            ref = str(o.get("asset", "")) if isinstance(o, dict) else ""
            if ref.startswith("res://assets/"):
                used.add(ref.split("/")[3] if ref.count("/") >= 4 else "")
    in_game = [f for f in have if f in used]
    unused = [f"{have[f].get('name') or f} ({have[f].get('why') or have[f].get('query', '')})" for f in have if f not in used]
    got_q = {str(info.get("query", "")) for info in have.values()}
    missing = [q for q, _w in wanted if q not in got_q]
    sources: dict[str, int] = {}
    for info in have.values():
        sources[info.get("source") or "?"] = sources.get(info.get("source") or "?", 0) + 1
    text = (f"Моделі: потрібно {len(wanted)}, завантажено {len(have)}"
            + (f" ({', '.join(f'{k} {v}' for k, v in sources.items())})" if sources else "")
            + f", у грі {len(in_game)}"
            + (f"; не стоять на рівнях: {', '.join(unused[:5])}" if unused else "")
            + (f"; не знайдено: {', '.join(missing[:6])} — будуть фігурами" if missing else ""))
    rep = {"wanted": len(wanted), "downloaded": len(have), "in_game": len(in_game), "unused": unused,
           "missing": missing, "sources": sources, "text": text}
    try:
        (root / MODELS_REPORT).parent.mkdir(parents=True, exist_ok=True)
        (root / MODELS_REPORT).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    return rep


_FILLER = {"the", "and", "with", "for", "low", "poly", "lowpoly", "model", "game", "asset", "stylized", "simple",
           "small", "big", "large", "old", "new", "cute", "cartoon", "wooden", "wood", "metal", "single", "object"}


def _stem(w: str) -> str:
    for end in ("ies", "es", "s"):
        if len(w) > 4 and w.endswith(end):
            return w[: -len(end)] + ("y" if end == "ies" else "")
    return w


def name_matches(query: str, asset) -> bool:
    """Чи назва чи опис моделі справді про те, що шукали (стіл — це table, а не кошик)."""
    words = {_stem(w) for w in re.findall(r"[a-z]{3,}", (query or "").lower())} - _FILLER
    if not words:
        return True
    text = f"{getattr(asset, 'name', '')} {getattr(asset, 'info', '')}".lower()
    have = {_stem(w) for w in re.findall(r"[a-z]{3,}", text)}
    return bool(words & have)


MAX_LEVELS = 5
# у вікні попереднього перегляду (viewer.gd) лише прості фігури — нові показуємо найближчими
PROPS = {"tree", "pine", "rock", "bush", "character", "animal"}
PROP_COLOR = {"tree": "#4a8c3f", "pine": "#2e6b3e", "rock": "#7f7f84", "bush": "#3f7f38", "character": "#d9534f",
              "animal": "#a8927a"}
VIEW_SHAPE = {"tree": "cylinder", "pine": "cylinder", "rock": "sphere", "bush": "sphere", "character": "capsule",
              "animal": "sphere"}
HEIGHT_LIMITS = {"npc": (0.5, 2.4), "enemy": (0.3, 2.6), "boss": (1.2, 6.0), "player": (0.2, 2.2),
                 "critter": (0.1, 1.5), "item": (0.05, 1.6), "pickup": (0.05, 1.2)}   # метри: модель у межах ролі
ROLE_HEIGHT = {"player": 1.2, "enemy": 1.2, "boss": 2.2, "npc": 1.6, "item": 0.5, "pickup": 0.5, "goal": 1.5}


_CITY = ("city", "street", "urban", "town", "alley", "місто", "вулиц", "площ")
_INDOOR = ("indoor", "interior", "room", "studio", "кімнат", "зал", "приміщ")
_DAYTIME = (("morning", "sunrise", "dawn", "ранок", "ранк", "світанок"), ("sunset", "evening", "dusk", "вечір", "захід"),
            ("night", "ніч"), ("overcast", "cloudy", "хмар", "похмур"))


def _hay(a) -> str:
    return " ".join([a.id, a.name, a.tags, a.category]).lower()


def sky_fits(a, query: str, strict: bool = False) -> bool:
    """Небо-панорама пасує до запиту: для села, лісу чи поля — не міська вулиця й не кімната.
    strict — ще й тієї ж пори дня (коли за словами нічого не знайшлося)."""
    q, cats, hay = query.lower(), a.category.lower(), _hay(a)
    if ("urban" in cats or any(w in hay for w in ("alley", "street", "city"))) and not any(w in q for w in _CITY):
        return False
    if any(w in cats for w in ("indoor", "studio")) and not any(w in q for w in _INDOOR):
        return False
    if strict:
        if not any(w in cats for w in ("skies", "nature", "outdoor")):
            return False
        for group in _DAYTIME:
            if any(w in q for w in group):
                return any(w in hay for w in group[:3]) or (group[0] == "morning" and "morning" in cats)
        return "midday" in hay or "clear" in hay or "partly cloudy" in hay
    return True


def sky_rank(a, query: str) -> float:
    """Чим вище — тим краще: чисте небо й природа, збіг пори дня, лише потім популярність."""
    hay, q = _hay(a), query.lower()
    score = 2.0 * ("skies" in hay) + 1.5 * ("nature" in hay) + 0.5 * ("outdoor" in hay)
    for group in _DAYTIME:
        if any(w in q for w in group) and any(w in hay for w in group[:3]):
            score += 2.0
    score += sum(1.0 for w in q.split() if len(w) > 3 and w in hay)
    return score


def search_warn(log: list, lib, what: str, exc: Exception) -> None:
    """Попередження про невдалий пошук; «забагато запитів» від сервісу — лише раз на будівництво."""
    msg = str(exc)
    if "забагато запитів" in msg:
        if any(k == "warn" and t.startswith(f"{lib.name}: забагато запитів") for k, t in log):
            return
        log.append(("warn", f"{lib.name}: забагато запитів — сервіс попросив паузу, до кінця кроку беру з інших "
                            "бібліотек"))
        return
    log.append(("warn", f"{lib.name}: пошук {what} не вдався ({msg})"))


def _zone_layout(objects: list, scen: list[dict], manual: dict, chapter: int) -> list[dict]:
    """Розкладає сцени в зони вздовж шляху (у бік −Z, куди ШІ будує й сам рівень): старт → зона 1 → … → ціль.
    Ставить персонажа кожної сцени в її зону, гравця на старт, ціль у кінці —
    щоб світ змінювався разом із подіями казки. Ручні позиції («Сцена») не чіпаємо."""
    from .bible import _key
    SP = 24.0          # відстань між зонами
    R = 10.0           # радіус зони
    Z0 = 14.0          # перша зона попереду старту
    n = len(scen)
    if n == 0:
        return []

    def is_manual(oid: str) -> bool:
        return f"{chapter}|{oid}" in manual

    def py(o: dict, d: float = 1.0) -> float:
        p = o.get("position")
        return float(p[1]) if isinstance(p, list) and len(p) > 2 else d

    npc_by: dict = {}
    for o in objects:
        if str(o.get("role")) == "npc" and o.get("name"):
            npc_by.setdefault(_key(o["name"]), o)

    zones: list[dict] = []
    for i, st in enumerate(scen):
        zc = -(Z0 + i * SP)      # раніше тут був +: персонажі опинялися по один бік, а світ — по інший
        zones.append({"c": [0.0, round(zc, 2)], "r": R, "env": st.get("env", "clearing"),
                      "label": st.get("place", "")})
        o = npc_by.get(_key(st["talk"]))
        if o is not None and not is_manual(str(o.get("id", ""))):
            o["position"] = [2.4 if i % 2 else -2.4, py(o, 1.0), round(zc, 2)]

    end_z = Z0 + (n - 1) * SP + SP
    for o in objects:
        r = str(o.get("role"))
        if is_manual(str(o.get("id", ""))):
            continue
        if r == "player":
            o["position"] = [0.0, py(o, 1.0), 0.0]
        elif r == "goal":
            o["position"] = [0.0, py(o, 1.5), -round(end_z, 2)]
    return zones


def _sculpt_prompt(s: dict, desc: str, need: list[dict]) -> str:
    """Запит до ШІ: описати фігури рецептами скульптора (sculptor.py)."""
    from . import sculptor
    return sculptor.prompt(str(s.get("title", "")), desc, need)


def own_design(root: Path, text: str) -> str:
    """Режим «агент ліпить сам»: з «## Моделі» лишаються тільки моделі, які вибрала чи затвердила сама людина."""
    from . import bible
    m = re.search(r"^#{2,3}\s*Моделі[^\n]*\n(.*?)(?=^#{1,3}\s|\Z)", text or "", re.M | re.S)
    if not m:
        return text
    try:
        choices = resources.load(root)["choices"] if resources.mode(root) != "agent" else {}
        book = bible.load(root)
    except Exception:  # noqa: BLE001
        choices, book = {}, None
    keep = []
    for q, why in wanted_models(text):
        hit = bible.find_entry(book, q) if book else None
        if isinstance(choices.get(f"model:{q}"), dict) or (hit and hit[1].get("model")):
            keep.append(f"- {q} | {why}")
    return text[:m.start()] + ("## Моделі\n" + "\n".join(keep) + "\n\n" if keep else "") + text[m.end():]


def own_assets(root: Path, assets: list[str], design_text: str) -> list[str]:
    """Без моделей, які агент колись сам узяв із бібліотек; покладене чи вибране людиною лишається."""
    notes = model_notes(root)
    keep = {q for q, _w in wanted_models(design_text)}
    return [a for a in assets if (notes.get(Path(a).parent.name) or {}).get("query", None) in (None, *keep)]


def sculptor_facts(root: Path, rel: str) -> dict:
    from . import sculptor
    return sculptor.load(root, rel)


def _levels_rule(s: dict, n: int) -> str:
    """Скільки рівнів у розділі: за «Масштабом» паспорта (1 рівень — рівно 1), інакше звичне."""
    from .story import scale_plan
    _ch, per = scale_plan((s.get("passport_values") or {}).get("scale", ""))
    if per:
        return f"РІВНО {per} рівень/рівні (так задано в паспорті, «Масштаб»)"
    return "1–2 рівні (перший розділ — вступний, коротший)" if n == 1 else "1–3 рівні"


def set_cover(godot_dir, images: list, chapter: int = 1) -> Path | None:
    """Знімок гри очима героя — заставкою головного меню (res://haviton/cover.png).
    Перший розділ — те, що гравець побачить першим, тому він головний; інші розділи ставлять
    заставку, лише коли її ще немає."""
    import shutil as _sh
    clean = [Path(str(p)[:-len("_hero.png")] + "_cover.png") for p in images if str(p).endswith("_hero.png")]
    hero = [Path(p) for p in images if str(p).endswith("_hero.png") and Path(p).is_file()]
    pick = ([p for p in clean if p.is_file()] or hero or [Path(p) for p in images if Path(p).is_file()])[:1]
    if not pick:
        return None
    dest = Path(godot_dir) / "haviton" / "cover.png"
    if chapter > 1 and dest.is_file():
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        _sh.copyfile(pick[0], dest)
    except OSError:
        return None
    (dest.parent / "cover.png.import").unlink(missing_ok=True)      # нове зображення — Godot перечитає
    return dest


def shot_files(root, chapter: int) -> list[Path]:
    """Знімки рівнів розділу, які агент зробив на «Перевірці»: logs/shots/ch<розділ>_l<рівень>_hero|top.png."""
    if not root:
        return []
    d = Path(root) / "logs" / "shots"
    if not d.is_dir():
        return []                      # _cover.png — чистий кадр для заставки, на картці оцінки не дублюємо
    return sorted(p for p in d.glob(f"ch{chapter}_l*_*.png") if p.name.endswith(("_hero.png", "_top.png")))


def wanted_models(design_text: str) -> list[tuple[str, str]]:
    """Розділ «## Моделі» дизайн-документа: рядки «- rabbit | заєць — герой» → [("rabbit", "заєць — герой")]."""
    m = re.search(r"^#{2,3}\s*Моделі[^\n]*\n(.*?)(?=^#{1,3}\s|\Z)", design_text or "", re.M | re.S)
    out: list[tuple[str, str]] = []
    for line in (m.group(1) if m else "").splitlines():
        mm = re.match(r"\s*[-*•]\s*`?([A-Za-z][A-Za-z0-9 \-]{1,40}?)`?\s*[|—:-]\s*(.+)$", line)
        if mm:
            q = mm.group(1).strip().lower()
            if q not in {x[0] for x in out}:
                cols = [c.strip() for c in mm.group(2).strip().split("|")]
                why = cols[0][:80] + (" | " + cols[-1][:30] if len(cols) > 1 else "")   # «… | живий: птах» лишається
                out.append((q, why))
    return out[:16]


def wanted_textures(design_text: str) -> list[tuple[str, str]]:
    """Розділ «## Текстури»: «- tiles | підлога кухні» → [("tiles", "підлога кухні")].
    Немає розділу (гра, задумана до цієї версії) — підбираємо текстури за словами з дизайну."""
    m = re.search(r"^#{2,3}\s*Текстури[^\n]*\n(.*?)(?=^#{1,3}\s|\Z)", design_text or "", re.M | re.S)
    out: list[tuple[str, str]] = []
    for line in (m.group(1) if m else "").splitlines():
        mm = re.match(r"\s*[-*•]\s*`?([A-Za-z][A-Za-z0-9 \-]{1,30}?)`?\s*[|—:-]\s*(.+)$", line)
        if mm:
            q = mm.group(1).strip().lower()
            if q not in {x[0] for x in out}:
                out.append((q, mm.group(2).strip()[:60]))
    if out or not (design_text or "").strip():
        from .dressing import kit
        for q, why in kit(design_text or ""):       # біом без своїх матеріалів виглядає бідно — докладаємо
            if len(out) >= 8:
                break
            if not any(q == x[0] or q.split()[-1] in x[0].split() for x in out):
                out.append((q, why))
        return out[:8]
    low = design_text.lower()
    for words, q, why in TEXTURE_HINTS:
        if any(w in low for w in words) and q not in {x[0] for x in out}:
            out.append((q, why))
    from .dressing import kit
    for q, why in kit(design_text):
        if q not in {x[0] for x in out}:
            out.append((q, why))
    return out[:6]


def have_texture(textures: list[str], notes: dict, query: str) -> str:
    """Чи є вже в грі текстура для запиту: за записом у design/textures.json або за назвою теки."""
    for folder, info in (notes or {}).items():
        if str(info.get("query", "")).lower() == query and any(tex_folder(t) == folder for t in textures):
            return folder
    words = [w for w in re.split(r"[\s_\-]+", query.lower()) if len(w) > 2]
    for t in textures:
        name = tex_folder(t).lower().replace("_", " ").replace("-", " ")
        if words and all(w in name for w in words):
            return tex_folder(t)
    return ""


def texture_notes(root: Path) -> dict:
    try:
        data = json.loads((Path(root) / TEXTURE_NOTES).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def wanted_sounds(design_text: str) -> list[tuple[str, str, str]]:
    """Розділ «## Звук і музика»: «- step | footsteps grass | кроки по траві» → [("step", "footsteps grass", …)].
    Немає розділу (гра, задумана раніше) — типовий набір, підібраний за описом рівнів."""
    events = ["music"] + SFX
    m = re.search(r"^#{2,3}\s*Звук[^\n]*\n(.*?)(?=^#{1,3}\s|\Z)", design_text or "", re.M | re.S)
    out: list[tuple[str, str, str]] = []
    for line in (m.group(1) if m else "").splitlines():
        parts = [x.strip(" `*") for x in re.sub(r"^\s*[-*•]\s*", "", line).split("|")]
        if len(parts) >= 2 and parts[0].lower() in events and re.match(r"[A-Za-z]", parts[1]):
            ev = parts[0].lower()
            if ev not in {x[0] for x in out}:
                out.append((ev, parts[1][:60].lower(), (parts[2] if len(parts) > 2 else "")[:60]))
    if out or not (design_text or "").strip():
        return out[:9]
    low = design_text.lower()
    place = ("forest" if re.search(r"ліс|forest|галяв|луг|луз|лук|поле|пол[іяю]|сад", low) else
             "cave" if re.search(r"печер|підзем|cave", low) else
             "castle" if re.search(r"замок|фортец|castle", low) else
             "city" if re.search(r"міст|вулиц|city", low) else "")
    mood = ("dark mystery" if re.search(r"таєм|темн|страш|mystery", low) else
            "epic" if re.search(r"епіч|битв|героїч|epic", low) else "calm happy")
    ground = "grass" if re.search(r"трав|ліс|луг|луз|лук|поле|пол[іяю]|сад|grass", low) else (
        "snow" if re.search(r"сніг|зим", low) else "stone" if re.search(r"камін|печер|замок", low) else "")
    out = [("music", f"{mood} {place} game music loop".replace("  ", " ").strip(), "музика рівня"),
           ("step", f"footsteps {ground}".strip(), "кроки"),
           ("jump", "cartoon jump", "стрибок"),
           ("coin", "coin pickup", "підбирання"),
           ("win", "victory jingle", "перемога"),
           ("lose", "game over", "поразка")]
    if re.search(r"вод|річк|озер|море|water|river", low):
        out.append(("splash", "water splash", "вода"))
    return out


def wanted_sky(design_text: str) -> tuple[str, str]:
    """Розділ «## Небо»: «- sunny meadow | ясний день над лугом» → ("sunny meadow", "ясний день над лугом").
    Немає розділу — підбираємо за описом (ніч, захід сонця, туман, хмари, ясно)."""
    m = re.search(r"^#{2,3}\s*Небо[^\n]*\n(.*?)(?=^#{1,3}\s|\Z)", design_text or "", re.M | re.S)
    for line in (m.group(1) if m else "").splitlines():
        parts = [x.strip(" `*") for x in re.sub(r"^\s*[-*•]\s*", "", line).split("|")]
        if parts and re.match(r"[A-Za-z]", parts[0]):
            return parts[0][:40].lower(), (parts[1] if len(parts) > 1 else "")[:60]
    if m or not (design_text or "").strip():
        return "", ""
    low = design_text.lower()
    for pat, q, why in ((r"ніч|night|зір", "night", "нічне небо"), (r"захід|вечір|sunset|сутін", "sunset", "захід сонця"),
                        (r"туман|fog|мряк", "foggy", "туман"), (r"хмар|похмур|дощ|cloud|rain", "cloudy", "хмарно")):
        if re.search(pat, low):
            return q, why
    return "clear sky", "ясне небо"


def sky_notes(root: Path) -> dict:
    try:
        data = json.loads((Path(root) / SKY_NOTES).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def search_variants(query: str, music: bool = False) -> list[str]:
    """Довгий запит рідко знаходить щось: «calm sea adventure music loop» → «calm sea adventure music loop»,
    «calm sea music», «calm music», (для музики) «ambient music»."""
    words = query.split()
    core = [w for w in words if w not in ("loop", "game", "adventure", "sound", "effect", "music")]
    out = [query]
    if len(words) > 2:
        out.append(" ".join(core[:2] + (["music"] if music else [])))
    if core:
        out.append(" ".join(core[:1] + (["music"] if music else [])))
    if music:
        out.append("ambient music")
    seen: list[str] = []
    for q in out:
        q = q.strip()
        if q and q not in seen:
            seen.append(q)
    return seen


def sound_notes(root: Path) -> dict:
    try:
        data = json.loads((Path(root) / SOUND_NOTES).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def have_model(assets: list[str], query: str) -> str:
    """Чи є вже в бібліотеці гри модель для запиту: збіг слова з назвою теки чи файлу."""
    words = [w for w in re.split(r"[\s_\-]+", query.lower()) if len(w) > 2]
    for a in assets:
        hay = (Path(a).parent.name + " " + Path(a).stem).lower().replace("_", " ").replace("-", " ")
        if words and all(w in hay for w in words):
            return a
    return ""


def level_plan(design: str, story_md: str = "") -> list[str]:
    """Рівні гри: нумерований список під «## Рівні» дизайн-документа (або «## Рівні гри» сюжету)."""
    for text, head in ((design, r"Рівні"), (story_md, r"Рівні гри")):
        m = re.search(r"^#{2,3}\s*" + head + r"[^\n]*\n(.*?)(?=^#{1,3}\s|\Z)", text or "", re.M | re.S)
        if m:
            items = [re.sub(r"^\s*\d+[.)]\s*", "", ln).strip() for ln in m.group(1).splitlines()
                     if re.match(r"^\s*\d+[.)]\s+\S", ln)]
            if items:
                return items[:MAX_LEVELS]
    return [""]


def _design_levels(s: dict, n: int) -> str:
    """Коли сценарій уже ділить розділ на місця (дім / надвір), дизайн пише саме ці рівні — як будівництво."""
    from . import bible, places
    from .story import scale_plan
    if s.get("root"):
        per = scale_plan((s.get("passport_values") or {}).get("scale", ""))[1]
        spots = places.places(bible.scenes_of(bible.load(Path(s["root"])), n), per)
        if len(spots) > 1:
            return ("РІВНО " + str(len(spots)) + ", по порядку, як у сценарії: "
                    + "; ".join(places.describe(*sp).replace("**", "") for sp in spots))
    return _levels_rule(s, n)


def _chapters_context(s: dict) -> str:
    """Список розділів гри — щоб ШІ бачив, де ми в історії."""
    ch = s.get("chapters") or []
    if len(ch) < 2:
        return ""
    cur = int(s.get("chapter", 1))
    lines = []
    for i, c in enumerate(ch, 1):
        mark = "✓ готовий" if i < cur else ("◀ ЗАРАЗ" if i == cur else "попереду")
        lines.append(f"{i}. {c.get('title', '')} — {mark}")
    return "Розділи гри:\n" + "\n".join(lines)


def failed_levels(errors: list[str], levels: list[dict]) -> set[int]:
    """Номери рівнів, яких стосуються помилки: «рівень 2: …» або скрипт, підключений до об'єктів рівня."""
    bad: set[int] = set()
    for whole in errors:
        # у звіті автотесту є й успішні рівні («рівень 1: бот дійшов») — беремо лише частини з ПОМИЛКА
        parts = re.split(r";\s*", whole) if "HAVITON" in whole or "автотест" in whole.lower() else [whole]
        e = " ".join(x for x in parts if "ПОМИЛКА" in x or "SCRIPT" in x or "scripts/" in x) \
            if len(parts) > 1 else whole
        for m in re.finditer(r"рів(?:ень|ні|ня)\s+(\d+)", e, re.I):
            bad.add(int(m.group(1)))
        for sp in re.findall(r"scripts/[\w\-./]+?\.gd", e):
            for i, lvl in enumerate(levels, 1):
                if any(str(o.get("script", "")).endswith(sp) for o in lvl.get("objects", []) if isinstance(o, dict)):
                    bad.add(i)
    return bad


def level_name(desc: str, i: int) -> str:
    m = re.search(r"\*\*(.+?)\*\*", desc) or re.match(r"([^—\-:.]{2,40})", desc)
    return (m.group(1).strip() if m else "") or f"Рівень {i}"


@dataclass
class StepResult:
    then: str                    # next | retry | back_build | wait | stuck | budget
    log: list[tuple[str, str]] = field(default_factory=list)      # (вид, текст)
    godot: list[dict] = field(default_factory=list)
    passport_updates: dict = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    design_file: str = ""
    tokens: tuple[int, int] = (0, 0)
    scripts: list[str] = field(default_factory=list)


def _json_from(text: str):
    """Дістає перший JSON-об'єкт з відповіді моделі (навіть якщо навколо є пояснення чи ```)."""
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    if start < 0:
        raise ValueError("у відповіді немає JSON")
    depth, in_str, esc = 0, False, False
    for i, ch in enumerate(text[start:], start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("JSON обірвано")


class Agent:
    def __init__(self, orchestrator):
        self.orc = orchestrator
        self.live = {"what": "", "started": 0.0, "tin": 0, "tout": 0, "asking": False}

    @property
    def run(self) -> Corridor:
        return self.orc.corridor

    # ================================================================ підготовка даних (головний потік)
    def _model_libs(self, ids=MODEL_LIBS, method: str = "search") -> list:
        """Підключені бібліотеки (або генератори) 3D-моделей, з яких Haviton може сам брати моделі
        (копії роз'ємів для потоку агента)."""
        out = []
        for cid in ids:
            try:
                c = self.orc.connector(cid)
            except StopIteration:
                continue
            if not c.enabled or not hasattr(c, method):
                continue
            try:
                ok = c.check().status.name == "READY"
            except Exception:  # noqa: BLE001
                ok = False
            if ok:
                out.append(copy.deepcopy(c))
        return out

    def _lib_problems(self) -> list[str]:
        """Увімкнені бібліотеки, що зараз не працюють (ключ не прийнято, сервіс не відповів), — із причиною."""
        out = []
        for cid in dict.fromkeys(MODEL_LIBS + TEXTURE_LIBS + SOUND_LIBS):
            try:
                c = self.orc.connector(cid)
                if not c.enabled:
                    continue
                r = c.check()
                if r.status.name != "READY":
                    out.append(f"{c.name}: {r.message}")
            except Exception:  # noqa: BLE001
                continue
        return out

    def snapshot(self) -> dict:
        orc = self.orc
        if hasattr(orc, "refresh_chapters"):
            orc.refresh_chapters()             # розділи з сюжету (він міг щойно з'явитися чи змінитися)
        run = self.run
        ai = orc.connector("ai_model")
        godot = orc.connector("godot")
        root = orc.project.root
        design_text = ""
        if run.design_file and (root / run.design_file).exists():
            design_text = (root / run.design_file).read_text(encoding="utf-8")
        assets = sorted(str(p.relative_to(root)).replace("\\", "/") for p in (root / "assets").rglob("*")
                        if p.suffix.lower() in (".gltf", ".glb")
                        and not p.with_name(p.stem + "_opt.glb").exists()) if (root / "assets").exists() else []
        sounds = sorted(str(p.relative_to(root)).replace("\\", "/") for p in (root / "assets").rglob("*")
                        if p.suffix.lower() in SOUND_EXT) if (root / "assets").exists() else []
        pin, pout = ai.prices() if hasattr(ai, "prices") else (0.0, 0.0)
        from . import config as _config
        own_only = not _config.load().get("use_model_libs", False)       # агент ліпить фігури сам, без чужих моделей
        if own_only:
            design_text = own_design(root, design_text)
            assets = own_assets(root, assets, design_text)
        return {
            "budget_left": orc.budget_left(),
            "rules_md": rules.text(root),
            "scope_hint": run.scope_hint,
            "design_file": run.design_file,
            "game_info": orc.game_info() if hasattr(orc, "game_info") else {},
            "price_in": pin,
            "price_out": pout,
            "stage": run.current().id if run.current() else "",
            "version": run.version, "version_code": run.version_code, "version_title": run.version_title,
            "version_goal": run.version_goal,
            "chapter": run.version + 1, "chapter_count": run.chapter_count,
            "chapters": [dict(c) for c in run.chapters],
            "lap": run.lap, "attempt": run.attempts + 1, "feedback": run.feedback, "errors": list(run.last_errors),
            "provider": ai.value("provider"), "model": ai.value("model"), "api_key": ai.value("api_key"),
            "model_eco": ai.eco_model(),       # рутинне будівництво — економнішою моделлю (економія ліміту)
            "passport_md": orc.passport.to_markdown() if orc.passport else "",
            "passport_values": dict(orc.passport.values) if orc.passport else {},
            "passport_approved": bool(orc.passport and orc.passport.approved),
            "sources_md": orc.sources.to_markdown() if orc.sources else "",
            "design_text": design_text, "assets": assets, "sounds": sounds,
            "model_libs": self._model_libs() if not own_only or wanted_models(design_text) else [],
            "model_makers": self._model_libs(MODEL_MAKERS, "generate") if not own_only else [], "own_only": own_only, "look_at_game": bool(_config.load().get("look_at_game", True)),
            "lookup": bool(_config.load().get("web_lookup", True)) and not str(ai.value("provider")).startswith("Тест"),
            "blender": next(iter(self._model_libs(("blender",), "process")), None),
            "vision": sees_images(str(ai.value("provider"))),
            "textures": texture_files(root),
            "texture_notes": texture_notes(root),
            "texture_libs": self._model_libs(TEXTURE_LIBS),
            "texture_makers": self._model_libs(TEXTURE_MAKERS, "generate"),
            "sound_notes": sound_notes(root),
            "sky_note": sky_notes(root),
            "sound_libs": self._model_libs(SOUND_LIBS),
            "lib_problems": self._lib_problems(),
            "sound_makers": self._model_libs(SOUND_MAKERS, "generate"),
            "skies": sorted(p.relative_to(root).as_posix() for p in (root / "assets" / "textures" / "sky").rglob("*")
                            if p.suffix.lower() in (".hdr", ".exr")) if (root / "assets" / "textures" / "sky").exists()
            else [], "root": str(root), "title": orc.project.name,
            "engine": getattr(orc.project, "engine", "godot"),
            "godot_exe": godot.value("godot_path"), "godot_driver": godot.value("render_driver").strip(), "godot_connected": self._godot_connected(),
            "last_scripts": list(getattr(self, "last_scripts", [])),
            "source_texts": [(x.title, str(orc.sources.text_path(x.id))) for x in orc.sources.ready()]
            if orc.sources else [],
            "story_md": (root / story.STORY_FILE).read_text(encoding="utf-8")
            if (root / story.STORY_FILE).exists() else "",
        }

    def _godot_connected(self) -> bool:
        link = getattr(self.orc, "godot_link", None)
        return bool(link and link.connected)

    # ================================================================ робота (фоновий потік)
    STAGE_TITLES = {"idea": "Задум", "design": "Дизайн", "build": "Будівництво", "check": "Перевірка",
                    "review": "Оцінка"}

    def _busy(self, key: str):
        """🔵 Поки виконується — роз'єм `key` світиться в списку. Без оркестратора (у тестах) — нічого не робить."""
        from contextlib import nullcontext
        orc = getattr(self, "orc", None)
        return orc.busy(key) if orc is not None and hasattr(orc, "busy") else nullcontext()

    def _say(self, what: str) -> None:
        """Що агент робить просто зараз — для живого рядка у вікні (читається з головного потоку)."""
        if getattr(self, "live", None) is None:
            self.live = {"what": "", "started": time.monotonic(), "tin": 0, "tout": 0, "asking": False}
        self.live["what"] = what

    def work(self, s: dict) -> StepResult:
        stage = s["stage"]
        self._step_tokens = [0, 0]
        self._extra = [0, 0]
        self._inflight = Path(s["root"]) / "agent" / "inflight.json" if s.get("root") else None
        self.live = {"what": self.STAGE_TITLES.get(stage, stage), "started": time.monotonic(), "tin": 0, "tout": 0,
                     "asking": False}
        try:
            story_log, story_tokens = self._story(s) if stage in ("idea", "design") else ([], (0, 0))
            res = {"idea": self._idea, "design": self._design, "build": self._build,
                    "check": self._check, "review": self._review}[stage](s)
            res.log = story_log + res.log
            res.tokens = (res.tokens[0] + story_tokens[0] + self._extra[0],
                          res.tokens[1] + story_tokens[1] + self._extra[1])
            return res
        except BudgetStop as exc:
            return StepResult("budget", [("fail", str(exc))], tokens=tuple(self._step_tokens))
        except Exception as exc:  # noqa: BLE001 — будь-яка помилка етапу йде в малий цикл
            return StepResult("retry", [("fail", f"Помилка етапу: {exc}")], errors=[str(exc)])

    def _ask(self, s: dict, prompt: str, limit: int = MAX_TOKENS) -> tuple[bool, str, tuple[int, int]]:
        system = (
            "Ти — агент станції Haviton: крок за кроком будуєш 3D-гру на Godot 4 разом з людиною, яка не знає коду. "
            "Пиши українською. Суворо дотримуйся формату відповіді, який просять.\n"
            f"[[stage:{s['stage']}]] [[attempt:{s['attempt']}]] [[lap:{s['lap']}]] [[version:{s['version_code']}]] "
            f"[[chapter:{s.get('chapter', 1)}]] "
            f"[[title:{s['title']}]]\n\n"
            f"Гра: «{s['title']}». Гра будується РОЗДІЛАМИ, як книжка: кожен розділ сюжету проходить усі етапи окремо. "
            f"Зараз — розділ {s.get('chapter', 1)} з {s.get('chapter_count', 1)} «{s['version_title']}»: "
            f"{s['version_goal']}\n" + _chapters_context(s) + "\n"
            f"{s['passport_md']}\n\n{s['sources_md'][:4000]}"
        )
        if s.get("story_md"):
            system += "\n\n" + s["story_md"][:6000]
        if s.get("rules_md"):
            system += "\n\nПРАВИЛА ПРОЄКТУ (від людини — дотримуйся їх завжди):\n" + s["rules_md"]
        tin = tout = 0
        live = getattr(self, "live", None)
        while True:
            self._budget_guard(s)
            if live is not None:
                live["asking"] = True
            with self._busy("ai_model"):          # 🔵 ШІ-модель працює зараз
                reply = ask(s["provider"], s["model"], s["api_key"], system, [{"role": "user", "content": prompt}],
                            max_tokens=limit, timeout=300)
            tin, tout = tin + reply.input_tokens, tout + reply.output_tokens
            steps = getattr(self, "_step_tokens", None)
            if steps is not None:
                steps[0] += reply.input_tokens
                steps[1] += reply.output_tokens
                live = getattr(self, "live", None)
                if live is not None:
                    live["tin"], live["tout"] = steps
                # витрати пишемо одразу після кожного запиту: якщо зникне світло, оплачене не загубиться
                infl = getattr(self, "_inflight", None)
                if infl is not None and (steps[0] or steps[1]):
                    try:
                        infl.parent.mkdir(parents=True, exist_ok=True)
                        infl.write_text(json.dumps({"tin": steps[0], "tout": steps[1]}), encoding="utf-8")
                    except OSError:
                        pass
            if not (reply.ok and reply.truncated):
                return reply.ok, reply.text, (tin, tout)
            if limit >= MAX_TOKENS_CAP:
                return False, (f"відповідь моделі обрізано навіть із лімітом {MAX_TOKENS_CAP} токенів — "
                               "спростіть завдання (менше об'єктів чи коротші скрипти)"), (tin, tout)
            limit = min(MAX_TOKENS_CAP, limit * 2)   # відповідь не влізла — просимо ще раз із більшим лімітом

    def _spend(self, tin: int, tout: int) -> None:
        """Витрати запитів поза _ask (перегляд «на око», Майстерня): у лічильник, бюджет і результат кроку."""
        extra = getattr(self, "_extra", None)
        if extra is None:
            extra = self._extra = [0, 0]
        extra[0] += tin
        extra[1] += tout
        steps = getattr(self, "_step_tokens", None)
        if steps is None:
            return
        steps[0] += tin
        steps[1] += tout
        if getattr(self, "live", None) is not None:
            self.live["tin"], self.live["tout"] = steps
        infl = getattr(self, "_inflight", None)
        if infl is not None:
            try:
                infl.parent.mkdir(parents=True, exist_ok=True)
                infl.write_text(json.dumps({"tin": steps[0], "tout": steps[1]}), encoding="utf-8")
            except OSError:
                pass

    def _budget_guard(self, s: dict) -> None:
        """Перевірка ліміту перед КОЖНИМ запитом, а не лише між кроками агента."""
        if "budget_left" not in s:
            return
        st = getattr(self, "_step_tokens", [0, 0])
        spent_now = st[0] / 1e6 * s.get("price_in", 0.0) + st[1] / 1e6 * s.get("price_out", 0.0)
        if s["budget_left"] - spent_now <= 0 and (s.get("price_in", 0.0) or s.get("price_out", 0.0)):
            raise BudgetStop(f"Бюджет вичерпано посеред етапу (ще ${spent_now:.2f} за цей крок) — "
                             "агента зупинено, наступний запит не надіслано")

    # ---------------------------------------------------------------- Задум
    def _story(self, s: dict) -> tuple[list[tuple[str, str]], tuple[int, int]]:
        """Книга → сюжет: якщо є прочитані джерела, а design/story.md ще немає — складаємо його."""
        text = story.collect_text(s.get("source_texts", []))
        if not story.needed(Path(s["root"]), text):
            return [], (0, 0)
        parts = story.chunks(text)
        tin = tout = 0
        notes = []
        for i, part in enumerate(parts, 1):
            self._say(f"Читаю джерела · частина {i} з {len(parts)}")
            ok, out, (a, b) = self._ask(dict(s, stage="story_map"), story.map_prompt(i, len(parts), part))
            tin, tout = tin + a, tout + b
            if not ok:
                return [("fail", f"Сюжет з книги не складено: {out}")], (tin, tout)
            notes.append(out.strip())
        ok, out, (a, b) = self._ask(dict(s, stage="story_reduce"), story.reduce_prompt(notes, (s.get("passport_values") or {}).get("scale", "")))
        tin, tout = tin + a, tout + b
        if not ok:
            return [("fail", f"Сюжет з книги не складено: {out}")], (tin, tout)
        path = Path(s["root"]) / story.STORY_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(out.strip() + "\n", encoding="utf-8")
        s["story_md"] = out
        levels = len(re.findall(r"^\s*\d+\.", out.split("## Рівні гри", 1)[-1].split("\n## ", 1)[0], re.M))
        size = f"{len(text):,}".replace(",", " ")
        msg = (f"📖 Прочитав джерела ({size} символів, частин: {len(parts)}) і склав сюжет: {story.STORY_FILE}"
               + (f" · рівнів: {levels}" if levels else ""))
        return [("ok", msg)], (tin, tout)

    def _idea(self, s: dict) -> StepResult:
        if s["passport_approved"] and int(s.get("chapter", 1)) > 1:
            return StepResult("next", [("ok", f"Розділ {s['chapter']} «{s['version_title']}»: загальне (паспорт, меню, "
                                              f"налаштування, власник) уже є — беру сюжет розділу: {s['version_goal']}")])
        if s["passport_approved"]:
            ch = self._characteristics(s)        # зупинка 1 «Характеристика»: розробник бачить і править усе до будівництва
            if ch is not None:
                return ch
            sc = self._scenario_gate(s)          # зупинка 2 «Сценарій» (кольоровий) — одразу після характеристики
            if sc is not None:
                return sc
            if not s.get("chapters"):            # сюжету з розділами немає (без джерел) — ділимо гру самі
                return self._plan_chapters(s)
            return StepResult("next", [("ok", "Паспорт гри затверджено — переходжу до дизайну")])
        values = s["passport_values"]
        wanted = [f for f in all_fields() if f.kind not in (AUTO, FILE, SOURCE)
                  and not values.get(f.key, "").strip() and (f.quick or f.key in IDEA_EXTRA)]
        if not wanted:
            return StepResult("wait", [("human", "Паспорт заповнено. Перевірте його й натисніть «Затвердити паспорт».")])
        fields_txt = "\n".join(f'- "{f.key}": {f.label} — {f.hint} (приклад: {f.example})' for f in wanted)
        ok, text, tokens = self._ask(s, "Заповни порожні поля паспорта гри так, щоб вони пасували до вже заповнених "
                                        "і до джерел. Відповідай ЛИШЕ JSON-об'єктом {\"ключ\": \"значення\"} для цих ключів:\n"
                                        + fields_txt)
        if not ok:
            return StepResult("stuck", [("fail", f"ШІ-модель недоступна: {text}")], tokens=tokens)
        data = _json_from(text)
        updates = {f.key: str(data[f.key]).strip() for f in wanted if str(data.get(f.key, "")).strip()}
        return StepResult("wait", [("ai", f"Агент запропонував {len(updates)} полів паспорта: "
                                          + ", ".join(f.label for f in wanted if f.key in updates)),
                                   ("human", "Перевірте паспорт (Ctrl+P), за потреби виправте й натисніть «Затвердити паспорт».")],
                          passport_updates=updates, tokens=tokens)

    def _characteristics(self, s: dict) -> StepResult | None:
        """Після паспорта: чернетка «Характеристики» (розділи, персонажі, об'єкти, місця, предмети) на затвердження.
        None — вже затверджено чи пропущено, можна йти далі."""
        from . import bible
        from . import story as story_mod
        root = Path(s["root"])
        b = bible.load(root)
        if b and b["status"] in (bible.APPROVED, bible.SKIPPED):
            return None
        if b and b["status"] == bible.DRAFT:
            if self._stop_char():
                return StepResult("wait", [("human", "📋 Характеристика гри чекає на вас — «Відкрити характеристику» "
                                                     "на «Огляді»: перевірте розділи, персонажів, об'єкти й ескізи")])
            bible.approve(root)          # зупинку на характеристиці вимкнено — перегляд буде на зупинці «Персонажі»
            return None
        if str(s.get("provider", "")).startswith("Тест"):
            bible.skip(root, "test")              # тестовий режим без ШІ — характеристику не складаємо
            return None
        pv = s.get("passport_values") or {}
        self._say("Задум · складаю характеристику гри")
        ok, text, tokens = self._ask(s, bible.draft_prompt(s.get("story_md", ""), s.get("passport_md", ""),
                                                           story_mod.chapters_rule(pv.get("scale", "")),
                                                           s.get("sources_md", "")))
        draft = bible.parse_draft(text) if ok else None
        if not draft:
            bible.skip(root, "failed")
            warn = ("warn", "Характеристику гри скласти не вдалося — агент іде звичним шляхом"
                            + (f" ({text[:120]})" if not ok else ""))
            if s.get("chapters"):
                return StepResult("next", [warn, ("ok", "Паспорт гри затверджено — переходжу до дизайну")],
                                  tokens=tokens)
            res = self._plan_chapters(s)
            res.log.insert(0, warn)
            res.tokens = (res.tokens[0] + tokens[0], res.tokens[1] + tokens[1])
            return res
        limit = story_mod.scale_plan(pv.get("scale", ""))[0]
        if limit:
            draft["chapters"] = draft["chapters"][:limit]
        draft["status"] = bible.DRAFT
        draft["source"] = "book" if s.get("story_md", "").strip() else "passport"
        draft["style"] = str(pv.get("visual_style") or "")
        bible.save(root, draft)
        src = " — з книги" if draft["source"] == "book" else " — за паспортом"
        if self._stop_char():
            return StepResult("wait", [("ai", "📋 Агент склав характеристику гри: " + bible.summary(draft) + src),
                                       ("human", "Відкрийте «Характеристику гри»: поправте описи, подивіться ескізи "
                                                 "персонажів і об'єктів (↻ новий ескіз, ✓ прийняти) і натисніть "
                                                 "«Затвердити й далі».")], tokens=tokens)
        bible.approve(root)              # зупинок рівно дві (Персонажі, Карта) — характеристику не спиняємо
        self._say("📋 Характеристику гри складено — перегляд і правки будуть на зупинці «Персонажі»")
        if not s.get("chapters"):
            res = self._plan_chapters(s)
            res.tokens = (res.tokens[0] + tokens[0], res.tokens[1] + tokens[1])
            return res
        return StepResult("next", [("ai", "📋 Характеристику гри складено: " + bible.summary(draft) + src),
                                   ("ok", "Паспорт гри затверджено — переходжу до дизайну")], tokens=tokens)

    @staticmethod
    def _stop_char() -> bool:
        """Чи спинятись на «Характеристиці». Усі зупинки під одним перемикачем «Зупинятись на етапах»."""
        from . import config
        return bool(config.load().get("stop_at_stages", True))

    def _scenario_gate(self, s: dict) -> StepResult | None:
        """Зупинка «Сценарій»: після характеристики показуємо кольоровий сценарій на підтвердження."""
        from . import bible, config
        if not config.load().get("stop_at_stages", True):
            return None
        root = Path(s["root"])
        if not bible.scenario_pending(root):
            return None
        return StepResult("wait", [("human", "📜 Сценарій (кольоровий) чекає — «Відкрити сценарій» на «Огляді»: "
                                             "🔵 опис · 🟢 подія · 🔴 діалог. Перегляньте, за потреби виправте й підтвердіть.")])

    def _plan_chapters(self, s: dict) -> StepResult:
        """Гра без джерел задуму: агент сам ділить її на розділи за паспортом і записує в design/story.md."""
        from . import story as story_mod
        passport = "\n".join(f"- {k}: {v}" for k, v in (s.get("passport_values") or {}).items() if str(v).strip())
        rule = story_mod.chapters_rule((s.get("passport_values") or {}).get("scale", ""))
        ok, text, tokens = self._ask(s, "[[plan:chapters]] Поділи цю гру на розділи, як книжку: " + rule + ", кожен — "
                                        "завершена частина історії з власною метою гравця. Перший розділ — коротший, "
                                        "вступний. Спирайся на паспорт гри:\n" + passport[:5000] +
                                        "\nВідповідай ЛИШЕ JSON: {\"chapters\": [{\"title\": \"коротка назва\", "
                                        "\"goal\": \"що відбувається, де, мета гравця, перешкоди\"}]}")
        items = []
        if ok:
            try:
                items = [c for c in (_json_from(text).get("chapters") or [])
                         if isinstance(c, dict) and str(c.get("title", "")).strip()]
            except (ValueError, AttributeError):
                items = []
        if not items:
            return StepResult("next", [("warn", "Не вдалося поділити гру на розділи — будую її одним розділом"),
                                       ("ok", "Паспорт гри затверджено — переходжу до дизайну")], tokens=tokens)
        items = items[:story_mod.scale_plan((s.get("passport_values") or {}).get("scale", ""))[0]
                      or story_mod.MAX_CHAPTERS]
        block = "## Розділи\n" + "\n".join(
            f"{i}. **{str(c['title']).strip()[:60]}** — {str(c.get('goal', '')).strip()[:500]}"
            for i, c in enumerate(items, 1))
        path = Path(s["root"]) / story_mod.STORY_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        old = path.read_text(encoding="utf-8") if path.exists() else f"# Сюжет гри «{s['title']}»\n"
        old = re.sub(r"^#{2,3}\s*Розділи[^\n]*\n.*?(?=^#{1,3}\s|\Z)", "", old, flags=re.M | re.S).rstrip()
        path.write_text(old + "\n\n" + block + "\n", encoding="utf-8")
        names = ", ".join(f"«{str(c['title']).strip()[:40]}»" for c in items)
        return StepResult("next", [("ai", f"Агент поділив гру на {len(items)} розділів: {names} (design/story.md)"),
                                   ("ok", "Паспорт гри затверджено — будую розділ 1")], tokens=tokens)

    # ---------------------------------------------------------------- Дизайн
    def _design(self, s: dict) -> StepResult:
        n = int(s.get("chapter", 1))
        prompt = (f"Напиши дизайн-документ РОЗДІЛУ {n} «{s['version_title']}» у форматі Markdown — лише цього розділу "
                  f"сюжету: {s['version_goal']}\n"
                  "Обов'язкові розділи (заголовки другого рівня): " + ", ".join(f"## {x}" for x in DESIGN_SECTIONS) +
                  ". У «## Рівні» — нумерований список рівнів цього розділу: "
                  + _design_levels(s, n) +
                  ". Коротко й конкретно, щоб за ним можна було збудувати сцену.\n"
                  "Додай ще розділ «## Моделі»: хто й що з'являється в рівнях — герой, вороги, персонажі, важливі "
                  "предмети, будівлі й речі світу (людей не вписуй — гра малює їх сама; виняток — ті, кому в характеристиці нижче вже задано модель) — по одному рядку «- англійська назва | хто це | як рухається». "
                  "Як рухається: «живий: людина», «живий: чотирилапе», «живий: птах», «живий: котиться» (кругле "
                  "тіло без ніг), «живий: стрибає» (без рук і ніг: ожила піч, лялька) або «річ» (не рухається сама). Думай за "
                  "твором: якщо в історії річ оживає й говорить — вона жива. Напр. «- grey wolf | сірий вовк — ворог | живий: чотирилапе», «- talking stove | піч, "
                  "що говорить | живий: стрибає», «- stone well | криниця | річ». Haviton сам збудує ці моделі "
                  "(живим — зі скелетом і рухами) чи знайде в бібліотеках.\n"
                  "Додай розділ «## Текстури»: 2–5 поверхонь рівнів (земля чи підлога, стіни, ящики…) — по одному "
                  "рядку «- англійське слово для пошуку | що це», напр. «- grass | трава — земля лісу», «- tiles | "
                  "плитка — підлога кухні», «- bricks | цегла — стіни замку», «- wood | дерево — ящики». Haviton сам "
                  "завантажить ці текстури (ambientCG, Poly Haven) і дасть їх для будівництва.\n"
                  "Додай розділ «## Звук і музика»: рядки «- подія | англійський запит для пошуку | що це». Події: "
                  "music (музика рівня, напр. «- music | calm forest adventure music loop | спокійна музика лісу»), "
                  + ", ".join(SFX) + " (напр. «- step | footsteps grass | кроки по траві», «- coin | magic chime "
                  "pickup | підбирання ромашки»). Лише ті події, що є в розділі. Haviton сам знайде звуки й музику "
                  "(Freesound, Openverse) і підключить їх до гри.\n"
                  "Додай розділ «## Небо»: один рядок «- англійський запит | яке небо», напр. «- sunny meadow | ясний "
                  "день над лугом», «- sunset | захід сонця», «- night | зоряна ніч». Haviton візьме справжнє небо-"
                  "панораму з Poly Haven.")
        from . import bible
        prompt += bible.design_context(bible.load(Path(s["root"])), n)
        if n > 1:
            prompt += ("\nМеню, налаштування, власник, попередження й загальні правила гри вже зроблені в розділі 1 — "
                       "не проєктуй їх. Продовжуй історію з того місця, де скінчився попередній розділ; герой, керування "
                       "й стиль — ті самі.")
        if s["lap"] > 1 and s["design_text"]:
            prompt += f"\n\nПопередня версія документа:\n{s['design_text'][:6000]}"
        if s["feedback"]:
            prompt += f"\n\nПобажання людини для цього кола: {s['feedback']}\nДодай розділ «## Що змінено в цьому колі»."
        if s["errors"]:
            prompt += "\n\nПопередня спроба не пройшла перевірку: " + "; ".join(s["errors"])
        if s.get("scope_hint"):
            prompt += "\n\n" + s["scope_hint"]
        ok, text, tokens = self._ask(s, prompt)
        if not ok:
            return StepResult("stuck", [("fail", f"ШІ-модель недоступна: {text}")], tokens=tokens)
        missing = [x for x in DESIGN_SECTIONS if not re.search(r"^#+\s*" + x, text, re.MULTILINE | re.IGNORECASE)]
        rel = f"design/rozdil{s.get('chapter', 1)}_kolo{s['lap']}.md"
        path = Path(s["root"]) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if missing:
            return StepResult("retry", [("fail", "У дизайн-документі бракує розділів: " + ", ".join(missing))],
                              errors=[f"бракує розділів {', '.join(missing)}"], tokens=tokens, design_file=rel)
        return StepResult("next", [("ok", f"Дизайн-документ готовий: {rel}")], design_file=rel, tokens=tokens)

    # ---------------------------------------------------------------- Будівництво
    def _build_prompt(self, s: dict) -> str:
        picked = {}
        try:
            for k, v in resources.load(Path(s["root"]))["choices"].items():
                if isinstance(v, dict) and v.get("applied") and k.startswith("model:"):
                    picked[v["applied"]] = k.split(":", 1)[1]
        except Exception:  # noqa: BLE001
            picked = {}
        mn = model_notes(Path(s["root"]))
        assets_txt = "\n".join(f"- {Path(a).parent.name}: {a}"
                               + (f" — для: {mn[Path(a).parent.name].get('why', '')}" if Path(a).parent.name in mn else "")
                               + (f" — ВИБРАЛА ЛЮДИНА для «{picked[a]}», бери саме її" if a in picked else "")
                               for a in s["assets"]) or "(немає)"
        if s["assets"]:
            assets_txt += ("\nУСІ ці моделі завантажено для цієї гри — постав кожну на рівень через \"asset\" "
                           "(назва — тека моделі), а не фігурою; фігура — лише для того, чого в списку немає.")
        by_file = {str(v.get("file", "")): ev for ev, v in (s.get("sound_notes") or {}).items() if isinstance(v, dict)}
        sounds_txt = "\n".join(f"- {Path(a).stem}" + (f" — {by_file[a]} (уже підключено)" if a in by_file else "")
                               for a in s.get("sounds", [])) or "(немає — гра синтезує звуки сама)"
        notes = s.get("texture_notes") or {}
        textures_txt = "\n".join(
            f"- {tex_folder(a)}" + (f" — {notes[tex_folder(a)].get('why', '')}" if tex_folder(a) in notes else "")
            for a in s.get("textures", [])) or "(немає)"
        return (
            "Збудуй грабельний рівень для Godot 4 за дизайн-документом. Відповідай ЛИШЕ JSON:\n"
            '{"title": "назва рівня", "quest": "завдання рівня", "sky": "day|evening|night|fog або назва неба з бібліотеки", '
            '"floor": "назва текстури з бібліотеки гри для підлоги/землі рівня (необов’язково)", '
            '"music": "calm|happy|tense|mystery|epic або '
            'назва музики з бібліотеки", "sounds": {"coin": "назва звуку з бібліотеки", ...} (необов’язково), '
            '"cutscene": ["кадр історії 1", "кадр 2"] (лише для ПЕРШОГО рівня розділу), "outro": "чим закінчився розділ" '
            '(лише для ОСТАННЬОГО рівня розділу), "hearts": 3, "weather": "none|rain|snow", "day_cycle": 0, '
            '"quest_steps": [{"text": "Знайди 3 моркви", "item": "Морква", "count": 3}, {"text": "Поговори з бабусею", '
            '"talk": "Бабуся"}, {"text": "Прожени вовка", "defeat": "Вовк"}] (необов’язково), '
            '"look": {"world": "village|meadow|forest|castle|city|sea|desert|jungle|mountain|swamp|cave|underwater|winter|space", "ground": "#rrggbb", '
            '"ground2": "#rrggbb", "path": "#rrggbb", "sky": "#rrggbb", "horizon": "#rrggbb"} (world — ОБОВ’ЯЗКОВО: де відбувається саме цей рівень; '
            'кольори — лише якщо твір вимагає незвичних, напр. червона планета), '
            '"notes": "що зроблено", "objects": [{"id": "унікальна_назва", "role": "player|enemy|boss|goal|pickup|hazard|'
            'ground|obstacle|decor|terrain|water|npc|item|checkpoint|critter", "shape": "box|sphere|cylinder|capsule|plane|tree|pine|rock|bush|'
            'character|animal|house|fence|well|gate|path", "size": [x, y, z], "color": "#rrggbb", '
            '"position": [x, y, z], "patrol": [dx, dy, dz], "speed": 0.3} або замість shape/size/color — '
            '"asset": "назва моделі", "script": "scripts/назва.gd" (необов’язково)], '
            '"scripts": [{"path": "scripts/назва.gd", "code": "GDScript для Godot 4"}]}\n'
            "Ролі: рівно один player (герой; гра сама керує ним і показує його живим персонажем, що ходить і стрибає), "
            "щонайменше один goal (дійти — перемога), enemy ходить туди-сюди на вектор patrol (торкнувся героя — "
            "мінус серце; shape character — людиноподібний ворог з анімацією ходьби), pickup — монети, hazard — "
            "пастка (мінус серце й назад на контрольну точку), obstacle і ground — тверді, decor — без зіткнень.\n"
            "БІЙ І ЗДОРОВ'Я: у героя \"hearts\" сердець (типово 3; 1 — старий режим «торкнувся — поразка»). Герой б'є "
            "клавішею J чи кліком: ворог має \"hp\" (типово 1). boss — сильний ворог наприкінці розділу: \"name\", "
            "\"hp\" 3–8, більший size, сам женеться за героєм; поки бос живий, ціль рівня не зараховується. Боса став "
            "лише на останній рівень розділу, і не в кожному розділі.\n"
            "ЖИВА ПРИРОДА: \"weather\": \"rain\" чи \"snow\" — дощ чи сніг; \"day_cycle\": 240 — день і ніч "
            "змінюються за 240 секунд (0 — небо як у sky). Дерева й кущі гра сама гойдає на вітрі. critter — тварина-"
            "мешканець (shape animal + kind), що сама блукає довкола (\"radius\": метри) і тікає від героя; додавай 1–4 "
            "у природні рівні, щоб світ був живим.\n"
            "ЗАВДАННЯ З КРОКІВ: \"quest_steps\" — 2–4 кроки по черзі: item+count — зібрати предмети (поклади стільки "
            "role item з цією назвою), talk — поговорити з npc (точне ім'я), defeat — перемогти ворога чи боса (точне "
            "name). Поки кроки не виконано, ціль рівня не зараховується. Гравець бачить крок у рядку зверху, I — список.\n"
            "ПОСЛІДОВНІСТЬ ТВОРУ: постав КОЖНОГО персонажа сцен цього розділу як окремий npc з ТОЧНИМ іменем зі "
            "сценарію й розклади їх у порядку подій уздовж шляху героя (перша сцена ближче до старту, остання — до "
            "цілі). Кроки завдання програма складе зі сцен сама; твоє діло — щоб усі персонажі були на рівні.\n"
            "СЦЕНКИ: \"cutscene\" — 2–4 короткі кадри історії перед розділом (що сталося, куди й навіщо йде герой), "
            "лише в першому рівні розділу; \"outro\" — 1–2 речення, чим закінчився розділ, лише в останньому.\n"
            "ІСТОРІЯ В РІВНІ: \"quest\": \"коротке завдання рівня\" (видно гравцеві). npc — персонаж, з яким можна "
            "поговорити (shape character, \"name\": \"Ім'я\", \"dialog\": [\"репліка 1\", \"репліка 2\"] — 1–4 короткі "
            "репліки, що підказують завдання). item — предмет, який герой підбирає (\"item\": \"Ключ\"). Поле \"requires\": "
            "\"Ключ\" у obstacle робить його брамою/дверима, що відчиняються цим предметом, а в goal — ціль "
            "зараховується лише з предметом. checkpoint — контрольна точка (після поразки гра починається з неї).\n"
            "ВОРОГИ: \"behavior\": \"chase\" — вартовий помічає героя (\"sight\": відстань у метрах, типово 6), "
            "женеться за ним і повертається на маршрут, якщо загубив; без behavior — просто ходить туди-сюди.\n"
            "ЛАНДШАФТ: terrain — пагорби: size [ширина, 0, довжина] у метрах (до 120), height — висота пагорбів, "
            "seed — число для форми, color — колір трави; біля об'єктів гри й на шляху героя до цілі гра сама "
            "робить рівно. water — вода: position — рівень поверхні (напр. y = 0.3), size [ширина, глибина, "
            "довжина]; у воді герой пливе повільніше, \"deep\": true — тоне (поразка). Дерева, ялинки, каміння, "
            "кущі — shape tree / pine / rock / bush (role obstacle або decor). Небо рівня — поле sky.\n"
            "Шлях від героя до цілі має бути прохідним (стрибок ≈ 1 м).\n"
            "Підлога вже є (y = 0) — нічого не став врівень з нею, низ об'єктів трохи вище 0; одиниці — метри, "
            "гравець стартує біля z = 2, рівень іде в бік від'ємного z.\n"
            "МАСШТАБ — як у житті: людина 1.6–1.8 м, стіни хати 2.4–3 м, двері 2 м, стіл 0.75 м, лава 0.45 м; "
            "маленький герой (мишка, лялька, комаха) — маленький, а світ довкола нього великий. "
            "МАТЕРІАЛИ: id фігур пиши словами, з яких видно матеріал (stina_liva, pich, pryzba, dakh, lava, stil, "
            "skrynia, tyn, vorota, kamin, kolodiaz) — гра сама вкриє їх побілкою, деревом, соломою чи каменем. "
            "Траву, квіти, камінці, гаї, пагорби й село на обрії гра розсипає сама — не став їх сотнями.\n"
            "БУДЬ-ЯКИЙ ТВІР: світ рівня бери з твору, а не з українського села. Гра сама будує землю, рослини, небо й обрій за look.world (вулиця з "
            "будинками, острів і море, печера, поверхня планети…). Кожну важливу річ і героя твору постав ОКРЕМИМ об'єктом зі зрозумілою назвою "
            "в name українською (Корабель, Дракон, Телескоп, Машина часу) і правдивим size — скульптор сам виліпить фігуру за назвою. "
            "КОРОБКИ Й КУЛІ ЗАБОРОНЕНО для речей, меблів і героїв: не складай річ із простих фігур і не дроби її на деталі — один об'єкт, одна назва. "
            "shape box — лише стіна, підлога, платформа, сходи (id: stina, pidloha, platforma, skhody). Нелюдських персонажів (робот, дракон, привид, лев) називай своїм словом у name.\n"
            "ГОТОВІ ФІГУРИ СЕЛА — лише для сільських творів (гра малює їх гарно й детально — НЕ складай їх із коробок і не добирай моделей): house — ціла хата зі "
            "стріхою, вікнами й дверима (size напр. [7, 4.6, 5]; style: khata|wood|shed — біла хата, зруб, хлів чи курник), fence — "
            "плетений тин (size [довжина, 1.1, 0.2] або [0.2, 1.1, довжина]), well — криниця з дашком [1.4, 2.4, 1.4], gate — ворота "
            "[2.6, 2.6, 0.8], path — ґрунтова стежка: \"points\": [[x, z], [x, z], …] від старту до цілі з 2–4 лагідними поворотами, "
            "\"size\": [2.2, 0.02, 2.2]. Дерева: tree|pine|bush, вид — у полі species: tree|birch|poplar|apple|willow|pine.\n"
            "КОМПОЗИЦІЯ: світ — не рядок на одній лінії. Герой починає там, де починається твір (у сільській казці: хата за 6–8 м збоку від старту, тин, "
            "криниця, яблуня, лава, кури; у морській — пристань і корабель; у міській — будинок, лавка, ліхтар), далі стежка веде від сцени до сцени. Біля кожної зустрічі — свій куточок за твором, напр.: заєць — у траві біля "
            "кущів, вовк — на узліссі між ялинами, ведмідь — біля поваленого дерева чи малинника, лисиця — на галявині з пеньком. "
            "Об'єкти кожного куточка став групою за 3–9 м від стежки по обидва її боки, різного розміру; на самій стежці — нічого.\n"
            "РУХ ПЕРСОНАЖІВ: гра сама веде їх природно — ходить патруль (enemy з patrol), тікають і блукають звірята (critter), "
            "повертає обличчям і переставляє ноги. НЕ рухай і НЕ обертай персонажів скриптом (жодного sin() по position чи rotation).\n"
            "ПОВЕДІНКА: щоб об'єкт щось робив (обертався, відчинявся, рахував час), напиши скрипт і "
            "вкажи його в полі script об'єкта. Шаблон скрипта:\n"
            "extends Node\nvar target: Node3D  # об'єкт, до якого прикріплено\nvar game: Node  # гра\n"
            "func _process(delta):\n    target.rotate_y(delta)\n"
            "Що дає game: game.player (герой, Node3D або null), game.win(\"текст\"), game.lose(\"текст\"), "
            "game.add_coin(), game.play_sound(\"" + "|".join(SFX) + "\"). Скрипти лише в scripts/. "
            "Заборонено: OS.execute та інші системні виклики, FileAccess, "
            "DirAccess, мережа, Expression, set_script, load не з res:// — такий скрипт відхилю.\n"
            "НЕБО з бібліотеки гри (поле sky): " + (", ".join(Path(x).parent.name for x in s.get("skies", [])) or "(немає)")
            + "\n"
            "ЗВУК: звуки подій (" + ", ".join(SFX) + ") і музику гра синтезує сама; поле sounds/music — лише якщо "
            f"хочеш звук із бібліотеки гри:\n{sounds_txt}\n"
            "ТЕКСТУРИ: поле \"texture\": \"назва\" у простої фігури (box, sphere, cylinder, plane) накладає картинку "
            f"(земля, стіни, ящики) — з бібліотеки гри:\n{textures_txt}\n"
            "ТВАРИНИ: shape \"animal\" + \"kind\": \"" + "|".join(sorted(ANIMALS)) + "\" — гра сама малює живу "
            "тварину, що бігає чи стрибає (герой-заєць: role player, shape animal, kind rabbit; лисиця-ворог: role enemy, "
            "shape animal, kind fox). size — габарити тварини в метрах. Людей ЗАВЖДИ малюй shape character (вбудований охайний персонаж Haviton з волоссям, одягом і анімацією ходьби), а «color» — під колір їхнього одягу; окремих моделей для людей не замовляй.\n"
            + ("МОДЕЛІ, які вибрала людина (поле \"asset\": назва теки моделі) — постав їх; size — бажані габарити в метрах:\n"
               if s.get("own_only") else
               "МОДЕЛІ з бібліотеки гри (поле \"asset\": назва теки моделі) — бери їх замість фігур для героя, ворогів і "
               "предметів, якщо назва підходить; size — бажані габарити в метрах, гра підгонить модель під них:\n")
            + f"{assets_txt}\n\n"
            "МЕЖІ ТВОЄЇ СВОБОДИ. Не твоє: місця, персонажі, репліки й порядок подій (їх задає сценарій), кількість рівнів "
            "(паспорт), речі, які людина поставила чи прибрала. Твоє: декор і кольори за твором, погода й музика, "
            "де стоять куточки сцен, завдання «збери» й «переможи», звірята. Не додавай нових персонажів сюжету.\n\n"
            f"Дизайн-документ:\n{s['design_text'][:8000]}"
        )

    # ---------------------------------------------------------------- вітрина ресурсів
    def _gather(self, s: dict, todo: list[dict]) -> list[dict]:
        """Для кожної потреби — до 3 варіантів з підключених бібліотек (без завантаження)."""
        from ..connectors.library import license_ok
        rows = []
        for need in todo:
            kind = need["kind"]
            if kind == "texture":
                libs, lib_kind = s.get("texture_libs") or [], "textures"
            elif kind == "model":
                libs, lib_kind = s.get("model_libs") or [], "models"
            elif kind == "sky":
                libs, lib_kind = [c for c in s.get("texture_libs") or [] if getattr(c, "id", "") == "polyhaven"], "hdris"
            else:
                libs, lib_kind = s.get("sound_libs") or [], "sounds"
                libs = sorted(libs, key=lambda c: 0 if (c.id == "openverse") == (kind == "music") else 1)
            lo, hi = SOUND_TIME.get(need.get("event", ""), (0.05, 4))
            options: list[dict] = []
            if lib_kind in ("models", "textures"):           # покажчики роз'ємів: тека → назви → живий пошук
                limit_faces = MAX_FACES * 10 if s.get("blender") else MAX_FACES
                cands = [c for c in self._find(s, lib_kind, need["query"], need.get("why", ""), libs)
                         if license_ok(c[1].license) and not (getattr(c[1], "faces", 0) > limit_faces)]
                per_lib: dict[str, int] = {}
                for lib, a, _sc, how in cands:              # до 2 з одного роз'єму — щоб було з чого порівняти
                    if len(options) >= resources.PER_NEED:
                        break
                    if per_lib.get(lib.id, 0) >= 2 and len({c[0].id for c in cands}) > 1:
                        continue
                    per_lib[lib.id] = per_lib.get(lib.id, 0) + 1
                    d = resources.asset_to_dict(lib.id, a)
                    d["found_by"] = how
                    options.append(d)
                rows.append(dict(need, options=options, star=0 if options else None))
                continue
            queries = search_variants(need["query"], kind == "music") if lib_kind in ("sounds", "hdris") \
                else [need["query"]]
            if lib_kind == "hdris":
                queries = [need["query"]] + need["query"].split()[::-1]
            for q in queries:
                for lib in libs:
                    if len(options) >= resources.PER_NEED:
                        break
                    self._say(f"Ресурси · шукаю варіанти «{q}» у {lib.name}")
                    try:
                        with self._busy(lib.id):      # 🔵 бібліотека ассетів працює зараз
                            found = lib.search(q, lib_kind, 12, duration=(lo, hi)) if lib_kind == "sounds" and \
                                lib.id == "freesound" else lib.search(q, lib_kind, 12)
                    except Exception:  # noqa: BLE001
                        continue
                    found = [a for a in found if license_ok(a.license)
                             and not (kind == "model" and getattr(a, "faces", 0) >
                                      (MAX_FACES * 10 if s.get("blender") else MAX_FACES))
                             and not (lib_kind == "sounds" and getattr(a, "seconds", 0)
                                      and not lo <= a.seconds <= hi)
                             and not (kind == "model" and not name_matches(q, a))     # лише схожі моделі
                             and not (lib_kind == "hdris" and not sky_fits(a, need["query"]))]
                    seen = {(o["lib"], o["id"]) for o in options}
                    for a in found:
                        if (lib.id, a.id) not in seen and len(options) < resources.PER_NEED:
                            options.append(resources.asset_to_dict(lib.id, a))
                            if sum(1 for o in options if o["lib"] == lib.id) >= 2 and len(libs) > 1:
                                break
                if len(options) >= resources.PER_NEED:
                    break
            rows.append(dict(need, options=options, star=0 if options else None))
        return rows

    def _suggest(self, s: dict, rows: list[dict]) -> tuple[int, int]:
        """Агент-дизайнер: дивиться на мініатюри й назви варіантів і позначає найкращий ★ для кожної потреби."""
        rows_opt = [r for r in rows if len(r.get("options") or []) > 1]
        if not rows_opt:
            return 0, 0
        root = Path(s["root"])
        thumbs_dir = root / "agent" / "thumbs"
        thumbs_dir.mkdir(parents=True, exist_ok=True)
        images: list[str] = []
        lines = []
        from ..connectors.library import _get
        for ri, r in enumerate(rows_opt, 1):
            lines.append(f"Р{ri}. {resources.KIND_TITLE.get(r['kind'], r['kind'])}: {r['why']} (шукали «{r['query']}»)")
            for oi, o in enumerate(r["options"], 1):
                pic = ""
                if s.get("vision") and o.get("thumb_url") and r["kind"] in ("texture", "model", "sky") and len(images) < 20:
                    try:
                        data = _get(o["thumb_url"], timeout=20, raw=True)
                        f = thumbs_dir / f"r{ri}_{oi}{_img_ext(data)}"
                        f.write_bytes(data)
                        images.append(str(f))
                        pic = f" [картинка №{len(images)}]"
                    except Exception:  # noqa: BLE001
                        pic = ""
                secs = f", {o['seconds']:.0f} с" if o.get("seconds") else ""
                lines.append(f"   {oi}) {o.get('name', '')} — {o.get('lib')}, {o.get('license', '')}{secs}; "
                             f"{o.get('info', '')[:80]}{pic}")
        prompt = ("Ти художник-дизайнер гри «" + s["title"] + "». Для кожної потреби вибери найкращий варіант — той, що "
                  "найбільше пасує до задуму, стилю й інших ресурсів гри (для текстур — безшовність і читабельність "
                  "зверху, для моделей — стиль low poly й відповідність ролі, для музики й звуків — настрій і "
                  "тривалість). Відповідай ЛИШЕ JSON: {\"Р1\": номер, \"Р2\": номер, …}.\n\n" + "\n".join(lines))
        try:
            if images:
                reply = ask_images(s["provider"], s["model"], s["api_key"], "Ти художник ігор. Пиши українською.",
                                   prompt, images, max_tokens=400)
                ok, text, tokens = reply.ok, reply.text, (reply.input_tokens, reply.output_tokens)
            else:
                ok, text, tokens = self._ask(s, prompt)
        except Exception:  # noqa: BLE001
            return 0, 0
        data = _json_from(text) if ok else None
        if isinstance(data, dict):
            for ri, r in enumerate(rows_opt, 1):
                v = data.get(f"Р{ri}", data.get(f"P{ri}"))
                if isinstance(v, (int, float)) and 1 <= int(v) <= len(r["options"]):
                    r["star"] = int(v) - 1
        return tokens

    def _resources_wait(self, s: dict) -> StepResult | None:
        """Режим «вибираю я» / «лише головне»: перед будівництвом показати варіанти й чекати вибору людини."""
        root = Path(s["root"])
        todo = resources.pending(root, s.get("design_text", ""))
        if not todo:
            return None
        rows = self._gather(s, todo)       # і порожні: «нічого не знайдено» — людина вирішить сама
        if not rows:
            return None
        tokens = self._suggest(s, rows)
        resources.save_candidates(root, rows)
        return StepResult("wait", [("human", f"Агент знайшов варіанти для {len(rows)} потреб гри (текстури, моделі, "
                                             "музика, звуки, небо) і позначив ★ свої поради. Виберіть ресурси — "
                                             "кнопка «Відкрити вибір ресурсів» на «Огляді».")],
                          tokens=tuple(tokens))

    # ---------------------------------------------------------------- покажчики роз'ємів і пошук потреб
    def _schema(self, s: dict):
        from . import taxonomy
        from .asset_index import index_dir
        folder = Path(s["index_dir"]) if s.get("index_dir") else index_dir()
        return taxonomy.schema(folder / "schema_user.json")

    def _term(self, s: dict, kind: str, query: str, why: str, log: list | None = None):
        """Потреба → запис схеми (тека + синоніми). Немає в словнику — ШІ один раз розписує, і це запам'ятовується."""
        from .taxonomy_data import KIND_ROOT
        sch = self._schema(s)
        t = sch.resolve(query, why, kind)
        if t is not None or not (s.get("provider") or getattr(self, "_ask_override", None)) or s.get("_no_learn"):
            return t
        root = KIND_ROOT.get(kind, "model")
        folders = sorted(f for f in sch.folders if f.startswith(root + "/") and f.count("/") >= 1)
        prompt = (f"Потреба гри: «{query}» ({why}). Куди її віднести і як вона називається англійською в бібліотеках "
                  "3D-моделей, текстур чи звуків? Теки:\n" + "\n".join(folders)
                  + '\nВідповідай ЛИШЕ JSON: {"uk": "назва українською, 1–2 слова", "path": "одна тека зі списку '
                  '(найглибша, що пасує)", "en": ["3–6 англійських назв і синонімів"]}')
        try:
            ok, reply, _tok = self._ask(s, prompt)
            data = _json_from(reply) if ok else None
        except Exception:  # noqa: BLE001
            data = None
        if isinstance(data, dict) and data.get("path") in sch.folders:
            t = sch.learn(str(data.get("uk") or query), data["path"], [str(x) for x in data.get("en") or []] + [query])
            if t is not None and log is not None:
                log.append(("info", f"Схема пошуку: «{query}» → {sch.folder_title(t.path)} ({', '.join(t.en[:4])})"))
        return t

    def _find(self, s: dict, kind: str, query: str, why: str, libs: list, log: list | None = None,
              limit: int = 12) -> list[tuple]:
        """Пошук потреби в покажчиках роз'ємів: найвужча тека → назви й теги → тека вище.
        Мало знайдено й слово давно не шукали — живий пошук у роз'ємі (за синонімами), результат — у покажчик.
        Повертає [(роз'єм, Asset, бали, чому)] з усіх роз'ємів, найкращі першими."""
        from .asset_index import AssetIndex
        from .taxonomy_data import KIND_ROOT
        t = self._term(s, kind, query, why, log)
        names = list(dict.fromkeys((t.names if t else []) + [query]))
        path = t.path if t else KIND_ROOT.get(kind, "model")
        term = t.uk if t else query.lower()
        folder = Path(s["index_dir"]) if s.get("index_dir") else None
        out = []
        report = []
        for lib in libs:
            idx = AssetIndex(getattr(lib, "id", "") or str(getattr(lib, "name", "lib")), folder)
            hits = idx.search(kind, path, names, term, limit=limit, query=query)
            fresh_live = 0
            strong = [h for h in hits if "назва" in h.why or "обирали" in h.why]
            if len(strong) < 3 and not idx.seeded_fresh(term, kind):
                words_ = list(dict.fromkeys([query] + (t.en[:3] if t else [])))
                for w in words_:
                    self._say(f"Пошук · «{w}» у {lib.name}")
                    try:
                        found = lib.search(w, kind, 24)
                    except Exception as exc:  # noqa: BLE001
                        if log is not None:
                            search_warn(log, lib, f"«{w}»", exc)
                        break
                    idx.add(found, kind)
                    fresh_live += len(found)
                    hits = idx.search(kind, path, names, term, limit=limit, query=query)
                    if sum(1 for h in hits if "назва" in h.why) >= 3:
                        break                              # досить схожих назвою — інші синоніми не питаємо
                idx.mark_seeded(term, kind, fresh_live)
            report.append(f"{lib.name} {len(hits)}" + (f" (живий пошук +{fresh_live})" if fresh_live else ""))
            if fresh_live and not hits and log is not None:
                log.append(("info", f"{lib.name}: знайшлося {fresh_live}, але жоден не схожий на «{query}» за назвою "
                                    "чи тегами — не підставляю"))
            out += [(lib, h.to_asset(), h.score, h.why) for h in hits]
        out.sort(key=lambda c: -c[2])
        if log is not None and libs:
            log.append(("info", f"Пошук «{query}» → {self._schema(s).folder_title(path)} [{', '.join(names[:5])}]: "
                                + "; ".join(report)))
        return out

    def _eye_check(self, s: dict, query: str, why: str, cands: list, log: list | None = None) -> list:
        """ШІ дивиться на мініатюри кращих кандидатів: чи це справді те, що шукали. Без зору — як є."""
        if not s.get("vision") or not cands:
            return cands
        from ..connectors.library import _get
        from .ai_client import ask_images
        root = Path(s["root"])
        tdir = root / "agent" / "thumbs"
        tdir.mkdir(parents=True, exist_ok=True)
        style = str((s.get("passport_values") or {}).get("visual_style") or "low poly, мультяшний")
        checked: list = []
        keep: list = []
        for _wave in range(2):                    # дві хвилі по 6: усіх забраковано — дивимось наступних
            shown, images = [], []
            for c in cands:
                if len(shown) >= 6:
                    break
                url = getattr(c[1], "thumb_url", "")
                if not url or c in checked:
                    continue
                try:
                    raw = _get(url, timeout=20, raw=True)
                    f = tdir / f"eye_{len(checked) + len(images) + 1}{_img_ext(raw)}"
                    f.write_bytes(raw)
                    images.append(str(f))
                    shown.append(c)
                except Exception:  # noqa: BLE001
                    continue
            if not images:
                break
            lines = [f"№{i}: «{c[1].name}» з {c[0].name}" for i, c in enumerate(shown, 1)]
            prompt = (f"Гравцеві потрібна модель: «{query}» — {why}. На яких картинках справді це (а не щось інше)? "
                      f"Стиль гри: {style}. Усі моделі гри мають бути в ОДНОМУ стилі: відкидай фотореалістичні "
                      "(скани людей, фото-текстури), якщо стиль не реалістичний; для казки чи старовини відкидай "
                      "сучасний одяг і речі (джинси, камуфляж, кросівки); відкидай цілі сцени чи набори, коли потрібен "
                      "один предмет; відкидай моделі без кольору (сірі заготовки).\n" + "\n".join(lines)
                      + '\nВідповідай ЛИШЕ JSON: {"так": [номери], "найкраща": номер або 0}')
            self._budget_guard(s)
            try:
                r = ask_images(s["provider"], s["model"], s["api_key"], "Ти художник ігор.", prompt, images,
                               max_tokens=200)
                self._spend(getattr(r, "input_tokens", 0), getattr(r, "output_tokens", 0))
                data = _json_from(r.text) if r.ok else None
            except Exception:  # noqa: BLE001
                data = None
            if not isinstance(data, dict):
                return cands if not checked else []      # зір не відповів — як є (у першій хвилі)
            yes = [int(n) for n in data.get("так") or data.get("yes") or []
                   if str(n).isdigit() and 1 <= int(n) <= len(shown)]
            best = data.get("найкраща") or data.get("best") or 0
            keep = [shown[n - 1] for n in yes]
            if isinstance(best, int) and 1 <= best <= len(shown) and shown[best - 1] in keep:
                keep.remove(shown[best - 1])
                keep.insert(0, shown[best - 1])
            checked += shown
            if log is not None:
                log.append(("info", f"«{query}»: на око пройшли {len(keep)} з {len(shown)}"
                                    + (f" — найкраща «{keep[0][1].name}»" if keep else " — жодна не схожа")))
            if keep:
                break
        if not checked:
            return cands
        if not keep:                               # усіх побачених забраковано — краще фігура, ніж чуже
            if log is not None:
                log.append(("warn", f"«{query}»: жодна з {len(checked)} моделей не схожа на око — не беру "
                                    "(буде фігура; можна вибрати самому в «Ресурси гри»)"))
            return []
        return keep + [c for c in cands if not getattr(c[1], "thumb_url", "")]   # без картинки — після перевірених

    # ---------------------------------------------------------------- пробний кадр світу
    def _refresh_files(self, s: dict) -> None:
        """Після заміни ресурсів — заново прочитати, що лежить у assets (як на початку кроку)."""
        root = Path(s["root"])
        a = root / "assets"
        s["assets"] = sorted(str(p.relative_to(root)).replace("\\", "/") for p in a.rglob("*")
                             if p.suffix.lower() in (".gltf", ".glb")
                             and not p.with_name(p.stem + "_opt.glb").exists()) if a.exists() else []
        if s.get("own_only"):
            s["assets"] = own_assets(root, s["assets"], s.get("design_text", ""))
        s["sounds"] = sorted(str(p.relative_to(root)).replace("\\", "/") for p in a.rglob("*")
                             if p.suffix.lower() in SOUND_EXT) if a.exists() else []
        s["textures"] = texture_files(root)
        s["texture_notes"] = texture_notes(root)
        s["sound_notes"] = sound_notes(root)
        s["sky_note"] = sky_notes(root)
        sky = a / "textures" / "sky"
        s["skies"] = sorted(p.relative_to(root).as_posix() for p in sky.rglob("*")
                            if p.suffix.lower() in (".hdr", ".exr")) if sky.exists() else []

    def _preview_wait(self, s: dict) -> StepResult | None:
        """Режими «вибираю я» / «лише головне»: перед будівництвом — кадр світу з фактичних файлів, на затвердження.
        Правки людини → агент шукає справжні ресурси → новий кадр, доки людина не підтвердить."""
        from . import world_preview as wp
        root = Path(s["root"])
        if resources.mode(root) == "agent" or not (wanted_models(s.get("design_text", ""))
                                                   or wanted_textures(s.get("design_text", ""))
                                                   or wanted_sky(s.get("design_text", ""))[0]):
            return None
        st = wp.load_state(root)
        if st.get("stamp") != wp.stamp(s):
            st = {"stamp": wp.stamp(s), "status": "new", "rounds": []}
        if st.get("status") == "approved":
            return None
        if st.get("status") == "pending" and st.get("rounds"):
            return StepResult("wait", [("human", "👁 Пробний кадр світу чекає на вас — «Відкрити кадр» на «Огляді»")])
        log: list[tuple[str, str]] = []
        tokens = (0, 0)
        if st.get("status") == "feedback" and st.get("feedback"):
            more, tokens = self._preview_feedback(s, st["feedback"])
            log += more
        self._say("Пробний кадр · завантажую вибрані ресурси")
        log += self._fetch_models(s) + self._fetch_textures(s) + self._fetch_sounds(s) + self._fetch_sky(s)
        self._refresh_files(s)
        n = len(st.get("rounds") or []) + 1
        rnd = self._preview_render(s, n)
        rnd["feedback"] = st.get("feedback", "") if st.get("status") == "feedback" else ""
        st.setdefault("rounds", []).append(rnd)
        st["status"] = "pending"
        st["feedback"] = ""
        wp.save_state(root, st)
        missing = [i for i in rnd["items"] if not i["ok"]]
        text = (f"👁 Пробний кадр світу №{n} готовий: {sum(1 for i in rnd['items'] if i['ok'])} ресурсів є"
                + (f", не завантажено {len(missing)} ({', '.join(i['name'] for i in missing[:4])})" if missing else "")
                + ". Подивіться й підтвердьте або напишіть, що змінити, — кнопка «Відкрити кадр» на «Огляді».")
        if not rnd["images"]:
            text += " (Знімок не вдався — " + (rnd.get("why") or "немає Godot") + "; список файлів — у вікні.)"
        return StepResult("wait", log + [("human", text)], tokens=tokens)

    def _preview_render(self, s: dict, n: int) -> dict:
        """Збирає пробну сцену в agent/preview/godot і просить Godot зняти її (очима героя й згори)."""
        from . import world_preview as wp
        root = Path(s["root"])
        pdir = root / wp.PREVIEW_DIR / "godot"
        wp.clean_assets(pdir)
        pdir.mkdir(parents=True, exist_ok=True)
        level, items = wp.compose(self, s, pdir)
        wp.write_project(pdir, s.get("title", "Гра"), level)
        hist = root / wp.HISTORY
        hist.mkdir(parents=True, exist_ok=True)
        base = hist / f"r{n}"
        images: list[str] = []
        why = ""
        exe = wp.godot_binary(s.get("godot_exe") or "")
        if exe and Path(exe).exists():
            self._say("Пробний кадр · Godot знімає світ")
            try:
                images = [p.relative_to(root).as_posix() for p in wp.shoot(exe, pdir, base)]
            except Exception as exc:  # noqa: BLE001
                why = str(exc)[:120]
            if not images and not why:
                why = "Godot не зміг зняти (немає відеокарти чи вікна)"
        else:
            why = "гра на Unity, а кадр знімає помічник Godot, якого немає" if s.get("engine") == "unity" else "роз'єм Godot не налаштовано"
        return {"n": n, "images": images, "items": items, "why": why, "time": time.strftime("%d.%m %H:%M")}

    def _preview_feedback(self, s: dict, text: str) -> tuple[list[tuple[str, str]], tuple[int, int]]:
        """Правки людини до кадру → нові слова пошуку для потреб → справжні ресурси з роз'ємів замість старих."""
        from ..connectors.library import license_ok
        root = Path(s["root"])
        needs = resources.needs(s.get("design_text", ""))
        have = {it["key"]: it for it in resources.game_items(root) if it.get("key")}
        lines = [f"- {n['key']} | {resources.KIND_TITLE.get(n['kind'], n['kind'])} | {n['why']} | шукали «{n['query']}»"
                 + (f" | зараз: {have[n['key']]['name']}" if n["key"] in have else " | зараз: не завантажено")
                 for n in needs]
        prompt = ("Людина подивилася на пробний кадр світу гри «" + s.get("title", "") + "» і пише, що змінити:\n«"
                  + text + "»\n\nРесурси гри (ключ | тип | для чого | пошук | що зараз):\n" + "\n".join(lines)
                  + "\n\nДля кожного ресурсу, який людина хоче змінити, дай нові слова для пошуку в бібліотеках "
                  "(англійською, 1–4 слова, конкретно: «birch tree», «dark grass», «sunset sky», «calm piano music»). "
                  "Не вигадуй змін, яких людина не просила. Відповідай ЛИШЕ JSON: "
                  '{"changes": [{"key": "ключ зі списку", "query": "нові слова"}], "note": "коротко, що зрозумів"}')
        ok, reply, tokens = self._ask(s, prompt)
        if not ok:
            return [("warn", f"Правки до кадру: ШІ недоступний ({reply[:120]}) — кадр без змін")], tokens
        try:
            data = _json_from(reply)
        except ValueError:
            return [("warn", "Правки до кадру: ШІ відповів не тим форматом — кадр без змін")], tokens
        log: list[tuple[str, str]] = []
        if str(data.get("note", "")).strip():
            log.append(("ai", "💬 Правки: " + str(data["note"])[:200]))
        by_key = {n["key"]: n for n in needs}
        for ch in data.get("changes") or []:
            key, query = str(ch.get("key", "")), str(ch.get("query", "")).strip()
            need = by_key.get(key)
            if not need or not query:
                continue
            kind = need["kind"]
            if kind == "model":
                libs, lk = s.get("model_libs") or [], "models"
            elif kind == "texture":
                libs, lk = s.get("texture_libs") or [], "textures"
            elif kind == "sky":
                libs, lk = [c for c in s.get("texture_libs") or [] if getattr(c, "id", "") == "polyhaven"], "hdris"
            else:
                libs, lk = s.get("sound_libs") or [], "sounds"
            pick = None
            if lk in ("models", "textures"):            # покажчики: тека → назви → живий пошук → на око
                cands = [c for c in self._find(s, lk, query, need["why"], libs, log)
                         if license_ok(c[1].license) and not (lk == "models" and getattr(c[1], "faces", 0) > (
                             MAX_FACES * 10 if s.get("blender") else MAX_FACES))]
                if lk == "models":
                    cands = self._eye_check(s, query, need["why"], cands, log)
                if cands:
                    pick = resources.asset_to_dict(cands[0][0].id, cands[0][1])
                libs = []
            for lib in libs:
                self._say(f"Правки · шукаю «{query}» у {lib.name}")
                try:
                    found = lib.search(query, lk, 8)
                except Exception as exc:  # noqa: BLE001
                    search_warn(log, lib, f"«{query}»", exc)
                    continue
                found = [a for a in found if license_ok(a.license) and (kind != "model" or name_matches(query, a))
                         and not (kind == "model" and getattr(a, "faces", 0) > (MAX_FACES * 10 if s.get("blender")
                                                                                else MAX_FACES))]
                if found:
                    pick = resources.asset_to_dict(lib.id, found[0])
                    break
            if not pick:
                log.append(("info", f"Правки: для «{need['why']}» за словами «{query}» нічого не знайшлося — лишаю як є"))
                continue
            old = have.get(key)
            if old:
                resources.remove(root, old)                # старий файл — в agent/removed (можна повернути)
            resources.choose(root, {key: pick})
            log.append(("ok", f"Правки: {need['why']} — «{pick.get('name', '')}» з {pick.get('lib', '')}"
                              + (f" замість «{old['name']}»" if old else "")))
        self._refresh_files(s)
        return log, tokens

    # ---------------------------------------------------------------- вибір людини
    def _picked(self, s: dict, key: str, libs: list) -> list:
        """Ресурс, який для цієї потреби вибрала людина: [(бібліотека, [ресурс])] — пробуємо першим."""
        ch = resources.chosen(Path(s["root"]), key)
        if not ch or ch.get("applied"):
            return []
        if ch.get("lib") == resources.LOCAL:
            return [(resources.LocalFiles(), [resources.dict_to_asset(ch)])]
        lib = next((c for c in libs if getattr(c, "id", "") == ch.get("lib")), None)
        return [(lib, [resources.dict_to_asset(ch)])] if lib is not None else []

    def _pending_pick(self, s: dict, key: str) -> bool:
        ch = resources.chosen(Path(s["root"]), key)
        return bool(ch and not ch.get("applied"))

    def _mark_applied(self, s: dict, key: str, rel: str) -> None:
        root = Path(s["root"])
        data = resources.load(root)
        ch = data["choices"].get(key)
        if isinstance(ch, dict):
            ch["applied"] = rel
            resources.save(root, data)
            kind = {"models": "models", "textures": "textures"}.get(ch.get("kind", ""))
            if kind and ch.get("lib") and ch.get("lib") != resources.LOCAL:
                try:                                # покажчик роз'єму вчиться: для цієї потреби обрали саме це
                    from .asset_index import AssetIndex
                    query = key.split(":", 1)[1] if ":" in key else key
                    t = self._schema(s).resolve(query, "", kind)
                    AssetIndex(ch["lib"], Path(s["index_dir"]) if s.get("index_dir") else None).remember_pick(
                        t.uk if t else query.lower(), str(ch.get("id")), kind)
                except Exception:  # noqa: BLE001
                    pass

    def _fetch_models(self, s: dict) -> list[tuple[str, str]]:
        """Шукає й завантажує моделі, яких бракує, у підключених бібліотеках. Оновлює s["assets"]."""
        libs = s.get("model_libs") or []
        want = wanted_models(s.get("design_text", ""))
        log: list[tuple[str, str]] = []
        if not want:
            return log
        root = Path(s["root"])
        got = 0
        for query, why in want:
            key = f"model:{query}"
            if resources.skipped(root, key):
                continue
            if have_model(s["assets"], query) and not self._pending_pick(s, key):
                continue
            if got >= MAX_FETCH:
                break
            if self._from_characteristics(s, query, why, log):
                got += 1
                continue
            if not self._pending_pick(s, key) and self._workshop_exe(s):
                from . import workshop
                if workshop.suits(query, self._schema(s)) and s.setdefault("_ws_made", 0) < workshop.MAX_WORKSHOP:
                    rel = self._from_workshop(s, query, why, log)
                    if rel:
                        got += 1
                        continue
            if not libs and not s.get("model_makers") and not self._pending_pick(s, key):
                if animal_kind(query):
                    log.append(("info", f"Модель «{query}» ({why}): бібліотеки моделей не підключено — гра намалює тварину сама"))
                continue
            done = False
            from ..connectors.library import license_ok
            limit_faces = MAX_FACES * 10 if s.get("blender") else MAX_FACES    # важку Blender спростить
            picked = self._picked(s, key, libs)
            if picked:                             # вибір людини (чи правки до кадру) — саме його
                attempts = [(lib, a, True) for lib, pre in picked for a in pre]
            else:                                  # покажчики роз'ємів: тека → назви → живий пошук → «на око»
                cands = self._find(s, "models", query, why, libs, log)
                usable = [c for c in cands if license_ok(c[1].license) and not (getattr(c[1], "faces", 0) > limit_faces)]
                if cands and not usable:
                    log.append(("info", f"Для «{query}» знайдено лише моделі з ліцензією «тільки некомерційно / без "
                                        "змін» або надто важкі — пропускаю"))
                usable = self._eye_check(s, query, why, usable, log)
                attempts = [(lib, a, False) for lib, a, _sc, _w in usable[:4]]
            tries = 0
            for lib, asset, pre in attempts:
                if tries >= 3:
                    break
                tries += 1
                self._say(f"Будівництво · {'беру вибрану' if pre else 'завантажую'} модель «{query}» з {lib.name}")
                try:
                    files = lib.download(asset, root)
                except Exception as exc:  # noqa: BLE001
                    log.append(("warn", f"{lib.name}: «{asset.name}» не завантажилась ({exc})"))
                    if "404" in str(exc):
                        from .asset_index import AssetIndex
                        AssetIndex(lib.id).forget(asset.id, "models")
                    continue
                main = next((f for f in files if Path(f).suffix.lower() in (".glb", ".gltf")), None)
                if not main and s.get("blender") and any(Path(f).suffix.lower() in (".fbx", ".obj") for f in files):
                    conv = self._blender_pass(s, log)          # FBX/OBJ → .glb, щоб гра могла прочитати
                    src = next(Path(f) for f in files if Path(f).suffix.lower() in (".fbx", ".obj"))
                    main = next((c for c in conv if Path(c).stem == src.stem), None)
                if main and not pre:
                    from .model_check import gaps
                    lack = gaps(Path(main))
                    if lack:                    # модель без частини текстур — у грі були б білі плями
                        log.append(("warn", f"{lib.name}: «{asset.name}» неповна (бракує: {', '.join(lack[:3])}) — "
                                            "беру іншу"))
                        shutil.rmtree(Path(main).parent, ignore_errors=True)
                        continue
                if main:
                    rel = Path(main).resolve().relative_to(root.resolve()).as_posix()
                    if rel not in s["assets"]:
                        s["assets"].append(rel)
                    if pre:
                        self._mark_applied(s, key, rel)
                    try:
                        mnotes = json.loads((root / MODEL_NOTES).read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        mnotes = {}
                    mnotes[Path(rel).parent.name] = {"query": query, "why": why, "source": lib.name,
                                                     "name": asset.name}
                    (root / MODEL_NOTES).parent.mkdir(parents=True, exist_ok=True)
                    (root / MODEL_NOTES).write_text(json.dumps(mnotes, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
                    log.append(("ok", f"Модель «{query}» ({why}) — «{asset.name}» з {lib.name}, автор "
                                      f"{asset.author or 'невідомий'}, {asset.license or 'ліцензія у титрах'}"))
                    got += 1
                    done = True
                    break
            makers = s.get("model_makers") or []
            if not done and makers and s.setdefault("_generated", 0) < MAX_GENERATE:
                maker = makers[0]
                self._say(f"Будівництво · генерую модель «{query}» у {maker.name}")
                try:
                    files = maker.generate(f"{query}, {why}, stylized low poly game asset, single object", root)
                    main = next((f for f in files if Path(f).suffix.lower() in (".glb", ".gltf")), None)
                    if main:
                        rel = Path(main).resolve().relative_to(root.resolve()).as_posix()
                        s["assets"].append(rel)
                        s["_generated"] += 1
                        got += 1
                        done = True
                        log.append(("ok", f"Модель «{query}» ({why}) згенеровано в {maker.name} — витрачено кредити "
                                          f"сервісу ({s['_generated']} з {MAX_GENERATE} за це будівництво)"))
                except Exception as exc:  # noqa: BLE001
                    log.append(("warn", f"{maker.name}: модель «{query}» не згенерувалась ({exc})"))
            if not done:
                log.append(("info", f"Модель «{query}» не знайдено в бібліотеках"
                                    + (" — гра намалює тварину сама" if animal_kind(query) else " — будуть прості фігури")
                                    + ". Можна дати свій файл чи згенерувати: «Гра → 🎨 Ресурси гри»"))
        if got and s.get("blender"):
            self._blender_pass(s, log)          # надто важкі моделі — спростити, щоб гра йшла плавно
        s["assets"].sort()
        return log

    def _workshop_exe(self, s: dict) -> str:
        """Blender для Майстерні: роз'єм увімкнено, програму знайдено й Майстерню не вимкнено в його налаштуваннях."""
        b = s.get("blender")
        if not b or not hasattr(b, "find"):
            return ""
        flag = str(b.value("workshop") if hasattr(b, "value") else "так").strip().lower()
        if flag in ("ні", "no", "0", "false", "вимк"):
            return ""
        try:
            return b.find()
        except Exception:  # noqa: BLE001
            return ""

    def _note_model(self, s: dict, rel: str, query: str, why: str, source: str, name: str) -> None:
        root = Path(s["root"])
        if rel not in s["assets"]:
            s["assets"].append(rel)
        try:
            mnotes = json.loads((root / MODEL_NOTES).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            mnotes = {}
        mnotes[Path(rel).parent.name] = {"query": query, "why": why, "source": source, "name": name}
        (root / MODEL_NOTES).parent.mkdir(parents=True, exist_ok=True)
        (root / MODEL_NOTES).write_text(json.dumps(mnotes, ensure_ascii=False, indent=1), encoding="utf-8")

    def _from_characteristics(self, s: dict, query: str, why: str, log: list) -> str:
        """Модель, яку розробник уже затвердив у «Характеристиці гри» (Майстерня зробила її за ескізом)."""
        from . import bible
        root = Path(s["root"])
        hit = bible.find_entry(bible.load(root), query)
        if not hit:
            return ""
        _sec, e = hit
        rel = e.get("model") or ""
        if rel and (root / rel).is_file():
            self._note_model(s, rel, query, why, "Характеристика гри", e.get("name", query))
            log.append(("ok", f"Модель «{e.get('name', query)}» — затверджена в характеристиці гри (за ескізом)"))
            return rel
        return ""

    def _from_workshop(self, s: dict, query: str, why: str, log: list) -> str:
        """Модель світу з Майстерні: спершу бібліотека Haviton (зроблене раніше), інакше агент будує в Blender."""
        from . import workshop
        root = Path(s["root"])
        style = str((s.get("passport_values") or {}).get("visual_style") or "")
        try:
            item = workshop.find_in_library(query)
            if item:
                rel = workshop.to_game(item, root)
                self._note_model(s, rel, query, why, workshop.CREDIT, Path(rel).stem)
                log.append(("ok", f"Модель «{query}» ({why}) — з бібліотеки Майстерні (зроблена раніше)"))
                return rel
            prov, model, key = s.get("provider", ""), s.get("model", ""), s.get("api_key", "")
            eco = s.get("model_eco") or model      # рутинне будування — економною моделлю
            if str(prov).startswith("Тест"):
                return ""                          # тестовий режим без ШІ — скриптів не пише
            if eco != model:
                self._say(f"Будівництво · Майстерня «{query}» — економна модель ({eco})")
            cur = [eco]                            # якщо економна не впорається — далі одразу сильна

            def ask_fn(system, messages):
                self._budget_guard(s)
                r = ask(prov, cur[0], key, system, messages, max_tokens=4000, timeout=300)
                self._spend(getattr(r, "input_tokens", 0), getattr(r, "output_tokens", 0))
                if not r.ok and cur[0] != model:   # економна не впоралася — доробляє сильна (і далі теж)
                    self._say("Будівництво · економна модель не впоралася — беру сильну")
                    cur[0] = model
                    r = ask(prov, model, key, system, messages, max_tokens=4000, timeout=300)
                    self._spend(getattr(r, "input_tokens", 0), getattr(r, "output_tokens", 0))
                if not r.ok:
                    raise RuntimeError(r.text)
                return r.text

            see_fn = None
            if s.get("vision"):
                def see_fn(prompt, images):
                    self._budget_guard(s)
                    r = ask_images(prov, model, key, "Ти художник ігор.", prompt, images, max_tokens=300)
                    self._spend(getattr(r, "input_tokens", 0), getattr(r, "output_tokens", 0))
                    return r.text if r.ok else ""
            self._say(f"Будівництво · Майстерня Blender робить «{query}»")
            alive = workshop.living_kind(query, self._schema(s), why)
            from . import bible
            hit = bible.find_entry(bible.load(root), query)
            ref_svg, ref_png = "", ""
            if hit:                              # опис і ескіз з «Характеристики» — головне джерело
                sec, e = hit
                why = bible.workshop_why(e)
                ref_svg = bible.sketch(e)
                ref_png = bible.sketch_png(root, e)
                if sec == "characters":
                    alive = e.get("alive") or alive
            res = workshop.build(ask_fn, self._workshop_exe(s), query, why, root / "agent" / "workshop", style,
                                 see=see_fn, say=self._say, alive=alive, sketch_svg=ref_svg, sketch_png=ref_png)
        except BudgetStop:
            raise
        except Exception as exc:  # noqa: BLE001
            log.append(("warn", f"Майстерня: «{query}» не вийшла ({str(exc)[:160]}) — шукаю в бібліотеках"))
            return ""
        if not res.ok:
            log.append(("warn", f"Майстерня: «{query}» не вийшла ({'; '.join(res.notes)[:160]}) — шукаю в бібліотеках"))
            return ""
        workshop.save_to_library(res, query, why, style)
        rel = workshop.to_game(res, root)
        s["_ws_made"] = s.get("_ws_made", 0) + 1
        self._note_model(s, rel, query, why, workshop.CREDIT, res.name)
        extra = f"; око агента: {res.notes[-1]}" if res.notes else ""
        log.append(("ok", f"Модель «{query}» ({why}) — зроблено в Майстерні Blender за {res.seconds:.0f} с"
                          + (f" — жива ({alive}): скелет і рухи" if alive else "") + ", "
                          f"{res.triangles} трикутників, розмір {' × '.join(str(v) for v in res.size_m)} м{extra}"))
        return rel

    def _blender_pass(self, s: dict, log: list) -> list[Path]:
        """Blender: FBX/OBJ → .glb і спрощення важких моделей. Спрощена модель (_opt) заміняє оригінал у грі."""
        blender = s.get("blender")
        root = Path(s["root"])
        if not blender or not blender.candidates(root):
            return []
        self._say("Будівництво · Blender готує моделі")
        try:
            done = blender.process(root, progress=self._say)
        except Exception as exc:  # noqa: BLE001
            log.append(("warn", f"Blender: {exc}"))
            return []
        for dst in done:
            rel = Path(dst).resolve().relative_to(root.resolve()).as_posix()
            if Path(dst).stem.endswith("_opt"):
                base = Path(dst).stem[:-4]
                s["assets"] = [rel if Path(a).parent == Path(rel).parent and Path(a).stem == base else a
                               for a in s["assets"]]
                log.append(("ok", f"Blender спростив модель «{base}», щоб гра не гальмувала"))
            else:
                log.append(("ok", f"Blender перевів «{Path(dst).stem}» у формат гри (.glb)"))
            if rel not in s["assets"] and not Path(dst).stem.endswith("_opt"):
                s["assets"].append(rel)
        return [Path(d) for d in done]

    def _fetch_sounds(self, s: dict) -> list[tuple[str, str]]:
        """Шукає й завантажує музику й звуки з «## Звук і музика». Оновлює s["sounds"] і s["sound_notes"]."""
        want = wanted_sounds(s.get("design_text", ""))
        log: list[tuple[str, str]] = []
        if not want:
            return log
        libs = s.get("sound_libs") or []
        makers = s.get("sound_makers") or []
        root = Path(s["root"])
        notes = s.setdefault("sound_notes", {})
        if not libs and not makers and not any(self._pending_pick(s, f"sound:{e}") for e, _q, _w in want):
            log.append(("info", "Звуки й музика: Freesound і Openverse вимкнені — гра синтезує їх сама"))
            return log
        from ..connectors.library import license_ok

        def refresh() -> list[str]:
            s["sounds"] = sorted(str(p.relative_to(root)).replace("\\", "/") for p in (root / "assets").rglob("*")
                                 if p.suffix.lower() in SOUND_EXT) if (root / "assets").exists() else []
            return s["sounds"]

        got = generated = 0
        for ev, query, why in want:
            key = f"sound:{ev}"
            if resources.skipped(root, key):
                continue
            have = notes.get(ev) if isinstance(notes.get(ev), dict) else None
            if have and have.get("file") in s.get("sounds", []) and have.get("query") == query \
                    and not self._pending_pick(s, key):
                continue
            if got >= MAX_SOUND_FETCH:
                break
            lo, hi = SOUND_TIME.get(ev, (0.05, 4))
            order = sorted(libs, key=lambda c: 0 if (c.id == "openverse") == (ev == "music") else 1)
            done = False
            tries = [(lib, query, pre) for lib, pre in self._picked(s, key, libs)] + \
                [(lib, q, None) for q in search_variants(query, ev == "music") for lib in order]
            for lib, q, pre in tries:
                if done:
                    break
                self._say(f"Будівництво · {'беру вибрану' if pre else 'шукаю'} {'музику' if ev == 'music' else 'звук'} "
                          f"«{q}» у {lib.name}")
                try:
                    found = pre if pre is not None else (
                        lib.search(q, "sounds", 15, duration=(lo, hi)) if lib.id == "freesound"
                        else lib.search(q, "sounds", 15))
                except Exception as exc:  # noqa: BLE001
                    search_warn(log, lib, f"«{q}»", exc)
                    continue
                usable = [a for a in found if license_ok(a.license)
                          and (pre is not None or not getattr(a, "seconds", 0) or lo <= a.seconds <= hi)]
                for asset in usable[:2]:
                    try:
                        files = lib.download(asset, root)
                    except Exception as exc:  # noqa: BLE001
                        log.append(("warn", f"{lib.name}: «{asset.name}» не завантажився ({exc})"))
                        continue
                    f = next((Path(x) for x in files if Path(x).suffix.lower() in SOUND_EXT), None)
                    if not f or not f.is_file():
                        continue
                    if lib.id != resources.LOCAL and f.stat().st_size > (MUSIC_MAX_BYTES if ev == "music" else 2_000_000):
                        f.unlink(missing_ok=True)          # завеликий для гри на планшеті — беремо інший
                        continue
                    refresh()
                    rel = f.resolve().relative_to(root.resolve()).as_posix()
                    if rel not in s["sounds"]:
                        continue
                    notes[ev] = {"file": rel, "query": query, "why": why, "source": lib.name, "name": asset.name,
                                 "author": asset.author, "license": asset.license}
                    if pre is not None:
                        self._mark_applied(s, key, rel)
                    log.append(("ok", f"{'Музика' if ev == 'music' else 'Звук «' + ev + '»'} ({why or query}) — "
                                      f"«{asset.name}» з {lib.name}, {asset.license or 'ліцензія у титрах'}"))
                    got += 1
                    done = True
                    break
            if not done and ev != "music" and makers and generated < MAX_SOUND_GENERATE:
                maker = makers[0]
                self._say(f"Будівництво · генерую звук «{query}» у {maker.name}")
                try:
                    files = maker.generate(query, root, duration=min(hi, 3.0))
                    f = Path(files[0]) if files else None
                    if f and f.is_file():
                        refresh()
                        notes[ev] = {"file": f.resolve().relative_to(root.resolve()).as_posix(), "query": query,
                                     "why": why, "source": maker.name, "name": query}
                        generated += 1
                        got += 1
                        done = True
                        log.append(("ok", f"Звук «{ev}» ({why or query}) згенеровано в {maker.name} — витрачено "
                                          f"кредити сервісу ({generated} з {MAX_SOUND_GENERATE} за це будівництво)"))
                except Exception as exc:  # noqa: BLE001
                    log.append(("warn", f"{maker.name}: звук «{query}» не згенерувався ({exc})"))
            if not done:
                log.append(("info", f"{'Музику' if ev == 'music' else 'Звук «' + ev + '»'} «{query}» не знайдено — "
                                    "гра синтезує сама"))
        if got:
            path = root / SOUND_NOTES
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(notes, ensure_ascii=False, indent=1), encoding="utf-8")
        return log

    def _fetch_sky(self, s: dict) -> list[tuple[str, str]]:
        """Небо з «## Небо»: панорама HDRI з Poly Haven (у assets/textures/sky). Оновлює s["skies"]."""
        query, why = wanted_sky(s.get("design_text", ""))
        if not query:
            return []
        root = Path(s["root"])
        if resources.skipped(root, "sky"):
            return []
        note = s.get("sky_note") or {}
        if note.get("query") == query and any(Path(x).parent.name == note.get("folder") for x in s.get("skies", [])) \
                and not self._pending_pick(s, "sky"):
            return []
        lib = next((c for c in s.get("texture_libs") or [] if getattr(c, "id", "") == "polyhaven"), None)
        picked = self._picked(s, "sky", [lib] if lib is not None else [])
        if picked and picked[0][0].id == resources.LOCAL:
            lib = picked[0][0]
        if lib is None:
            return [("info", "Небо: Poly Haven вимкнено — небо буде вбудоване")]
        self._say(f"Будівництво · {'беру вибране' if picked else 'шукаю'} небо «{query}» у {lib.name}")
        try:
            words = query.split()
            if picked:
                found = picked[0][1]
            else:
                pool, seen = [], set()
                for q in [query] + ([words[-1]] if len(words) > 1 else []) + [words[0]]:
                    for a in lib.search(q, "hdris", 12):
                        if a.id not in seen:
                            seen.add(a.id)
                            pool.append(a)
                found = [a for a in pool if sky_fits(a, query)]
                if not found:                  # за словами нічого придатного — небо тієї ж пори дня з природи
                    found = [a for a in lib.search("", "hdris", 5000) if sky_fits(a, query, strict=True)]
                found.sort(key=lambda a: -sky_rank(a, query))
        except Exception as exc:  # noqa: BLE001
            return [("warn", f"{lib.name}: пошук неба «{query}» не вдався ({exc})")]
        for asset in found[:2]:
            try:
                files = lib.download(asset, root)
            except Exception as exc:  # noqa: BLE001
                return [("warn", f"{lib.name}: небо «{asset.name}» не завантажилось ({exc})")]
            hdr = next((Path(f) for f in files if Path(f).suffix.lower() in (".hdr", ".exr")), None)
            if not hdr:
                continue
            s["skies"] = sorted(p.relative_to(root).as_posix() for p in (root / "assets" / "textures" / "sky").rglob("*")
                                if p.suffix.lower() in (".hdr", ".exr"))
            s["sky_note"] = {"query": query, "why": why, "folder": hdr.parent.name, "name": asset.name,
                             "author": asset.author, "license": asset.license}
            path = root / SKY_NOTES
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(s["sky_note"], ensure_ascii=False, indent=1), encoding="utf-8")
            if picked:
                self._mark_applied(s, "sky", hdr.parent.name)
            return [("ok", f"Небо «{query}» ({why or query}) — «{asset.name}» з {lib.name}, CC0")]
        return [("info", f"Небо «{query}» не знайдено — буде вбудоване")]

    def _auto_sounds(self, s: dict, godot_dir: Path, lvl: dict, sounds: dict) -> None:
        """Підключає знайдені звуки й музику там, де ШІ не назвав свої (музика-настрій → справжня музика)."""
        notes = s.get("sound_notes") or {}
        for ev, info in notes.items():
            if not isinstance(info, dict) or info.get("file") not in s.get("sounds", []):
                continue
            ref = self._sound_ref(s, godot_dir, Path(str(info["file"])).stem)
            if not ref:
                continue
            if ev == "music":
                if not str(lvl.get("music", "")).startswith("res://"):
                    lvl["music"] = ref
            elif ev in SFX and ev not in sounds:
                sounds[ev] = ref

    def _fetch_textures(self, s: dict) -> list[tuple[str, str]]:
        """Шукає й завантажує текстури з «## Текстури» (ambientCG, Poly Haven). Оновлює s["textures"]."""
        libs = s.get("texture_libs") or []
        want = wanted_textures(s.get("design_text", ""))
        log: list[tuple[str, str]] = []
        if not want:
            return log
        root = Path(s["root"])
        notes = s.setdefault("texture_notes", {})
        makers = s.get("texture_makers") or []
        if not libs and not makers and not any(self._pending_pick(s, f"texture:{q}") for q, _w in want):
            log.append(("info", "Текстури: бібліотеки ambientCG і Poly Haven вимкнені — поверхні будуть одноколірні"))
            return log
        generated = 0
        from ..connectors.library import license_ok
        got = 0
        for query, why in want:
            key = f"texture:{query}"
            if resources.skipped(root, key):
                continue
            if have_texture(s.get("textures", []), notes, query) and not self._pending_pick(s, key):
                continue
            if got >= MAX_TEX_FETCH:
                break
            done = False
            picked = self._picked(s, key, libs)
            plan = picked or [(lib, [a]) for lib, a, _sc, _w in self._find(s, "textures", query, why, libs, log)[:3]]
            for lib, pre_list in plan:
                pre = pre_list if picked else None
                self._say(f"Будівництво · {'беру вибрану' if pre else 'завантажую'} текстуру «{query}» з {lib.name}")
                found = [a for a in pre_list if license_ok(a.license)]
                for asset in found[:2]:
                    try:
                        lib.download(asset, root)
                    except Exception as exc:  # noqa: BLE001
                        log.append(("warn", f"{lib.name}: текстура «{asset.name}» не завантажилась ({exc})"))
                        continue
                    before = set(s.get("textures", []))
                    s["textures"] = texture_files(root)
                    new = [x for x in s["textures"] if x not in before]
                    if not new:
                        continue
                    folder = tex_folder(new[0])
                    for f_old, info in list(notes.items()):      # вибір людини заміняє попередню текстуру
                        if pre is not None and info.get("query") == query:
                            notes.pop(f_old, None)
                    notes[folder] = {"query": query, "why": why, "source": lib.name, "name": asset.name}
                    if pre is not None:
                        self._mark_applied(s, key, new[0])
                    log.append(("ok", f"Текстура «{query}» ({why}) — «{asset.name}» з {lib.name}, CC0"))
                    got += 1
                    done = True
                    break
                if done:
                    break
            if not done and makers and generated < MAX_TEX_GENERATE:
                maker = makers[0]
                self._say(f"Будівництво · генерую текстуру «{query}» у {maker.name}")
                before = set(s.get("textures", []))
                try:
                    maker.generate(f"{query}, {why}, seamless tileable texture, flat top-down view, game asset",
                                   root, texture=True)
                    s["textures"] = texture_files(root)
                    new = [x for x in s["textures"] if x not in before]
                    if new:
                        folder = tex_folder(new[0])
                        notes[folder] = {"query": query, "why": why, "source": maker.name, "name": query}
                        generated += 1
                        got += 1
                        done = True
                        log.append(("ok", f"Текстуру «{query}» ({why}) згенеровано в {maker.name} — витрачено кредити "
                                          f"сервісу ({generated} з {MAX_TEX_GENERATE} за це будівництво)"))
                except Exception as exc:  # noqa: BLE001
                    log.append(("warn", f"{maker.name}: текстура «{query}» не згенерувалась ({exc})"))
            if not done:
                log.append(("info", f"Текстуру «{query}» не знайдено — ця поверхня буде одноколірною"))
        if got:
            path = root / TEXTURE_NOTES
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(notes, ensure_ascii=False, indent=1), encoding="utf-8")
        return log

    def _book(self, s: dict) -> str:
        """Усе, що дала людина: повний текст твору й додані джерела."""
        from . import story
        try:
            return story.collect_text(s.get("source_texts") or []) or str(s.get("story_md") or "")
        except OSError:
            return str(s.get("story_md") or "")

    def _senses(self, s: dict):
        """Чим агент дізнається про світ: спитати, подивитися на картинки, пошукати в мережі. Плюс лічильник токенів."""
        from . import sculptor
        used = [0, 0]

        def order(text: str) -> tuple[bool, str]:
            ok, reply, (a, b) = self._ask(s, text, sculptor.LIMIT)
            used[0], used[1] = used[0] + a, used[1] + b
            return ok, reply

        def look(text: str, shots: list) -> tuple[bool, str]:
            from .ai_client import ask_images
            self._budget_guard(s)
            with self._busy("ai_model"):
                r = ask_images(s["provider"], s["model"], s["api_key"], "Ти — вимогливий художник ігор. Пиши українською.",
                               text, shots, max_tokens=sculptor.LIMIT)
            used[0], used[1] = used[0] + r.input_tokens, used[1] + r.output_tokens
            return r.ok, r.text

        def web(text: str) -> tuple[bool, str]:
            from . import claude_cli
            with self._busy("ai_model"):
                ok, reply, a, b = claude_cli.search(s["model"], text)
            used[0], used[1] = used[0] + a, used[1] + b
            return ok, reply
        return order, look if s.get("vision") else None, web if str(s.get("provider", "")).startswith("Claude (моя") else None, used

    def _art_direct(self, s: dict, lvl: dict, desc: str, number: int, earlier: list[dict]) -> tuple[str, tuple[int, int]]:
        """Художник світу: агент вибирає прийоми рушія (світло, хвилі, серпанок, яри…) за твором. Невдача — типова палітра світу."""
        from . import look as _look
        from . import lore, palette
        root = Path(s["root"])
        _look.settle(lvl, "\n".join([str(s.get("title", "")), desc, str(s.get("design_text", ""))]))
        allowed = palette.allowed_for(root)           # галочки у «Налаштуваннях агента»
        hand = palette.human_choice(root, number)
        if hand:                                     # людина вже налаштувала цей рівень — її слово останнє
            palette.choose(lvl["look"], palette.clean(hand, lvl["look"]["world"]), allowed)
            lvl["look"]["fx_human"] = 1
            return "ваша", (0, 0)
        order, _l, _w, used = self._senses(s)
        self._say(f"Будівництво · рівень {number}: художник добирає світло, воду й повітря")
        place = str(sculptor_facts(root, lore.WORLD).get(f"розділ {s.get('chapter', 1)}", {}).get("text", "")
                    or next((v.get("text", "") for k, v in reversed(sculptor_facts(root, lore.WORLD).items())
                             if str(k).startswith(f"розділ {s.get('chapter', 1)} ·") and isinstance(v, dict)), ""))
        seen = [palette.say(x["look"]) for x in earlier if isinstance(x.get("look"), dict) and x["look"].get("fx")]
        told = palette.direct(lvl, str(s.get("title", "")), desc, order, place, [t for t in seen if t], str(s.get("feedback", "") or ""), allowed)
        return told, (used[0], used[1])

    def _sculpt_missing(self, s: dict, lvl: dict, desc: str) -> tuple[dict, tuple[int, int]]:
        """Скульптор: усе назване, чого немає серед готових фігур, агент ліпить сам (sculptor.py): партіями, з повторною
        спробою, і сам дивиться на знімок. Готові рецепти лишаються в design/sculpt.json."""
        import copy

        from . import casting, lore, sculptor
        root = Path(s["root"])
        own = casting.own_recipes(root)
        probe = copy.deepcopy(lvl)                    # пробне розпізнавання: що лишиться коробкою?
        casting.recast(probe, casting.manual_ids(root), None, root / "godot", s.get("title", "") + "\n" + desc, own)
        need = [m for m in casting.missing(probe) + casting.simple(probe) + casting.strangers(probe) if not own.get(m["key"])]
        facts = sculptor.load(root, lore.FACTS)
        need = [m for m in need if not (m.get("maybe") and facts.get(m["key"], {}).get("human"))]
        if not need:
            return own, (0, 0)
        order, look, web, used = self._senses(s)
        need = lore.study(root, str(s.get("title", "")), need, order, self._book(s), web, bool(s.get("lookup")),
                          lambda t: self._say("Будівництво · " + t))
        if not need:
            return own, (used[0], used[1])
        s.setdefault("_sources", []).extend(f"{m['name']} — {m['source']}" for m in need if m.get("source") not in ("", "знає сам", "твір", None))
        sculptor.godot_exe = str(s.get("godot_exe") or "")
        _own, good, bad = sculptor.make(root, str(s.get("title", "")), desc, need, order, look if s.get("vision") else None,
                                        lambda t: self._say("Будівництво · " + t))
        if good:
            s.setdefault("_sculpted", []).extend(good)
        if bad:
            s.setdefault("_unsculpted", []).extend(bad)
        return casting.own_recipes(root), (used[0], used[1])

    def _gate_stamp(self, s: dict) -> str:
        """Мітка зупинок: та сама, доки будуємо цей розділ на цьому колі (переживає перерви й відновлення)."""
        return f"{s.get('design_file', '')}|розділ {s.get('chapter', 1)}|коло {s.get('lap', 1)}"

    def _stage_msg(self, kind: str) -> tuple[str, str]:
        if kind == "characters":
            return ("human", "👤 Персонажі: перегляньте й поправте моделі — «Відкрити персонажів» на «Огляді»")
        return ("human", "🗺 Карта: перевірте й поправте розміщення об'єктів — «Відкрити карту» на «Огляді»")

    def _stage_scene(self, s: dict) -> tuple[list[dict], list[str]]:
        """Збережена сцена для вікна зупинки: команди показу першого рівня + наявні скрипти."""
        from ..bridge.level_view import load_levels, view_commands
        godot_dir = Path(s["root"]) / "godot"
        levels = load_levels(godot_dir)
        cmds = view_commands(levels[0], godot_dir) if levels else [{"cmd": "clear"}]
        scripts = sorted(p.relative_to(godot_dir).as_posix() for p in (godot_dir / "scripts").glob("*.gd")) \
            if (godot_dir / "scripts").exists() else []
        return cmds, scripts

    def _build(self, s: dict) -> StepResult:
        from . import stage_gate
        root = Path(s["root"])
        gstamp = self._gate_stamp(s)
        gst = stage_gate.state(root)
        if gst.get("open") and gst.get("stamp") == gstamp:   # зупинки відкрито — не перебудовуємо, лише чекаємо/завершуємо
            kind = stage_gate.pending_kind(root, gstamp)
            cmds, scripts = self._stage_scene(s)
            if kind:
                return StepResult("wait", [self._stage_msg(kind)], godot=cmds, scripts=scripts)
            stage_gate.close(root)
            return StepResult("next", [("ok", "Перегляд персонажів і карти завершено — переходжу до «Перевірки»")],
                              godot=cmds, scripts=scripts)
        waiting = self._resources_wait(s)        # людина хоче вибрати ресурси сама — спершу вітрина
        if waiting is not None:
            return waiting
        waiting = self._preview_wait(s)          # потім — пробний кадр світу з цих самих файлів, на затвердження
        if waiting is not None:
            return waiting
        godot_dir = root / "godot"
        from ..bridge.godot_files import ensure_viewer
        from ..bridge.level_view import load_levels, view_commands
        ensure_viewer(godot_dir, s["title"])
        plan = level_plan(s["design_text"], "" if int(s.get("chapter", 1)) > 1 else s.get("story_md", ""))
        from .story import scale_plan
        per = scale_plan((s.get("passport_values") or {}).get("scale", ""))[1]
        if per and len(plan) > per:                   # «Масштаб: 1 рівень» — будуємо рівно стільки, скільки задано
            self._say(f"Будівництво · за паспортом «Масштаб» — {per} рівень(і) у розділі (у дизайні було {len(plan)})")
            plan = plan[:per]
        chapter = int(s.get("chapter", 1))
        from . import bible as _bb, places
        spots = places.places(_bb.scenes_of(_bb.load(root), chapter), per)   # дім і надвір — різні рівні, але не понад паспорт
        split = len(spots) > 1
        if split:
            plan = [places.describe(*sp) for sp in spots]
            self._say(f"Будівництво · за сценарієм — {len(plan)} окремі місця (у домі й надворі)")
        parts = spots if split else places.share(spots, len(plan))   # які сцени має кожен рівень
        if parts and not split:
            plan = [places.describe(*p) for p in parts]
        everything = load_levels(godot_dir)            # уся гра: рівні всіх розділів
        before = [x for x in everything if int(x.get("chapter", 1)) < chapter]   # готові розділи — не чіпаємо
        after = [x for x in everything if int(x.get("chapter", 1)) > chapter]
        prev = [x for x in everything if int(x.get("chapter", 1)) == chapter]   # цей розділ: попереднє коло чи спроба
        offset = len(before)                            # номер рівня в грі = offset + номер у розділі
        if split and len(prev) != len(plan):
            prev = []                                   # стара одна кімната — не основа для окремих місць
        elif len(prev) != len(plan):
            prev = prev[:len(plan)] if prev and len(plan) > 1 else prev[:1]
        # Повторна спроба після помилок: перебудовуємо лише рівні, яких стосуються помилки.
        rebuild = set(range(1, len(plan) + 1))
        if s["errors"] and int(s.get("attempt", 1)) > 1 and len(prev) == len(plan):
            bad = {k - offset for k in failed_levels(s["errors"], before + prev) if offset < k <= offset + len(prev)}
            if bad:
                rebuild = bad & rebuild or rebuild
        fetch_log = [("warn", f"Роз'єм не використано — {p}") for p in s.get("lib_problems") or []]
        fetch_log += self._fetch_models(s)         # моделі з «## Моделі» — самі з бібліотек, до запиту до ШІ
        fetch_log += self._fetch_textures(s)       # текстури з «## Текстури» — так само, самі
        fetch_log += self._fetch_sounds(s)         # музика й звуки з «## Звук і музика» — так само, самі
        fetch_log += self._fetch_sky(s)            # небо-панорама з «## Небо»
        try:
            manual = json.loads((Path(s["root"]) / "design" / "manual_edits.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            manual = {}
        try:
            removed = set(json.loads((Path(s["root"]) / "design" / "manual_removed.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            removed = set()
        try:
            appearance = json.loads((Path(s["root"]) / "design" / "manual_appearance.json").read_text(encoding="utf-8"))
            appearance = appearance if isinstance(appearance, dict) else {}
        except (OSError, ValueError):
            appearance = {}
        mine_edits = {k.split("|", 1)[1]: v for k, v in manual.items() if k.split("|", 1)[0] == str(chapter)}
        from . import bible
        base = self._build_prompt(s)
        if s.get("engine") == "unity":
            base += ("\n\nЦЯ ГРА ЗБИРАЄТЬСЯ В UNITY: скрипти GDScript там не діють. Поле \"scripts\" лиши порожнім [], поле \"script\" "
                     "в об'єктах не став; усе, що рухається й діє, описуй готовими ролями, квестами, сценами й предметами.")
        if parts:                                    # вказівки не мають суперечити одна одній
            base = base.replace(places.ALL_CAST, places.HERE_CAST)
        look_tokens = [0, 0]
        if s.get("lookup"):                          # спершу побачити місце дії: твір, статті, світлини
            from . import lore
            order, look, web, look_tokens = self._senses(s)
            rooms = [sc for ins, scs in spots for sc in scs if ins or places.cave(scs)]
            inside = len(rooms) * 2 > sum(len(scs) for _i, scs in spots)        # більшість дії — у приміщенні
            seen = "\n".join(" · ".join(str(sc.get(k) or "") for k in ("place", "action", "look")) for sc in rooms[:6])[:1000] if inside else ""
            wish = str(s.get("feedback") or "")
            place = lore.world(root, str(s.get("title", "")), f"{s.get('version_title', '')}. {s.get('version_goal', '')}\n{seen}\n" + str(s.get("design_text", ""))[:1200],
                               order, look, self._book(s), True, lambda t: self._say("Будівництво · " + t),
                               tag=f"розділ {s.get('chapter', 1)}" + (" · зсередини" if inside else "") + (f" · коло {s.get('lap', 1)}" if wish else ""),
                               web=web, inside=inside, wish=wish)
            if place:
                base += ("\n\nЯКИЙ ВИГЛЯД МАЄ МІСЦЕ ДІЇ (з твору, статей і світлин — бери звідси рослини, будівлі, речі й кольори look; "
                         "твір важливіший за довідку):\n" + place + "\n"
                         + ("Приміщення має бути БАГАТИМ: постав окремими об'єктами щонайменше 12 речей із цієї довідки — центр, краї, стіни, світло, дрібниці. "
                            "Назви давай точні: незнайоме Haviton виліпить сам. Шлях героя й місце бою лиши вільними.\n" if inside else ""))
        if s["feedback"]:
            base += f"\n\nПобажання людини: {s['feedback']}"
        if mine_edits:
            base += ("\n\nЛЮДИНА ВРУЧНУ ПОСТАВИЛА ці об'єкти (збережи ті самі id, позиції Haviton поверне сам): "
                     + ", ".join(f"{k} → {v}" for k, v in mine_edits.items()))
        vnotes = Path(s["root"]) / "design" / "visual_notes.md"
        seen_txt = vnotes.read_text(encoding="utf-8") if vnotes.is_file() else ""
        if f"(розділ {chapter}," in seen_txt:          # зауваження до іншого розділу сюди не тягнемо
            base += ("\n\nЩО АГЕНТ ПОБАЧИВ НА ЗНІМКАХ МИНУЛОГО КОЛА — виправ лише те, що стосується цього рівня; "
                     "побажання людини головніші:\n" + seen_txt[:2000])
        if s["errors"]:
            base += "\n\nПОПЕРЕДНЯ СПРОБА МАЛА ПОМИЛКИ — виправ їх:\n" + "\n".join(s["errors"])
        if s.get("scope_hint"):
            base += "\n\n" + s["scope_hint"]
        tin, tout = look_tokens
        painted: list[str] = []
        existing = sorted(p.relative_to(godot_dir).as_posix() for p in (godot_dir / "scripts").glob("*.gd")) \
            if (godot_dir / "scripts").exists() else []
        scripts: list[str] = []          # нові й переписані скрипти цього будівництва (їх перевірить Godot)
        levels: list[dict] = []
        sounds: dict[str, str] = {}
        notes: list[str] = []
        roles_total: dict[str, int] = {}
        kept, asked = [], []
        stamp = f"{s.get('design_file', '')}|коло {s.get('lap', 1)}"   # мітка: рівень збудовано за цим дизайном
        for li, desc in enumerate(plan, 1):
            old = prev[li - 1] if li - 1 < len(prev) else None
            resumed = old is not None and not s["errors"] and old.get("stamp") == stamp
            if resumed:
                self._say(f"Будівництво · рівень {li} з {len(plan)} уже збудовано до перерви — беру його")
            else:
                self._say(f"Будівництво · рівень {li} з {len(plan)}: {level_name(desc, li)}")
            if old is not None and (li not in rebuild or resumed):
                levels.append(old)          # цей рівень без помилок — не чіпаємо (і не платимо за нього)
                kept.append(li)
                self._count_roles(old.get("objects", []), roles_total)
                continue
            prompt = base
            if len(plan) > 1:   # кожен рівень — окремий запит: відповіді коротші, а помилка одного не губить інші
                prompt += (f"\n\n[[level:{li}]] Зараз будуємо РІВЕНЬ {li} з {len(plan)}: {desc}\n"
                           "Інші рівні будуються окремими запитами — тут лише цей. Кожен рівень має свого player і goal.")
                if parts:
                    prompt += places.brief(*parts[li - 1])
            known = sorted(set(existing) | set(scripts))
            if known:
                prompt += "\nУже написані скрипти (можна підключати, не переписуючи): " + ", ".join(known)
            if old is not None and (s["feedback"] or s["errors"] or int(s.get("lap", 1)) > 1):
                prompt += ("\n\nПОТОЧНА ВЕРСІЯ ЦЬОГО РІВНЯ (JSON). Змінюй лише те, чого вимагають побажання чи помилки, "
                           "решту лиши як є (ті самі id, позиції, кольори). Якщо цей рівень змінювати не треба — "
                           "відповідай лише {\"keep\": true}.\n"
                           + json.dumps(old, ensure_ascii=False, separators=(",", ":"))[:14000])
            asked.append(li)
            ok, text, (a, b) = self._ask(s, prompt)
            tin, tout = tin + a, tout + b
            if not ok:
                return StepResult("stuck", [("fail", f"ШІ-модель недоступна: {text}")], tokens=(tin, tout))
            data = _json_from(text)
            if old is not None and data.get("keep") is True and not data.get("objects"):
                old = dict(old, stamp=stamp)
                levels.append(old)          # модель сказала: цей рівень лишити як є
                kept.append(li)
                self._count_roles(old.get("objects", []), roles_total)
                continue
            if s.get("engine") == "unity":                # код Godot у Unity не діє — не збираємо його зовсім
                data["scripts"] = []
                for o in data.get("objects") or []:
                    if isinstance(o, dict):
                        o.pop("script", None)
            new_scripts, blocked = self._write_scripts(godot_dir, data)
            if blocked:
                # рівні, збудовані досі, зберігаємо: наступна спроба переробить лише цей
                self._save_partial(godot_dir, s, before + levels + prev[li - 1:] + after, len(plan), sounds)
                return StepResult("retry", [("fail", f"Рівень {offset + li}: скрипти відхилено:\n" + "\n".join(blocked[:6]))],
                                  errors=[f"рівень {offset + li}: {x}" for x in blocked[:8]], tokens=(tin, tout))
            scripts += [x for x in new_scripts if x not in scripts]
            objects, roles, _view = self._objects(s, data, godot_dir, sorted(set(existing) | set(scripts)))
            if removed:                            # об'єкти, які людина прибрала в «Карті», — не повертаємо
                objects = [o for o in objects if f"{chapter}|{o.get('id')}" not in removed]
            if spots:
                _spot = (parts[li - 1] if parts else spots[0])
                objects = places.walls(objects, _spot[0], keep=any(places.cave([x]) for x in _spot[1]))
                room_kind = places.room_kind(_spot[1]) if _spot[0] or places.cave(_spot[1]) else ""
            for k, v in roles.items():
                roles_total[k] = roles_total.get(k, 0) + v
            for o in objects:                      # позиції, які людина виставила руками в «Сцені», — святе
                key = f"{chapter}|{o.get('id')}"
                if key in manual and isinstance(manual.get(key), list) and isinstance(o.get("position"), list):
                    o["position"] = list(manual[key])
                if key in appearance and isinstance(appearance.get(key), dict):   # вигляд, який людина поправила на зупинці «Персонажі»
                    if isinstance(appearance[key].get("size"), list) and len(appearance[key]["size"]) == 3:
                        from .char_edit import resize
                        resize(o, appearance[key]["size"])      # ноги лишаються на підлозі
                    o.update({k: v for k, v in appearance[key].items()
                              if k in ("color", "kind", "shape", "name", "size")})
            lvl = {"title": str(data.get("title") or (old or {}).get("title") or level_name(desc, li))[:60],
                   "chapter": chapter, "chapter_title": s.get("version_title", ""), "stamp": stamp, "objects": objects}
            if spots and room_kind:
                lvl["room_kind"] = room_kind          # з чого стіни й дах: хата, замок, каюта, школа, станція, печера
            sky_raw = str(data.get("sky", "") or (old or {}).get("sky", ""))
            here = parts[li - 1][1] if parts else _bb.scenes_of(_bb.load(root), chapter)
            hour = places.time_of(here)
            if hour:                                  # пору доби вирішує твір; режисер у грі вже не чіпає
                lvl["sky_set"] = True
                if hour != "day" and sky_raw.lower() in ("", "day"):
                    sky_raw = hour
            note_sky = (s.get("sky_note") or {}).get("folder", "")
            if note_sky and sky_raw.lower() in ("", "day"):      # день чи нічого — справжнє небо з бібліотеки
                sky_raw = note_sky
            if sky_raw.lower() in SKIES:
                lvl["sky"] = sky_raw.lower()
            elif sky_raw.startswith("res://"):
                lvl["sky"] = sky_raw
            elif sky_raw:
                hdri = self._sky_ref(s, godot_dir, sky_raw)
                if hdri:
                    lvl["sky"] = hdri
            floor_ref = self._floor_ref(s, godot_dir, str(data.get("floor", "") or (old or {}).get("floor", "")),
                                        objects)
            if floor_ref:
                lvl["floor"] = floor_ref
            from . import dressing
            dress_notes = dressing.dress_level(self, s, godot_dir, lvl, objects,
                                               s.get("design_text", "") + "\n" + str(desc))
            if dress_notes:
                self._say(f"Будівництво · рівень {offset + li}: " + "; ".join(dress_notes))
            cs = data.get("cutscene") or (old or {}).get("cutscene")
            if isinstance(cs, str):
                cs = [cs]
            if isinstance(cs, list) and any(str(x).strip() for x in cs):
                lvl["cutscene"] = [str(x).strip()[:300] for x in cs[:5] if str(x).strip()]
            if str(data.get("outro", "") or (old or {}).get("outro", "")).strip():
                lvl["outro"] = str(data.get("outro") or old.get("outro")).strip()[:300]
            weather = str(data.get("weather", "") or (old or {}).get("weather", "")).lower()
            if weather in ("rain", "snow"):
                lvl["weather"] = weather
            dc = data.get("day_cycle", (old or {}).get("day_cycle", 0))
            if isinstance(dc, (int, float)) and not isinstance(dc, bool) and 30 <= dc <= 3600:
                lvl["day_cycle"] = int(dc)
            steps = data.get("quest_steps") or (old or {}).get("quest_steps") or []
            clean = []
            for st in steps if isinstance(steps, list) else []:
                if isinstance(st, dict) and str(st.get("text", "")).strip():
                    c = {"text": str(st["text"]).strip()[:100]}
                    for k in ("item", "talk", "defeat"):
                        if str(st.get(k, "")).strip():
                            c[k] = str(st[k]).strip()[:40]
                            break
                    if "item" in c:
                        c["count"] = max(1, min(20, int(st.get("count", 1)))) if str(st.get("count", 1)).isdigit() else 1
                    clean.append(c)
            from . import bible as _bq       # сценарій головний: кроки = події казки по порядку
            _book = here if parts else _bq.scenes_of(_bq.load(Path(s["root"])), chapter)
            _steps, _scen = _bq.story_steps(_book, objects, clean)
            if _steps:
                clean = _steps
                lvl["story"] = 2
                _scen = [st for st in _scen if st.get("talk")]
                inside = bool(spots) and spots[li - 1 if split else 0][0]
                # у домі сцени поруч: розставляти їх за 24 м одна від одної — значить вивести за стіни
                _zn = [] if inside else _zone_layout(objects, _scen, manual, chapter)
                if _zn:
                    lvl["zones"] = _zn
            from . import casting          # хата, тин, криниця, стежка, герої твору — власними фігурами; дорога через усі сцени
            if isinstance(data.get("look"), dict):
                lvl["look"] = {k: v for k, v in data["look"].items() if isinstance(v, str)}
            if lvl.get("room_kind") == "cave":
                lvl.setdefault("look", {})["world"] = "cave"
            own, (a, b) = self._sculpt_missing(s, lvl, str(desc))
            tin, tout = tin + a, tout + b
            told, (a, b) = self._art_direct(s, lvl, str(desc), offset + li, before + levels)
            tin, tout = tin + a, tout + b
            if told:
                painted.append(f"рівень {offset + li} — {told}")
            made = casting.recast(lvl, casting.manual_ids(Path(s["root"])), casting.moved_ids(Path(s["root"])), godot_dir,
                                  "\n".join([s.get("title", ""), str(desc), s.get("design_text", "")]), own)
            if made:
                self._say(f"Будівництво · рівень {offset + li}: {made} об'єктів — власними фігурами за твором")
            if clean:
                lvl["quest_steps"] = clean[:6]
            pushed = places.clear_spots(lvl["objects"], casting.manual_ids(Path(s["root"])) | casting.moved_ids(Path(s["root"])))
            if pushed:
                self._say(f"Будівництво · рівень {offset + li}: відсунув {pushed} речей, що стояли на персонажах чи цілі")
            if spots:                       # кіно перед рівнем і поїздки — за сценами цього місця
                from . import extras
                lvl["shots"] = extras.shots(here)
                from . import events
                lvl["events"] = events.events(here, lvl["objects"], [st.get("talk", "") for st in lvl.get("quest_steps", [])])
                gaps = events.missing(here, lvl["objects"], lvl["events"], str(s.get("title", "")))
                if gaps:
                    s.setdefault("_gaps", []).extend(f"рівень {offset + li}, {g}" for g in gaps)
                if not spots[li - 1 if split else 0][0]:
                    lvl["objects"] += extras.rides(here, lvl["objects"])
            if isinstance(data.get("hearts"), (int, float)) and 1 <= int(data["hearts"]) <= 10:
                lvl["hearts"] = int(data["hearts"])
            if str(data.get("quest", "")).strip():
                lvl["quest"] = str(data["quest"]).strip()[:120]
            elif old and old.get("quest"):
                lvl["quest"] = old["quest"]
            music = self._sound_ref(s, godot_dir, str(data.get("music", "")))
            if music:
                lvl["music"] = music
            elif str(data.get("music", "")).lower() in MOODS:
                lvl["music"] = str(data["music"]).lower()
            elif old and old.get("music"):
                lvl["music"] = old["music"]
            for name, ref in (data.get("sounds") or {}).items() if isinstance(data.get("sounds"), dict) else []:
                path = self._sound_ref(s, godot_dir, str(ref))
                if name in SFX and path and name not in sounds:
                    sounds[name] = path
            self._auto_sounds(s, godot_dir, lvl, sounds)
            levels.append(lvl)
            # кожен рівень зберігаємо одразу: після збою агент продовжить з наступного, а не почне знову
            self._save_partial(godot_dir, s, before + levels + prev[li:] + after,
                               len(before) + len(plan) + len(after), sounds)
            if data.get("notes"):
                notes.append(f"{li}. {data['notes']}" if len(plan) > 1 else str(data["notes"]))
        if not sounds:
            try:        # звуки з попереднього будівництва лишаються, якщо нових не обрано
                sounds = json.loads((godot_dir / "haviton" / "level.json").read_text(encoding="utf-8")).get("sounds") or {}
            except (OSError, ValueError, AttributeError):
                sounds = {}
        for lvl in levels:                  # рівні, лишені як є, теж знають свій розділ
            lvl.setdefault("chapter", chapter)
            lvl["chapter_title"] = s.get("version_title", lvl.get("chapter_title", ""))
        self._save_partial(godot_dir, s, before + levels + after, len(before) + len(plan) + len(after), sounds,
                           " ".join(notes))
        if s.get("game_info"):                               # власник і права — для заставки й титрів
            safe_io.write_json(godot_dir / "haviton" / "game_info.json", s["game_info"])
        credits_src = root / "assets" / "credits.json"      # титри гри: автори моделей і звуків
        if credits_src.exists():
            safe_io.write_text(godot_dir / "haviton" / "credits.json", credits_src.read_text(encoding="utf-8"))
        cmds = view_commands(levels[0], godot_dir) if levels else [{"cmd": "clear"}]   # у сцені — перший рівень
        roles_txt = ", ".join(f"{k} {v}" for k, v in sorted(roles_total.items()))
        count = sum(len(x["objects"]) for x in levels)
        names = ", ".join(f"«{x.get('title', '')}»" for x in levels)
        how = ""
        if kept:
            how = (f" Без змін лишено рівні {', '.join(map(str, kept))}; запитів до ШІ: {len(asked)} з {len(plan)}.")
        msg = (f"Розділ {chapter}: збудовано рівнів {len(levels)} ({names}); усього в грі {len(before) + len(levels) + len(after)} · об'єктів {count} ({roles_txt}), нових скриптів "
               f"{len(scripts)}, звуків з бібліотеки "
               f"{len(sounds) + sum(1 for x in levels if str(x.get('music', '')).startswith('res://'))}.{how}"
               f" {' '.join(notes)}").strip()
        log = [("ok", msg[:1500])] + fetch_log
        from . import events as _ev
        _b = bible.load(root) or {}
        things = [e for k in ("objects", "items") for e in _b.get(k) or []
                  if not e.get("chapters") or chapter in e["chapters"]]
        lost = _ev.missing_things(things, [o for x in levels for o in x.get("objects", [])])
        if lost:
            s.setdefault("_gaps", []).extend(lost)
        if s.get("_gaps"):
            gaps = list(dict.fromkeys(s.pop("_gaps")))
            log.append(("info", "Звірка зі сценарієм — чого бракує: " + "; ".join(gaps[:8])))
        if s.get("_sculpted"):
            log.append(("ok", "Скульптор зліпив сам: " + ", ".join(dict.fromkeys(s["_sculpted"]))))
        if painted:
            log.append(("ai", "🎨 Палітра світу: " + "; ".join(painted)))
        if s.get("_sources"):
            log.append(("info", "Звідки агент узнав вигляд: " + "; ".join(dict.fromkeys(s["_sources"]))))
        if s.get("_unsculpted"):
            log.append(("warn", "Скульпторові не вдалося: " + ", ".join(dict.fromkeys(s["_unsculpted"]))
                        + " — поки що проста фігура. На зупинці «Карта» виберіть річ і натисніть «🔁 Переліпити», або приберіть її"))
        rep = models_report(root, s.get("design_text", ""), before + levels + after)
        if (rep["wanted"] or rep["downloaded"]) and not (s.get("own_only") and not rep["wanted"]):
            log.append(("ok" if not rep["unused"] and not rep["missing"] else "info", rep["text"]))
        big = scope.on_build(count, len(set(existing) | set(scripts)), len(levels))
        if big:
            log.append(("scope", big))
        if not s["godot_connected"] and s.get("engine") != "unity":
            log.append(("info", "Godot не на зв'язку — сцену покажу, щойно він запуститься"))
        from . import config as _cfg
        c = _cfg.load()
        kinds = tuple(k for k in stage_gate.KINDS if c.get(f"stop_{k}", True))
        if c.get("stop_at_stages", True) and kinds:      # зупинки для перегляду наприкінці будівництва
            stage_gate.open_gate(root, gstamp, kinds)
            kind = stage_gate.pending_kind(root, gstamp)
            if kind:
                return StepResult("wait", log + [self._stage_msg(kind)], godot=cmds, tokens=(tin, tout),
                                  scripts=scripts or existing)
        return StepResult("next", log, godot=cmds, tokens=(tin, tout), scripts=scripts or existing)

    @staticmethod
    def _count_roles(objects: list, out: dict) -> None:
        for o in objects:
            if isinstance(o, dict):
                r = str(o.get("role", "obstacle"))
                out[r] = out.get(r, 0) + 1

    @staticmethod
    def _save_partial(godot_dir: Path, s: dict, levels: list[dict], planned: int, sounds: dict, notes: str = ""):
        if not levels:
            return
        chapters = [{"title": str(c.get("title", "")), "intro": str(c.get("goal", ""))} for c in s.get("chapters") or []]
        try:                                  # переклад розділів (title_en, intro_en) не губимо при перебудові
            old_ch = json.loads((godot_dir / "haviton" / "level.json").read_text(encoding="utf-8")).get("chapters") or []
        except (OSError, ValueError, AttributeError):
            old_ch = []
        for new, old in zip(chapters, old_ch, strict=False):
            if isinstance(old, dict) and old.get("title") == new["title"] and old.get("intro") == new["intro"]:
                new.update({k: v for k, v in old.items() if k.endswith("_en")})
        hearts = next((int(x["hearts"]) for x in levels if x.get("hearts")), 3)
        doc = {"title": s["title"], "version": s["version_code"], "lap": s["lap"], "chapters": chapters,
               "levels": levels, "objects": levels[0].get("objects", []), "sounds": sounds, "notes": notes,
               "hearts": hearts}
        text = json.dumps(doc, ensure_ascii=False, indent=2)
        (godot_dir / "haviton").mkdir(parents=True, exist_ok=True)
        safe_io.write_text(godot_dir / "haviton" / "level.json", text)
        if len(levels) == planned:
            safe_io.write_text(godot_dir / "haviton" / f"level_{s['version_code']}.json", text)

    def _write_scripts(self, godot_dir: Path, data: dict) -> tuple[list[str], list[str]]:
        scripts, blocked = [], []
        for sc in (data.get("scripts") or [])[:20]:
            rel_raw = str(sc.get("path", ""))
            target = script_guard.safe_path(godot_dir, rel_raw)
            if target is None:
                blocked.append(f"шлях скрипта «{rel_raw[:80]}» недозволений — лише scripts/назва.gd")
                continue
            bad = script_guard.problems(sc.get("code", ""))
            if bad:
                blocked.append(f"{rel_raw}: " + "; ".join(bad))
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(sc.get("code", "")), encoding="utf-8")
            scripts.append(target.relative_to(godot_dir.resolve()).as_posix())
        return scripts, blocked

    def _sound_ref(self, s: dict, godot_dir: Path, name: str) -> str:
        """Назва звуку з бібліотеки → res://assets/sounds/файл (файл копіюється в проєкт Godot)."""
        key = Path(name.strip()).stem.lower()
        if not key or key in MOODS:
            return ""
        match = next((a for a in s.get("sounds", []) if Path(a).stem.lower() == key), None) \
            or next((a for a in s.get("sounds", []) if key in Path(a).stem.lower()), None)
        if not match:
            return ""
        src = Path(s["root"]) / match
        dst = godot_dir / "assets" / "sounds" / src.name
        if src.is_file() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        return f"res://assets/sounds/{src.name}"

    def _floor_ref(self, s: dict, godot_dir: Path, name: str, objects: list) -> str:
        """Текстура землі рівня: названа ШІ або, якщо не назвав, та, що в «## Текстури» позначена як
        підлога чи земля. Є ландшафт (terrain) — текстура лягає на нього (якщо ШІ не дав свою), а не на підлогу."""
        if not name:
            notes = s.get("texture_notes") or {}
            have = {tex_folder(t) for t in s.get("textures", [])}
            name = next((f for f, info in notes.items() if f in have and re.search(
                r"підлог|земл|ґрунт|floor|ground|grass|трав|пісок|sand|сніг|snow", str(info.get("why", "")) + " "
                + str(info.get("query", "")), re.I)), "")
        ref = name if name.startswith("res://") else (self._texture_ref(s, godot_dir, name) if name else "")
        terrains = [o for o in objects if isinstance(o, dict) and o.get("role") == "terrain"]
        if terrains:
            for o in terrains:
                if ref and not o.get("texture"):
                    o["texture"] = ref
            return ""
        return ref

    def _sky_ref(self, s: dict, godot_dir: Path, name: str) -> str:
        """Небо з бібліотеки (HDRI у assets/textures/sky) → res://assets/sky/файл."""
        key = Path(name.strip()).stem.lower()
        skies = s.get("skies", [])
        match = next((x for x in skies if Path(x).parent.name.lower() == key or Path(x).stem.lower() == key), None) \
            or next((x for x in skies if key and key in x.lower()), None)
        if not match:
            return ""
        src = Path(s["root"]) / match
        dst = godot_dir / "assets" / "sky" / src.name
        if src.is_file() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        return f"res://assets/sky/{src.name}"

    def _texture_ref(self, s: dict, godot_dir: Path, name: str) -> str:
        key = Path(name.strip()).stem.lower()
        if not key:
            return ""
        match = next((t for t in s.get("textures", []) if tex_folder(t).lower() == key), None) \
            or next((t for t in s.get("textures", []) if key in tex_folder(t).lower()), None)
        if not match:
            return ""
        src = Path(s["root"]) / match
        dst = godot_dir / "assets" / "textures" / f"{tex_folder(match)}{src.suffix.lower()}"
        if src.is_file() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        # карта нормалей поруч (ambientCG «NormalGL», Poly Haven «nor_gl») — гра додає рельєф поверхні
        nrm = next((p for p in sorted(src.parent.rglob("*")) if p.suffix.lower() in IMAGE_EXT
                    and re.search(r"normalgl|nor_gl|normal", p.stem, re.I) and not re.search(r"normaldx|nor_dx", p.stem, re.I)),
                   None)
        if nrm and nrm.suffix.lower() == src.suffix.lower():
            ndst = dst.with_name(f"{dst.stem}_normal{dst.suffix}")
            if not ndst.exists():
                shutil.copy2(nrm, ndst)
        return f"res://assets/textures/{dst.name}"

    def _match_asset(self, s: dict, name: str) -> str | None:
        """Назва моделі від ШІ → файл: точно за текою чи файлом, потім за словами (ШІ міг назвати трохи інакше)."""
        from .taxonomy import words
        low = name.lower().strip()
        assets = s.get("assets") or []
        exact = next((a for a in assets if Path(a).parent.name.lower() == low or Path(a).stem.lower() == low), None)
        if exact:
            return exact
        want = words(name)
        if not want:
            return None
        notes = model_notes(Path(s["root"]))
        best, score = None, 0
        for a in assets:
            info = notes.get(Path(a).parent.name) or {}
            have = words(Path(a).parent.name) | words(info.get("query", "")) | words(info.get("name", ""))
            sc = len(want & have)
            if sc > score:
                best, score = a, sc
        return best

    def _model_for(self, s: dict, o: dict) -> str:
        """Чи є завантажена модель для об'єкта, який ШІ описав фігурою (за назвою об'єкта й запитом моделі)."""
        from .taxonomy import words
        ow = words(str(o.get("id", ""))) | words(str(o.get("name", "")))
        if not ow:
            return ""
        notes = model_notes(Path(s["root"]))
        for a in s.get("assets") or []:
            info = notes.get(Path(a).parent.name) or {}
            qw = words(info.get("query", ""))
            if qw and qw <= ow:
                return Path(a).parent.name
        return ""

    def _objects(self, s: dict, data: dict, godot_dir: Path, scripts: list[str]):
        root = Path(s["root"])
        from . import bible
        _bib = bible.load(root)                 # сценарій: дослівні репліки персонажів → у діалоги гри
        _chap = int(s.get("chapter", 1))
        view: list[dict] = []
        level = []
        roles_found: dict[str, int] = {}
        for o in (data.get("objects") or [])[:200]:
            if not isinstance(o, dict):
                continue
            oid = re.sub(r"[^\w\-]", "_", str(o.get("id", "obj")))[:40]
            pos = [float(v) for v in (o.get("position") or [0, 0, 0])[:3]]
            role = str(o.get("role", "obstacle")).lower()
            role = role if role in ROLES else "obstacle"
            extra = {"role": role}
            from . import appearance            # вигляд за описом — лише коли ШІ не задав
            app_color = "" if appearance.has_color(o) else appearance.color_for(o)
            app_mul = 1.0 if appearance.has_size(o) else appearance.size_mul(o)
            if o.get("patrol"):
                extra["patrol"] = [float(v) for v in list(o["patrol"])[:3]]
            if o.get("speed"):
                extra["speed"] = float(o["speed"])
            for key in ("height", "roughness"):
                if isinstance(o.get(key), (int, float)):
                    extra[key] = float(o[key])
            if isinstance(o.get("seed"), (int, float)):
                extra["seed"] = int(o["seed"])
            if o.get("deep"):
                extra["deep"] = True
            for key in ("name", "item", "requires"):
                if o.get(key):
                    extra[key] = str(o[key])[:40]
            if o.get("dialog"):
                lines = o["dialog"] if isinstance(o["dialog"], list) else [o["dialog"]]
                extra["dialog"] = [str(x)[:240] for x in lines[:8] if str(x).strip()]
            if role == "npc" and extra.get("name"):     # розмова сцени — обмін репліками (хто що каже)
                exch = bible.exchange_for(_bib, _chap, extra["name"])
                if exch:
                    extra["dialog"] = exch
                else:
                    said = bible.lines_for(_bib, _chap, extra["name"])
                    if said:
                        extra["dialog"] = [{"who": extra["name"], "text": t} for t in said]
                if bible.char_menace(_bib, _chap, extra["name"]):   # ворожий — показує загрозу в грі
                    extra["menace"] = True
            if isinstance(o.get("radius"), (int, float)) and role == "critter":
                extra["radius"] = max(1.0, min(30.0, float(o["radius"])))
            if isinstance(o.get("hp"), (int, float)) and role in ("enemy", "boss"):
                extra["hp"] = max(1, min(50, int(o["hp"])))
            if str(o.get("behavior", "")).lower() == "chase":
                extra["behavior"] = "chase"
                if isinstance(o.get("sight"), (int, float)):
                    extra["sight"] = float(o["sight"])
            if o.get("texture"):
                tex = self._texture_ref(s, godot_dir, str(o["texture"]))
                if tex:
                    extra["texture"] = tex
            if o.get("script"):
                sp = script_guard.safe_path(godot_dir, str(o["script"]))
                rel_sc = sp.relative_to(godot_dir.resolve()).as_posix() if sp else ""
                if rel_sc in scripts:
                    extra["script"] = "res://" + rel_sc
            _nm = str(o.get("name") or extra.get("name") or oid).lower()
            if any(k in _nm for k in ("хат", "будин", "хатк", "хатин", "cottage", "house", "izba", "cabin")):
                o = dict(o, shape="house")         # хату будуємо власною надійною фігурою, а не крихкою моделлю
                o.pop("asset", None)
            if not o.get("asset") and o.get("shape") != "house" \
                    and role not in ("ground", "terrain", "water", "goal", "pickup"):
                auto = self._model_for(s, o)       # ШІ дав фігуру, а модель для цього є — ставимо модель
                if auto:
                    o = dict(o, asset=auto)
            if o.get("asset"):
                match = self._match_asset(s, str(o["asset"]))
                if match:
                    # ресурс копіюється всередину Godot-проєкту, щоб потрапити в готову гру
                    src_dir = (root / match).parent
                    dst_dir = godot_dir / "assets" / src_dir.name
                    if not dst_dir.exists():
                        shutil.copytree(src_dir, dst_dir)
                    inner = dst_dir / Path(match).name
                    view.append({"cmd": "spawn_model", "id": oid, "path": str(inner), "position": pos})
                    asz = [max(0.05, float(v)) for v in (o.get("size") or [])[:3]]
                    if len(asz) < 3:
                        hh = ROLE_HEIGHT.get(role, 1.0) * app_mul    # «великий»/«маленький» — коли ШІ розміру не дав
                        asz = [hh * 0.6, hh, hh * 0.6]
                    lim = HEIGHT_LIMITS.get(role)
                    if lim and not lim[0] <= asz[1] <= lim[1]:     # дід вищий за хату — не буває
                        k = min(max(asz[1], lim[0]), lim[1]) / asz[1]
                        asz = [round(v * k, 3) for v in asz]
                    if pos[1] < asz[1] * 0.5 - 0.02:
                        # гра ставить модель центром у position; ШІ часто дає низ (y≈0) — тоді хата наполовину
                        # під землею, видно лише дах. Нижче половини висоти — це низ: піднімаємо на пів висоти.
                        pos = [pos[0], round(max(pos[1], 0.0) + asz[1] * 0.5, 3), pos[2]]
                    level.append({"id": oid, "asset": f"res://assets/{src_dir.name}/{Path(match).name}",
                                  "position": pos, "size": asz, "fit": True, **extra})
                    roles_found[role] = roles_found.get(role, 0) + 1
                    continue
                # назву моделі не впізнано — не викидаємо об'єкт, а ставимо фігурою
            shape = str(o.get("shape", "box")).lower()
            kind = animal_kind(shape) or animal_kind(str(o.get("kind", "")))
            if kind or shape == "animal":      # «shape: rabbit» чи «shape: animal, kind: заєць»
                shape = "animal"
                extra["kind"] = kind or "rabbit"
            if role == "critter" and shape != "animal" and not o.get("asset"):
                shape = "animal"
                extra["kind"] = animal_kind(str(o.get("name", ""))) or "rabbit"
            shape = shape if shape in SHAPES else "box"
            if shape == "character":            # щоб фігура відповідала героєві (дід, баба, хлопчик…)
                from . import human
                feat = human.features(str(o.get("name") or extra.get("name") or oid),
                                      str(o.get("desc") or o.get("look") or ""), role)
                if feat:
                    extra["human"] = feat
            if o.get("size"):
                size = [max(0.02, float(v)) for v in list(o["size"])[:3]]
            else:
                size = [round(1.0 * app_mul, 3)] * 3    # «великий вовк» більший, «мишка» менша, коли розміру не задано
            while len(size) < 3:
                size.append(size[-1] if size else 1.0)
            color = str(o.get("color") or "")
            if not color:
                color = app_color                       # «сірий», «рудий» зі слів, інакше колір за видом тварини
            if not color and shape not in PROPS and role not in ("terrain", "water"):
                color = "#9aa0aa"
            if role == "terrain":
                vshape, vsize, vpos, vcol = "box", [size[0], 0.1, size[2]], [pos[0], 0.05, pos[2]], color or "#5a8a3c"
            elif role == "water":
                vshape, vsize, vpos, vcol = "box", [size[0], 0.05, size[2]], pos, "#2f7fbf"
            else:
                vshape, vsize, vpos, vcol = VIEW_SHAPE.get(shape, shape), size, pos, color or PROP_COLOR.get(shape, "#9aa0aa")
            view.append({"cmd": "spawn_shape", "id": oid, "shape": vshape, "size": vsize, "color": vcol,
                         "position": vpos})
            item = {"id": oid, "shape": shape, "size": size, "position": pos, **extra}
            if color:                 # без кольору дерева, каміння й ландшафт мають природні кольори гри
                item["color"] = color
            if isinstance(o.get("points"), list) and shape == "path":       # звивиста стежка: точки [x, z]
                pts = [[round(float(q[0]), 2), round(float(q[1]), 2)] for q in o["points"][:15]
                       if isinstance(q, (list, tuple)) and len(q) >= 2 and all(isinstance(v, (int, float)) for v in q[:2])]
                if len(pts) >= 2:
                    item["points"] = pts
            for key in ("style", "species"):
                if isinstance(o.get(key), str):
                    item[key] = o[key][:20]
            if o.get("gap"):
                item["gap"] = True
            level.append(item)
            roles_found[role] = roles_found.get(role, 0) + 1
        return level, roles_found, view

    # ---------------------------------------------------------------- Перевірка
    def _check(self, s: dict) -> StepResult:
        errors: list[str] = []
        exe = s["godot_exe"]
        godot_dir = Path(s["root"]) / "godot"
        scripts = list(s["last_scripts"])
        if not scripts and (godot_dir / "scripts").exists():
            scripts = [str(p.relative_to(godot_dir)).replace("\\", "/") for p in (godot_dir / "scripts").rglob("*.gd")]
        if s.get("engine") == "unity" and (not exe or not Path(exe).is_file()):
            return self._check_unity(s, godot_dir)
        if s.get("engine") == "unity":
            scripts = []                          # скрипти GDScript у Unity не працюють — перевіряти нічого
        if not exe or not Path(exe).is_file():
            return StepResult("stuck", [("fail", "Для перевірки потрібен Godot — вкажіть шлях у роз'ємі «Рушій Godot»")])
        for i, rel in enumerate(scripts, 1):
            self._say(f"Перевірка · Godot перевіряє код {i} з {len(scripts)}: {rel}")
            with self._busy("godot"):             # 🔵 Godot перевіряє код
                rc, out = proc.run([exe, "--headless", "--path", str(godot_dir), "--check-only", "--script", f"res://{rel}"],
                                   timeout=120)
            found = []
            for line in out.splitlines():
                if "Parse Error" in line or "SCRIPT ERROR" in line or line.strip().startswith("ERROR:"):
                    found.append(line.strip())
            if rc != 0 and not found:
                found.append(f"Godot повернув код {rc}")
            errors += [f"{rel}: {e}" for e in found[:5]]
        log: list[tuple[str, str]] = []
        if not errors:
            # Автотест рівня: Godot будує гру без вікна, бот-гравець іде до цілі.
            from ..bridge.godot_files import GAME_SCENE, ensure_viewer
            ensure_viewer(godot_dir, s["title"])
            n_levels = 1
            try:
                n_levels = max(1, len(json.loads((godot_dir / "haviton" / "level.json").read_text(encoding="utf-8"))
                                      .get("levels") or [1]))
            except (OSError, ValueError, AttributeError):
                pass
            from ..bridge.level_view import load_levels
            allv = load_levels(godot_dir)
            mine = [i for i, x in enumerate(allv, 1) if int(x.get("chapter", 1)) == int(s.get("chapter", 1))]
            rng = [f"--haviton-test-from={mine[0]}", f"--haviton-test-to={mine[-1]}"] if mine else []
            n_levels = len(mine) or n_levels
            limit = 60 + 115 * n_levels         # бот проходить рівні розділу підряд: 20 с на короткий, до 110 с на довгу дорогу
            self._say(f"Перевірка · бот проходить рівні розділу ({n_levels})")
            with self._busy("godot"):             # 🔵 Godot: бот проходить рівні
                rc, out = proc.run([exe, "--headless", "--path", str(godot_dir), GAME_SCENE, "--", "--haviton-autotest", *rng],
                                   timeout=limit)
            if rc == 124 and "HAVITON_AUTOTEST_" not in out:
                out += f"\nHAVITON_AUTOTEST_FAIL · Godot не завершив автотест за {limit} с"
            line = next((ln for ln in out.splitlines() if "HAVITON_AUTOTEST_" in ln), "")
            lines = out.splitlines()
            for i, ln in enumerate(lines):     # помилки скриптів ШІ під час гри
                if "SCRIPT ERROR" in ln:
                    where = lines[i + 1].strip() if i + 1 < len(lines) and "res://" in lines[i + 1] else ""
                    errors.append(("помилка скрипта під час гри: " + ln.split("SCRIPT ERROR:", 1)[-1].strip()
                                   + (f" ({where})" if where else ""))[:300])
            if "HAVITON_AUTOTEST_OK" in line:
                log.append(("ok", "Автотест гри: " + line.split("HAVITON_AUTOTEST_OK", 1)[1].strip()))
            else:
                tail = " ".join(out.strip().splitlines()[-3:])[:300]
                detail = line.split("HAVITON_AUTOTEST_FAIL", 1)[-1].strip() if line else "гра не запустилася: " + tail
                errors.append("автотест рівня: " + detail)
        if errors and any("автотест" in e for e in errors):
            from . import casting
            mine_ids = casting.moved_ids(Path(s["root"])) | casting.manual_ids(Path(s["root"]))
            from ..bridge.level_view import load_levels as _ll
            held = [str(o.get("name") or o.get("id")) for x in _ll(godot_dir)
                    if int(x.get("chapter", 1)) == int(s.get("chapter", 1))
                    for o in x.get("objects", []) if o.get("id") in mine_ids and o.get("role") == "obstacle"]
            if held:
                log.append(("human", "Якщо рівень не проходиться, перевірте речі, які ви поставили самі: "
                                     + ", ".join(dict.fromkeys(held[:6])) + " — агент їх не зрушує"))
        if errors:
            return StepResult("back_build", log + [("fail", "Перевірка знайшла помилки:\n" + "\n".join(errors[:8]))],
                              errors=errors[:10])
        note = f"Код перевірено Godot ({len(scripts)} скрипт(и)) — помилок немає" if scripts or s.get("engine") != "unity" else "Рівні перевірено"
        vis_log, vis_tokens = [], (0, 0)
        if s.get("vision") and s.get("look_at_game", True):
            from ..bridge.level_view import load_levels
            mine = [i for i, x in enumerate(load_levels(godot_dir), 1)
                    if int(x.get("chapter", 1)) == int(s.get("chapter", 1))]
            vis_log, vis_tokens = self._visual_review(s, exe, godot_dir, mine[:3] or [1])
        return StepResult("next", [("ok", note)] + log + vis_log, tokens=vis_tokens)

    def _check_unity(self, s: dict, godot_dir: Path) -> StepResult:
        """Гра на Unity без Godot: станція сама складає світ рівнів розділу й шукає, чого бракує."""
        import tempfile

        from .. import worldgen
        from ..bridge.level_view import load_levels
        from . import casting
        casting.recast_file(godot_dir)
        every = load_levels(godot_dir)
        mine = [i for i, x in enumerate(every, 1) if int(x.get("chapter", 1)) == int(s.get("chapter", 1))] or list(range(1, len(every) + 1))
        errors = [] if every else ["рівня немає: level.json порожній"]
        for n in mine:
            self._say(f"Перевірка · станція складає світ рівня {n} для Unity")
            if not any(o.get("role") == "goal" for o in every[n - 1].get("objects", [])):
                errors.append(f"рівень {n}: немає цілі (role: goal)")
            with tempfile.TemporaryDirectory(prefix="hv_check_") as tmp:
                r = worldgen.build(godot_dir, n, Path(tmp))
            if not r["ok"]:
                errors.append(f"рівень {n}: {r['why']}")
        if errors:
            return StepResult("back_build", [("fail", "Перевірка знайшла помилки:\n" + "\n".join(errors[:8]))], errors=errors[:10])
        return StepResult("next", [("ok", f"Світ рівнів складається для Unity без помилок ({len(mine)}). Без Godot бот рівні не проходить, "
                                          "і знімків немає — пройдіть гру самі в Unity")])

    def _visual_review(self, s: dict, exe: str, godot_dir: Path, levels: list[int]):
        """Агент дивиться на гру: Godot знімає рівні (очима героя й згори), ШІ шукає видимі проблеми.
        Нотатки йдуть у design/visual_notes.md і в наступне будівництво; перевірку вони не зупиняють."""
        from .ai_client import ask_images
        from ..bridge.godot_files import GAME_SCENE
        root = Path(s["root"])
        shots = root / "logs" / "shots"
        shots.mkdir(parents=True, exist_ok=True)
        images = []
        for n in levels:
            base = shots / f"ch{s.get('chapter', 1)}_l{n}"
            for suf in ("_hero.png", "_top.png", "_cover.png"):
                Path(str(base) + suf).unlink(missing_ok=True)
            self._say(f"Перевірка · агент дивиться на рівень {n}")
            with self._busy("godot"):             # 🔵 Godot знімає рівень
                proc.run([exe, *(["--rendering-driver", s["godot_driver"]] if s.get("godot_driver") else []),
                          "--path", str(godot_dir), "--resolution", "960x540", "--position", "-4000,-4000",
                          GAME_SCENE, "--", f"--haviton-shot={base.as_posix()}", f"--haviton-level={n}"], timeout=120)
            images += [p for p in (Path(str(base) + "_hero.png"), Path(str(base) + "_top.png")) if p.is_file()]
        if not images:
            return [("info", "Знімки рівня не вдалися (немає відеокарти чи вікна) — агент оцінить гру лише кодом")], (0, 0)
        cover = set_cover(godot_dir, images, int(s.get("chapter", 1)))
        if cover:
            self._say("Перевірка · знімок гри поставлено заставкою головного меню")
        prompt = ("Ти перевіряєш, як ВИГЛЯДАЄ рівень 3D-гри (знімки очима героя й згори, рівні розділу "
                  f"{s.get('chapter', 1)}). Знайди помітні гравцеві проблеми: предмети висять у повітрі чи провалилися "
                  "в землю, героя чи ціль не видно, надто темно чи пересвічено, порожньо й нудно, усе одного кольору, "
                  "щось перекриває камеру, ворог стоїть у стіні. Не вигадуй того, чого не видно. Відповідай ЛИШЕ JSON: "
                  '{"ok": true|false, "problems": ["коротко й конкретно"], "good": "що вдалося"}')
        from ..bridge.level_view import load_levels
        from . import bible, palette
        every = load_levels(godot_dir)
        told = [f"{sc.get('place', '')}: {sc.get('who', '')} — {sc.get('action', '')}"
                for sc in bible.scenes_of(bible.load(root), int(s.get("chapter", 1)))]
        if told:                       # звіряємо картинку з твором, а не лише шукаємо вади
            prompt += ("\n\nЗВІР ЗІ СЦЕНАМИ ТВОРУ: якщо на знімках не видно місця, персонажа чи важливої речі зі сцени — "
                       "додай це в problems (назви сцену):\n" + "\n".join(told[:12]))
        if 0 < levels[0] <= len(every):               # знімки першого з рівнів: чи не підкрутити прийоми картинки
            prompt += palette.review_rule(every[levels[0] - 1], palette.allowed_for(root))
        r = ask_images(s["provider"], s["model"], s["api_key"], "Ти уважний тестувальник ігор. Пиши українською.",
                       prompt, images)
        tokens = (r.input_tokens, r.output_tokens)
        if not r.ok:
            return [("info", f"Агент не зміг подивитися на знімки: {r.text[:160]}")], tokens
        try:
            data = _json_from(r.text)
        except ValueError:
            return [("info", "Агент подивився на знімки, але відповів не тим форматом")], tokens
        tuned = palette.adjust_file(godot_dir, levels[0], data.get("fx"))
        extra = [("ai", f"🎨 Після знімка художник підкрутив: {tuned}")] if tuned else []
        problems = [str(x)[:200] for x in (data.get("problems") or []) if str(x).strip()][:8]
        notes = root / "design" / "visual_notes.md"
        if problems:
            notes.parent.mkdir(parents=True, exist_ok=True)
            notes.write_text(f"# Що агент побачив на знімках (розділ {s.get('chapter', 1)}, коло {s['lap']})\n\n"
                             + "\n".join(f"- {p}" for p in problems) + "\n", encoding="utf-8")
            return [("ai", f"👁 Агент подивився на рівень ({len(images)} знімк.): помітив " + "; ".join(problems[:4])
                     + " — виправлю в наступному колі")] + extra, tokens
        notes.unlink(missing_ok=True)
        good = str(data.get("good", "")).strip()
        return [("ai", f"👁 Агент подивився на рівень ({len(images)} знімк.): видимих проблем немає"
                 + (f" · {good[:120]}" if good else ""))] + extra, tokens

    # ---------------------------------------------------------------- Оцінка
    def _review(self, s: dict) -> StepResult:
        n, total = int(s.get("chapter", 1)), int(s.get("chapter_count", 1))
        after = (f"прийняти розділ (агент почне розділ {n + 1})" if n < total else "прийняти розділ (це останній — гру завершено)")
        return StepResult("wait", [("human", f"Розділ {n} «{s['version_title']}» · коло {s['lap']} готовий. Пограйте й "
                                              f"подивіться сцену, тоді вирішіть: {after} чи повернути з побажаннями.")])

    # ================================================================ застосування (головний потік)
    def apply(self, r: StepResult) -> None:
        run = self.run
        run.tokens_in += r.tokens[0]
        run.tokens_out += r.tokens[1]
        if run.root:                     # крок завершено — витрати вже в лічильнику
            (Path(run.root) / "agent" / "inflight.json").unlink(missing_ok=True)
        for kind, text in r.log:
            run.log(kind, text)
        if r.passport_updates and self.orc.passport:
            for k, v in r.passport_updates.items():
                if not self.orc.passport.values.get(k, "").strip():
                    self.orc.passport.values[k] = v
            self.orc.save_passport(self.orc.passport)
        if r.design_file:
            run.design_file = r.design_file
        if r.scripts:
            self.last_scripts = r.scripts
        link = getattr(self.orc, "godot_link", None)
        if r.godot and link:
            link.apply_level(r.godot)

        if r.then == "next":
            run.next_stage()
        elif r.then in ("retry", "back_build"):
            run.attempts += 1
            prev = list(run.last_errors)
            run.last_errors = r.errors
            signal = scope.on_retry(run, prev, r.errors) if run.attempts < MAX_ATTEMPTS else ""
            if signal:
                run.log("scope", signal)
            if run.attempts >= MAX_ATTEMPTS:
                run.set_status(STUCK)
                run.log("fail", f"Після {MAX_ATTEMPTS} спроб помилки лишилися — потрібна ваша допомога "
                                "(напишіть побажання на «Оцінці» або виправте код у вкладці «Код»)")
            elif r.then == "back_build":
                run.goto("build", f"Малий цикл: повертаюся до будівництва, спроба {run.attempts + 1} з {MAX_ATTEMPTS}")
            else:
                run.log("back", f"Повторюю етап, спроба {run.attempts + 1} з {MAX_ATTEMPTS}")
        elif r.then == "wait":
            run.set_status(WAITING)
        elif r.then == "stuck":
            run.set_status(STUCK)
        elif r.then == "budget":
            run.set_status(BUDGET)
        run.save()
