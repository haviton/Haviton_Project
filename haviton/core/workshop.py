"""Майстерня моделей: агент повністю керує Blender і будує моделі світу в одному стилі гри.

Як працює одна модель:
  1. ШІ отримує опис («хата-мазанка…») і довідку бібліотеки hv_blender → пише короткий скрипт для Blender;
  2. Blender у фоні виконує скрипт → .glb (формат гри) + знімки з трьох боків;
  3. помилка в скрипті → ШІ бачить текст помилки й виправляє (до 3 спроб);
  4. ШІ з зором дивиться на знімки: «це справді воно? що виправити?» → ще одне коло, якщо треба;
  5. готове лягає в бібліотеку Haviton (переходить у наступні ігри) і в теку гри.

Персонажів і тварин Майстерня робить «живими»: бібліотека ставить скелет і рухи (стоїть, іде, біжить, стрибає,
замах) за назвами частин. Не вийшло — агент бере модель з бібліотек.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

LIB_FILE = Path(__file__).resolve().parent.parent / "workshop" / "hv_blender.py"
NOT_FOR_WORKSHOP = ("персонажі", "тварини")        # корені таксономії «живих» — Майстерня робить їх зі скелетом
MAX_WORKSHOP = 10                                  # моделей за одне будівництво (кожна — 1–3 хв)
STYLE_DEFAULT = "казковий низькополігональний (low poly), м'які кольори, як у мультфільмі"
CREDIT = "Haviton · Майстерня Blender"

API_DOC = """Бібліотека hv_blender (усе вже імпортовано: from hv_blender import *). Одиниці — метри, Z угору, земля z=0.
reset(seed)                                   — порожня сцена (першим рядком після імпорту)
material(колір, jitter=0.0, rough=0.85)      — колір: назва з палітри або (r,g,b) 0..1; jitter — розкид відтінку 0..0.1
box(name, (x,y,z розмір), (x,y,z центр), mat, rot=(0,0,0) градуси, bevel=0.0)
cyl(name, radius, height, (центр), mat, verts=10, rot=(0,0,0), radius_top=None, bevel=0.0)  — циліндр/конус, вісь Z
blob(name, radius, (центр), mat, scale=(1,1,1), detail=1, wobble=0.12)  — кругляк: камінь, крона, кущ, хліб
rod(name, (точка a), (точка b), radius, mat, verts=6)                   — палиця, лозина, мотузка
hip_roof(name, width, depth, height, (низ даху), mat, overhang=0.35, ridge=0.45, thickness=0.18) — чотирисхилий
gable_roof(name, width, depth, height, (низ даху), mat, overhang=0.15, thickness=0.08)        — двосхилий
tree(name, (основа), height=4.0, kind="листяне"|"ялинка")
mirror_x([об'єкти])                            — дзеркальні копії праворуч (вікна, віконниці; arm_l → arm_r)
living("людина" | "чотирилапе" | "птах" | "котиться" | "стрибає") — ЖИВА модель: скелет і рухи (idle, walk,
                                                 run, jump, attack) бібліотека зробить сама за назвами частин:
   людина: head…, arm_l…, arm_r…, leg_l…, leg_r… (усе інше — тулуб: сукня, пояс, кошик у руці → arm_r_basket)
   чотирилапе: head…, tail…, leg_fl…, leg_fr…, leg_bl…, leg_br… (передні/задні, ліві/праві)
   птах: head…, tail…, wing_l…, wing_r…, leg_l…, leg_r…
   котиться (Колобок, м'яч) і стрибає (без рук і ніг: ожила піч, лялька, гриб) — назви частин будь-які
finish(NAME, OUT)                              — ОСТАННІМ рядком: експорт .glb і знімки
Палітра: {palette}"""

SYSTEM = """Ти — 3D-художник ігор. Пишеш короткі скрипти Python для Blender на бібліотеці hv_blender.
Правила:
- Стиль гри: {style}. Усі моделі гри мають виглядати як від одного художника: лише кольори з палітри
  (або близькі), фаски bevel 0.02–0.08 на дерев'яних і кам'яних частинах, без дрібних деталей менших за 3 см.
- Реальний розмір у метрах (людина 1.7 м, двері 2 м, стіл 0.75 м). Модель стоїть на землі (z=0), центр — x=0, y=0.
- Одна річ, а не сцена (без землі, неба, світла, камер — їх додає бібліотека).
- Багата, впізнавана форма: 15–80 частин, характерні деталі (ручки, обручі, дошки, каміння, візерунок).
- Лише функції бібліотеки й стандартний math/random. Жодних файлів, мережі, bpy.ops — крім того, що вже в бібліотеці.
- Відповідай ЛИШЕ кодом у блоці ```python … ```. Структура:
```python
import os, sys, math
sys.path.insert(0, os.environ["HV_LIB"])
from hv_blender import *
reset(seed=1)
# … частини моделі …
finish(os.environ["HV_NAME"], os.environ["HV_OUT"])
```
{api}"""


@dataclass
class Result:
    ok: bool
    name: str = ""
    glb: str = ""
    shots: list = field(default_factory=list)
    script: str = ""
    size_m: list = field(default_factory=list)
    triangles: int = 0
    notes: list = field(default_factory=list)
    seconds: float = 0.0


def library_dir() -> Path:
    from .config import config_dir
    d = config_dir() / "workshop"
    d.mkdir(parents=True, exist_ok=True)
    return d


def slug(query: str) -> str:
    s = re.sub(r"[^0-9a-zA-Zа-яА-ЯіїєґІЇЄҐ]+", "_", query.strip().lower()).strip("_")
    return s[:48] or "model"


def suits(query: str, schema=None) -> bool:
    """Чи робити в Майстерні: так — і речі світу, і живих (персонажам і тваринам — скелет і рухи)."""
    return bool(str(query or "").strip())


MOTION = ("людина", "чотирилапе", "птах", "котиться", "стрибає")


def motion_from(why: str) -> str | None:
    """Позначка ШІ з дизайну: «… | живий: птах» → «птах»; «… | річ» → "" (точно нерухома); немає позначки → None."""
    low = str(why or "").lower()
    m = re.search(r"живий\W{0,3}(людина|чотирилап\w*|птах|котиться|стрибає)", low)
    if m:
        k = m.group(1)
        return "чотирилапе" if k.startswith("чотирилап") else k
    if re.search(r"(^|\|)\s*(річ|неживий|нерухом)", low):
        return ""
    return None


def living_kind(query: str, schema=None, why: str = "") -> str:
    """Як рухається модель: позначка ШІ з дизайну (вона розуміє казку), інакше — словник Haviton за назвою."""
    mark = motion_from(why)
    if mark is not None:
        return mark
    from .agent import animal_kind
    if animal_kind(query):
        k = animal_kind(query)
        return "птах" if k in ("bird", "chicken", "duck", "owl", "crow", "rooster") else \
            "" if k in ("fish", "snake") else "чотирилапе"
    try:
        if schema is None:
            from .taxonomy import schema as _schema
            schema = _schema()
        parts = str(schema.classify("models", query) or "").split("/")
    except Exception:  # noqa: BLE001
        return ""
    root = parts[1] if len(parts) > 1 else ""
    if root.startswith("персонажі"):
        return "людина"
    if root.startswith("тварини"):
        return "чотирилапе"
    return ""


ALIVE_RULES = {
    "людина": ("Це ЖИВА модель (людина): другим рядком після reset виклич living(\"людина\"). Стоїть прямо, обличчям "
               "до −Y, руки опущені вздовж тіла (не в боки), ноги прямі й трохи розставлені. Кожну руку й ногу роби "
               "окремими частинами з префіксами arm_l / arm_r / leg_l / leg_r (від плеча/стегна донизу, разом із "
               "кистю, взуттям і тим, що в руці: arm_r_basket), голову й усе на ній — head_… (head_hat, head_hair). "
               "Тулуб, одяг, пояс — будь-які інші назви. arm_l і leg_l — з боку x > 0, arm_r і leg_r — з боку x < 0."),
    "птах": ("Це ЖИВА модель (птах): другим рядком після reset виклич living(\"птах\"). Тіло вздовж Y, дзьоб до −Y. "
             "Крила — окремими частинами wing_l (x > 0) і wing_r (x < 0), складені вздовж тіла; лапки — leg_l / leg_r; "
             "голова, дзьоб, гребінець — head_…; хвіст — tail_…"),
    "котиться": ("Це ЖИВА модель, що котиться (як Колобок): другим рядком після reset виклич living(\"котиться\"). "
                 "Кругла, центр на висоті половини зросту, обличчя (очі, рот) — на боці −Y. Назви частин будь-які."),
    "стрибає": ("Це ЖИВА модель без рук і ніг (рухається підскоками): другим рядком після reset виклич "
                "living(\"стрибає\"). Стоїть на землі, обличчя чи перед — до −Y. Назви частин будь-які."),
    "чотирилапе": ("Це ЖИВА модель (чотирилапа тварина): другим рядком після reset виклич living(\"чотирилапе\"). "
                   "Тіло вздовж осі Y, морда до −Y. Лапи — окремими частинами leg_fl / leg_fr (передні), leg_bl / "
                   "leg_br (задні), від тулуба донизу до землі; голова й вуха — head_…; хвіст — tail_…"),
}


def palette_names() -> str:
    try:
        src = LIB_FILE.read_text(encoding="utf-8")
        m = re.search(r"PALETTE = \{(.*?)\n\}", src, re.S)
        return ", ".join(re.findall(r'"([^"]+)":', m.group(1))) if m else ""
    except OSError:
        return ""


def system_prompt(style: str = "") -> str:
    return SYSTEM.format(style=style or STYLE_DEFAULT, api=API_DOC.format(palette=palette_names()))


def extract_script(text: str) -> str:
    """Код зі відповіді ШІ (блок ```python … ``` або весь текст, якщо блоку немає)."""
    m = re.search(r"```(?:python)?\s*\n(.*?)```", text or "", re.S)
    code = (m.group(1) if m else text or "").strip()
    if "hv_blender" not in code or "finish(" not in code:
        return ""
    return code + "\n"


BANNED = ("import subprocess", "import socket", "urllib", "requests", "open(", "os.system", "os.remove", "shutil",
          "__import__", "eval(", "exec(", "os.popen", "rmtree", "unlink")


def unsafe(code: str) -> str:
    """Скрипт ШІ виконується на комп'ютері розробника — лише моделювання, без файлів і мережі."""
    low = code.replace(" ", "")
    for b in BANNED:
        if b.replace(" ", "") in low:
            return b
    return ""


def run_blender(blender: str, code: str, out_dir: Path, name: str, timeout: int = 300,
                fast: bool = True) -> tuple[dict | None, str]:
    """Виконує скрипт агента в Blender (у фоні, без вікна). Повертає (довідку HV_WORKSHOP, хвіст журналу)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    script = out_dir / f"{name}.py"
    script.write_text(code, encoding="utf-8")
    env = dict(os.environ, HV_LIB=str(LIB_FILE.parent), HV_OUT=str(out_dir), HV_NAME=name,
               HV_SAMPLES="10" if fast else "24", HV_RES="480x360" if fast else "640x480")
    kw = {}
    if sys.platform.startswith("win"):
        kw["creationflags"] = 0x08000000          # без чорного вікна консолі
    try:
        p = subprocess.run([blender, "-b", "--factory-startup", "--python", str(script)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env, **kw)
        out = (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return None, f"Blender не встиг за {timeout} с — модель надто складна"
    except OSError as exc:
        return None, f"Blender не запустився: {exc}"
    info = None
    for ln in out.splitlines():
        if ln.startswith("HV_WORKSHOP "):
            try:
                import ast
                info = ast.literal_eval(ln[len("HV_WORKSHOP "):])
            except (ValueError, SyntaxError):
                info = None
    if info and Path(info.get("glb", "")).is_file():
        return info, ""
    tail = [ln for ln in out.splitlines() if ln.strip() and not ln.startswith(("Blender ", "Read prefs", "Fra:"))]
    err = "\n".join(tail[-12:])
    return None, err or "Blender не створив модель"


def build(ask, blender: str, query: str, why: str, out_dir: Path, style: str = "", feedback: str = "",
          prev_script: str = "", see=None, say=lambda _t: None, tries: int = 3, look_rounds: int = 1,
          alive: str = "", sketch_svg: str = "", sketch_png: str = "") -> Result:
    """Повний цикл однієї моделі. ask(system, messages) → текст; see(prompt, images) → текст (або None — без зору)."""
    t0 = time.time()
    name = slug(query)
    system = system_prompt(style)
    task = f"Зроби модель: «{query}»" + (f" — {why}" if why else "") + "."
    if alive in ALIVE_RULES:
        task += "\n" + ALIVE_RULES[alive]
    if sketch_svg:                      # ескіз, який розробник затвердив у «Характеристиці гри»
        task += ("\nРозробник затвердив ескіз (SVG). Бери з нього силует, пропорції, кольори й характерні деталі, "
                 "переклади фігури ескізу в об'ємні частини hv_blender:\n```svg\n" + sketch_svg[:7000] + "\n```")
    if prev_script and feedback:
        task += f"\nОсь попередній скрипт:\n```python\n{prev_script}```\nРозробник просить змінити: {feedback}"
    elif feedback:
        task += f"\nПобажання розробника: {feedback}"
    messages = [{"role": "user", "content": task}]
    notes: list[str] = []
    code = ""
    look = 0
    for attempt in range(tries + look_rounds):
        say(f"Майстерня · «{query}»: ШІ пише скрипт для Blender (спроба {attempt + 1})")
        reply = ask(system, messages)
        code = extract_script(reply)
        if not code:
            messages += [{"role": "assistant", "content": reply or ""},
                         {"role": "user", "content": "Потрібен лише код у блоці ```python``` з hv_blender і finish(...)."}]
            continue
        bad = unsafe(code)
        if bad:
            messages += [{"role": "assistant", "content": reply},
                         {"role": "user", "content": f"У скрипті заборонене «{bad}». Лише функції hv_blender."}]
            continue
        say(f"Майстерня · «{query}»: Blender будує модель")
        info, err = run_blender(blender, code, out_dir, name)
        if not info:
            notes.append(f"спроба {attempt + 1}: помилка Blender")
            messages += [{"role": "assistant", "content": reply},
                         {"role": "user", "content": f"Blender повідомив помилку:\n{err[-1500:]}\nВиправ скрипт."}]
            continue
        res = Result(True, name, info["glb"], info.get("shots", []), code, info.get("size_m", []),
                     int(info.get("triangles", 0)), notes, 0.0)
        if see is not None and look < look_rounds and res.shots:
            look += 1
            ref = [sketch_png] if sketch_png and Path(sketch_png).is_file() else []
            verdict = see(("Перше зображення — ескіз, який затвердив розробник; далі — " if ref else "Це ")
                          + f"знімки 3D-моделі «{query}» ({why}) з трьох боків. Стиль гри: {style or STYLE_DEFAULT}. "
                          + ("Чи модель схожа на ескіз (силует, пропорції, кольори, деталі)? " if ref else
                             "Чи впізнається річ, чи правильні пропорції й кольори? ")
                          + 'Відповідай ЛИШЕ JSON: {"добре": true/false, "виправити": "коротко що змінити"}',
                          ref + list(res.shots))
            m = re.search(r"\{.*\}", verdict or "", re.S)
            try:
                v = json.loads(m.group(0)) if m else {}
            except ValueError:
                v = {}
            fix = str(v.get("виправити") or v.get("fix") or "").strip()
            if v and not v.get("добре", v.get("ok", True)) and fix:
                notes.append(f"око агента: {fix}")
                messages += [{"role": "assistant", "content": reply},
                              {"role": "user", "content": f"Подивився на знімки: {fix}. Поправ скрипт."}]
                continue
        res.seconds = round(time.time() - t0, 1)
        return res
    return Result(False, name, notes=notes or ["ШІ не дала робочого скрипту"], script=code,
                  seconds=round(time.time() - t0, 1))


def save_to_library(res: Result, query: str, why: str = "", style: str = "") -> Path:
    """Готова модель → бібліотека Haviton (config/workshop/<назва>/): модель, скрипт, знімки, довідка."""
    d = library_dir() / res.name
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    shutil.copy2(res.glb, d / f"{res.name}.glb")
    (d / "script.py").write_text(res.script, encoding="utf-8")
    shots = []
    for s in res.shots:
        if Path(s).is_file():
            shutil.copy2(s, d / Path(s).name)
            shots.append(Path(s).name)
    meta = {"query": query, "why": why, "style": style or STYLE_DEFAULT, "size_m": res.size_m,
            "triangles": res.triangles, "shots": shots, "made": time.strftime("%Y-%m-%d %H:%M"), "credit": CREDIT}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def library_items() -> list[dict]:
    out = []
    for meta in sorted(library_dir().glob("*/meta.json")):
        try:
            m = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        glb = meta.parent / f"{meta.parent.name}.glb"
        if glb.is_file():
            m["dir"] = str(meta.parent)
            m["glb"] = str(glb)
            out.append(m)
    return out


def find_in_library(query: str, style: str = "") -> dict | None:
    """Вже зроблена модель для цього запиту (той самий запит або всі його слова в назві) — береться миттєво."""
    words = [w for w in re.split(r"[\s_\-]+", query.lower()) if len(w) > 2]
    best = None
    for m in library_items():
        q = str(m.get("query", "")).lower()
        if style and m.get("style") and m["style"] != style:
            continue
        if q == query.lower():
            return m
        hay = q + " " + Path(m["dir"]).name.replace("_", " ")
        if words and all(w in hay for w in words):
            best = best or m
    return best


def to_game(item: dict | Result, root: Path) -> str:
    """Копія моделі в теку гри (assets/models/<назва>/) і запис у титри. Повертає шлях відносно гри."""
    glb = Path(item.glb if isinstance(item, Result) else item["glb"])
    name = glb.stem
    d = Path(root) / "assets" / "models" / name
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(glb, d / glb.name)
    from ..connectors.library import add_credit
    rel = (d / glb.name).relative_to(Path(root)).as_posix()
    add_credit(Path(root), {"file": rel, "name": name.replace("_", " "), "source": "Haviton", "url": "",
                            "author": CREDIT, "license": "власна модель (Майстерня)"})
    return (d / glb.name).relative_to(Path(root)).as_posix()
