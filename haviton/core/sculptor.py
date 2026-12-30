"""Скульптор-агент: ліпить те, чого немає серед готових фігур, — так, як це робить людина-художник.

Замовлення (назва, роль, розмір) → зразки з бібліотеки, найближчі до речі → рецепт від ШІ → перевірка числами
(мало частин, один колір, щось висить у повітрі) → знімок із двох боків → ШІ дивиться й виправляє.
Простою коробкою нічого мовчки не підмінюємо: що не вдалося, лишається в design/sculpt_notes.json і видно на «Карті».
Рецепти зберігаються в design/sculpt.json — удруге за них не платимо.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from . import recipes, safe_io, sculpt

BATCH = 4                   # скільки фігур в одному замовленні: більше — і ШІ починає економити на деталях
TRIES = 2                   # скільки разів просимо ту саму фігуру, якщо рецепт не годиться
LOOKS = 2                   # скільки разів ШІ дивиться на знімок і виправляє
MAX_LEVEL = 40              # запобіжник: більше нових фігур за один рівень не замовляємо
MIN_PARTS = 8
LIMIT = 12000               # токенів на відповідь
NOTES = "design/sculpt_notes.json"
RECIPES = "design/sculpt.json"

FORMAT = (
    '{"recipes": {"ключ зі списку": {"colors": {"a": "#8a5a33", "b": "#e6c23a"}, "parts": [ ... ]}}}\n'
    "Координати в метрах: y = 0 — земля, x — вправо, перед фігури дивиться в бік −z. Частини (поле s):\n"
    '- {"s":"box","at":[x,y,z центр],"size":[ш,в,г],"rot":[градуси x,y,z],"bevel":0.03,"color":"a"}; так само cylinder, cone, pyramid, prism (двосхилий '
    "дах, гребінь уздовж x), ball (еліпсоїд);\n"
    '- {"s":"tube","path":[[x,y,z],...],"r":0.1,"r2":0.05,"color":"a"} — гнучка трубка: шия, хвіст, рука, гілка, мотузка;\n'
    '- {"s":"torus","at":[...],"r":0.5,"r2":0.05} — кільце, лежить горизонтально; {"s":"plate","points":[[x,y],...],"at":[...],"thick":0.04} — пласка '
    "деталь за контуром у площині XY: крило, вітрило, плавник.\n"
    'Додатково: "join":"b" — м\'які частини (ball, tube) з однаковим join зливаються в одне гладке тіло; '
    '"mirror":true — дзеркальна копія по x (пиши лише праву сторону, x > 0); "repeat":{"n":8,"ring":true} — по колу навколо осі y, або '
    '{"n":5,"step":[dx,dy,dz]}; "glow":true — світиться; "bone":"leg_r" / "arm_r" — рухома нога чи рука (з mirror ліва з\'явиться сама; у '
    "чотирилапих передні лапи — arm_r, задні — leg_r).\n"
)

# Досвід, з яким зроблено готові фігури Haviton (Колобок, звірі, корабель, замок)
CRAFT = (
    "ЯК ЛІПИТИ (порядок роботи художника):\n"
    "1. СИЛУЕТ. Спершу назви собі 2–3 ознаки, за якими річ упізнають навіть чорною тінню (телескоп — довга похила труба на тринозі; "
    "лисиця — гостра морда, великі вуха, пишний хвіст). Саме їх зроби найбільшими й трохи перебільш.\n"
    "2. ПРОПОРЦІЇ — казкова іграшка: у живих голова 1/3–1/2 зросту, тіло округле, лапи короткі й товсті, шия коротка. У речей — "
    "справжні пропорції, але товстіші дрібні деталі, щоб їх було видно з 10 метрів.\n"
    "3. ТІЛО БЕЗ ШВІВ. Тулуб, голова, шия, лапи й хвіст живого — ball і tube з одним join одного кольору; сусідні частини заходять одна в "
    "одну на чверть розміру. Живіт, морда, щоки — інший колір, трохи виступають уперед (менше z).\n"
    "4. ОБЛИЧЧЯ дивиться в −z і лежить НА поверхні голови, а не всередині: білок, перед ним темна зіниця, перед нею маленький білий блиск "
    "вгорі; ніс, брови чи повіки, усмішка — тонка вигнута tube. Очі великі. Без обличчя герой мертвий.\n"
    "5. БУДОВА РЕЧІ. Збирай так, як її роблять насправді: основа, корпус, рухомі частини, кріплення. Кожна велика площина має щось своє: "
    "дошки, обручі, заклепки, вікна, ручку, шов, смугу іншого кольору. Гола коробка чи куля — брак.\n"
    "6. КОЛЬОРИ: 4–6, теплі й чисті, один головний, один темніший того ж тону для низу й країв, один яскравий акцент. Не чорний і не "
    "чисто сірий.\n"
    "7. ОПОРА. Найнижча точка — y = 0, ноги чи дно на землі. Кожна частина торкається сусідньої: перевір числа at ± size/2.\n"
    "8. ПЕРЕВІР СЕБЕ: 15–45 частин; прибери подумки назву — чи впізнає дитина, що це? Якщо ні, додай те, чого бракує.\n"
)

# зразок до замовлення: найближчий родич із готових
_KIN = (
    (("дракон", "змі", "ящ", "птах", "птиц", "орел", "сова", "ворон", "крил", "фенікс", "грифон", "пегас", "drak", "ptah", "bird", "dragon"), ("dragon", "parrot")),
    (("риб", "кит", "дельф", "медуз", "краб", "черепах", "морськ", "ryb", "fish", "whale"), ("shark", "octopus")),
    (("їж", "миш", "зай", "кріл", "білк", "крот", "борсук", "хом", "mole", "rabbit"), ("hedgehog", "monkey")),
    (("робот", "машиніст", "залізн", "механ", "лицар", "robot", "mech"), ("robot", "monster")),
    (("жук", "бджол", "мурах", "комах", "метел", "павук", "bug", "bee"), ("spider", "parrot")),
    (("корабел", "човен", "пліт", "яхт", "підводн", "субмарин", "судн", "ship", "boat"), ("ship",)),
    (("машин", "авто", "мотоц", "велосипед", "трактор", "танк", "карет", "візок", "сани", "car", "bike", "truck"), ("car", "cart")),
    (("літак", "гелікоптер", "вертол", "дирижабл", "куля повітр", "супутник", "plane", "balloon"), ("plane", "rocket")),
    (("будин", "палац", "храм", "церк", "фабрик", "завод", "вокзал", "театр", "крамн", "намет", "palace", "house", "temple"), ("cottage", "lighthouse")),
)


def _kin(m: dict) -> tuple[str, ...]:
    name = f"{m.get('name', '')} {m.get('key', '')}".lower()
    for keys, got in _KIN:
        if any(w.startswith(k) for w in re.split(r"[\s_\-]+", name) for k in keys):
            return got
    if m.get("role") in ("player", "npc", "enemy", "boss", "critter"):
        return ("giraffe", "monster")
    big = max([float(x) for x in m.get("size") or [1]] or [1])
    return ("windmill", "cottage") if big > 4 else ("telescope", "time_machine") if big > 0.9 else ("lantern", "treasure")


def samples(need: list[dict], n: int = 3) -> str:
    """Готові рецепти, найближчі до замовлення, — щоб ШІ бачив рівень деталей, а не вигадував з нуля."""
    names: list[str] = []
    for i in range(2):                                  # спершу по найближчому родичу на кожну річ, потім другі
        for m in need:
            kin = _kin(m)
            if i < len(kin) and kin[i] not in names:
                names.append(kin[i])
    out = []
    for nm in names[:n]:
        fn = getattr(recipes, nm, None)
        if fn:
            out.append(f"{nm}: " + json.dumps(_round(fn()), ensure_ascii=False, separators=(",", ":")))
    return "\n".join(out)


def _round(v):
    if isinstance(v, float):
        return round(v, 3)
    if isinstance(v, dict):
        return {k: _round(x) for k, x in v.items()}
    return [_round(x) for x in v] if isinstance(v, (list, tuple)) else v


def prompt(title: str, desc: str, need: list[dict]) -> str:
    """Замовлення для ШІ. need: [{key, name, role, size, why?, before?, wish?}]."""
    rows = []
    for m in need:
        row = f'- "{m["key"]}" — {m["name"]} (роль {m["role"]}, приблизний розмір {m["size"]} м)'
        if m.get("quote"):
            row += "\n  У творі: " + m["quote"].replace("\n", " ")[:800]
        if m.get("look"):
            row += "\n  Вигляд: " + str(m["look"])[:500]
        if m.get("facts"):
            row += "\n  Довідка з інтернету (лише опис вигляду; якщо це не про ту річ — не зважай): " + str(m["facts"]).replace("\n", " ")[:1500]
        if m.get("shots"):
            row += "\n  Світлини цієї речі: №" + ", №".join(map(str, m["shots"])) + " — візьми з них форму, пропорції й кольори, але в казковому стилі гри"
        if m.get("invent"):
            row += ("\n  Ніде не описано — ВИГАДАЙ сам: за звучанням назви, роллю й духом твору. Визнач одну головну ознаку й зроби істоту чи річ "
                    "такою, щоб її запам'ятали.")
        if m.get("wish"):
            row += f"\n  Побажання людини — виконай обов'язково: {str(m['wish'])[:400]}"
        if m.get("why"):
            row += f"\n  Попередня спроба не годиться: {str(m['why'])[:400]}"
        if m.get("before"):
            row += "\n  Попередній рецепт (виправ його): " + json.dumps(_round(m["before"]), ensure_ascii=False, separators=(",", ":"))[:9000]
        rows.append(row)
    return ("[[stage:sculpt]] Ти — скульптор ігрових фігур. Опиши кожну річ чи героя рецептом із частин. Відповідай ЛИШЕ JSON:\n"
            + FORMAT + CRAFT + "\nЗРАЗКИ готових фігур гри (тримай цей рівень або кращий; форму не копіюй, якщо річ інша):\n" + samples(need)
            + "\n\nПобажання людини — обов'язкове; твір, інтернет і світлини — підказки: збережи зміст і впізнаваність, решта — твоя уява."
            + f"\n\nТвір: {title}\nРівень: {desc[:800]}\n\nЩо зліпити:\n" + "\n".join(rows))


# ------------------------------------------------------------------ перевірка числами
def _boxes(r: dict) -> list[tuple[np.ndarray, np.ndarray, bool]]:
    """Габарити кожної частини з копіями (наближено, з запасом)."""
    out = []
    for p in r["parts"]:
        at = np.array(p["at"], float)
        if p["s"] == "tube":
            pts, pad = np.array(p["path"], float), max(p["r"], p["r2"])
            lo, hi = pts.min(0) - pad, pts.max(0) + pad
        else:
            if p["s"] == "torus":
                h = np.array([p["r"] * 1.2, p["r"] * 0.2, p["r"] * 1.2]) if p["r2"] == p["r"] else np.array([p["r"] + p["r2"], p["r2"], p["r"] + p["r2"]])
                a, b = -h, h
            elif p["s"] == "plate":
                q = np.array(p["points"], float)
                a, b = np.array([*q.min(0), -p["thick"] / 2]), np.array([*q.max(0), p["thick"] / 2])
            else:
                b = np.array(p["size"], float) / 2
                a = -b
            m = sculpt._rot(p["rot"])
            c, h = m @ ((a + b) / 2), np.abs(m) @ ((b - a) / 2)
            lo, hi = at + c - h, at + c + h
        for rm, off, flip in sculpt._copies(p):
            c, h = rm @ ((lo + hi) / 2) + off, np.abs(rm) @ ((hi - lo) / 2)
            if flip:
                c = c * np.array([-1.0, 1, 1])
            out.append((c - h, c + h, p["glow"]))
    return out


def problem(recipe) -> str:
    """Чому рецепт не годиться (порожньо — годиться)."""
    r = sculpt.clean(recipe)
    if r is None:
        return "рецепт не читається: потрібні colors і parts"
    boxes = _boxes(r)
    if len(boxes) < MIN_PARTS:
        return f"лише {len(boxes)} частин — це майже проста фігура; потрібно 15–45 частин із деталями"
    if len({p["color"] for p in r["parts"]}) < 2:
        return "усе одного кольору — потрібно 4–6 кольорів"
    lo, hi = np.min([b[0] for b in boxes], 0), np.max([b[1] for b in boxes], 0)
    span = float((hi - lo).max())
    if (hi - lo).min() < span * 0.015:
        return "фігура пласка, як аркуш, — потрібен об'єм"
    tol, left = span * 0.03, set(range(1, len(boxes)))
    front = [0]
    while front:                                       # від першої частини йдемо по дотиках
        a = boxes[front.pop()]
        near = [i for i in left if np.all(boxes[i][0] <= a[1] + tol) and np.all(a[0] <= boxes[i][1] + tol)]
        left.difference_update(near)
        front += near
    air = [i for i in left if not boxes[i][2]]          # сяйво, іскри й зорі можуть висіти
    if air and len(boxes) - len(air) < len(air):        # перша частина сама виявилась осторонь
        air = air[:1]
    if air:
        c = (boxes[air[0]][0] + boxes[air[0]][1]) / 2
        return f"{len(air)} частин не торкаються решти (наприклад, біля точки {[round(float(x), 2) for x in c]}) — з'єднай їх із фігурою"
    try:
        sculpt.pack(r)
    except (ValueError, IndexError, MemoryError, np.linalg.LinAlgError):
        return "з цього рецепта не вийшла поверхня — спрости злиті частини"
    return ""


# ------------------------------------------------------------------ відповідь ШІ
def _json(text: str) -> dict:
    from .agent import _json_from
    try:
        d = _json_from(text)
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _norm(k) -> str:
    return re.sub(r"[^\w]+", " ", str(k).lower()).strip()


def answers(data: dict, need: list[dict]) -> dict:
    """Рецепти з відповіді за ключами замовлення (ШІ може трохи змінити ключ)."""
    got = data.get("recipes") if isinstance(data.get("recipes"), dict) else data
    by = {_norm(k): v for k, v in got.items() if isinstance(v, dict)}
    out = {}
    for m in need:
        v = by.get(_norm(m["key"])) or by.get(_norm(m["name"]))
        if v is None and len(need) == 1:
            v = next(iter(by.values()), None) if "parts" not in got else got
        if v is not None:
            out[m["key"]] = v
    return out


def load(root: Path, rel: str) -> dict:
    d, _n = safe_io.read_json(Path(root) / rel, default=None)
    return d if isinstance(d, dict) else {}


def save(root: Path, rel: str, data: dict) -> None:
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    safe_io.write_text(path, json.dumps(data, ensure_ascii=False))


def make(root: Path, title: str, desc: str, need: list[dict], ask, look=None, say=None) -> tuple[dict, list[str], list[str]]:
    """Ліпить замовлення. ask(запит) → (чи вдалося, текст); look(запит, знімок) → те саме, або None — без зору.
    Повертає (рецепти гри, що вдалося, що ні)."""
    root = Path(root)
    own, notes = load(root, RECIPES), load(root, NOTES)
    good, bad = [], []
    need = need[:MAX_LEVEL]
    for at in range(0, len(need), BATCH):
        part = [dict(m) for m in need[at:at + BATCH]]
        names = {m["key"]: m["name"] for m in part}
        ready: dict[str, dict] = {}
        todo, dead = part, False
        for t in range(TRIES):
            if say:
                say(("Скульптор ліпить: " if not t else "Скульптор переробляє: ") + ", ".join(m["name"] for m in todo))
            shots = []
            for m in todo:                                # світлини-довідки — щоб агент бачив справжню річ
                m["shots"] = []
                for p in m.get("pics") or []:
                    if look and (root / p).is_file():
                        shots.append(root / p)
                        m["shots"].append(len(shots))
            text = prompt(title, desc, todo)
            ok, text = look(text, shots) if shots else ask(text)
            if not ok and shots:                          # світлини не пройшли — замовляємо словами
                ok, text = ask(prompt(title, desc, [dict(m, shots=[]) for m in todo]))
            if not ok:
                dead = True
                for m in todo:
                    m["why"] = "ШІ не відповів"
                break
            got, left = answers(_json(text), todo), []
            for m in todo:
                m["why"] = problem(got[m["key"]]) if m["key"] in got else "у відповіді немає цієї фігури"
                if m["why"]:
                    if m["key"] in got and sculpt.clean(got[m["key"]]):
                        m["before"] = got[m["key"]]
                    left.append(m)
                else:
                    ready[m["key"]] = got[m["key"]]
            todo = left
            if not todo:
                break
        doubts = _review(root, title, ready, names, look, say) if look and ready else {}
        for k, r in ready.items():
            own[k] = sculpt.clean(r)
            if k in doubts:
                notes[k] = {"name": names[k], "why": doubts[k], "made": True}
            else:
                notes.pop(k, None)
            good.append(names[k])
        for m in todo:
            notes[m["key"]] = {"name": m["name"], "why": m["why"], "made": False}
            bad.append(m["name"])
        save(root, RECIPES, own)                          # оплачене зберігаємо одразу
        save(root, NOTES, notes)
        if dead:                                          # ШІ недоступний — решту не мучимо, наступного разу
            bad += [m["name"] for m in need[at + BATCH:]]
            break
    return own, good, bad


def _review(root: Path, title: str, ready: dict, names: dict, look, say) -> dict:
    """ШІ дивиться на свої фігури й виправляє. Змінює ready; повертає {ключ: що й далі не так}."""
    doubts: dict[str, str] = {}
    keys = list(ready)
    for n in range(LOOKS):
        shot = snapshot(root, [ready[k] for k in keys])
        if shot is None:
            return doubts
        if say:
            say("Скульптор дивиться на свою роботу" + (" ще раз" if n else ""))
        rows = "\n".join(f'№{i} "{k}" — {names[k]}: ' + json.dumps(_round(ready[k]), ensure_ascii=False, separators=(",", ":")) for i, k in enumerate(keys, 1))
        ok, text = look("[[stage:sculpt_review]] На знімку фігури, які ти зліпив для гри за твором «" + title + "»: зліва направо №1…, верхній ряд — "
                        "спереду, нижній — збоку й ззаду. Подивись чесно, як вимоглива людина: чи впізнає дитина цю річ без підпису? Чи немає дірок, "
                        "частин у повітрі, перекошеного чи схованого обличчя, частин не на своєму місці, голих коробок і куль, злиття в одну пляму? "
                        "Інша уява, ніж у творі чи на світлині, — НЕ помилка: ok = false став лише за справжній брак.\n"
                        + CRAFT + "\nРЕЦЕПТИ:\n" + rows + "\n\nВідповідай ЛИШЕ JSON: "
                        '{"figures": [{"n": 1, "ok": true, "why": "що саме не так, коротко"}], "recipes": {"ключ": ПОВНИЙ виправлений рецепт}} — '
                        "recipes лише для тих, де ok = false. Формат рецепта:\n" + FORMAT, [shot])
        if not ok:
            return doubts
        data = _json(text)
        fixes, again = answers({"recipes": data.get("recipes") or {}}, [{"key": k, "name": names[k]} for k in keys] + [{"key": "", "name": ""}]), []
        for f in data.get("figures") or []:
            i = f.get("n") if isinstance(f, dict) else None
            if not isinstance(i, int) or not 1 <= i <= len(keys):
                continue
            k = keys[i - 1]
            if f.get("ok") is not False:
                doubts.pop(k, None)
                continue
            doubts[k] = str(f.get("why") or "не схоже")[:200]
            if k in fixes and not problem(fixes[k]):
                ready[k] = fixes[k]
                again.append(k)
        if not again:
            return doubts
        keys = again
        if n == LOOKS - 1:                                 # останнє виправлення вже ніхто не бачив — чесно скажемо людині
            for k in again:
                doubts[k] = "виправлено після знімка, гляньте самі (було: " + doubts[k] + ")"
    return doubts


# ------------------------------------------------------------------ знімок фігур
SHEET_GD = '''extends Node3D
const Props = preload("res://haviton/props.gd")

func _ready() -> void:
	var cfg = JSON.parse_string(FileAccess.get_file_as_string("res://sheet.json"))
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.72, 0.82, 0.9)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.75, 0.82, 0.95)
	env.ambient_light_energy = 0.55
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, 150, 0)
	sun.shadow_enabled = true
	sun.light_energy = 1.3
	add_child(sun)
	var figs: Array = cfg["files"]
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = 6.6
	add_child(cam)
	var step := 2.9
	for i in figs.size():
		var d: Array = figs[i]["dim"]
		var k := 2.2 / maxf(maxf(float(d[0]), float(d[2])), maxf(float(d[1]), 0.01))
		for row in 2:
			var x := ((figs.size() - 1) * 0.5 - i) * step
			var base := Vector3(x, 0.25 if row == 0 else -2.95, 0.0)
			var n: Node3D = Props.sculpted(str(figs[i]["file"]), float(d[1]) * k, 0.0)
			if n == null:
				continue
			n.position = base
			n.rotation.y = -0.45 if row == 0 else 2.2
			add_child(n)
			var plate := MeshInstance3D.new()
			var disc := CylinderMesh.new()
			disc.top_radius = 1.3
			disc.bottom_radius = 1.3
			disc.height = 0.06
			plate.mesh = disc
			var m := StandardMaterial3D.new()
			m.albedo_color = Color(0.55, 0.62, 0.5)
			plate.material_override = m
			plate.position = base + Vector3(0, -0.03, 0)
			add_child(plate)
			if row == 0:
				var l := Label3D.new()
				l.text = "%d" % (i + 1)
				l.font_size = 72
				l.outline_size = 16
				l.modulate = Color.WHITE
				l.outline_modulate = Color.BLACK
				l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
				l.no_depth_test = true
				l.position = base + Vector3(1.2, 2.5, 0)
				add_child(l)
	cam.position = Vector3(0, 4.2, -14)
	cam.look_at(Vector3(0, 0.05, 0))
	for i in 12:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(str(cfg["out"]))
	get_tree().quit()
'''
SHEET_TSCN = '''[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://sheet.gd" id="1"]

[node name="Sheet" type="Node3D"]
script = ExtResource("1")
'''
godot_exe = ""              # шлях до Godot (виставляє той, хто викликає make)


def snapshot(root: Path, figures: list[dict]) -> Path | None:
    """Знімок фігур (верхній ряд — спереду, нижній — збоку й ззаду) окремим маленьким проєктом Godot."""
    from ..bridge.godot_files import ensure_viewer
    from . import proc
    from .world_preview import godot_binary
    exe = godot_binary(godot_exe)
    if not exe or not Path(exe).exists():
        return None
    try:
        pdir = ensure_viewer(Path(root) / "agent" / "sculpt_view", "sheet")
        for old in (pdir / "haviton" / "sculpt").glob("*.bin"):
            old.unlink(missing_ok=True)
        files = []
        for i, r in enumerate(figures):
            got = sculpt.store(pdir, f"f{i}", r)
            if got is None:
                return None
            files.append({"file": got[0], "dim": got[1]})
        out = pdir / "sheet.png"
        out.unlink(missing_ok=True)
        (pdir / "sheet.gd").write_text(SHEET_GD, encoding="utf-8")
        (pdir / "sheet.tscn").write_text(SHEET_TSCN, encoding="utf-8")
        (pdir / "sheet.json").write_text(json.dumps({"files": files, "out": out.as_posix()}), encoding="utf-8")
        proc.run([exe, "--path", str(pdir), "--resolution", "1280x720", "--position", "-4000,-4000", "res://sheet.tscn"], timeout=90)
    except OSError:
        return None
    return out if out.is_file() else None


# ------------------------------------------------------------------ «Карта»: що не вдалося й «Переліпити»
def key_of(o: dict) -> str:
    return str(o.get("name", "") or o.get("id", "")).lower().strip()


def _doc(root: Path) -> dict:
    return load(root, "godot/haviton/level.json")


def unresolved(root: Path) -> list[dict]:
    """Речі всіх рівнів, які лишилися простою фігурою або викликали сумнів: [{id, name, level, why, made}]."""
    from . import casting
    doc, notes = _doc(root), load(root, NOTES)
    out = []
    for i, lv in enumerate(doc.get("levels") or [doc]):
        if not isinstance(lv, dict) or not isinstance(lv.get("objects"), list):
            continue
        plain = {m["key"] for m in casting.missing(lv)}
        seen: set[str] = set()
        for o in lv["objects"]:
            k = key_of(o) if isinstance(o, dict) else ""
            if not k or k in seen or not (k in plain or (notes.get(k, {}).get("made") and o.get("shape") == "sculpt")):
                continue
            seen.add(k)
            out.append({"id": str(o.get("id", "")), "name": str(o.get("name") or o.get("item") or o.get("id")), "level": i + 1,
                        "why": str(notes.get(k, {}).get("why", "")), "made": k not in plain})
    return out


def redo(root: Path, oid: str, level: int, title: str, wish: str, ask, look=None, book: str = "", web=None, online: bool = True,
         say=None) -> tuple[bool, str]:
    """Переліпити одну річ з рівня (і всі такі самі в грі). Повертає (чи вийшло, що сказати людині)."""
    from . import casting, lore
    root = Path(root)
    urls, wish = lore.links(wish)                           # посилання в побажанні — теж джерело
    doc = _doc(root)
    levels = doc.get("levels") or [doc]
    objs = levels[level - 1].get("objects", []) if 0 < level <= len(levels) else []
    o = next((x for x in objs if isinstance(x, dict) and str(x.get("id")) == oid), None)
    if o is None:
        return False, "Цієї речі вже немає в рівні"
    if o.get("role") in ("terrain", "water"):
        return False, "Землю й воду гра малює сама — переліпити їх не можна"
    key = key_of(o)
    own = load(root, RECIPES)
    item = {"key": key, "name": str(o.get("name") or o.get("item") or oid.replace("_", " ")), "role": str(o.get("role", "decor")),
            "size": casting._nums((o.get("was") or {}).get("size") or o.get("size"), (1, 1, 1)), "wish": wish.strip()}
    if own.get(key):
        item["before"] = own[key]
        if not wish.strip():
            item["why"] = load(root, NOTES).get(key, {}).get("why") or "людині не сподобалося — зроби виразніше й детальніше"
    lore.study(root, title, [item], ask, book, web, online, say)
    if urls and online:
        page = "\n".join(t for t in map(lore.from_link, urls) if t)
        if page:
            item.update(facts=page + "\n" + item.get("facts", ""), invent=False)
        else:
            return False, "Посилання не відкрилося — перевірте адресу або опишіть річ словами"
    _own, good, _bad = make(root, title, str(levels[level - 1].get("title", "")), [item], ask, look)
    note = load(root, NOTES).get(key, {})
    if not good:
        return False, f"«{item['name']}» не вийшло: {note.get('why', 'ШІ не впорався')}"
    apply(root, key)
    return True, f"«{item['name']}» переліплено" + (f" — {note['why']}" if note.get("why") else "")


def apply(root: Path, key: str) -> int:
    """Ставить новий рецепт на всі однойменні речі гри."""
    from . import casting
    root = Path(root)
    doc, n, ids = _doc(root), 0, set()
    for lv in doc.get("levels") or [doc]:
        for o in lv.get("objects", []) or []:
            if not isinstance(o, dict) or key_of(o) != key or o.get("role") in ("terrain", "water"):
                continue
            now, p = casting._nums(o.get("size"), (1, 1, 1)), casting._nums(o.get("position"), (0, 0, 0))
            was = casting._nums((o.get("was") or {}).get("size"), now)
            low = max(p[1] - now[1] / 2, 0.0)              # низ лишається там, де був
            for k in ("file", "asset", "fit", "human", "mat"):
                o.pop(k, None)
            o.update(shape="box", size=was, position=[p[0], round(low + was[1] / 2, 3), p[2]])
            ids.add(str(o.get("id")))
            n += 1
    if not n:
        return 0
    if doc.get("levels"):
        doc["objects"] = doc["levels"][0].get("objects", [])
    looks = load(root, "design/manual_appearance.json")
    for k, v in looks.items():                              # давніший ручний вибір моделі поступається новій фігурі
        if k.split("|", 1)[-1] in ids and isinstance(v, dict):
            for f in ("asset", "shape", "kind"):
                v.pop(f, None)
    if looks:
        save(root, "design/manual_appearance.json", looks)
    safe_io.write_text(root / "godot" / "haviton" / "level.json", json.dumps(doc, ensure_ascii=False, indent=1))
    casting.recast_file(root / "godot")
    return n
