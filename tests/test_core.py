"""Швидкі перевірки ядра Haviton без вікон і без Godot (запускаються першими в збірці)."""

import os
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
TMP = Path(tempfile.mkdtemp())
os.environ["APPDATA"] = str(TMP / "appdata")

from haviton.connectors.ai_model import AIModelConnector  # noqa: E402
from haviton.core import ai_client, config, safe_io, script_guard  # noqa: E402
from haviton.core.agent import Agent, BudgetStop  # noqa: E402
from haviton.core.fake_model import SPIN_OK  # noqa: E402

checks = 0


def _mini_glb() -> bytes:
    """Найменший справжній .glb (лише заголовок і JSON) — для підробних бібліотек у тестах."""
    import json as _j, struct as _s
    js = _j.dumps({"asset": {"version": "2.0"}}).encode()
    js += b" " * (-len(js) % 4)
    return b"glTF" + _s.pack("<II", 2, 20 + len(js)) + _s.pack("<II", len(js), 0x4E4F534A) + js


_GLB = _mini_glb()

def ok(cond, what):
    global checks
    assert cond, what
    checks += 1


# --- 1. охорона скриптів ШІ ---
g = TMP / "godot"
ok(script_guard.safe_path(g, "scripts/door.gd") == (g / "scripts/door.gd").resolve(), "звичайний шлях")
ok(script_guard.safe_path(g, "res://scripts/sub/a.gd") is not None, "шлях res://")
for bad in ("C:/Windows/x.gd", "/etc/x.gd", "scripts/../../x.gd", "scripts/a.txt", "haviton/game.gd", "..\\x.gd"):
    ok(script_guard.safe_path(g, bad) is None, f"недозволений шлях пропущено: {bad}")
ok(script_guard.problems(SPIN_OK) == [], "чесний скрипт відхилено")
for bad_code in ('extends Node\nfunc _ready():\n\tOS.execute("cmd", [])',
                 'extends Node\nfunc _ready():\n\tvar f = FileAccess.open("C:/a", FileAccess.WRITE)',
                 'extends Node\nfunc _ready():\n\tvar h = HTTPRequest.new()',
                 'extends Node\nfunc _ready():\n\tvar e = Expression.new()',
                 'extends Node\nfunc _ready():\n\tload("user://x.gd")',
                 'extends CharacterBody3D\nfunc _ready():\n\tpass'):
    ok(script_guard.problems(bad_code), f"небезпечний скрипт пропущено: {bad_code.splitlines()[-1]}")
ok(script_guard.problems('extends Node\n# OS.execute у коментарі — не страшно\nfunc _ready():\n\tpass') == [],
   "коментар з OS.execute не має блокувати")

# --- 2. надійні запити ---
seq = []


def fake_post(url, headers, body, timeout):
    x = seq.pop(0)
    if isinstance(x, Exception):
        raise x
    return x


ai_client._post = fake_post
ai_client.RETRY_DELAYS = (0, 0, 0, 0)
reply_ok = {"content": [{"type": "text", "text": "гаразд"}], "usage": {"input_tokens": 3, "output_tokens": 4},
            "stop_reason": "end_turn"}
seq[:] = [HTTPError("u", 529, "overloaded", {}, None), URLError("reset"), reply_ok]
r = ai_client.ask("Anthropic (Claude)", "m", "k", "s", [{"role": "user", "content": "x"}])
ok(r.ok and r.text == "гаразд" and not seq, "повтор після 529 і збою мережі")
seq[:] = [HTTPError("u", 401, "no", {}, None), reply_ok]
r = ai_client.ask("Anthropic (Claude)", "m", "k", "s", [{"role": "user", "content": "x"}])
ok(not r.ok and "401" in r.text and len(seq) == 1, "401 не повторюється")
seq[:] = [HTTPError("u", 529, "x", {}, None)] * 5
r = ai_client.ask("Anthropic (Claude)", "m", "k", "s", [{"role": "user", "content": "x"}])
ok(not r.ok and "перевантажений" in r.text, "після 5 спроб — зрозуміла відмова")

agent = Agent.__new__(Agent)
agent._step_tokens = [0, 0]
snap = dict(stage="build", attempt=1, lap=1, version_code="v1", title="t", version_title="p", version_goal="g",
            passport_md="", sources_md="", provider="Anthropic (Claude)", model="m", api_key="k",
            budget_left=5.0, price_in=5.0, price_out=25.0)
cut = {"content": [{"type": "text", "text": '{"a":'}], "usage": {"input_tokens": 10, "output_tokens": 6000},
       "stop_reason": "max_tokens"}
seq[:] = [cut, {**reply_ok, "content": [{"type": "text", "text": '{"a": 1}'}]}]
good, text, tokens = agent._ask(snap, "збудуй")
ok(good and text == '{"a": 1}' and tokens == (13, 6004), "обрізана відповідь — повтор із більшим лімітом")

# --- 4. бюджет ---
agent._step_tokens = [0, 300_000]          # 300 тис. вихідних × $25 = $7.5 > $5
try:
    agent._ask(snap, "ще")
    ok(False, "бюджет мав зупинити запит")
except BudgetStop:
    ok(True, "")
a = AIModelConnector()
a.values.update(provider="Anthropic (Claude)", price_in="2,5", price_out=" $25 ", budget_usd="20,5")
ok(a.prices() == (2.5, 25.0) and a.budget() == 20.5, "ціни й ліміт з комою")
a.values["price_in"] = "казна-що"
ok(a.prices()[0] == 5.0, "незрозуміла ціна — типова, а не нуль")

# --- 3. захист даних ---
config.save({"ключ": 1})
config.save({"ключ": 2})
config.config_file().write_text("{зіпсовано", encoding="utf-8")
data = config.load()
ok(data == {"ключ": 1} and config.RECOVERY_NOTES, "пошкоджені налаштування відновлено з копії")
ok(any(p.name.startswith("settings.broken-") for p in config.config_dir().iterdir()), "зіпсований файл відкладено")
f = TMP / "x.json"
safe_io.write_json(f, {"a": 1})
ok(safe_io.read_json(f) == ({"a": 1}, None), "запис і читання")
ok(not [p for p in TMP.iterdir() if p.suffix == ".tmp"], "тимчасових файлів не лишилося")

# --- назви папок ігор і стійкість ходу агента ---
from haviton.core.corridor import Corridor  # noqa: E402
from haviton.core.workspace import GameProject, slugify  # noqa: E402

ok(slugify("con") != "con" and slugify("LPT1") != "LPT1", "зарезервовані імена Windows")
ok(len(GameProject.create(str(TMP / "store"), "Дуже " * 30).root.name) <= 40, "довга назва гри скорочена")
proj = TMP / "store" / "p1"
(proj / "agent").mkdir(parents=True)
(proj / "agent" / "run.json").write_text('{"stage": 99, "version": -3, "lap": "x", "status": "дивне",'
                                         ' "events": [{"text": "a"}, 5]}', encoding="utf-8")
c = Corridor.load(proj)
ok(0 <= c.stage < len(c.stages) and c.current() is not None and c.status == "пауза", "зіпсований run.json")

# --- версії: збереження й повернення ---
import shutil  # noqa: E402
from haviton.connectors.versions import GitConnector  # noqa: E402

if shutil.which("git"):
    gr = TMP / "gitgame"
    gr.mkdir()
    git = GitConnector()
    git.values["author"] = "Іван Петренко"
    (gr / "level.json").write_text("перший", encoding="utf-8")
    ok(git.save_version(gr, "перша").startswith("Версію збережено"), "перша версія")
    (gr / "level.json").write_text("другий", encoding="utf-8")
    (gr / "new.gd").write_text("extends Node", encoding="utf-8")
    git.save_version(gr, "друга")
    (gr / "level.json").write_text("незбережений", encoding="utf-8")
    first = git.history(gr)[-1][0]
    ok(git.restore(gr, first).startswith("Гру повернуто"), "повернення до першої версії")
    ok((gr / "level.json").read_text(encoding="utf-8") == "перший" and not (gr / "new.gd").exists(),
       "файли першої версії")
    msgs = [m for _h, _d, m in git.history(gr)]
    ok(any("Стан перед поверненням" in m for m in msgs), "незбережений стан записано перед поверненням")
    ok(git.save_version(gr, "без змін").startswith("Змін немає"), "без змін — без нової версії")
    ok(git.restore(gr, "zzz; rm -rf") == "Невідома версія", "дивний ідентифікатор версії відхилено")

# --- фаза Б: правила проєкту, сигнали «зменш обсяг», відгуки гравців ---
import json as _json
import tempfile as _tf
from pathlib import Path as _P

from haviton.core import rules as _rules, scope as _scope
from haviton.core.corridor import Corridor as _Corridor
from haviton.core.feedback import Feedback as _Feedback
from haviton.core import agent as _agent_mod

with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    body = _rules.text(root)
    ok((root / _rules.RULES_FILE).exists() and "## Рецепти" in body, "правила створено з шаблону")
    ok(_rules.own_rules(body) == [], "приклад у «Мої правила» не рахується правилом")
    (root / _rules.RULES_FILE).write_text(body.replace("- (наприклад", "- Вороги повільні\n- (наприклад"), encoding="utf-8")
    ok(_rules.own_rules(_rules.text(root)) == ["Вороги повільні"], "власне правило людини")
    seen = {}
    a = _agent_mod.Agent.__new__(_agent_mod.Agent)
    old_ask = _agent_mod.ask
    _agent_mod.ask = lambda p, m, k, system, msgs, **kw: (seen.update(system=system) or
        type("R", (), {"ok": True, "truncated": False, "input_tokens": 1, "output_tokens": 1, "text": "x"})())
    a._ask({"stage": "design", "attempt": 1, "lap": 1, "version_code": "v1", "version_title": "П", "version_goal": "",
            "title": "Т", "passport_md": "", "sources_md": "", "rules_md": _rules.text(root),
            "provider": "", "model": "", "api_key": ""}, "привіт")
    _agent_mod.ask = old_ask
    ok("Вороги повільні" in seen.get("system", ""), "правила йдуть агенту в кожному запиті")

    run = _Corridor(root=root)
    run.goto("build")
    run.attempts = 1
    ok("вдруге" in _scope.on_retry(run, ["Parse Error at line 5"], ["Parse Error at line 9"]), "та сама помилка вдруге")
    run.attempts = 2
    msg = _scope.on_retry(run, ["a"], ["b"])
    ok("утретє" in msg and run.scope_hint == _scope.SHRINK, "третя спроба — прохання зменшити обсяг")
    run.lap = 2
    run.new_lap("ще ящиків")
    ok(run.lap == 3 and "коло 3" in run.scope_hint and run.events[-1].kind == "scope", "третє коло — сигнал")
    ok(_scope.review_tip(run).startswith("⚠"), "порада на картці оцінки")
    run.accept_version()
    ok(run.scope_hint == "", "прийнята версія скидає «зменш обсяг»")
    ok(_scope.on_build(400, 3, 2) and not _scope.on_build(60, 3, 1), "великий обсяг рівнів")

    fb = _Feedback(root)
    e1 = fb.add({"rating": 2, "tags": ["Важко", "Чужа"], "text": "Рівень 2 занадто складний", "level": 2,
                 "level_title": "Джунглі"})
    ok(e1 and e1["tags"] == ["Важко"], "відгук додано, невідомі позначки відкинуто")
    ok(fb.add(dict(e1)) is None and fb.add({"rating": 0}) is None, "дубль і порожній відгук не додаються")
    gamefile = root / "feedback.json"
    gamefile.write_text(_json.dumps([{"id": "f1", "rating": 5, "tags": ["Цікаво"], "level": 1},
                                     {"id": "f2", "rating": 4, "tags": ["Нудно"], "text": "мало монет", "level": 1}]),
                        encoding="utf-8")
    ok(fb.import_file(gamefile, "Оля") == 2 and fb.import_file(gamefile) == 0, "імпорт файлу відгуків без дублів")
    with fb.file.open("a", encoding="utf-8") as f:
        f.write("пошкоджений рядок\n")
    ok(len(fb.all()) == 3, "пошкоджений рядок не губить відгуки")
    w = fb.wishes(fb.new())
    ok("середня оцінка 3.7" in w and "Рівень 2 «Джунглі» здається важким" in w and "мало монет" in w, "побажання з відгуків")
    fb.mark_used(fb.new())
    ok(fb.new() == [] and len(fb.all()) == 3, "враховані відгуки не повторюються")

# --- аудит 3: агент змінює лише потрібне, значок гри, нові роз'єми ---
import base64 as _b64
from haviton.core import fake_model as _fm, game_icon as _icon
from haviton.connectors import makers as _mk

with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    calls = []
    old_ask = _agent_mod.ask

    def _fake(p, m, k, system, msgs, **kw):
        if "[[stage:sculpt" not in msgs[0]["content"] and "[[stage:palette" not in msgs[0]["content"]:        # запити скульптора — окремо від рівнів
            calls.append(msgs[0]["content"])
        return type("R", (), {"ok": True, "truncated": False, "input_tokens": 1, "output_tokens": 1,
                              "text": _fm.answer(system, msgs[0]["content"])})()
    _agent_mod.ask = _fake
    ag = _agent_mod.Agent.__new__(_agent_mod.Agent)
    _cfg0 = config.load(); _cfg0["stop_at_stages"] = False; config.save(_cfg0)   # ці тести перевіряють саме складання, без зупинок
    base = {"stage": "build", "attempt": 1, "lap": 1, "version_code": "v1", "version_title": "П", "version_goal": "",
            "title": "Т", "passport_md": "", "sources_md": "", "design_text": _fm.answer("[[stage:design]]", ""),
            "assets": [], "provider": "", "model": "", "api_key": "", "sounds": [], "textures": [], "root": str(root),
            "feedback": "", "errors": [], "godot_connected": False, "game_info": {}}
    r = ag._build(dict(base))
    ok(r.then == "next" and len(calls) == 2, "розділ 1 — 2 рівні, 2 запити")
    calls.clear()
    r = ag._build(dict(base, attempt=2, errors=["автотест рівня: ПОМИЛКА: рівень 2: герой провалився крізь підлогу"]))
    asked = sorted(c.split("[[level:")[1][0] for c in calls)
    ok(asked == ["2"] and "лишено рівні 1" in r.log[0][1], f"помилка рівня 2 — перебудовано лише його: {asked}")
    lv = __import__("haviton.bridge.level_view", fromlist=["x"])
    levels = lv.load_levels(root / "godot")
    rep = ("автотест рівня: рівнів: 3 · рівень 1 «Берег»: бот дійшов до цілі; "
           "ПОМИЛКА: рівень 2: герой провалився крізь підлогу")
    ok(_agent_mod.failed_levels([rep], levels) == {2}, "успішні рівні зі звіту автотесту не перебудовуються")
    calls.clear()
    r = ag._build(dict(base, lap=2, feedback="більше ящиків"))
    ok(all("ПОТОЧНА ВЕРСІЯ ЦЬОГО РІВНЯ" in c for c in calls) and "лишено рівні 2" in r.log[0][1],
       "нове коло бачить попередні рівні, незмінний лишається як є")
    ok(len(lv.load_levels(root / "godot")) == 2, "рівнів після кола — 2")
    ch1 = _json.dumps(lv.load_levels(root / "godot"), sort_keys=True)
    # --- розділ 2: будується лише він, розділ 1 лишається як був ---
    chapters = [{"title": "Берег острова", "goal": "вступ"}, {"title": "Маяк", "goal": "ніч біля маяка"},
                {"title": "Печера", "goal": "скарб"}]
    calls.clear()
    s2 = dict(base, chapter=2, chapter_count=3, chapters=chapters, version_code="ch2", version_title="Маяк",
              design_text=_fm.answer("[[stage:design]] [[chapter:2]]", ""))
    r = ag._build(s2)
    allv = lv.load_levels(root / "godot")
    ok(len(calls) == 1, "розділ 2 — один запит")
    ok(len(allv) == 3 and [x.get("chapter") for x in allv] == [1, 1, 2] and allv[2]["title"] == "Маяк",
       f"рівні гри: розділ 1 (2) + розділ 2 (1): {[x.get('chapter') for x in allv]}")
    ok(_json.dumps(allv[:2], sort_keys=True) == ch1, "розділ 1 не змінився")
    doc = _json.loads((root / "godot" / "haviton" / "level.json").read_text(encoding="utf-8"))
    ok([c["title"] for c in doc.get("chapters", [])] == ["Берег острова", "Маяк", "Печера"], "гра знає розділи")
    calls.clear()
    r = ag._build(dict(s2, attempt=2, errors=["автотест рівня: ПОМИЛКА: рівень 3: немає цілі"]))
    ok(len(calls) == 1 and len(lv.load_levels(root / "godot")) == 3, "помилка рівня 3 гри = рівень 1 розділу 2")
    from haviton.core.corridor import Corridor as _C2
    run2 = _C2(root=root)
    run2.set_chapters(chapters)
    run2.goto("review")
    ok(run2.label().startswith("Розділ 1/3 «Берег острова»"), run2.label())
    ok(run2.accept_version() and run2.version == 1 and run2.current().id == "idea",
       "прийнятий розділ → наступний розділ починається з «Задуму»")
    run2.set_chapters([{"title": "Інше", "goal": ""}] + chapters[1:])
    ok(run2.chapters[0]["title"] == "Берег острова", "пройдений розділ не переписується зміненим сюжетом")
    run2.version = 2
    ok(not run2.accept_version() and run2.status == "гру завершено", "останній розділ → гру завершено")
    from haviton.core import story as _story
    ok([c["title"] for c in _story.chapters(_fm.answer("[[stage:story_reduce]]", ""))] ==
       ["Берег острова", "Маяк", "Печера"], "розділи з сюжету книги")
    cmds = lv.view_commands(levels[1], root / "godot")
    terr = [c for c in cmds if c.get("role") == "terrain"]
    ok(terr and terr[0]["anchors"] and terr[0]["paths"] and any(c.get("shape") == "pine" for c in cmds),
       "сцена отримує пагорби з рівними місцями й справжні дерева")
    _agent_mod.ask = old_ask

    # значок гри
    png = _icon.draw("Тест")
    ok(png.startswith(b"\x89PNG") and len(png) > 500, "значок PNG")
    gd = root / "g"
    gd.mkdir()
    _icon.ensure(gd, "Тест", gd / "game.ico")
    ico = (gd / "game.ico").read_bytes()
    ok(ico[:4] == b"\x00\x00\x01\x00" and ico[22:26] == b"\x89PNG", "значок ICO для Windows")
    (gd / "icon.png").write_bytes(b"own")
    (gd / _icon.AUTO_MARK).unlink()
    _icon.ensure(gd, "Інша")
    ok((gd / "icon.png").read_bytes() == b"own", "власний значок людини не перезаписується")
    txt = _icon.project_settings("[application]\n\nconfig/name=\"X\"\n")
    ok('config/icon="res://icon.png"' in txt and "boot_splash/show_image=false" in txt and
       _icon.project_settings(txt) == txt, "значок і заставка в project.godot — один раз")

    # нові роз'єми (мережу підмінено)
    seen = []

    def _http(url, data=None, headers=None, timeout=60, raw=False):
        seen.append(url)
        if raw:
            return b"glTF-binary"
        if url.endswith("/task"):
            return {"code": 0, "data": {"task_id": "t1"}}
        if "/task/t1" in url:
            return {"data": {"status": "success", "output": {"pbr_model": "https://x/m.glb"}}}
        if "images/generations" in url:
            return {"data": [{"b64_json": _b64.b64encode(b"\x89PNG fake").decode()}]}
        raise AssertionError(url)
    _mk._http = _http
    tr = _mk.TripoConnector()
    tr.values["api_key"] = "k"
    out = tr.generate("old wooden chest", root, poll=0)
    ok(out[0].suffix == ".glb" and out[0].read_bytes() == b"glTF-binary", "Tripo: модель .glb")
    oi = _mk.OpenAIImagesConnector()
    oi.values["api_key"] = "k"
    out = oi.generate("mossy stone wall", root)
    ok(out[0].suffix == ".png" and out[0].read_bytes().startswith(b"\x89PNG"), "OpenAI Images: текстура")
    _mk._post_form = lambda url, fields, headers, timeout=180: (seen.append(fields["prompt"]) or b"\x89PNG st")
    st = _mk.StabilityConnector()
    st.values["api_key"] = "k"
    out = st.generate("sand", root)
    ok(out[0].exists() and "seamless" in seen[-1], "Stability: безшовна текстура")
    ok(_agent_mod.texture_files(root) and any("mossy_stone_wall" in t for t in _agent_mod.texture_files(root)),
       "агент бачить текстури бібліотеки")
    credit_rows = _json.loads((root / "assets" / "credits.json").read_text(encoding="utf-8"))
    ok(len(credit_rows) == 3, "титри: автори згенерованих ресурсів")
    bl = _mk.BlenderConnector()
    (root / "assets" / "models" / "box").mkdir(parents=True)
    (root / "assets" / "models" / "box" / "box.fbx").write_bytes(b"x")
    ok([p.name for p in bl.candidates(root)] == ["box.fbx"], "Blender: FBX потрібно перевести")
    for c in (tr, oi, st):
        c.values.pop("api_key")
        c.set_enabled(True)
        ok(c.check().status.name == "NOT_CONFIGURED", f"{c.name}: без ключа — підказка")

# --- безкоштовні бібліотеки: ambientCG, Openverse, Sketchfab, Poly Pizza (мережу підмінено) ---
import io as _io
import zipfile as _zip
from haviton.connectors import free_libs as _fl


def _zipbytes(files):
    buf = _io.BytesIO()
    with _zip.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    net = []

    def _net(url, timeout=40, raw=False, headers=None):
        net.append((url, headers or {}))
        if "ambientcg.com/api/v3/assets" in url and "id=" in url:
            return {"totalResults": 1, "currentPageHttp": "https://ambientcg.com/api/v3/assets?id=wood051&include=downloads",
                    "assets": [{"id": "Wood051", "downloads": [
                        {"attributes": "2K-JPG", "extension": "zip", "url": "https://ambientcg.com/get?file=Wood051_2K-JPG.zip", "size": 9},
                        {"attributes": "1K-JPG", "extension": "zip", "url": "https://ambientcg.com/get?file=Wood051_1K-JPG.zip", "size": 3}]}]}
        if "ambientcg.com/api/v3/assets" in url:
            return {"assets": [{"id": "Wood051", "title": "Wood 051", "tags": ["wood", "planks"],
                                "thumbnails": {"256-PNG": "https://acg.cdn/Wood051_256.png"}}]}
        if "Wood051_1K-JPG.zip" in url:
            return _zipbytes({"Wood051_1K-JPG_Color.jpg": b"jpg", "Wood051_1K-JPG_NormalGL.jpg": b"n",
                              "Wood051_1K-JPG_Displacement.jpg": b"d", "../evil.jpg": b"x"})
        if "openverse.org/v1/images" in url:
            return {"results": [{"id": "abc12345-x", "title": "Old bricks", "creator": "Ann", "license": "by",
                                 "license_version": "4.0", "url": "https://img/x.jpg", "thumbnail": "https://t",
                                 "filetype": "jpg", "foreign_landing_url": "https://flickr/x"},
                                {"id": "z", "title": "Svg", "url": "https://img/y.svg", "filetype": "svg"}]}
        if "openverse.org/v1/audio" in url:
            return {"results": [{"id": "snd1", "title": "Steps", "creator": "Bob", "license": "cc0",
                                 "url": "https://cdn/steps.mp3", "filetype": "mp3"},
                                {"id": "snd2", "title": "Flac", "url": "https://cdn/a.flac", "filetype": "flac"}]}
        if "sketchfab.com/v3/search" in url:
            return {"results": [{"uid": "u1", "name": "Pirate Ship", "isDownloadable": True,
                                 "user": {"displayName": "Carl"}, "license": {"label": "CC Attribution"},
                                 "thumbnails": {"images": [{"url": "https://t/1024", "width": 1024},
                                                           {"url": "https://t/256", "width": 256}]}}]}
        if "/models/u1/download" in url:
            return {"glb": {"url": "https://s3/ship.glb"}}
        if "poly.pizza/v1.1/search" in url:
            raise RuntimeError("сервіс відповів помилкою 404")
        if "poly.pizza/v1/search" in url:
            return {"results": [{"ID": "pp1", "Title": "Knight", "Creator": {"Username": "Quaternius"},
                                 "Download": "https://poly/knight.glb", "Licence": "CC0 1.0", "Animated": True,
                                 "TriangleCount": 2400, "Thumbnail": "https://poly/t.png"}]}
        if raw:
            return b"glTF-or-media"
        raise AssertionError(url)
    _fl._get = _net
    acg = _fl.AmbientCGConnector()
    found = acg.search("wood", "textures")
    ok(found and found[0].id == "Wood051" and found[0].thumb_url.endswith(".png") and found[0].license == "CC0",
       "ambientCG: пошук текстур")
    files = acg.download(found[0], root)
    names = sorted(f.name for f in files)
    ok(names == ["Wood051_1K-JPG_Color.jpg", "Wood051_1K-JPG_NormalGL.jpg"], f"ambientCG: колір і нормалі: {names}")
    ok(not (root / "assets" / "textures" / "evil.jpg").exists(), "архів не пише за межі папки")
    ok(any("Wood051" in t for t in _agent_mod.texture_files(root)), "агент бачить текстуру ambientCG")
    ov = _fl.OpenverseConnector()
    imgs = ov.search("bricks", "textures")
    ok(len(imgs) == 1 and imgs[0].license == "CC BY 4.0", "Openverse: лише формати, які читає гра; ліцензія")
    f = ov.download(imgs[0], root)[0]
    ok(f.suffix == ".jpg" and f.exists(), "Openverse: зображення завантажено")
    snd = ov.search("steps", "sounds")
    ok(len(snd) == 1 and snd[0].license == "CC0", "Openverse: звуки mp3/ogg/wav")
    ok(ov.download(snd[0], root)[0].parent.name == "sounds", "Openverse: звук у assets/sounds")
    sk = _fl.SketchfabConnector()
    ms = sk.search("ship")
    ok(ms and ms[0].thumb_url == "https://t/256" and ms[0].license == "CC Attribution", "Sketchfab: пошук")
    try:
        sk.download(ms[0], root)
        ok(False, "Sketchfab без токена мав відмовити")
    except RuntimeError as exc:
        ok("токен" in str(exc), "Sketchfab: без токена — зрозуміла підказка")
    sk.values["api_key"] = "tok"
    f = sk.download(ms[0], root)[0]
    ok(f.suffix == ".glb" and net[-2][1].get("Authorization") == "Token tok", "Sketchfab: модель .glb з токеном")
    pp = _fl.PolyPizzaConnector()
    pp.values["api_key"] = "k"
    ms = pp.search("knight")
    ok(ms and "анімацією" in ms[0].info and net[-1][1].get("X-Auth-Token") == "k", "Poly Pizza: анімовані моделі")
    ok(_fl.PolyPizzaConnector.API.endswith("/v1"), "Poly Pizza: нова адреса не відповіла — узято запасну й запам'ятано")
    ok(pp.download(ms[0], root)[0].name == "Knight.glb", "Poly Pizza: модель .glb")
    credit_rows = _json.loads((root / "assets" / "credits.json").read_text(encoding="utf-8"))
    ok({c["source"] for c in credit_rows} == {"ambientCG", "Openverse", "Sketchfab", "Poly Pizza"},
       "титри: усі джерела з авторами й ліцензіями")
    ok(_fl.AmbientCGConnector().enabled and _fl.OpenverseConnector().enabled and
       not _fl.SketchfabConnector().enabled, "без ключа — увімкнені одразу, з ключем — після налаштування")

# --- автоматичне оновлення Haviton і джерел задуму ---
import datetime as _dt
import hashlib as _hl
import os as _os
from haviton.core import updater as _up
_up.ASSET = "HavitonSetup.exe"            # тест однаковий на Windows і Mac
from haviton.core.sources import SourceLibrary as _SL

rels = [{"tag_name": "build-90", "draft": False, "name": "Haviton (збірка 90)",
         "assets": [{"name": "HavitonSetup.exe", "browser_download_url": "https://gh/90.exe", "size": 5,
                     "digest": "sha256:" + _hl.sha256(b"12345").hexdigest()}]},
        {"tag_name": "build-95", "draft": True, "assets": [{"name": "HavitonSetup.exe", "browser_download_url": "x"}]},
        {"tag_name": "build-88", "assets": [{"name": "DemoGame_Setup.exe"}]}]
u = _up.latest(rels)
ok(u and u.build == 90 and u.url.endswith("90.exe") and u.sha256, "оновлення: найновіша готова збірка (без чернеток)")
ok(_up.newer(u, 81) and not _up.newer(u, 90) and not _up.newer(u, 0), "оновлення: лише новіша, і не з вихідного коду")


import io as _io2


class _FakeResp(_io2.BytesIO):
    headers = {"Content-Length": "5"}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


with _tf.TemporaryDirectory() as _d:
    _up.urlopen = lambda req, timeout=60: _FakeResp(b"12345")
    path = _up.download(u, folder=_P(_d))
    ok(path.exists() and path.read_bytes() == b"12345", "оновлення: інсталятор завантажено й перевірено")
    _up.urlopen = lambda req, timeout=60: _FakeResp(b"54321")
    path.unlink()
    try:
        _up.download(u, folder=_P(_d))
        ok(False, "інсталятор з іншою контрольною сумою мав бути відкинутий")
    except RuntimeError as exc:
        ok("контрольна сума" in str(exc) and not any(_P(_d).rglob("*.exe")), "оновлення: підмінений файл відкинуто")

    seen_req = []
    _up.urlopen = lambda req, timeout=60: (seen_req.append(req) or _FakeResp(b"12345"))
    _up.TOKEN = "tok"
    rels[0]["assets"][0]["url"] = "https://api.github.com/repos/x/releases/assets/7"
    u2 = _up.latest(rels)
    _up.download(u2, folder=_P(_d) / "priv")
    r0 = seen_req[-1]
    ok(r0.full_url.endswith("/assets/7") and r0.get_header("Authorization") == "Bearer tok" and
       r0.get_header("Accept") == "application/octet-stream", "приватне сховище: інсталятор через API з ключем")
    _up.TOKEN = ""
    root = _P(_d) / "game"
    root.mkdir()
    book = root / "book.txt"
    book.write_text("Розділ перший. " * 50, encoding="utf-8")
    lib = _SL(root)
    src = lib.add_file(str(book))
    lib.extract(src)
    ok(src.status == "прочитано" or src.chars > 0, "джерело прочитано")
    ok(lib.due() == [], "свіже джерело не перечитується")
    old = _dt.datetime.now().timestamp() + 5
    book.write_text("Розділ перший і новий. " * 50, encoding="utf-8")
    _os.utime(book, (old, old))
    ok([s.id for s in lib.due()] == [src.id], "змінений файл — у черзі на оновлення")
    ok(lib.refresh() == [src.title] and "новий" in lib.text(src.id), "файл перечитано, зміну помічено")
    ok(lib.refresh() == [], "без змін — нічого не оновлюється")
    url = lib.add_url("https://example.org/book")
    url.status, url.checked = "прочитано", (_dt.datetime.now() - _dt.timedelta(hours=30)).isoformat()
    lib.text_path(url.id).write_text("Джерело: x\nhttps://example.org/book\n\nстарий текст", encoding="utf-8")
    import haviton.core.sources as _srcmod
    _srcmod.read_url = lambda u, timeout=30: (_ for _ in ()).throw(OSError("немає інтернету"))
    ok(lib.refresh() == [] and lib.get(url.id).status == url.status and "старий текст" in lib.text(url.id),
       "без інтернету посилання не ламається — лишається старий текст")

# --- збій посеред будівництва: збудовані рівні не губляться, токени враховуються ---
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    asked = []
    old_ask = _agent_mod.ask

    def _flaky(p, m, k, system, msgs, **kw):
        if "[[stage:sculpt" not in msgs[0]["content"] and "[[stage:palette" not in msgs[0]["content"]:
            asked.append(msgs[0]["content"])
        if len(asked) == 2 and "boom" in globals().get("_MODE", ""):
            raise KeyboardInterrupt("світло вимкнули")
        _own = ("[[stage:sculpt" in msgs[0]["content"] or "[[stage:palette" in msgs[0]["content"])         # тут рахуємо витрати лише самих рівнів
        return type("R", (), {"ok": True, "truncated": False, "input_tokens": 0 if _own else 100, "output_tokens": 0 if _own else 50,
                              "text": _fm.answer(system, msgs[0]["content"])})()
    _agent_mod.ask = _flaky
    ag = _agent_mod.Agent(type("O", (), {})())
    base = {"stage": "build", "attempt": 1, "lap": 1, "version_code": "ch1", "version_title": "Берег",
            "version_goal": "", "title": "Т", "passport_md": "", "sources_md": "",
            "design_text": _fm.answer("[[stage:design]] [[chapter:1]]", ""), "design_file": "design/rozdil1_kolo1.md",
            "assets": [], "provider": "", "model": "", "api_key": "", "sounds": [], "textures": [], "root": str(root),
            "feedback": "", "errors": [], "godot_connected": False, "game_info": {}}
    _MODE = "boom"
    ag._step_tokens = [0, 0]
    ag._inflight = root / "agent" / "inflight.json"
    try:
        ag._build(dict(base))
    except KeyboardInterrupt:
        pass
    saved = lv.load_levels(root / "godot")
    ok(len(saved) == 1 and saved[0]["stamp"].startswith("design/rozdil1_kolo1.md"), "рівень 1 збережено до збою")
    infl = _json.loads((root / "agent" / "inflight.json").read_text(encoding="utf-8"))
    ok(infl == {"tin": 100, "tout": 50}, f"витрати записано одразу після запиту: {infl}")
    from haviton.core.corridor import Corridor as _C3
    c3 = _C3(root=root)
    c3.save()
    c3 = _C3.load(root)
    ok(c3.tokens_in == 100 and c3.tokens_out == 50 and not (root / "agent" / "inflight.json").exists(),
       "після перезапуску токени обірваного кроку враховано")
    _MODE = ""
    asked.clear()
    r = ag._build(dict(base))
    ok(len(asked) == 1 and "[[level:2]]" in asked[0] and "лишено рівні 1" in r.log[0][1],
       f"після збою агент продовжив з рівня 2: запитів {len(asked)}")
    _agent_mod.ask = old_ask

# --- історія в рівні: персонажі, предмети, брами, завдання, розумні вороги ---
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    old_ask = _agent_mod.ask
    _agent_mod.ask = lambda p, m, k, system, msgs, **kw: type("R", (), {"ok": True, "truncated": False,
        "input_tokens": 1, "output_tokens": 1, "text": _fm.answer(system, msgs[0]["content"])})()
    ag = _agent_mod.Agent.__new__(_agent_mod.Agent)
    base = {"stage": "build", "attempt": 2, "lap": 1, "version_code": "ch1", "version_title": "Берег", "version_goal": "",
            "title": "Т", "passport_md": "", "sources_md": "", "design_text": _fm.answer("[[stage:design]] [[chapter:1]]", ""),
            "assets": [], "provider": "", "model": "", "api_key": "", "sounds": [], "textures": [], "skies": [],
            "root": str(root), "feedback": "", "errors": [], "godot_connected": False, "game_info": {}}
    ag._build(base)
    l1, l2 = lv.load_levels(root / "godot")
    by = {o["id"]: o for o in l1["objects"]}
    ok(l1.get("quest", "").startswith("Знайди ключ"), "завдання рівня збережено")
    ok(by["captain"]["role"] == "npc" and len(by["captain"]["dialog"]) == 2 and by["captain"]["name"] == "Капітан Смолетт",
       "персонаж із розмовою")
    ok(by["key"]["role"] == "item" and by["key"]["item"] == "Ключ" and by["gate"]["requires"] == "Ключ",
       "предмет і брама, що ним відчиняється")
    ok(by["camp"]["role"] == "checkpoint", "контрольна точка")
    pir = next(o for o in l2["objects"] if o["id"] == "pirate_2")
    ok(pir.get("behavior") == "chase" and pir.get("sight") == 6.0, "вартовий, що переслідує героя")
    sky_dir = root / "assets" / "textures" / "sky" / "evening_sky"
    sky_dir.mkdir(parents=True)
    (sky_dir / "evening_sky_1k.hdr").write_bytes(b"#?RADIANCE")
    ok(ag._sky_ref(dict(base, skies=["assets/textures/sky/evening_sky/evening_sky_1k.hdr"]), root / "godot",
                   "evening_sky") == "res://assets/sky/evening_sky_1k.hdr" and
       (root / "godot" / "assets" / "sky" / "evening_sky_1k.hdr").exists(), "небо з бібліотеки потрапляє в гру")
    _agent_mod.ask = old_ask

# --- Claude через підписку (Claude Code, без ключа) ---
from haviton.core import claude_cli as _cc
ok(_cc.parse_output('{"type":"result","subtype":"success","is_error":false,"result":"привіт",'
                    '"usage":{"input_tokens":10,"cache_read_input_tokens":5,"output_tokens":3}}') == (True, "привіт", 15, 3),
   "відповідь Claude Code розібрано")
r = _cc.parse_output('{"type":"result","subtype":"success","is_error":true,"result":"Claude usage limit reached"}')
ok(not r[0] and "ліміт" in r[1], "вичерпаний ліміт підписки пояснено людською мовою")
ok("[КОРИСТУВАЧ]" in _cc.build_prompt("s", [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"},
                                             {"role": "user", "content": "c"}]), "розмова зібрана в один запит")
from haviton.connectors.ai_model import AIModelConnector as _AIM
_m = _AIM(); _m.values["provider"] = "Claude (моя підписка)"
ok(_m.is_free() and _m.cost(10**6, 10**6) == 0, "підписка не рахується як витрати з балансу API")
_old_find = _cc.find_claude; _cc.find_claude = lambda: None
ok(_m.check().status.name == "NOT_CONFIGURED", "без Claude Code — підказка, як встановити")
_cc.find_claude = _old_find

# --- тварини й моделі, які Haviton сам шукає в бібліотеках ---
from haviton.core import agent as _ag
ok(_ag.animal_kind("Заєць") == "rabbit" and _ag.animal_kind("fox") == "fox" and _ag.animal_kind("стілець") == "",
   "назви тварин розпізнано (укр/англ)")
_wm = _ag.wanted_models("## Рівні\n1. Ліс\n\n## Моделі\n- rabbit | заєць — герой\n- fox | лисиця — ворог\n"
                        "- carrot: морква — предмет\n\n## Керування\nWASD")
ok([w[0] for w in _wm] == ["rabbit", "fox", "carrot"], "список моделей із дизайн-документа")
ok(_ag.have_model(["assets/models/Rabbit_low/Rabbit_low.glb"], "rabbit") and not _ag.have_model([], "fox"),
   "уже завантажену модель не шукаємо вдруге")
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    class _FakeLib:
        name = "Тестова бібліотека"
        def __init__(self): self.calls = []
        def search(self, q, kind="models", limit=6):
            self.calls.append(q)
            from haviton.connectors.library import Asset
            return [] if q == "carrot" else [Asset(q + "1", q.title() + " Low Poly", "models", "Автор", "CC0")]
        def download(self, asset, project_root):
            f = _P(project_root) / "assets" / "models" / asset.name.replace(" ", "_") / "m.glb"
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(_GLB)
            return [f]
    lib = _FakeLib()
    ag = _ag.Agent.__new__(_ag.Agent)
    st = {"root": str(root), "assets": [], "model_libs": [lib],
          "design_text": "## Моделі\n- rabbit | заєць — герой\n- fox | лисиця — ворог\n- carrot | морква\n"}
    lg = ag._fetch_models(st)
    ok(len(st["assets"]) == 2 and [c for c in lib.calls if c in ("rabbit", "fox", "carrot")] == ["rabbit", "fox", "carrot"]
       and "hare" in lib.calls, f"моделі знайдено й завантажено самі (пошук і за синонімами): {lib.calls}")
    ok(any("carrot" in m and "не знайдено" in m for _, m in lg), "якщо моделі немає — сказано, що буде замість неї")
    import json as _json
    _mn = _json.loads((root / "design" / "models.json").read_text(encoding="utf-8"))
    ok(_mn["Rabbit_Low_Poly"]["why"] == "заєць — герой", "записано, для чого кожна модель")
    lib.calls.clear(); ag._fetch_models(st)
    ok(lib.calls == [], f"повторне будівництво не качає моделі вдруге й не питає роз'єм про те, що вже шукали: {lib.calls}")
    st2 = {"root": str(root), "assets": [], "model_libs": [], "design_text": "## Моделі\n- hare | заєць\n"}
    ok(any("намалює тварину" in m for _, m in ag._fetch_models(st2)), "без бібліотек — тварину намалює гра")
    class _WrongLib(_FakeLib):
        def search(self, q, kind="models", limit=6):
            from haviton.connectors.library import Asset
            return [Asset("b1", "Wicker Basket 01", "models", "A", "CC0")]
    st3 = {"root": str(root), "assets": [], "model_libs": [_WrongLib()], "design_text": "## Моделі\n- kitchen table | стіл\n"}
    lg3 = ag._fetch_models(st3)
    ok(not st3["assets"] and any("не підставляю" in m for _, m in lg3), "несхожу модель (кошик замість стола) не підставлено")
    from haviton.core import resources as _rs
    _own = root / "table.glb"; _own.write_bytes(_GLB)
    _rs.choose(root, {"model:kitchen table": _rs.own_file(root, "model", _own)})
    ag._fetch_models(st3)
    ok(any(a.endswith("table.glb") for a in st3["assets"]), f"свій файл став моделлю гри: {st3['assets']}")
    _rs.choose(root, {"model:fox": _rs.SKIP})
    lib.calls.clear(); ag._fetch_models({"root": str(root), "assets": [], "model_libs": [lib],
                                         "design_text": "## Моделі\n- fox | лисиця\n"})
    ok("fox" not in lib.calls, "«обійтися без цього» — агент модель не шукає")

# --- текстури, які Haviton сам шукає в бібліотеках ---
_wt = _ag.wanted_textures("## Рівні\n1. Кухня\n\n## Текстури\n- tiles | плитка — підлога кухні\n- wood: дерево — шафи\n")
ok(_wt == [("tiles", "плитка — підлога кухні"), ("wood", "дерево — шафи")], "список текстур із дизайн-документа")
ok([q for q, _ in _ag.wanted_textures("## Рівні\n1. Кіт ловить мишу на кухні\n")][:1] == ["tiles"],
   "старий дизайн без «## Текстури» — текстури підібрано за словами (кухня → плитка)")
ok(_ag.wanted_textures("") == [], "без дизайну — нічого не шукаємо")
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    class _FakeTex:
        name = "ambientCG"
        def __init__(self): self.calls = []
        def search(self, q, kind="textures", limit=8):
            self.calls.append((q, kind))
            from haviton.connectors.library import Asset
            return [] if q == "zzglow" else [Asset(q.title() + "001", q.title() + "001", "textures", "ambientCG", "CC0")]
        def download(self, asset, project_root):
            f = _P(project_root) / "assets" / "textures" / asset.id / (asset.id + "_Color.jpg")
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b"jpg")
            return [f]
    tl = _FakeTex()
    ag = _ag.Agent.__new__(_ag.Agent)
    ag._say = lambda *_a, **_k: None
    st = {"root": str(root), "textures": [], "texture_libs": [tl],
          "design_text": "## Текстури\n- tiles | плитка — підлога кухні\n- wood | дерево — шафи\n- zzglow | сяйво\n"}
    lg = ag._fetch_textures(st)
    ok(len(st["textures"]) == 2 and [c[0] for c in tl.calls if c[0] in ("tiles", "wood", "zzglow")] == ["tiles", "wood", "zzglow"]
       and all(c[1] == "textures" for c in tl.calls), f"текстури знайдено й завантажено самі: {tl.calls} {st['textures']}")
    ok(st["texture_notes"]["Tiles001"]["why"] == "плитка — підлога кухні"
       and (root / "design" / "textures.json").is_file(), "записано, яка текстура для чого")
    ok(any("zzglow" in m and "одноколірн" in m for _, m in lg), "якщо текстури немає — сказано, що буде замість неї")
    tl.calls.clear(); st2 = dict(st, textures=_ag.texture_files(root), texture_notes=_ag.texture_notes(root))
    ag._fetch_textures(st2)
    ok(tl.calls == [], f"повторне будівництво не качає текстури вдруге (покажчик пам'ятає пошук): {tl.calls}")
    g = root / "godot"
    ref = ag._floor_ref(st2, g, "", [])
    ok(ref == "res://assets/textures/Tiles001.jpg" and (g / "assets" / "textures" / "Tiles001.jpg").is_file(),
       "підлога рівня сама отримала текстуру, позначену як підлога")
    _ter = [{"role": "terrain"}]
    ok(ag._floor_ref(st2, g, "", _ter) == "" and _ter[0]["texture"] == "res://assets/textures/Tiles001.jpg",
       "на рівні з ландшафтом текстура землі лягає на ландшафт, а не на підлогу")
    _ter2 = [{"role": "terrain", "texture": "res://x.jpg"}]
    ag._floor_ref(st2, g, "", _ter2)
    ok(_ter2[0]["texture"] == "res://x.jpg", "текстуру ландшафту, яку дав ШІ, не перебиваємо")
    ok("плитка — підлога кухні" in ag._build_prompt(dict(st2, assets=[], sounds=[], design_text="")),
       "ШІ бачить, для чого кожна текстура")
    _nf = root / "assets" / "textures" / "Tiles001" / "Tiles001_NormalGL.jpg"
    _nf.write_bytes(b"jpg")
    _g2 = root / "godot2"
    ok(ag._texture_ref(st2, _g2, "Tiles001") == "res://assets/textures/Tiles001.jpg"
       and (_g2 / "assets" / "textures" / "Tiles001_normal.jpg").is_file(), "карта нормалей іде в гру поруч із текстурою")
    ok(any("вимкнені" in m for _, m in ag._fetch_textures({"root": str(root), "textures": [], "texture_libs": [],
                                                          "design_text": "## Текстури\n- sand | пісок\n"})),
       "бібліотеки текстур вимкнені — сказано про це")

# --- музика й звуки, які Haviton сам шукає в бібліотеках ---
_ws = _ag.wanted_sounds("## Рівні\n1. Ліс\n\n## Звук і музика\n- music | calm forest music loop | спокійна\n"
                        "- step | footsteps grass | кроки\n- dragon | roar\n")
ok([w[0] for w in _ws] == ["music", "step"] and _ws[0][1] == "calm forest music loop", "звуки з дизайну (лише відомі події)")
_wf = _ag.wanted_sounds("## Рівні\n1. Заєць збирає ромашки на лузі біля річки\n")
ok(_wf[0][0] == "music" and "forest" in _wf[0][1] and ("step", "footsteps grass", "кроки") in _wf
   and any(w[0] == "splash" for w in _wf), "старий дизайн — типові звуки за описом (луг → трава, річка → вода)")
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    from haviton.connectors.library import Asset as _A
    class _FakeSnd:
        def __init__(self, cid, name): self.id, self.name, self.calls = cid, name, []
        def search(self, q, kind="sounds", limit=15, duration=None):
            self.calls.append((q, duration))
            if q == "nothing":
                return []
            secs = 60.0 if "music" in q else 1.0
            return [_A(q.replace(" ", "_") + "_long", "too long", "sounds", "a", "CC0", seconds=999.0),
                    _A(q.replace(" ", "_"), q, "sounds", "Автор", "CC0", seconds=secs),
                    _A("nc", "nc", "sounds", "x", "CC BY-NC 4.0", seconds=secs)]
        def download(self, asset, project_root):
            f = _P(project_root) / "assets" / "sounds" / (asset.id + ".mp3")
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b"ID3")
            return [f]
    class _FakeGen:
        name = "ElevenLabs"
        def generate(self, prompt, project_root, duration=None, **_k):
            f = _P(project_root) / "assets" / "sounds" / "gen_jump.mp3"
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b"ID3")
            return [f]
    fs, ov = _FakeSnd("freesound", "Freesound"), _FakeSnd("openverse", "Openverse")
    ag = _ag.Agent.__new__(_ag.Agent)
    ag._say = lambda *_a, **_k: None
    st = {"root": str(root), "sounds": [], "sound_libs": [fs, ov], "sound_makers": [_FakeGen()],
          "design_text": "## Звук і музика\n- music | calm music loop | музика\n- step | footsteps grass | кроки\n"
                         "- jump | nothing | стрибок\n"}
    lg = ag._fetch_sounds(st)
    ok(st["sound_notes"]["music"]["source"] == "Openverse" and st["sound_notes"]["step"]["source"] == "Freesound",
       "музику шукаємо спершу в Openverse, звуки — у Freesound")
    ok(st["sound_notes"]["music"]["file"].endswith("calm_music_loop.mp3"), "задовгий і некомерційний — пропущено")
    ok(fs.calls[0][1] == (0.05, 4) and st["sound_notes"]["jump"]["source"] == "ElevenLabs"
       and any("згенеровано" in m for _, m in lg), "коротке для звуків; не знайшлося — згенеровано (з лімітом)")
    ok((root / "design" / "sounds.json").is_file(), "записано, який звук до якої події")
    fs.calls.clear(); ov.calls.clear()
    st2 = dict(st, sound_notes=_ag.sound_notes(root))
    ag._fetch_sounds(st2)
    ok(not fs.calls and not ov.calls, "повторне будівництво не качає звуки вдруге")
    g = root / "godot"
    lvl, snd = {"music": "calm"}, {}
    ag._auto_sounds(st2, g, lvl, snd)
    ok(lvl["music"] == "res://assets/sounds/calm_music_loop.mp3" and snd.get("step", "").endswith("footsteps_grass.mp3")
       and (g / "assets" / "sounds" / "calm_music_loop.mp3").is_file(), "музика й звуки самі підключені до рівня")
    lvl2 = {"music": "res://assets/sounds/my.mp3"}
    ag._auto_sounds(st2, g, lvl2, {"step": "res://x.mp3"})
    ok(lvl2["music"] == "res://assets/sounds/my.mp3", "музику, яку вибрав ШІ, не перебиваємо")

# --- небо-панорама з Poly Haven ---
ok(_ag.wanted_sky("## Небо\n- sunny meadow | ясний день\n") == ("sunny meadow", "ясний день"), "небо з дизайну")
ok(_ag.wanted_sky("## Рівні\n1. Нічний ліс\n")[0] == "night", "старий дизайн — небо за описом (ніч)")
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    from haviton.connectors.library import Asset as _A2
    class _FakePH:
        id, name = "polyhaven", "Poly Haven"
        def __init__(self): self.calls = []
        def search(self, q, kind="models", limit=6):
            self.calls.append((q, kind))
            return [] if q == "sunny meadow" else [_A2("meadow_2", "Meadow 2", "hdris", "Greg", "CC0")]
        def download(self, asset, project_root):
            f = _P(project_root) / "assets" / "textures" / "sky" / asset.id / (asset.id + "_1k.hdr")
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b"#?RADIANCE")
            return [f]
    ph = _FakePH()
    ag = _ag.Agent.__new__(_ag.Agent)
    ag._say = lambda *_a, **_k: None
    st = {"root": str(root), "skies": [], "texture_libs": [ph], "design_text": "## Небо\n- sunny meadow | ясний день\n"}
    lg = ag._fetch_sky(st)
    ok(ph.calls[0] == ("sunny meadow", "hdris") and ph.calls[1][0] == "meadow" and st["sky_note"]["folder"] == "meadow_2"
       and st["skies"] and any(k == "ok" for k, _ in lg), "небо знайдено (запасне слово) і завантажено")
    ph.calls.clear()
    ag._fetch_sky(dict(st, sky_note=_ag.sky_notes(root)))
    ok(not ph.calls, "повторне будівництво не качає небо вдруге")
    ok(ag._fetch_sky(dict(st, texture_libs=[], sky_note={}, skies=[]))[0][0] == "info", "без Poly Haven — вбудоване небо")

# --- Blender сам спрощує важкі моделі й переводить FBX ---
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    from haviton.connectors.library import Asset as _A3
    class _FakeBlender:
        def __init__(self): self.runs = 0
        def candidates(self, r):
            return [p for p in (_P(r) / "assets" / "models").rglob("*")
                    if p.suffix in (".fbx",) or (p.suffix == ".glb" and p.stat().st_size > 150 and "_opt" not in p.stem
                                                 and not p.with_name(p.stem + "_opt.glb").exists())]
        def process(self, r, progress=lambda _t: None):
            self.runs += 1
            out = []
            for c in self.candidates(r):
                d = c.with_name(c.stem + ("_opt" if c.suffix == ".glb" else "") + ".glb")
                d.write_bytes(_GLB); out.append(d)
            return out
    class _FakeLib3:
        name = "Sketchfab"
        def search(self, q, kind="models", limit=6):
            return [_A3(q, q.title(), "models", "Автор", "CC-BY", faces=600_000)]
        def download(self, asset, project_root):
            d = _P(project_root) / "assets" / "models" / asset.id
            d.mkdir(parents=True, exist_ok=True)
            if asset.id == "chair":
                f = d / "chair.fbx"; f.write_bytes(b"FBX")
            else:
                f = d / f"{asset.id}.glb"; f.write_bytes(_GLB + b"\0" * 200)     # «важка» модель
            return [f]
    ag = _ag.Agent.__new__(_ag.Agent)
    ag._say = lambda *_a, **_k: None
    st = {"root": str(root), "assets": [], "model_libs": [_FakeLib3()], "blender": _FakeBlender(),
          "design_text": "## Моделі\n- castle | замок\n- chair | стілець\n"}
    lg = ag._fetch_models(st)
    ok("assets/models/castle/castle_opt.glb" in st["assets"] and "assets/models/castle/castle.glb" not in st["assets"],
       "важку модель Blender спростив, і в грі — спрощена")
    ok("assets/models/chair/chair.glb" in st["assets"], f"FBX переведено в .glb і взято в гру: {st['assets']} {lg}")
    st_nb = {"root": str(root), "assets": [], "model_libs": [_FakeLib3()], "design_text": "## Моделі\n- tower | вежа\n"}
    ag._fetch_models(st_nb)
    ok(not st_nb["assets"], "без Blender надто важку модель не беремо, як і раніше")

# --- текстуру, якої немає в бібліотеках, генерує OpenAI/Stability (з лімітом) ---
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    class _NoTex:
        name = "ambientCG"
        def search(self, q, kind="textures", limit=8): return []
    class _GenTex:
        name = "Stability AI"
        def __init__(self): self.n = 0
        def generate(self, prompt, project_root, texture=True, **_k):
            self.n += 1
            name = f"gen{self.n}"
            f = _P(project_root) / "assets" / "textures" / name / f"{name}.png"
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b"png")
            return [f]
    gt = _GenTex()
    ag = _ag.Agent.__new__(_ag.Agent)
    ag._say = lambda *_a, **_k: None
    st = {"root": str(root), "textures": [], "texture_libs": [_NoTex()], "texture_makers": [gt],
          "design_text": "## Текстури\n- lava | лава\n- moss | мох\n- crystal | кристал\n"}
    lg = ag._fetch_textures(st)
    ok(gt.n == 2 and len(st["textures"]) == 2 and st["texture_notes"]["gen1"]["why"] == "лава"
       and any("crystal" in m and "одноколірн" in m for _, m in lg), "згенеровано не більше 2 текстур, решта — колір")

# --- вибір ресурсів людиною: вітрина, ★ агента, запам'ятовування ---
from haviton.core import resources as _res
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    design = ("## Текстури\n- grass | трава — земля\n- wood | дерево — ящики\n## Моделі\n- rabbit | заєць — герой\n"
              "- fox | лисиця — ворог\n## Звук і музика\n- music | calm music loop | музика\n- coin | coin | монета\n"
              "## Небо\n- sunset | захід\n")
    ok(_res.pending(root, design) == [], "режим «агент» — нічого не питаємо")
    _res.set_mode(root, "main")
    ok({n["key"] for n in _res.pending(root, design)} == {"texture:grass", "model:rabbit", "sound:music", "sky"},
       "режим «лише головне»: земля, герой, музика, небо")
    _res.set_mode(root, "me")
    ok(len(_res.pending(root, design)) == 7, "режим «вибираю я»: усе")
    from haviton.connectors.library import Asset as _A4
    class _Lib:
        def __init__(self, cid, name): self.id, self.name, self.dl = cid, name, []
        def search(self, q, kind="textures", limit=12, duration=None):
            if q == "nothing":
                return []
            return [_A4(f"{q}_{i}", f"{q} {i}", kind, "a", "CC0", thumb_url="", seconds=60.0 if "music" in q else 1.0)
                    for i in range(1, 4)]
        def download(self, asset, project_root):
            self.dl.append(asset.id)
            if asset.kind == "textures":
                f = _P(project_root) / "assets" / "textures" / asset.id / f"{asset.id}_Color.jpg"
            elif asset.kind == "models":
                f = _P(project_root) / "assets" / "models" / asset.id / f"{asset.id}.glb"
            elif asset.kind == "hdris":
                f = _P(project_root) / "assets" / "textures" / "sky" / asset.id / f"{asset.id}.hdr"
            else:
                f = _P(project_root) / "assets" / "sounds" / f"{asset.id}.mp3"
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b"x")
            return [f]
    amb, ph, pp, fs = _Lib("ambientcg", "ambientCG"), _Lib("polyhaven", "Poly Haven"), _Lib("polypizza", "Poly Pizza"), \
        _Lib("freesound", "Freesound")
    ag = _ag.Agent.__new__(_ag.Agent)
    ag._say = lambda *_a, **_k: None
    _ag_asked = []
    ag._ask = lambda s, prompt: (_ag_asked.append(prompt) or True, '{"Р1": 3, "Р2": 2}', (10, 5))
    st = {"root": str(root), "title": "Заєць", "design_text": design, "vision": False, "textures": [], "assets": [],
          "sounds": [], "skies": [], "texture_libs": [amb, ph], "model_libs": [pp], "sound_libs": [fs]}
    w = ag._resources_wait(st)
    rows = _res.load_candidates(root)
    ok(w is not None and w.then == "wait" and len(rows) == 7 and all(len(r["options"]) >= 2 for r in rows),
       "перед будівництвом — варіанти для кожної потреби, агент чекає людину")
    ok(rows[0]["star"] == 2 and rows[1]["star"] == 1 and _ag_asked, "агент позначив ★ свої поради")
    ok(not amb.dl and not pp.dl, "варіанти лише показано, нічого не завантажено")
    picks = {r["key"]: r["options"][1] for r in rows if r["key"] in ("texture:grass", "model:rabbit")}
    _res.choose(root, picks)
    _res.accept_suggestions(root)            # решта — як радить агент
    ok(_res.chosen(root, "texture:grass")["id"] == rows[0]["options"][1]["id"], "вибір людини не перебито порадами")
    ok(ag._resources_wait(st) is None, "усе вибрано — будуємо без питань")
    ag._fetch_textures(st)
    ok(amb.dl[0] == rows[0]["options"][1]["id"] and _res.chosen(root, "texture:grass").get("applied"),
       "будівництво бере саме вибрану текстуру")
    ag._fetch_models(st)
    ok(pp.dl[0] == rows[2]["options"][1]["id"] if rows[2]["key"] == "model:rabbit" else True,
       "і саме вибрану модель")
    n_before = len(amb.dl)
    ag._fetch_textures(dict(st, texture_notes=_ag.texture_notes(root)))
    ok(len(amb.dl) == n_before, "на новому колі вибране не качається вдруге")
    _res.reset_choices(root)
    ok(len(_res.pending(root, design)) == 7, "«Вибрати ресурси заново» — агент знову покаже варіанти")

# --- «Ресурси гри»: що в грі, звідки, замінити чи прибрати ---
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    from haviton.connectors.library import add_credit as _cred
    for rel, src in (("assets/textures/Grass001/Grass001_Color.jpg", "ambientCG"), ("assets/sounds/forest.mp3", "Openverse"),
                     ("assets/models/rabbit/rabbit.glb", "Poly Pizza"), ("assets/textures/sky/meadow/meadow_1k.hdr", "Poly Haven")):
        f = root / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b"x")
        _cred(root, {"file": rel, "name": _P(rel).stem, "source": src, "author": "a", "license": "CC0"})
    (root / "design").mkdir(exist_ok=True)
    (root / "design" / "textures.json").write_text('{"Grass001": {"query": "grass", "why": "трава — земля"}}', encoding="utf-8")
    (root / "design" / "sounds.json").write_text('{"music": {"file": "assets/sounds/forest.mp3", "why": "музика лісу"}}',
                                                 encoding="utf-8")
    (root / "design" / "sky.json").write_text('{"query": "meadow", "folder": "meadow", "why": "ясний день"}', encoding="utf-8")
    items = _res.game_items(root)
    ok([i["kind"] for i in items] == ["texture", "model", "music", "sky"] and items[0]["key"] == "texture:grass"
       and items[2]["why"] == "музика лісу", "ресурси гри: для чого кожен і звідки")
    ok(_res.replace_later(root, items[0]) == "me" and "Grass001" not in _ag.texture_notes(root),
       "«Замінити» — агент покаже варіанти на наступному будівництві")
    _res.remove(root, items[2])
    ok(not (root / "assets/sounds/forest.mp3").exists() and (root / "agent/removed/forest.mp3").exists()
       and "music" not in _ag.sound_notes(root), "«Прибрати» — файл у agent/removed, гра візьме синтез")
    ok("polypizza" in _res.CONNECTOR_USE and "itch" in _res.CONNECTOR_USE, "на картках роз'ємів — як вони працюють")

# --- аудит 4: розділи без джерел, рівні в один рядок, ліцензії моделей ---
from haviton.core import story as _st
_ch = _st.chapters("", "1. Нора 2. Поле 3. Темний ліс")
ok([c["title"] for c in _ch] == ["Нора", "Поле", "Темний ліс"], "«Список рівнів» в один рядок — три розділи")
ok(len(_st.chapters("", "1. Нора\n2. Поле")) == 2, "«Список рівнів» по рядку — як раніше")
from haviton.connectors.library import license_ok
ok(license_ok("CC0") and license_ok("CC Attribution") and license_ok("CC-BY-4.0") and license_ok(""),
   "вільні ліцензії дозволено")
ok(not license_ok("CC Attribution-NonCommercial") and not license_ok("CC BY-NC-SA") and not license_ok("CC-BY-ND"),
   "некомерційні й «без змін» ліцензії відкинуто")
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    old_ask = _agent_mod.ask
    _agent_mod.ask = lambda p, m, k, system, msgs, **kw: type("R", (), {"ok": True, "truncated": False,
        "input_tokens": 1, "output_tokens": 1, "text": _fm.answer(system, msgs[0]["content"])})()
    ag = _agent_mod.Agent.__new__(_agent_mod.Agent)
    st = {"stage": "idea", "attempt": 1, "lap": 1, "version_code": "ch1", "version_title": "Уся гра", "version_goal": "",
          "title": "Зайчик", "chapter": 1, "chapter_count": 1, "chapters": [], "passport_approved": True,
          "passport_values": {"title": "Зайчик", "genre": "пригоди"}, "provider": "", "model": "", "api_key": "",
          "root": str(root), "passport_md": "", "sources_md": "", "feedback": "", "errors": []}
    from haviton.core import bible as _bbx
    _bbx.skip(root, "test")              # характеристику перевіряємо окремо — тут старий шлях без неї
    r = ag._idea(st)
    story_txt = (root / _st.STORY_FILE).read_text(encoding="utf-8")
    ok(r.then == "next" and [c["title"] for c in _st.chapters(story_txt)] == ["Нора", "Поле", "Ліс"],
       "гра без джерел — агент сам поділив її на розділи")
    st["chapters"] = _st.chapters(story_txt)
    ok(ag._idea(st).then == "next" and story_txt == (root / _st.STORY_FILE).read_text(encoding="utf-8"),
       "розділи вже є — вдруге не ділить")
    _agent_mod.ask = old_ask

# --- пакет 3: переклад гри англійською й озвучення ---
import json
from haviton.core import localize as _loc, voice as _voice
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    lj = root / "godot" / "haviton" / "level.json"
    lj.parent.mkdir(parents=True)
    lj.write_text(json.dumps({"chapters": [{"title": "Нора", "intro": "Зайчик прокидається"}], "levels": [
        {"title": "Поле", "quest": "Знайди моркву", "cutscene": ["Ранок.", "Зайчик голодний."], "outro": "Ситий!",
         "quest_steps": [{"text": "Знайди 3 моркви", "item": "Морква", "count": 3}],
         "objects": [{"id": "baba", "role": "npc", "name": "Бабуся", "dialog": ["Привіт!", "Морква за полем."]}]}]},
        ensure_ascii=False), encoding="utf-8")
    ok(_loc.pending(root) == 8, "знайдено тексти для перекладу")
    calls = []
    def _ask(system, prompt):
        arr = json.loads(prompt[prompt.index("["):])
        calls.append(len(arr))
        return True, json.dumps(["EN:" + x for x in arr], ensure_ascii=False)
    n, rep_txt = _loc.translate(root, _ask)
    doc = json.loads(lj.read_text(encoding="utf-8"))
    lv = doc["levels"][0]
    ok(n == 8 and lv["title_en"] == "EN:Поле" and lv["cutscene_en"] == ["EN:Ранок.", "EN:Зайчик голодний."]
       and lv["objects"][0]["dialog_en"] == ["EN:Привіт!", "EN:Морква за полем."]
       and lv["quest_steps"][0]["text_en"] == "EN:Знайди 3 моркви" and doc["chapters"][0]["intro_en"], "гру перекладено")
    ok(_loc.translate(root, _ask)[0] == 0 and calls == [10], f"перекладене вдруге не перекладається {calls}")
    ok(_loc.translate(root, lambda a, b: (True, "[1]"))[0] == 0, "без нових текстів ШІ не викликається")
    ok(_voice.count_lines(root, "uk") == 5 and _voice.count_lines(root, "en") == 5, "рядки для озвучення пораховано")
    hits = []
    def _http(url, data, headers, timeout=0, raw=False):
        hits.append((url, data["text"], headers.get("xi-api-key")))
        return b"ID3" + b"x" * 400
    made, msg = _voice.voice_game(root, "key", "uk", http=_http)
    doc = json.loads(lj.read_text(encoding="utf-8"))
    lv = doc["levels"][0]
    ok(made == 5 and len(lv["cutscene_voice"]) == 2 and lv["outro_voice"].startswith("res://assets/voice/")
       and len(lv["objects"][0]["dialog_voice"]) == 2, "репліки й сценки озвучено")
    ok(all(h[2] == "key" for h in hits) and _voice.NARRATOR in hits[0][0], "сценки читає оповідач, ключ передано")
    ok(_voice.voice_game(root, "key", "uk", http=_http)[0] == 0, "озвучене вдруге не генерується")
    ok(_voice.voice_game(root, "key", "en", http=_http)[0] == 5 and "dialog_voice_en" in json.dumps(
        json.loads(lj.read_text(encoding="utf-8"))), "англійське озвучення окремо")

# --- пакет 4: порівняння версій гри ---
from haviton.connectors.versions import GitConnector as _Git
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    lj = root / "godot" / "haviton" / "level.json"
    lj.parent.mkdir(parents=True)
    lj.write_text(json.dumps({"levels": [{"title": "Поле", "objects": [{"role": "player"}, {"role": "enemy"}]}]}), encoding="utf-8")
    g = _Git()
    if g._git():
        g.save_version(root, "перша", push=False)
        sha = g.history(root)[0][0]
        lj.write_text(json.dumps({"levels": [{"title": "Поле", "objects": [{"role": "player"}, {"role": "enemy"},
                                  {"role": "enemy"}]}, {"title": "Ліс", "objects": []}]}), encoding="utf-8")
        cmp_txt = g.compare(root, sha)
        ok("Тоді рівнів: 1 · зараз: 2" in cmp_txt and "enemy 1→2" in cmp_txt and "новий рівень 2. Ліс" in cmp_txt,
           "порівняння версій зрозуміле: " + cmp_txt.replace("\n", " | "))

# --- пакет 4: публікація на itch.io ---
from haviton.connectors.itch import ItchConnector as _Itch
_it = _Itch()
_it.set_enabled(True)
ok(_it.check().status.name == "NOT_CONFIGURED", "itch.io без ключа — підказка")
_it.values.update({"api_key": "k", "target": "haviton/zaichyk"})
ok(_it.check().status.name == "READY", "itch.io готовий з ключем і сторінкою")
with _tf.TemporaryDirectory() as _d:
    (_P(_d) / "win").mkdir(); (_P(_d) / "web").mkdir()
    cmds = _it.commands(str(_P(_d) / "win"), str(_P(_d) / "web"), "0113122026")
    ok([c[2] for c in cmds] == ["haviton/zaichyk:windows", "haviton/zaichyk:html5"] and "--userversion" in cmds[0],
       "butler push: канали windows і html5 з версією")
    calls = []
    import haviton.connectors.itch as _itm
    _itm.ItchConnector.butler = lambda self, progress=None: "/bin/butler"
    rep_txt = _it.publish(str(_P(_d) / "win"), str(_P(_d) / "web"), "1", run=lambda cmd, key: (calls.append((cmd, key)) or (0, "ok")))
    ok(len(calls) == 2 and calls[0][1] == "k" and rep_txt.endswith("https://haviton.itch.io/zaichyk"), "публікація: " + rep_txt)

# --- пакет 4: генерація моделі, якщо в бібліотеках немає ---
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    class _Maker:
        name = "Тестовий генератор"
        def __init__(self): self.prompts = []
        def generate(self, prompt, project_root, progress=None):
            self.prompts.append(prompt)
            f = _P(project_root) / "assets" / "models" / f"gen{len(self.prompts)}" / "m.glb"
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(_GLB)
            return [f]
    mk = _Maker()
    ag = _ag.Agent.__new__(_ag.Agent)
    st = {"root": str(root), "assets": [], "model_libs": [], "model_makers": [mk],
          "design_text": "## Моделі\n- carrot | морква\n- basket | кошик\n- hat | капелюх\n"}
    lg = ag._fetch_models(st)
    ok(len(mk.prompts) == 2 and len(st["assets"]) == 2 and any("кредити" in m for _, m in lg),
       "немає в бібліотеках — генерується, але не більше 2 за будівництво")

# --- пакет 4: ручні позиції зі «Сцени» агент не перезаписує ---
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    old_ask = _agent_mod.ask
    _agent_mod.ask = lambda p, m, k, system, msgs, **kw: type("R", (), {"ok": True, "truncated": False,
        "input_tokens": 1, "output_tokens": 1, "text": _fm.answer(system, msgs[0]["content"])})()
    (root / "design").mkdir(parents=True)
    (root / "design" / "manual_edits.json").write_text(json.dumps({"1|key": [3.3, 0.5, -2.2]}), encoding="utf-8")
    ag = _agent_mod.Agent.__new__(_agent_mod.Agent)
    base = {"stage": "build", "attempt": 2, "lap": 1, "version_code": "ch1", "version_title": "Берег", "version_goal": "",
            "title": "Т", "passport_md": "", "sources_md": "", "design_text": _fm.answer("[[stage:design]] [[chapter:1]]", ""),
            "assets": [], "provider": "", "model": "", "api_key": "", "sounds": [], "textures": [], "skies": [],
            "root": str(root), "feedback": "", "errors": [], "godot_connected": False, "game_info": {}}
    ag._build(base)
    from haviton.bridge.level_view import load_levels as _ll
    l1 = _ll(root / "godot")[0]
    key_obj = next(o for o in l1["objects"] if o["id"] == "key")
    ok(key_obj["position"] == [3.3, 0.5, -2.2], f"ручну позицію збережено: {key_obj['position']}")
    _agent_mod.ask = old_ask

# --- пакет 5: ключі API у сховищі паролів системи ---
from haviton.core import secrets as _sec
_store = {}
class _FakeKeyring:
    priority = 1
    def set_password(self, s, n, v): _store[(s, n)] = v
    def get_password(self, s, n): return _store.get((s, n))
    def delete_password(self, s, n): _store.pop((s, n), None)
_fk = _FakeKeyring()
_old_kr = _sec._keyring
_sec._keyring = type("KR", (), {"get_keyring": staticmethod(lambda: _fk), "set_password": staticmethod(_fk.set_password),
                                "get_password": staticmethod(_fk.get_password),
                                "delete_password": staticmethod(_fk.delete_password)})
saved = _sec.protect({"api_key": "sk-ant-123", "model": "x"}, ["api_key"], "ai_model")
ok(saved["api_key"] == _sec.MARK and saved["model"] == "x" and _store[("Haviton", "ai_model.api_key")] == "sk-ant-123",
   "ключ API пішов у сховище системи, у файлі лише позначка")
ok(_sec.reveal(dict(saved), ["api_key"], "ai_model")["api_key"] == "sk-ant-123", "ключ повертається зі сховища")
_sec._keyring = None
ok(_sec.protect({"api_key": "k"}, ["api_key"], "x")["api_key"] == "k", "без сховища системи — як раніше, у файлі")
_sec._keyring = _old_kr

# --- свій файл, «обійтися без цього», чесний пошук моделей ---
import tempfile as _tf
from haviton.core import resources as _res
from haviton.core.agent import name_matches as _nm
from haviton.connectors.library import Asset as _A
ok(not _nm("kitchen table", _A("1", "Wicker Basket 01", "models")), "кошик не пасує під «kitchen table»")
ok(not _nm("chair", _A("2", "Sofa 02", "models")), "диван не пасує під «chair»")
ok(_nm("wooden chairs", _A("3", "Old Chair", "models")), "«Old Chair» пасує під «wooden chairs»")
ok(_nm("rabbit", _A("4", "Bunny", "models", info="rabbit animal")), "збіг за описом (тегами) теж рахується")
with _tf.TemporaryDirectory() as _d:
    _root = Path(_d)
    _src = _root / "my hare.glb"
    _src.write_bytes(_GLB)
    _opt = _res.own_file(_root, "model", _src)
    ok(_opt["lib"] == _res.LOCAL and (_root / _res.OWN_DIR / _opt["id"] / "my hare.glb").is_file(),
       "свій файл чекає в agent/own")
    try:
        _res.own_file(_root, "model", _root / "x.txt")
        ok(False, "файл не того типу відхилено")
    except ValueError:
        ok(True, "файл не того типу відхилено")
    _files = _res.LocalFiles().download(_res.dict_to_asset(_opt), _root)
    ok(_files and _files[0].is_file() and _files[0].parent.parent.name == "models", f"свій файл у грі: {_files}")
    _cred = json.loads((_root / "assets" / "credits.json").read_text(encoding="utf-8"))
    ok(any(c["license"] == "ваш файл" for c in _cred), "свій файл у титрах")
    _snd = _root / "song.mp3"
    _snd.write_bytes(b"ID3")
    _so = _res.own_file(_root, "music", _snd)
    _sf = _res.LocalFiles().download(_res.dict_to_asset(_so), _root)
    ok(_sf[0].parent.name == "sounds" and _sf[0].suffix == ".mp3", f"своя музика — в assets/sounds: {_sf}")
    _res.choose(_root, {"model:hare": _res.SKIP, "sky": _opt})
    ok(_res.skipped(_root, "model:hare") and not _res.skipped(_root, "sky"), "«обійтися без цього» запам'ятовано")
    ok(_res.chosen(_root, "sky")["lib"] == _res.LOCAL and _res.chosen(_root, "model:hare") is None,
       "вибір свого файлу запам'ятовано")

# --- пробний кадр світу: склад із фактичних файлів, правки, підтвердження ---
from haviton.core import world_preview as _wp, live_check as _lc
from haviton.core import agent as _agm
with _tf.TemporaryDirectory() as _d:
    _root = Path(_d)

    class _PM:
        id, name = "polypizza", "Poly Pizza"
        def search(self, q, kind="models", limit=6):
            return {"pine tree": [_A("t1", "Pine Tree", "models", "A", "CC0")],
                    "birch tree": [_A("t2", "Birch Tree", "models", "A", "CC0")]}.get(q, [_A("w", "Wicker Basket", "models", "A", "CC0")])
        def download(self, a, r):
            from haviton.connectors.library import add_credit
            d = Path(r) / "assets" / "models" / a.name.replace(" ", "_")
            d.mkdir(parents=True, exist_ok=True)
            (d / "m.glb").write_bytes(_GLB)
            add_credit(r, {"file": (d / "m.glb").relative_to(r).as_posix(), "name": a.name, "source": "Poly Pizza",
                           "author": "A", "license": "CC0"})
            return [d / "m.glb"]
    _design = "## Рівні\n1. Ліс\n\n## Моделі\n- pine tree | ялинка — ліс\n- kitchen table | стіл\n"
    _ag2 = _agm.Agent.__new__(_agm.Agent)
    _ag2._say = lambda t: None
    _ag2._ask = lambda s_, p_, **k: (True, '{"changes": [{"key": "model:pine tree", "query": "birch tree"}], '
                                          '"note": "береза замість ялинки"}', (3, 4))
    _res.set_mode(_root, "me")
    _res.choose(_root, {n["key"]: _res.AUTO for n in _res.needs(_design)})
    _s = {"root": str(_root), "title": "Ліс", "design_text": _design, "design_file": "design/d.md", "chapter": 1,
          "lap": 1, "assets": [], "textures": [], "sounds": [], "skies": [], "texture_notes": {}, "sound_notes": {},
          "sky_note": {}, "model_libs": [_PM()], "texture_libs": [], "sound_libs": [], "godot_exe": ""}
    _r = _ag2._preview_wait(_s)
    _st = _wp.load_state(_root)
    _items = {i["what"]: i for i in _st["rounds"][-1]["items"]}
    ok(_r.then == "wait" and _st["status"] == "pending", "кадр світу чекає на людину перед будівництвом")
    ok(_items["ялинка — ліс"]["ok"] and _items["ялинка — ліс"]["name"] == "Pine Tree", "на кадрі — справжня модель")
    ok(not _items["стіл"]["ok"], "чого не завантажено (кошик ≠ стіл) — позначено як відсутнє")
    _lvl = json.loads((_root / _wp.PREVIEW_DIR / "godot" / "haviton" / "level.json").read_text(encoding="utf-8"))
    ok(any("НЕ ЗАВАНТАЖЕНО: kitchen table" in str(o.get("label", "")) for o in _lvl["levels"][0]["objects"]),
       "на кадрі червоний куб «НЕ ЗАВАНТАЖЕНО» замість стола")
    ok(any(str(o.get("asset", "")).endswith("m.glb") for o in _lvl["levels"][0]["objects"]),
       "модель скопійовано в пробний проєкт Godot")
    ok("Godot" in _st["rounds"][-1]["why"], "без Godot кадр не знято — сказано чому, список файлів є")
    ok(_ag2._preview_wait(_s).then == "wait" and len(_wp.load_state(_root)["rounds"]) == 1,
       "поки людина не вирішила — кадр не перезнімається")
    _wp.ask_changes(_root, "заміни ялинку на березу")
    _ag2._refresh_files(_s)
    _r2 = _ag2._preview_wait(_s)
    _st = _wp.load_state(_root)
    _items = {i["what"]: i for i in _st["rounds"][-1]["items"]}
    ok(len(_st["rounds"]) == 2 and _items["ялинка — ліс"]["name"] == "Birch Tree", "правки → новий кадр з березою")
    ok(not (_root / "assets" / "models" / "Pine_Tree").exists() and (_root / "agent" / "removed" / "Pine_Tree").exists(),
       "стара модель — в agent/removed, у гру не потрапить")
    ok(_st["rounds"][-1]["feedback"] == "заміни ялинку на березу", "правки записано до кадру")
    _wp.approve(_root)
    ok(_ag2._preview_wait(_s) is None, "після «Підтвердити» агент будує гру")
    ok(_ag2._preview_wait(dict(_s, lap=2)) is None, "нове коло з тими самими ресурсами — кадр удруге не питає")
    _s2 = dict(_s, lap=2, design_text=_s["design_text"] + "- birch tree | береза\n")
    ok(_ag2._preview_wait(_s2) is not None, "з'явилися нові ресурси — новий кадр на затвердження")
    _res.set_mode(_root, "agent")
    ok(_ag2._preview_wait(dict(_s, lap=3)) is None, "повний автомат — без кадру, як раніше")
    _lr = _lc.run(None, _PM())
    ok(_lr.ok and "chair" in _lr.text, f"перевірка наживо бібліотеки: {_lr.text}")
    ok(_lc.costs_credits(type("C", (), {"id": "elevenlabs"})()) and not _lc.costs_credits(_PM()),
       "платна перевірка попереджає про кредити, безкоштовна — ні")

# --- схема пошуку (дерево тек) і покажчик роз'єму ---
from haviton.core import taxonomy as _tx, asset_index as _aix
_S = _tx.schema()
ok(_S.resolve("hare").path == "model/тварини/дикі/лісові" and "bunny" in _S.resolve("hare").en, "заєць → лісові звірі")
ok(_S.resolve("oak tree").uk == "дуб" and _S.resolve("pine tree").uk == "ялинка", "дуб і ялинка — не просто «дерево»")
ok(_S.resolve("x", "заєць — герой").uk == "заєць", "потреба впізнається й за українським «для чого»")
ok(_S.classify("models", "Low Poly Bunny") == "model/тварини/дикі/лісові", "Bunny → тека зайця")
ok(_S.classify("models", "Thing 7", "", "Animals") == "model/тварини", "без назви — тека за категорією бібліотеки")
with _tf.TemporaryDirectory() as _d:
    _ix = _aix.AssetIndex("testlib", Path(_d))
    _ix.add([_A("b1", "Low Poly Bunny", "models", tags="cute"), _A("w1", "Wicker Basket", "models"),
             _A("t1", "Wooden Table", "models"), _A("a1", "Critter 3", "models", tags="rabbit, animal"),
             _A("z1", "Blob", "models", category="animals")], "models")
    _h = _ix.search("models", "model/тварини/дикі/лісові", _S.resolve("hare").names, "заєць")
    ok([h.uid for h in _h][:2] == ["b1", "a1"] or {h.uid for h in _h} == {"b1", "a1"}, f"заєць: Bunny і Critter(теги) — {[h.name for h in _h]}")
    ok(not _ix.search("models", "model/меблі", _S.resolve("kitchen table").names, "стіл") or
       all(h.uid == "t1" for h in _ix.search("models", "model/меблі", _S.resolve("kitchen table").names, "стіл")),
       "стіл: лише Wooden Table, кошика немає")
    _ix.remember_pick("заєць", "a1", "models")
    ok(_ix.search("models", "model/тварини/дикі/лісові", _S.resolve("hare").names, "заєць")[0].uid == "a1",
       "покажчик учиться: вибране для зайця — першим")
    _ix.forget("a1", "models")
    ok(all(h.uid != "a1" for h in _ix.search("models", "model/тварини/дикі/лісові", ["hare", "rabbit", "bunny"], "заєць")),
       "зниклий з бібліотеки ресурс прибрано з покажчика")
    ok("Покажчик:" in _ix.describe() and _ix.stats()["items"] == 4, f"опис покажчика: {_ix.describe()}")
    class _PH:
        id, name = "polyhaven", "Poly Haven"
        def list_all(self, kind):
            return [_A(f"{kind}1", "Pine Tree" if kind == "models" else "Grass", kind)]
    ok("Додано нових записів: 3" in _aix.refresh(_PH(), Path(_d)), "Poly Haven: увесь каталог у покажчик")
    _ix.clear()
    ok(_ix.stats()["items"] == 0, "покажчик очищено")

# --- щотижневе тихе оновлення покажчиків ---
with _tf.TemporaryDirectory() as _d:
    class _St:
        def __init__(self, n): self.name = n
    class _Chk:
        def __init__(self, n): self.status = _St(n); self.message = ""
    class _PHw:
        id, name, enabled = "polyhaven", "Poly Haven", True
        calls = 0
        def check(self): return _Chk("READY")
        def list_all(self, kind):
            type(self).calls += 1
            return [_A(f"{kind}{type(self).calls}", "Pine Tree", kind)]
    class _Off(_PHw):
        id, name, enabled = "sketchfab", "Sketchfab", False
    _r1 = _aix.weekly([_PHw(), _Off()], Path(_d))
    ok(len(_r1) == 1 and "Poly Haven: +3" in _r1[0], f"щотижневе оновлення: лише увімкнені — {_r1}")
    ok(_aix.weekly([_PHw()], Path(_d)) == [], "за тиждень удруге не оновлює")
    import time as _tm
    ok(len(_aix.weekly([_PHw()], Path(_d), now=_tm.time() + 8 * 86400)) == 1, "через 8 днів — оновлює знову")
    ok(_aix.weekly([_PHw()], Path(_d), stop=lambda: True, now=_tm.time() + 20 * 86400) == [], "закриття Haviton зупиняє")

# --- мініатюри для «на око»: правильне розширення (Claude Code відкриває лише .png/.jpg/.webp) ---
from haviton.core.agent import _img_ext
ok(_img_ext(b"\xff\xd8\xff\xe0rest") == ".jpg" and _img_ext(b"RIFF1234WEBPVP8 ") == ".webp"
   and _img_ext(b"\x89PNG\r\n") == ".png", "мініатюри зберігаються з правильним розширенням")

# --- насичена картинка: небо, повнота моделей, матеріали за назвами, двір довкола хати ---
from haviton.connectors.library import Asset as _As
from haviton.core.agent import sky_fits, sky_rank
_alley = _As("braustuble_alley", "Braustuble Alley", "hdris", "", "CC0", "", tags="urban, alley",
             category="outdoor, urban, morning-afternoon")
_meadow = _As("meadow_2", "Meadow 2", "hdris", "", "CC0", "", tags="field, grass, sunrise",
              category="outdoor, nature, skies, sunrise-sunset")
ok(not sky_fits(_alley, "early morning village") and sky_fits(_alley, "city street morning"),
   "міська вулиця не стає небом села (а для міста — можна)")
ok(sky_fits(_meadow, "early morning village", strict=True) and sky_rank(_meadow, "morning") > sky_rank(_alley, "morning"),
   "для села — небо з природи тієї ж пори дня")
from haviton.core import model_check as _mc, dressing as _dr
with _tf.TemporaryDirectory() as _d:
    _g = _P(_d) / "dido.gltf"
    _g.write_text(json.dumps({"asset": {"version": "2.0"}, "images": [{"uri": "textures/head%20skin.png"},
                                                                      {"uri": "textures/body.png"}],
                              "buffers": [{"uri": "dido.bin", "byteLength": 4}]}), encoding="utf-8")
    (_P(_d) / "dido.bin").write_bytes(b"1234")
    (_P(_d) / "textures").mkdir()
    (_P(_d) / "textures" / "body.png").write_bytes(b"x")
    ok(_mc.gaps(_g) == ["textures/head skin.png"], "модель без текстури голови — неповна (буде біла пляма)")
    (_P(_d) / "textures" / "head skin.png").write_bytes(b"x")
    ok(_mc.gaps(_g) == [], "повна модель проходить перевірку")
    _bad = _P(_d) / "x.glb"; _bad.write_bytes(b"glTF")
    ok(_mc.gaps(_bad) == ["x.glb"] and _mc.gaps(_P(_d) / "ok.glb") == ["ok.glb"], "битий файл моделі — відкидаємо")
    (_P(_d) / "ok.glb").write_bytes(_GLB)
    ok(_mc.gaps(_P(_d) / "ok.glb") == [], "справжній .glb — повний")
ok(_dr.material_query({"id": "stina_liva"}) == "plaster" and _dr.material_query({"id": "pich"}) == "plaster"
   and _dr.material_query({"id": "lava_2"}) == "wood planks" and _dr.material_query({"id": "dakh"}) == "thatch"
   and _dr.material_query({"id": "tyn"}) == "wood" and _dr.material_query({"id": "kolobok"}) == "",
   "матеріал фігури за назвою: стіна — побілка, лава — дошки, дах — солома")
ok(_dr.biome("Колобок у хаті діда й баби, двір") == "village" and _dr.biome("Зайчик у лісі") == "forest"
   and _dr.biome("Кухня, шафи з дерева (wood)") == "", "біом гри за словами дизайну (не за частиною слова)")
_vt = _ag.wanted_textures("## Рівні\n1. Хата діда й баби\n2. Двір\n\n## Текстури\n- wood floor | підлога хати\n")
ok([q for q, _ in _vt][:1] == ["wood floor"] and {"plaster", "thatch", "grass"} <= {q for q, _ in _vt},
   f"село без побілки, соломи й трави виглядає бідно — їх докладено: {_vt}")
_walls = [{"id": "stina_l", "role": "obstacle", "position": [-4, 1, 0], "size": [0.3, 2, 8]},
          {"id": "stina_r", "role": "obstacle", "position": [4, 1, 0], "size": [0.3, 2, 8]},
          {"id": "stina_z", "role": "obstacle", "position": [0, 1, -4], "size": [8, 2, 0.3]}]
ok(_dr.floor_area(_walls) == [-4.15, -4.15, 4.15, 4.0] and _dr.floor_area(_walls[:1]) is None,
   "підлога хати — у межах стін")
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    texs, notes = [], {}
    for f, q in (("Plaster001", "plaster"), ("WoodFloor041", "wood floor"), ("Grass004", "grass")):
        (root / "assets" / "textures" / f).mkdir(parents=True)
        (root / "assets" / "textures" / f / f"{f}_Color.png").write_bytes(b"x")
        texs.append(f"assets/textures/{f}/{f}_Color.png")
        notes[f] = {"query": q, "why": q}
    st = {"root": str(root), "textures": texs, "texture_notes": notes}
    ag = _ag.Agent.__new__(_ag.Agent)
    objs = [dict(o) for o in _walls] + [{"id": "kolobok", "role": "player", "position": [0, 0, 0]}]
    lvl = {"floor": "res://assets/textures/WoodFloor041.png"}
    _n = _dr.dress_level(ag, st, root / "godot", lvl, objs, "Хата діда й баби, двір")
    ok(all(o.get("texture", "").endswith("Plaster001.png") for o in objs[:3]) and "texture" not in objs[3],
       "стіни отримали побілку, герой — ні")
    ok(lvl.get("floor_area") and lvl.get("ground", "").endswith("Grass004.png") and lvl.get("scatter") == "village",
       f"довкола хати — трава, розсип і обрій села: {lvl} {_n}")
    lvl2 = {"floor": "res://assets/textures/WoodFloor041.png"}
    _dr.dress_level(ag, st, root / "godot", lvl2, [{"id": "kolobok", "role": "player", "position": [0, 0, 0]}],
                    "Двір діда й баби")
    ok(lvl2["floor"].endswith("Grass004.png") and "floor_area" not in lvl2, "двір без стін — земля трав'яна, не дошка")
ok(_ag.HEIGHT_LIMITS["npc"][1] < 2.6, "дід не може бути вищим за хату")
from haviton.core.agent import shot_files as _sf
with _tf.TemporaryDirectory() as _d:
    (_P(_d) / "logs" / "shots").mkdir(parents=True)
    for n in ("ch1_l1_hero.png", "ch1_l1_top.png", "ch2_l1_hero.png"):
        (_P(_d) / "logs" / "shots" / n).write_bytes(b"x")
    ok([f.name for f in _sf(_d, 1)] == ["ch1_l1_hero.png", "ch1_l1_top.png"] and _sf(None, 1) == [],
       "на картці Оцінки — знімки саме цього розділу")

# --- текстури Poly Haven лежать у <назва>/textures/ — тека має називатися <назва>, а не «textures» ---
from haviton.core.agent import tex_folder as _tf_, texture_files as _tfs
ok(_tf_("assets/textures/wood_planks_dirt/textures/wood_planks_dirt_diff_1k.jpg") == "wood_planks_dirt"
   and _tf_("assets/textures/Plaster001/Plaster001_Color.jpg") == "Plaster001", "тека текстури — за назвою ресурсу")
with _tf.TemporaryDirectory() as _d:
    root = _P(_d)
    for f in ("thatch_roof_angled", "wood_planks_dirt"):
        (root / "assets" / "textures" / f / "textures").mkdir(parents=True)
        (root / "assets" / "textures" / f / "textures" / f"{f}_diff_1k.jpg").write_bytes(b"x")
    st = {"root": str(root), "textures": _tfs(root)}
    ag = _ag.Agent.__new__(_ag.Agent)
    r1 = ag._texture_ref(st, root / "godot", "thatch_roof_angled")
    r2 = ag._texture_ref(st, root / "godot", "wood_planks_dirt")
    ok(r1.endswith("thatch_roof_angled.jpg") and r2.endswith("wood_planks_dirt.jpg") and r1 != r2,
       f"дві текстури Poly Haven не затирають одна одну: {r1} {r2}")
    ok(_ag.have_texture(st["textures"], {}, "wood planks") == "wood_planks_dirt", "текстуру Poly Haven знайдено за назвою")

# --- «на око» забраковано всіх — модель не береться; хата не під землею; пауза сервісу — один запис ---
import haviton.core.ai_client as _aic
import haviton.connectors.library as _libm
from haviton.connectors.library import Asset as _A5
class _L5:
    name = "Sketchfab"; id = "sketchfab"
_c5 = [(_L5(), _A5(f"m{i}", f"Summer Girl {i}", "models", "a", "CC-BY", thumb_url=f"http://x/{i}.jpg"), 1.0, "")
       for i in range(9)]
_old_get, _old_ask = _libm._get, _aic.ask_images
_calls = []
class _R:
    ok = True
    def __init__(self, t): self.text = t
def _fake_ask(*a, **k):
    _calls.append(len(a[5]))
    return _R('{"так": [], "найкраща": 0}') if len(_calls) == 1 else _R('{"так": [2], "найкраща": 2}')
_libm._get = lambda *a, **k: b"\xff\xd8\xff" + b"0" * 20
_aic.ask_images = _fake_ask
try:
    with _tf.TemporaryDirectory() as _d:
        ag = _ag.Agent.__new__(_ag.Agent)
        st = {"root": _d, "vision": True, "provider": "x", "model": "x", "api_key": ""}
        _lg5 = []
        got = ag._eye_check(st, "red riding hood girl", "героїня", _c5, _lg5)
        ok(_calls == [6, 3] and [c[1].id for c in got] == ["m7"],
           f"перші 6 забраковано — дивимось наступних, беремо схвалену: {_calls} {[c[1].id for c in got]}")
        _calls.clear()
        _aic.ask_images = lambda *a, **k: _R('{"так": [], "найкраща": 0}')
        _lg5 = []
        ok(ag._eye_check(st, "basket", "кошик", _c5, _lg5) == [] and any("не беру" in t for _k, t in _lg5),
           "усіх забраковано — не беремо чужу модель (буде фігура)")
finally:
    _libm._get, _aic.ask_images = _old_get, _old_ask
_lg6 = []
for _i in range(3):
    _ag.search_warn(_lg6, _L5(), f"«q{_i}»", RuntimeError("забагато запитів — сервіс попросив паузу"))
_ag.search_warn(_lg6, _L5(), "«x»", RuntimeError("сервіс відповів помилкою 500"))
ok(len(_lg6) == 2, f"«забагато запитів» — один запис на будівництво: {_lg6}")

# --- Майстерня Blender: агент пише скрипт, Blender будує, помилку ШІ виправляє, око просить поправку ---
import os as _os
from haviton.core import workshop as _ws
ok(_ws.suits("wooden table") and _ws.suits("girl red hood") and _ws.living_kind("girl red hood") == "людина"
   and _ws.living_kind("сірий вовк") == "чотирилапе" and _ws.living_kind("stone well") == "",
   "Майстерня робить і світ, і живих: персонажам і тваринам — скелет і рухи")
ok(_ws.extract_script("ось:\n```python\nfrom hv_blender import *\nfinish('a','b')\n```") != ""
   and _ws.extract_script("просто текст") == "", "код з відповіді ШІ")
ok(_ws.unsafe("import subprocess") and _ws.unsafe("open('x')") and not _ws.unsafe("box('a',(1,1,1),(0,0,0))"),
   "скрипт ШІ — лише моделювання, без файлів і мережі")
with _tf.TemporaryDirectory() as _d:
    _old_appdata = _os.environ.get("APPDATA")
    _os.environ["APPDATA"] = _d
    _old_run = _ws.run_blender
    _runs = []
    def _fake_run(blender, code, out_dir, name, timeout=300, fast=True):
        _runs.append(code)
        if "BROKEN" in code:
            return None, "NameError: name 'boxx' is not defined"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{name}.glb").write_bytes(_GLB)
        shots = []
        for t in ("front", "side", "top"):
            (out_dir / f"{name}_{t}.png").write_bytes(b"png")
            shots.append(str(out_dir / f"{name}_{t}.png"))
        return {"glb": str(out_dir / f"{name}.glb"), "shots": shots, "size_m": [2.3, 1.8, 2.6], "triangles": 900}, ""
    _ws.run_blender = _fake_run
    _asks = []
    def _ask(system, messages):
        _asks.append(messages[-1]["content"])
        n = len(_asks)
        body = "BROKEN\n" if n == 1 else ""
        return f"```python\nimport os\nfrom hv_blender import *\n{body}reset(1)\nfinish('x', os.environ['HV_OUT'])\n```"
    _seen = []
    def _see(prompt, images):
        _seen.append(len(images))
        return '{"добре": false, "виправити": "дах вищий"}' if len(_seen) == 1 else '{"добре": true}'
    try:
        _ws.build(lambda sy, m: (_asks.append(m[0]["content"]) or ""), "blender", "сірий вовк", "", _P(_d) / "o2",
                  tries=1, look_rounds=0, alive="чотирилапе")
        ok("living(" in _asks[-1] and "leg_fl" in _asks[-1], "живому — правила частин для скелета")
        ok(_ws.living_kind("kolobok bun", None, "Колобок — герой | живий: котиться") == "котиться"
           and _ws.living_kind("talking stove", None, "піч | живий: стрибає") == "стрибає"
           and _ws.living_kind("grey wolf", None, "вовк | річ") == ""
           and _ws.living_kind("kolobok bun") == "",
           "ШІ з дизайну вирішує, хто живий і як рухається (Колобок котиться, піч стрибає)")
        _md = _ag.wanted_models("## Моделі\n- kolobok bun | Колобок — герой | живий: котиться\n")
        ok(_md == [("kolobok bun", "Колобок — герой | живий: котиться")], f"позначка руху з дизайну не губиться: {_md}")
        _asks.clear()
        r = _ws.build(_ask, "blender", "stone well", "криниця в селі", _P(_d) / "out", see=_see)
        ok(r.ok and len(_runs) == 3 and "NameError" in _asks[1] and "дах вищий" in _asks[2] and _seen == [3],
           f"помилка Blender → ШІ виправляє; око → поправка: {r.ok} {len(_runs)} {_seen} {r.notes}")
        item = _ws.save_to_library(r, "stone well", "криниця")
        ok((item / "script.py").exists() and (item / "meta.json").exists() and _ws.find_in_library("stone well"),
           "готова модель — у бібліотеці Майстерні")
        ok(_ws.find_in_library("old stone well") is None and _ws.find_in_library("well") is not None,
           "з бібліотеки — лише коли всі слова запиту збігаються")
        game = _P(_d) / "game"
        rel = _ws.to_game(_ws.find_in_library("stone well"), game)
        cr = json.loads((game / "assets" / "credits.json").read_text(encoding="utf-8"))
        ok(rel == "assets/models/stone_well/stone_well.glb" and cr[0]["author"] == _ws.CREDIT,
           f"модель з Майстерні — у теці гри й у титрах: {rel}")
        # агент: Майстерня перед бібліотеками; для персонажа — бібліотеки
        class _B:
            def find(self): return "blender"
            def value(self, k): return "так"
            def candidates(self, root): return []
        ag = _ag.Agent.__new__(_ag.Agent)
        ag._say = lambda *_a, **_k: None
        _old_ask_ag = _ag.ask
        _asks.clear()
        _ag.ask = lambda *a, **k: _aic.AIReply(True, _ask(a[3], a[4]))
        try:
            root = _P(_d) / "g2"
            (root / "design").mkdir(parents=True)
            st = {"root": str(root), "assets": [], "model_libs": [], "blender": _B(), "provider": "Claude (моя підписка)",
                  "model": "x", "api_key": "", "vision": False,
                  "design_text": "## Моделі\n- wooden table | стіл у хаті\n- stone well | криниця\n"}
            lg = ag._fetch_models(st)
            ok(any("assets/models/stone_well/" in a for a in st["assets"])
               and any("assets/models/wooden_table/" in a for a in st["assets"])
               and any("бібліотеки Майстерні" in t for _k, t in lg) and any("Майстерні Blender" in t for _k, t in lg),
               f"агент бере світ з Майстерні (готове — з бібліотеки, нове — будує): {lg}")
        finally:
            _ag.ask = _old_ask_ag
    finally:
        _ws.run_blender = _old_run
        if _old_appdata is None:
            _os.environ.pop("APPDATA", None)
        else:
            _os.environ["APPDATA"] = _old_appdata

# --- «Масштаб» паспорта: 1 рівень — рівно 1 розділ і 1 рівень (а не 5 розділів) ---
from haviton.core import story as _stm
ok(_stm.scale_plan("1 РІВЕНЬ") == (1, 1) and _stm.scale_plan("одне коло") == (1, 1)
   and _stm.scale_plan("3 рівні по 5 хв") == (3, 1) and _stm.scale_plan("2 розділи по 2 рівні") == (2, 2)
   and _stm.scale_plan("коротка гра") == (None, None), "масштаб з паспорта → розділи й рівні")
_md5 = "## Розділи\n" + "".join(f"{i}. **Р{i}** — подія\n" for i in range(1, 6))
ok(len(_stm.chapters(_md5, "", "1 рівень")) == 1 and len(_stm.chapters(_md5, "", "")) == 5,
   "сюжет з 5 розділів, а в паспорті 1 рівень — у грі 1 розділ")
ok("РІВНО 1 розділ" in _stm.reduce_prompt(["x"], "1 рівень") and "3–8" in _stm.reduce_prompt(["x"], ""),
   "ШІ просимо рівно стільки розділів, скільки в паспорті")
ok("РІВНО 1 рівень" in _ag._levels_rule({"passport_values": {"scale": "1 рівень"}}, 1), "і рівно 1 рівень у розділі")

# --- готовність до роботи: 🟢 / 🟡 / 🔴 перед початком ---
from haviton.connectors import default_connectors as _dc
from haviton.core import readiness as _rd


class _Orc:
    def __init__(self):
        self.connectors = _dc()

    def connector(self, cid):
        return next(c for c in self.connectors if c.id == cid)


_o = _Orc()
_o.connector("storage").values["folder"] = str(TMP / "games_ready")
_o.connector("ai_model").values["provider"] = "Тест (без ШІ)"
_r = _rd.assess(_o)
ok(_r.level == _rd.RED and "Тест" in _r.of(_rd.RED)[0].text, "тестовий ШІ — червоне: гри за паспортом не вийде")
_fake_godot = TMP / "godot_fake.exe"
_fake_godot.write_text("x")
_g = _o.connector("godot")
_g.check = lambda: _rd.Status and type("R", (), {"status": _rd.Status.READY, "message": "Godot 4.5"})()
_o.connector("ai_model").values.update({"provider": "Anthropic (Claude)", "api_key": "k", "model": "claude-opus-5-5"})
_b = _o.connector("blender")
_b.find = lambda: str(_fake_godot)
_b.values["enabled"] = "1"
_r = _rd.assess(_o)
ok(_r.level in (_rd.GREEN, _rd.YELLOW) and not _r.of(_rd.RED), "сильна модель + Godot + Blender — без червоного")
ok(any(i.title == "Моделі світу" and i.level == _rd.GREEN for i in _r.items), "Майстерня Blender — зелене")
_o.connector("ai_model").values["model"] = "claude-haiku-4-5"
ok(next(i for i in _rd.assess(_o).items if i.title == "ШІ-агент").level == _rd.YELLOW, "слабка модель — жовте")
_o.connector("ai_model").values["model"] = "claude-opus-5-5"
_b.values["workshop"] = "ні"
ok(next(i for i in _rd.assess(_o).items if i.title == "Моделі світу").level == _rd.YELLOW,
   "Майстерню вимкнено — жовте (стиль різнобійний)")
_b.find = lambda: ""
for _cid in ("polypizza", "sketchfab", "polyhaven", "meshy", "tripo"):
    _o.connector(_cid).values["enabled"] = "0"
_it = next(i for i in _rd.assess(_o).items if i.title == "Моделі світу")
ok(_it.level == _rd.RED and _it.connector == "blender", "ні Blender, ні бібліотек моделей — червоне, підказка на Blender")
_o.connector("polyhaven").values["enabled"] = "1"
ok(next(i for i in _rd.assess(_o).items if i.title == "Моделі світу").level == _rd.YELLOW,
   "без Blender, але з Poly Haven (без ключа) — жовте, не червоне")
_o.connector("ai_model").values.update({"provider": "Ollama (локально)"})
_o.connector("ollama").values["model"] = "qwen2.5:14b"
ok(next(i for i in _rd.assess(_o).items if i.title == "ШІ-агент").level == _rd.YELLOW, "Ollama 14b — жовте")
ok("🟡" in _rd.assess(_o).text(), "звіт для журналу з кольорами")

# --- заставка меню: чистий знімок гри → res://haviton/cover.png ---
_cg = TMP / "cover_game"
(_cg / "haviton").mkdir(parents=True, exist_ok=True)
_sh = TMP / "cover_shots"
_sh.mkdir(exist_ok=True)
for _n, _b in (("ch1_l1_hero.png", b"H"), ("ch1_l1_cover.png", b"C"), ("ch1_l1_top.png", b"T")):
    (_sh / _n).write_bytes(_b)
_dst = _ag.set_cover(_cg, [_sh / "ch1_l1_hero.png", _sh / "ch1_l1_top.png"], 1)
ok(_dst and _dst.read_bytes() == b"C", "заставка — чистий кадр без написів (cover), а не кадр з HUD")
(_sh / "ch2_l1_cover.png").write_bytes(b"2")
(_sh / "ch2_l1_hero.png").write_bytes(b"2")
ok(_ag.set_cover(_cg, [_sh / "ch2_l1_hero.png"], 2) is None and _dst.read_bytes() == b"C",
   "пізніші розділи не міняють заставку першого")
(_sh / "ch1_l1_cover.png").unlink()
ok(_ag.set_cover(_cg, [_sh / "ch1_l1_hero.png"], 1).read_bytes() == b"H", "без чистого кадру — знімок очима героя")
_shroot = TMP / "shroot"
(_shroot / "logs" / "shots").mkdir(parents=True, exist_ok=True)
for _n in ("ch1_l1_hero.png", "ch1_l1_top.png", "ch1_l1_cover.png"):
    (_shroot / "logs" / "shots" / _n).write_bytes(b"x")
ok([p.name for p in _ag.shot_files(_shroot, 1)] == ["ch1_l1_hero.png", "ch1_l1_top.png"],
   "картка оцінки показує героя й огляд, без кадру заставки")
ok("--haviton-menu-shot=" in (Path(_ag.__file__).parents[1] / "bridge" / "game.gd").read_text(encoding="utf-8"),
   "гра вміє зняти своє меню із заставкою")

# --- «Характеристика гри»: розділи, персонажі, об'єкти, місця, предмети; ескізи SVG; модель за ескізом ---
from haviton.core import bible as _bb
from haviton.core import story as _st2
_broot = TMP / "bible_game"
(_broot / "design").mkdir(parents=True, exist_ok=True)
_draft_json = json.dumps({
    "chapters": [{"title": "Хатинка", "summary": "Колобок тікає з хати", "mood": "весело"},
                 {"title": "Ліс", "summary": "зустріч із вовком", "mood": "тривожно"},
                 {"title": "Лисиця", "summary": "хитра лиса", "mood": "казково"}],
    "characters": [{"name": "Колобок", "en": "kolobok bun", "desc": "круглий жовтий хлібчик", "role": "герой",
                    "alive": "котиться", "chapters": [1, 2, 3]},
                   {"name": "Вовк", "en": "grey wolf", "desc": "сірий вовк", "role": "ворог", "alive": "чотирилапе",
                    "chapters": "2"}],
    "objects": [{"name": "Хата баби", "en": "old cottage", "desc": "біла мазанка", "chapters": [1]}],
    "places": [{"name": "Ліс", "desc": "ялинки, вечір", "chapters": [2]}],
    "items": [{"name": "Ромашка", "en": "daisy", "desc": "квітка для бонусу"}]}, ensure_ascii=False)
_d = _bb.parse_draft("Ось:\n```json\n" + _draft_json + "\n```")
ok(_d and len(_d["chapters"]) == 3 and _d["characters"][1]["alive"] == "чотирилапе"
   and _d["characters"][1]["chapters"] == [2] and _d["characters"][0]["role"] == "герой", "чернетка характеристики")
ok(all(e.get("id") for sec, _t in _bb.SECTIONS for e in _d[sec]), "у кожного запису є id")
ok(_bb.parse_draft("не json") is None, "зіпсована відповідь — None")
_bad = ('<svg viewBox="0 0 512 512" onload="alert(1)"><script>alert(2)</script><rect width="10" height="10" '
        'fill="red"/><circle r="5"/><ellipse rx="3" ry="2"/><image href="http://x/y.png"/>'
        '<a href="http://evil">x</a><polygon points="1,2 3,4 5,6" onclick="z()"/></svg>')
_clean = _bb.extract_svg("```svg\n" + _bad + "\n```")
ok(_clean and "script" not in _clean and "onload" not in _clean and "onclick" not in _clean
   and "http://x" not in _clean and "http://evil" not in _clean and "<rect" in _clean and "xmlns" in _clean,
   "ескіз SVG очищено: без скриптів, подій і зовнішніх посилань")
ok(_bb.extract_svg("<svg><rect/></svg>") == "", "порожній ескіз (менше 3 фігур) відкинуто")
_sp = _bb.sketch_prompt("characters", _d["characters"][1], "low poly", "<svg/>", "веселий сірий вовк")
ok("веселий сірий вовк" in _sp and "чотирилапе" in _sp and "```svg" in _sp, "запит нового ескізу з правкою")
_d["characters"][1]["sketches"] = [{"svg": _clean, "desc": "сірий вовк"}]
_d["characters"][1]["pick"] = 0
_d["status"] = _bb.DRAFT
_bb.save(_broot, _d)
ok(_bb.is_pending(_broot) and _bb.design_context(_bb.load(_broot), 2) == "", "чернетка: ще не джерело для дизайну")
_bb.approve(_broot)
_bl = _bb.load(_broot)
_ctx2 = _bb.design_context(_bl, 2)
ok("grey wolf" in _ctx2 and "kolobok bun" in _ctx2 and "old cottage" not in _ctx2 and "ялинки" in _ctx2
   and "тривожно" in _ctx2, "дизайн розділу 2: вовк і колобок, без хати з розділу 1, місце й настрій")
ok("old cottage" in _bb.design_context(_bl, 1) and "daisy" in _bb.design_context(_bl, 3),
   "предмет без розділів — у всіх розділах")
_sttxt = (_broot / _st2.STORY_FILE).read_text(encoding="utf-8")
ok(len(_st2.chapters(_sttxt)) == 3 and "Хатинка" in _sttxt, "затверджені розділи → design/story.md")
_hit = _bb.find_entry(_bl, "grey wolf")
ok(_hit and _hit[1]["name"] == "Вовк" and _bb.find_entry(_bl, "wolf")[1]["name"] == "Вовк"
   and _bb.find_entry(_bl, "dragon") is None, "модель з дизайну → запис характеристики")
ok(_bb.sketch(_hit[1]) == _clean, "вибраний ескіз")

# агент: після паспорта складає чернетку й чекає; затверджено — іде далі; тестовий ШІ — пропускає
_ag2 = _agent_mod.Agent.__new__(_agent_mod.Agent)
_broot2 = TMP / "bible_game2"
_broot2.mkdir(exist_ok=True)
_old_ask2 = _agent_mod.ask
_agent_mod.ask = lambda p, m, k, system, msgs, **kw: type("R", (), {"ok": True, "truncated": False,
    "input_tokens": 5, "output_tokens": 7, "text": _draft_json})()
_cfgc = config.load(); _cfgc["stop_at_stages"] = True; config.save(_cfgc)   # зупинки увімкнено (вкл. характеристику)
_s2 = {"stage": "idea", "attempt": 1, "lap": 1, "version_code": "v1", "version_title": "П", "version_goal": "",
       "title": "Колобок", "passport_md": "# Паспорт", "sources_md": "", "rules_md": "", "provider": "Claude (моя підписка)",
       "model": "", "api_key": "", "root": str(_broot2), "passport_approved": True, "chapter": 1,
       "passport_values": {"scale": "1 рівень"}, "story_md": "", "chapters": []}
_r = _ag2._idea(_s2)
_b2 = _bb.load(_broot2)
ok(_r.then == "wait" and _b2["status"] == _bb.DRAFT and _b2["source"] == "passport" and len(_b2["chapters"]) == 1,
   "після паспорта — чернетка характеристики на затвердження (масштаб «1 рівень» → 1 розділ)")
ok(_ag2._idea(_s2).then == "wait", "доки не затверджено — агент чекає")
_bb.approve(_broot2)
# зупинки вимкнено — чернетка складається, але агент НЕ спиняється на характеристиці
_cfgc["stop_at_stages"] = False; config.save(_cfgc)
_broot2b = TMP / "bible_game2b"; _broot2b.mkdir(exist_ok=True)
_r2 = _ag2._idea(dict(_s2, root=str(_broot2b)))
_b2b = _bb.load(_broot2b)
ok(_r2.then != "wait" and _b2b and _b2b["status"] == _bb.APPROVED,
   "без зупинки на характеристиці — чернетка складається й одразу затверджується, процес іде далі")
_s2["chapters"] = [{"title": "Хатинка"}]
ok(_ag2._idea(_s2).then == "next", "затверджено — до дизайну")
_agent_mod.ask = _old_ask2
_broot3 = TMP / "bible_game3"
_broot3.mkdir(exist_ok=True)
_r3 = _ag2._idea(dict(_s2, root=str(_broot3), provider="Тест (без ШІ)", chapters=[{"title": "x"}]))
ok(_r3.then == "next" and _bb.status(_broot3) == _bb.SKIPPED, "тестовий ШІ — без характеристики")

# модель, затверджена в характеристиці, береться в гру без пошуку
(_broot / "assets" / "models" / "grey_wolf").mkdir(parents=True, exist_ok=True)
(_broot / "assets" / "models" / "grey_wolf" / "grey_wolf.glb").write_bytes(b"glTF")
_bl["characters"][1]["model"] = "assets/models/grey_wolf/grey_wolf.glb"
_bb.save(_broot, _bl)
_lg: list = []
_sx = {"root": str(_broot), "assets": []}
ok(_ag2._from_characteristics(_sx, "grey wolf", "ворог", _lg) == "assets/models/grey_wolf/grey_wolf.glb"
   and "assets/models/grey_wolf/grey_wolf.glb" in _sx["assets"], "затверджена модель за ескізом — у гру")

# --- дві зупинки наприкінці будівництва: Персонажі → Карта → далі ---
from haviton.core import stage_gate as _sgt
_cfgg = config.load()
_cfgg.update({"stop_at_stages": True, "stop_characters": True, "stop_map": True, "stop_characteristics": False})
config.save(_cfgg)

def _fakeg(p, m, k, system, msgs, **kw):
    return type("R", (), {"ok": True, "truncated": False, "input_tokens": 1, "output_tokens": 1,
                          "text": _fm.answer(system, msgs[0]["content"])})()
_agent_mod.ask = _fakeg
with _tf.TemporaryDirectory() as _gd:
    groot = _P(_gd)
    gag = _agent_mod.Agent.__new__(_agent_mod.Agent)
    gbase = {"stage": "build", "attempt": 1, "lap": 1, "version_code": "v1", "version_title": "П", "version_goal": "",
             "title": "Т", "passport_md": "", "sources_md": "", "design_text": _fm.answer("[[stage:design]]", ""),
             "assets": [], "provider": "", "model": "", "api_key": "", "sounds": [], "textures": [], "root": str(groot),
             "feedback": "", "errors": [], "godot_connected": False, "game_info": {}}
    g1 = gag._build(dict(gbase))
    ok(g1.then == "wait" and _sgt.pending_kind(groot) == "characters", "стоп 1: будівництво спиняється на Персонажах")
    _nlv = len((__import__("haviton.bridge.level_view", fromlist=["x"]).load_levels(groot / "godot")))
    ok(_nlv >= 1, "до зупинки рівні вже збудовані (є що показати)")
    _sgt.approve(groot, "characters")
    g2 = gag._build(dict(gbase))
    ok(g2.then == "wait" and _sgt.pending_kind(groot) == "map", "стоп 2: після Персонажів — Карта")
    # ручна правка карти переживає відновлення (агент не перебудовує, доки зупинки відкриті)
    _lvp = groot / "godot" / "haviton" / "level.json"
    _doc = _json.loads(_lvp.read_text(encoding="utf-8"))
    _doc["levels"][0]["objects"][0]["position"] = [9.0, 0.5, 9.0]
    _lvp.write_text(_json.dumps(_doc, ensure_ascii=False), encoding="utf-8")
    g2b = gag._build(dict(gbase))
    _doc2 = _json.loads(_lvp.read_text(encoding="utf-8"))
    ok(g2b.then == "wait" and _doc2["levels"][0]["objects"][0]["position"] == [9.0, 0.5, 9.0],
       "правка карти не затирається при відновленні зупинки")
    _sgt.approve(groot, "map")
    g3 = gag._build(dict(gbase))
    ok(g3.then == "next" and not _sgt.state(groot).get("open"), "після двох підтверджень — далі до «Перевірки»")
    _doc3 = _json.loads(_lvp.read_text(encoding="utf-8"))
    ok(_doc3["levels"][0]["objects"][0]["position"] == [9.0, 0.5, 9.0], "правка карти збережена й після завершення зупинок")
    # перемикач вимкнено — зупинок немає
    _cfgg["stop_at_stages"] = False; config.save(_cfgg)
    with _tf.TemporaryDirectory() as _gd2:
        g0 = gag._build(dict(gbase, root=str(_P(_gd2))))
        ok(g0.then == "next", "перемикач «Зупинятись на етапах» вимкнено — будівництво не спиняється")
_cfgg["stop_at_stages"] = False; _cfgg["stop_characters"] = False; _cfgg["stop_map"] = False; config.save(_cfgg)

# --- правки персонажа в розмові з агентом (char_edit) ---
from haviton.core import char_edit as _ce
with _tf.TemporaryDirectory() as _cd:
    croot = _P(_cd)
    (croot / "godot" / "haviton").mkdir(parents=True)
    _lvl = {"levels": [{"chapter": 1, "objects": [
        {"id": "vovk", "role": "enemy", "shape": "character", "color": "#333333", "size": [1, 1.6, 1], "name": "Вовк"},
        {"id": "kolobok", "role": "player", "shape": "sphere", "color": "#e8b04b", "size": [0.5, 0.5, 0.5]},
        {"id": "pich", "role": "obstacle", "shape": "box"}]}]}
    (croot / "godot" / "haviton" / "level.json").write_text(_json.dumps(_lvl), encoding="utf-8")
    chs = _ce.characters(croot)
    ok([c["id"] for c in chs] == ["vovk", "kolobok"], f"персонажі гри (без obstacle): {[c['id'] for c in chs]}")
    ok(_ce.parse_edit('{"color":"#808080","size":[1.5,2.4,1.5],"kind":"Wolf!","note":"більший сірий вовк"}')
       == {"color": "#808080", "size": [1.5, 2.4, 1.5], "kind": "wolf", "note": "більший сірий вовк"},
       "розбір правки: колір, розмір, вид очищені")
    ok(_ce.parse_edit("нема json") == {} and _ce.parse_edit('{"color":"сірий"}') == {}, "сміття у правці відкидається")
    msg = _ce.apply_edit(croot, "vovk", {"color": "#808080", "size": [1.5, 2.4, 1.5], "note": "сірий великий"})
    _lvl2 = _json.loads((croot / "godot" / "haviton" / "level.json").read_text(encoding="utf-8"))
    _v = _lvl2["levels"][0]["objects"][0]
    ok(_v["color"] == "#808080" and _v["size"] == [1.5, 2.4, 1.5] and "сірий" in msg, "правку накладено на модель у level.json")
    ok(_ce.load_appearance(croot).get("1|vovk", {}).get("color") == "#808080", "правка вигляду збережена для наступних кіл")
    ok("вигляд персонажа" in _ce.edit_prompt(chs[0], "зроби більшим і сірішим").lower()
       or "персонаж" in _ce.edit_prompt(chs[0], "x").lower(), "є підказка для агента")

# --- вигляд за описом (appearance): запас на першу збірку ---
from haviton.core import appearance as _ap
ok(_ap.color_for({"name": "Сірий вовк"}) == "#8a8d93", "колір зі слова «сірий»")
ok(_ap.color_for({"name": "руда лисиця"}) == "#c8702f", "колір зі слова «рудий»")
ok(_ap.color_for({"name": "Вовк", "kind": "wolf"}) == "#7d7f86", "колір за видом тварини, коли слова нема")
ok(_ap.color_for({"name": "ящик"}) == "", "нема підказки — нема кольору")
ok(_ap.color_for({"name": "сірий", "color": "#123456"}) == "#8a8d93" and _ap.has_color({"color": "#123456"}),
   "власний колір ШІ має пріоритет (застосовується лише коли свого нема)")
ok(_ap.size_mul({"name": "великий ведмідь"}) == 1.4 and _ap.size_mul({"name": "маленька мишка"}) == 0.6
   and _ap.size_mul({"name": "вовк"}) == 1.0, "множник розміру: великий 1.4, малий 0.6, звичайний 1.0")
ok(not _ap.has_size({}) and _ap.has_size({"size": [1, 2, 1]}), "has_size бачить заданий розмір")
# інтеграція: описаний об'єкт без кольору/розміру отримує їх; із власними — лишаються
with _tf.TemporaryDirectory() as _apd:
    _apr = _P(_apd); (_apr / "godot").mkdir(parents=True)
    _apag = _agent_mod.Agent.__new__(_agent_mod.Agent)
    _aps = {"root": str(_apr), "chapter": 1}
    _lv, _roles, _view = _apag._objects(_aps, {"objects": [
        {"id": "vovk", "role": "enemy", "shape": "box", "name": "Великий сірий вовк"},
        {"id": "box1", "role": "obstacle", "shape": "box", "color": "#112233", "size": [2, 2, 2]}]}, _apr / "godot", [])
    _wolf = next(o for o in _lv if o["id"] == "vovk")
    _box = next(o for o in _lv if o["id"] == "box1")
    ok(_wolf.get("color") == "#8a8d93" and _wolf["size"][1] == 1.4, f"описаний вовк: сірий і більший ({_wolf.get('color')}, {_wolf['size']})")
    ok(_box.get("color") == "#112233" and _box["size"] == [2, 2, 2], "об'єкт із власним кольором/розміром не змінено")

# --- зупинка «Сценарій» (кольоровий): ворота після характеристики ---
from haviton.core import bible as _bbl
_cfgs = config.load(); _cfgs["stop_at_stages"] = True; config.save(_cfgs)
with _tf.TemporaryDirectory() as _scd:
    _scr = _P(_scd)
    _agsc = _agent_mod.Agent.__new__(_agent_mod.Agent)
    _sst = {"root": str(_scr)}
    ok(_agsc._scenario_gate(_sst) is None, "нема характеристики — зупинки сценарію нема")
    _bbl.save(_scr, {"status": _bbl.APPROVED, "chapters": [{"n": 1, "title": "Р"}], "characters": [], "objects": [],
                     "scenes": [{"chapter": 1, "place": "ліс", "action": "котиться", "who": "Колобок", "lines": []}]})
    ok(_bbl.scenario_pending(_scr), "сцени є й не підтверджено → зупинка сценарію чекає")
    _g = _agsc._scenario_gate(_sst)
    ok(_g is not None and _g.then == "wait", "агент спиняється на сценарії")
    _bbl.confirm_scenario(_scr)
    ok(not _bbl.scenario_pending(_scr) and _agsc._scenario_gate(_sst) is None, "після підтвердження сценарію — агент іде далі")
    _cfgs["stop_at_stages"] = False; config.save(_cfgs)
    _bbl.save(_scr, {"status": _bbl.APPROVED, "chapters": [{"n": 1}], "characters": [], "objects": [],
                     "scenes": [{"chapter": 1, "place": "ліс", "action": "к", "who": "К", "lines": []}]})
    ok(_bbl.scenario_pending(_scr) and _agsc._scenario_gate(_sst) is None, "перемикач вимкнено — зупинки сценарію нема")
_cfgs["stop_at_stages"] = False; config.save(_cfgs)

# --- риси людини-персонажа (дід/баба/дитина) з опису ---
from haviton.core import human as _hu
_did = _hu.features("Дід")
ok(_did.get("sex") == "m" and _did.get("age") == "old" and _did.get("beard") is True and _did.get("hair") == "#d9d9d9",
   f"Дід → старий чоловік із сивою бородою ({_did})")
_bab = _hu.features("Баба")
ok(_bab.get("sex") == "f" and _bab.get("age") == "old" and _bab.get("kerchief") is True,
   f"Баба → стара жінка в хустці ({_bab})")
ok(_hu.features("Хлопчик").get("age") == "child" and _hu.features("Хлопчик").get("sex") == "m", "хлопчик → дитина, чоловік")
ok(_hu.features("Вовчик-братик") == {} or "sex" in _hu.features("Вовчик-братик"), "без людських підказок — порожньо чи нейтрально")
# інтеграція: об'єкт-людина у level отримує риси
with _tf.TemporaryDirectory() as _hd:
    _hr = _P(_hd); (_hr / "godot").mkdir(parents=True)
    _hag = _agent_mod.Agent.__new__(_agent_mod.Agent)
    _hlv, _hr2, _hv = _hag._objects({"root": str(_hr), "chapter": 1}, {"objects": [
        {"id": "did", "role": "npc", "shape": "character", "name": "Дід"}]}, _hr / "godot", [])
    _o = _hlv[0]
    ok(_o.get("human", {}).get("beard") is True and _o["human"].get("age") == "old", f"фігура Діда несе риси ({_o.get('human')})")

# --- згладження: органічні моделі позначаються smooth, тверді — ні ---
from haviton.bridge import level_view as _lv
_cmds = _lv.view_commands({"objects": [
    {"id": "vovk", "role": "enemy", "asset": "res://assets/wolf/wolf.glb"},
    {"id": "hata", "role": "obstacle", "asset": "res://assets/house/house.glb"}]}, _P("/tmp"))
_sm = {c["id"]: c.get("smooth") for c in _cmds if c.get("cmd") == "spawn_model"}
ok(_sm.get("vovk") is True and _sm.get("hata") is False, f"персонаж → smooth, ящик/хата → ні ({_sm})")

# --- живі індикатори роз'ємів (🔵 працює зараз) ---
from haviton.core.orchestrator import Orchestrator as _Orc
import time as _tm
_o = _Orc()
ok(_o.busy_connectors() == set(), "спершу жоден роз'єм не працює")
with _o.busy("godot"):
    ok("godot" in _o.busy_connectors(), "під час роботи роз'єм — у списку працюючих")
ok("godot" in _o.busy_connectors(), "одразу після завершення — ще світиться (післясвіт)")
with _o.busy("ai_model"):
    with _o.busy("ai_model"):
        pass
    ok("ai_model" in _o.busy_connectors(), "вкладені виклики: світиться, доки не завершились усі")
_tm.sleep(1.3)
ok("godot" not in _o.busy_connectors() and "ai_model" not in _o.busy_connectors(), "післясвіт згас — роз'єми вільні")

# Майстерня отримує ескіз: у завданні ШІ — SVG, у перевірці оком — спершу ескіз
_seen_task: dict = {}
_ws_b = __import__("haviton.core.workshop", fromlist=["x"])
_old_run = _ws_b.run_blender
_ws_b.run_blender = lambda exe, code, out, name, **kw: (None, "стоп")
_ws_b.build(lambda system, messages: (_seen_task.update(t=messages[0]["content"]) or ""), "blender", "grey wolf",
            "сірий вовк", TMP / "wsb", sketch_svg=_clean, tries=1, look_rounds=0)
_ws_b.run_blender = _old_run
ok("```svg" in _seen_task.get("t", "") and "<rect" in _seen_task.get("t", ""), "Майстерня будує за ескізом")

ok(_bb._en("Хата матері", "mother's house") == "mothers house", "англійська назва без «mother s house»")

# --- етап 1: графіка (повний режим Forward+, AGX-тон проти пересвічення, чиста заставка) ---
from haviton.bridge import godot_files as _gf
_pg = _gf.project_godot("Гра")
ok("forward_plus" in _pg and 'rendering_method.mobile="gl_compatibility"' in _pg, "повний режим Forward+ з відкотом на простий")
_gg = (Path(_ag.__file__).parents[1] / "bridge" / "game.gd").read_text(encoding="utf-8")
ok("TONE_MAPPER_AGX" in _gg, "AGX-тонування — без пересвічення")
ok("func _hide_world_labels" in _gg and "_hide_world_labels(self, hidden3d)" in _gg, "заставка без підписів над персонажами")
ok("ssao_enabled" in _gg, "обʼємне затінення у повному режимі")

# --- етап 2: насичений світ (обрій на рівнях будь-якого розміру, кущі, густіша зелень) ---
_dr = (Path(_ag.__file__).parents[1] / "bridge" / "dress.gd").read_text(encoding="utf-8")
ok("if r0 > 33.0:" not in _dr, "обрій будується й на великих рівнях (прибрано межу r0>33)")
ok('name = "Bushes"' in _dr, "кущі — середній ярус зелені")
ok("* 2.4 * dens" in _dr, "густіша трава")
ok("for ring in 2:" in _dr, "два кільця дерев на обрії — глибина")

# --- етап 3: персонажі (охайна фігура; люди без моделі — вбудований shape character) ---
_pr = (Path(_ag.__file__).parents[1] / "bridge" / "props.gd").read_text(encoding="utf-8")
ok("_HAIRS" in _pr and "_OUTFITS" in _pr and "_shoulders" in _pr, "персонаж: волосся, одяг, плечі")
ok("static func _outfit" in _pr, "білий колір → приємний одяг (не біла пляма)")
from haviton.core import bible as _bb3
_bbp = {"status": _bb3.APPROVED, "characters": [
    {"id": "a", "name": "Шапочка", "en": "red girl", "desc": "дівчинка в червоному", "role": "герой",
     "alive": "людина", "chapters": [], "model": ""},
    {"id": "b", "name": "Вовк", "en": "grey wolf", "desc": "сірий", "role": "ворог", "alive": "чотирилапе",
     "chapters": [], "model": ""},
    {"id": "c", "name": "Фея", "en": "fairy", "desc": "модель", "role": "друг", "alive": "людина",
     "chapters": [], "model": "assets/models/fairy/fairy.glb"}], "objects": [], "places": [], "items": []}
_ctx3 = _bb3.design_context(_bb3.normalize(_bbp), 1)
ok("shape character" in _ctx3 and "Шапочка" in _ctx3.split("## Моделі")[0], "людина без моделі → shape character")
ok("grey wolf" in _ctx3, "тварина лишається моделлю/кіндом")
ok("fairy" in _ctx3 and "shape character" in _ctx3, "людина з власною моделлю — лишається моделлю")

# --- етап 4: умови використання, гейт платних роз'ємів, апаратна перевірка ---
from haviton.core import terms as _tm
import tempfile as _tf2, os as _os2
_os2.environ["APPDATA"] = _tf2.mkdtemp()
ok(not _tm.accepted(), "спершу умови не прийнято")
class _Free: pricing = "Безкоштовно"
class _Paid: pricing = "Платно (свій API-ключ)"
ok(_tm.gated(_Paid()) and not _tm.gated(_Free()), "гейт лише на платні роз'єми")
_tm.accept()
ok(_tm.accepted() and _tm.record().get("version") == _tm.VERSION and _tm.record().get("date"), "згода збережена з датою й версією")
ok("ПЕРЕВАЖАЄ" in _tm.TERMS_UK.upper() and "PREVAIL" in _tm.TERMS_EN.upper(), "умови: переважає українська")
ok("відповідає за такі списання" in _tm.TERMS_UK and "not responsible for such charges" in _tm.TERMS_EN, "умови: відповідальність за платні сервіси")
from haviton.core import readiness as _rd2
ok(callable(_rd2._hardware) and isinstance(_rd2._hardware(), list) and _rd2._hardware(), "апаратна перевірка (пам'ять, відеокарта)")

# --- етап 5: економна модель для рутинного будування ---
from haviton.connectors.ai_model import AIModelConnector as _AIM
_aim = _AIM()
_aim.values = {"provider": "Claude (моя підписка)", "model": "claude-opus-5-5", "model_eco": ""}
ok(_aim.eco_model() == "claude-haiku-5-5", "підписка: економна модель за замовчуванням — дешевша")
_aim.values["model_eco"] = "custom-model"
ok(_aim.eco_model() == "custom-model", "задану економну модель поважаємо")
_aim.values = {"provider": "Ollama (локально)", "model": "qwen", "model_eco": ""}
ok(_aim.eco_model() == "qwen", "Ollama — та сама модель (нема дешевшої)")
_agsrc = (Path(_ag.__file__)).read_text(encoding="utf-8")
ok('"model_eco": ai.eco_model()' in _agsrc, "знімок стану несе економну модель")
ok("економна модель не впоралася — беру сильну" in _agsrc and "ask(prov, cur[0], key" in _agsrc,
   "рутина Майстерні — економна модель з відкотом на сильну")

# --- Сценарій: чисте джерело + сцени з цитатами й репліками ---
from haviton.core.sources import html_to_text as _h2t
_html = ("<html><head><title>Колобок</title></head><body><header><nav><ul>"
         "<li><a href=/>Головна</a></li></ul></nav></header>"
         "<aside><ul><li><a href=/1>Ріпка</a></li><li><a href=/2>Рукавичка</a></li></ul></aside>"
         "<main><article><h1>Колобок</h1><p>Жили дід та баба. Просить дід: Спече, бабо, колобка.</p>"
         "<p>Баба спекла колобка, поклала на вікно. Колобок покотився з вікна.</p>"
         "<p>Назустріч заєць: Колобок, я тебе з'їм! Колобок утік.</p></article></main>"
         "<footer>Реклама. Контакти.</footer></body></html>")
_txt, _ttl = _h2t(_html)
ok("Ріпка" not in _txt and "Рукавичка" not in _txt and "Головна" not in _txt and "Реклама" not in _txt,
   "джерело очищене від бічних списків, меню й підвалу")
ok("колобка" in _txt and "заєць" in _txt and len(_txt) < 500, "лишилася сама казка")
from haviton.core import bible as _bsc
_raw = {"chapters": [{"title": "Казка", "summary": "x"}], "scenes": [
    {"chapter": 1, "place": "Хата", "who": "дід, баба, колобок", "action": "баба пече колобка",
     "player": "стрибни у вікно", "look": "тепла хата з піччю",
     "lines": [{"who": "Дід", "text": "Спече, бабо, колобка"}], "cite": "Просить дід: Спече, бабо, колобка"},
    {"chapter": 1, "place": "Стежка", "who": "колобок, заєць", "action": "зустріч", "player": "прокотись повз",
     "look": "лісова стежка", "lines": [{"who": "Заєць", "text": "Колобок, я тебе з'їм!"}], "cite": "Назустріч заєць"}]}
_b = _bsc.parse_draft(json.dumps(_raw, ensure_ascii=False))
ok(len(_b["scenes"]) == 2 and _b["scenes"][0]["place"] == "Хата"
   and _b["scenes"][0]["lines"] == [{"who": "Дід", "text": "Спече, бабо, колобка"}]
   and _b["scenes"][1]["lines"][0]["who"] == "Заєць"
   and _b["scenes"][0]["cite"] and _b["scenes"][0]["look"], "сцена: місце, гравець, уява, діалог з мовцем, цитата")
ok(_bsc.parse_draft(json.dumps({"scenes": [{"place": "x", "action": "y", "quotes": ["стара"]}]}, ensure_ascii=False))["scenes"][0]["lines"][0]["text"] == "стара", "старий формат quotes читається як репліка без мовця")
ok([s["place"] for s in _bsc.scenes_of(_b, 1)] == ["Хата", "Стежка"], "сцени розділу по порядку")
ok(_bsc.parse_draft(json.dumps({"scenes": [{"place": "Ліс", "action": "щось"}]}, ensure_ascii=False)) is not None,
   "сценарій сам по собі — валідна чернетка")
_sp = _bsc.scenario_prompt("сюжет", "паспорт", "Жили дід та баба, спекли колобка")
ok("ДОСЛІВНИМ" in _sp and '"scenes"' in _sp and "Жили дід та баба" in _sp, "запит сценарію несе казку й просить дослівні репліки")
ok("scenes" in _bsc.JSON_SHAPE and "lines" in _bsc.JSON_SHAPE and "cite" in _bsc.JSON_SHAPE, "формат чернетки містить сцени з діалогом")
_dp = _bsc.draft_prompt("", "паспорт", "3–8 розділів", "ПОВНА КАЗКА ТУТ")
ok("ПОВНА КАЗКА ТУТ" in _dp and "ДОСЛІВНІ репліки" in _dp, "чернетка характеристики отримує повну казку")
for _w in ("колоб", "казк"):
    ok(_w not in (_bsc.draft_prompt("", "", "3 розділи") + _bsc.scenario_prompt("", "") + _bsc.scenario_review_prompt("x")).lower(),
       f"запити не прив'язані до одного твору: {_w}")

# --- крок Б (ланка 1): дослівні репліки сценарію → діалоги NPC у грі ---
_bL = {"scenes": [{"chapter": 1, "lines": [{"who": "Заєць", "text": "Колобок, я тебе з'їм!"},
                                            {"who": "Колобок", "text": "Не їж мене"}]},
                  {"chapter": 2, "lines": [{"who": "Вовк", "text": "З'їм!"}]}]}
ok(_bsc.lines_for(_bL, 1, "заєць") == ["Колобок, я тебе з'їм!"], "репліка персонажа з розділу — дослівно")
ok(_bsc.lines_for(_bL, 1, "Вовк") == [] and _bsc.lines_for(_bL, 2, "вовк") == ["З'їм!"], "репліки беруться з потрібного розділу")
ok(_bsc.lines_for(_bL, 1, "") == [] and _bsc.lines_for(None, 1, "заєць") == [], "без імені чи сценарію — порожньо")
_ags = (Path(_ag.__file__)).read_text(encoding="utf-8")
ok('said = bible.lines_for(_bib, _chap, extra["name"])' in _ags and 'for t in said]' in _ags,
   "рівень дає NPC репліки зі сценарію")

# --- крок Б (ланка 2): кроки завдання = сцени казки по порядку ---
_bQ = {"scenes": [
 {"chapter": 1, "place": "хата", "who": ["Колобок", "Баба"], "action": "Спекли", "lines": [{"who": "Баба", "text": "Спечу"}]},
 {"chapter": 1, "place": "стежка", "who": ["Колобок", "Заєць"], "action": "Заєць на стежці", "lines": [{"who": "Заєць", "text": "З'їм!"}]},
 {"chapter": 1, "place": "ліс", "who": ["Колобок", "Вовк"], "action": "Вовк", "lines": [{"who": "Вовк", "text": "З'їм!"}]}]}
_npcA = {_bsc._key(x) for x in ["Баба", "Заєць", "Вовк"]}
_q = _bsc.quest_from_scenes(_bQ, 1, "Колобок", _npcA)
ok([st["talk"] for st in _q] == ["Баба", "Заєць", "Вовк"], "кроки йдуть у порядку сцен казки")
ok(_q[1]["text"] == "Заєць на стежці", "текст кроку — дія сцени")
ok([st["talk"] for st in _bsc.quest_from_scenes(_bQ, 1, "Колобок", {_bsc._key("Заєць")})] == ["Заєць"],
   "персонажа без NPC на рівні — крок пропущено (виконуваність)")
ok(_bsc.quest_from_scenes(_bQ, 2, "Колобок", _npcA) == [], "нема сцен розділу — нема кроків")
_agQ = (Path(_ag.__file__)).read_text(encoding="utf-8")
ok('_bq.story_steps(_book, objects, clean)' in _agQ, "рівень бере кроки зі сценарію")

# --- крок Б (ланка 3): кожна сцена — своя зона середовища вздовж шляху ---
ok(_bsc.scene_env({"place": "хата діда"}) == "home", "хата → home")
ok(_bsc.scene_env({"place": "лісова стежка"}) == "path", "стежка → path")
ok(_bsc.scene_env({"place": "темний ліс", "look": "дерева"}) == "forest", "ліс → forest")
ok(_bsc.scene_env({"place": "галявина"}) == "clearing", "галявина → clearing")
ok(_bsc.scene_env({"place": "берег річки"}) == "water", "річка → water")
ok(_bsc.scene_env({"place": "незрозуміле"}) == "clearing", "невідоме → clearing (типове)")
from haviton.core.agent import _zone_layout as _zl
_bZ = {"scenes": [
 {"chapter": 1, "place": "хата", "who": ["Колобок", "Баба"], "lines": [{"who": "Баба", "text": "Спечу"}]},
 {"chapter": 1, "place": "ліс", "who": ["Колобок", "Вовк"], "lines": [{"who": "Вовк", "text": "З'їм"}]}]}
_sc = _bsc.quest_from_scenes(_bZ, 1, "Колобок", {_bsc._key("Баба"), _bsc._key("Вовк")})
ok([st["env"] for st in _sc] == ["home", "forest"], "сцени несуть середовище по порядку")
_objz = [{"id": "p", "role": "player", "position": [1, 1, 1]},
         {"id": "g", "role": "goal", "position": [2, 1, 2]},
         {"id": "a", "role": "npc", "name": "Баба", "position": [0, 1, 0]},
         {"id": "b", "role": "npc", "name": "Вовк", "position": [0, 1, 0]}]
_zs = _zl(_objz, _sc, {}, 1)
ok(len(_zs) == 2 and _zs[0]["env"] == "home" and _zs[1]["env"] == "forest", "зони в порядку сцен")
ok(_zs[0]["c"][1] > _zs[1]["c"][1], "зони йдуть уздовж шляху (у бік −Z)")
ok(_objz[0]["position"] == [0.0, 1.0, 0.0], "гравець на старті зони")
ok(_objz[1]["position"][2] < _zs[1]["c"][1] < _zs[0]["c"][1] < 0, "ціль за останньою зоною, усе — в бік −z, як і світ")
ok(abs(_objz[2]["position"][2] - _zs[0]["c"][1]) < 0.01, "персонаж стоїть у своїй зоні")
_objm = [{"id": "a", "role": "npc", "name": "Баба", "position": [77, 1, 77]}]
_zl(_objm, _sc, {"1|a": [77, 1, 77]}, 1)
ok(_objm[0]["position"] == [77, 1, 77], "ручну позицію зона не чіпає")
_gg = Path("haviton/bridge/game.gd").read_text(encoding="utf-8")
ok("Dress.zone_trees(env, ctr, rr, blocked, q" in _gg and "if has_zones:" in _gg, "гра оформлює зони")
_dd = Path("haviton/bridge/dress.gd").read_text(encoding="utf-8")
ok("func zone_trees(" in _dd and "func _hut(" in _dd, "dress має зони й хату")
_agz = Path(_ag.__file__).read_text(encoding="utf-8")
ok("lvl[\"zones\"] = _zn" in _agz, "рівень зберігає зони")

# --- покращення №1: діалог у два боки (обмін репліками сцени) ---
_bX = {"scenes": [{"chapter": 1, "place": "стежка", "who": ["Колобок", "Заєць"],
  "lines": [{"who": "Заєць", "text": "Я тебе з'їм!"}, {"who": "Колобок", "text": "Не їж мене"}]}]}
_ex = _bsc.exchange_for(_bX, 1, "Заєць")
ok([x["who"] for x in _ex] == ["Заєць", "Колобок"], "обмін: уся розмова сцени по порядку, обидва мовці")
ok(_bsc.exchange_for(_bX, 1, "Колобок") == _ex, "будь-який учасник сцени дає ту саму розмову")
ok(_bsc.exchange_for(_bX, 2, "Заєць") == [] and _bsc.exchange_for(_bX, 1, "Вовк") == [], "нема персонажа в сцені — нема обміну")
_gx = Path("haviton/bridge/game.gd").read_text(encoding="utf-8")
ok("func _dline(" in _gx and 'dialog_name.text = d0["who"]' in _gx, "діалог показує мовця кожного рядка")
_agx = Path(_ag.__file__).read_text(encoding="utf-8")
ok("exch = bible.exchange_for(_bib, _chap, extra[\"name\"])" in _agx, "NPC отримує обмін зі сценарію")

# --- покращення №2 Б: ворожі персонажі показують загрозу ---
ok(_bsc.scene_menace({"action": "вовк хоче з'їсти героя", "lines": []}), "ворожа дія → загроза")
ok(_bsc.scene_menace({"action": "зустріч", "lines": [{"who": "Вовк", "text": "Я тебе з'їм!"}]}), "ворожа репліка → загроза")
ok(not _bsc.scene_menace({"action": "баба пече", "player": "поговори", "lines": [{"who": "Баба", "text": "Привіт"}]}), "мирна сцена → без загрози")
_bM = {"scenes": [{"chapter": 1, "who": ["Колобок", "Вовк"], "action": "вовк женеться", "lines": [{"who": "Вовк", "text": "З'їм!"}]},
                  {"chapter": 1, "who": ["Колобок", "Баба"], "action": "розмова", "lines": [{"who": "Баба", "text": "Печу"}]}]}
ok(_bsc.char_menace(_bM, 1, "Вовк") and not _bsc.char_menace(_bM, 1, "Баба"), "ворожість персонажа — з його сцени")
ok(not _bsc.char_menace(_bM, 2, "Вовк"), "нема сцени розділу — не ворожий")
_gm = Path("haviton/bridge/game.gd").read_text(encoding="utf-8")
ok("func _update_menace(" in _gm and "_update_menace(delta)" in _gm and 'off = off.normalized() * 1.5' in _gm,
   "гра: ворожий персонаж реагує, прив'язаний до місця")
_agm = Path(_ag.__file__).read_text(encoding="utf-8")
ok('bible.char_menace(_bib, _chap, extra["name"])' in _agm and 'extra["menace"] = True' in _agm, "рівень позначає ворожих персонажів")

# --- версія: читабельний стандартний рядок (не склеєне число) ---
import haviton as _hv
ok(_hv.version_date() == "01.01.2027", "дата версії читабельна ДД.ММ.РРРР")
_lbl = _hv.version_label()
ok(_lbl.startswith("v. " + _hv.VERSION_NUMBER + " · "), "версія починається з v. <номер>")
ok("01.01.2027" in _lbl and _hv.VERSION_DATE not in _lbl, "у рядку читабельна дата, без склеєного числа")
ok(("збірка" in _lbl) or ("розробка" in _lbl), "показує збірку або розробку")

# --- сцени в домі й надворі — окремі місця ---
from haviton.core import places as _plc
_sc = [{"place": "Дім жінки"}, {"place": "Квітковий горщик на столі"}, {"place": "Ставок із лататтям"}, {"place": "Поле"},
       {"place": "Нора миші"}]
_sp = _plc.places(_sc)
ok([(k, len(v)) for k, v in _sp] == [(True, 2), (False, 2), (True, 1)], "дім → надвір → нора: три місця")
ok(not _plc.indoor({"place": "Двір біля хати"}) or _plc.indoor({"place": "Двір біля хати", "look": "сад"}) is False,
   "двір біля хати — не кімната")
ok(len(_plc.places(_sc + [{"place": "Ліс"}, {"place": "Кімната"}, {"place": "Луг"}])) <= 3, "не більше трьох місць")
_w = [{"id": "stina_liva", "role": "obstacle", "size": [0.3, 1.0, 6], "position": [-3, 0.5, 0]}]
ok(_plc.walls(_w, False) == [] and _plc.walls(_w, True)[0]["size"][1] == 2.6, "надворі стін нема, у домі — повні")

ok([len(v) for _k, v in _plc.places(_sc, 1)] == [5] and len(_plc.places(_sc, 2)) <= 2, "«Масштаб» паспорта головніший за поділ на місця")
ok(_plc.ALL_CAST in ag._build_prompt(dict(st2, assets=[], sounds=[], design_text="")), "вказівку про персонажів можна звузити")
_st = _plc.keep_steps([{"talk": "Жаба"}, {"talk": "Миша"}], [{"item": "Зерно", "count": 1}, {"talk": "Х"}, {"item": "Нема", "count": 1}],
                      [{"role": "item", "item": "Зерно"}])
ok([s.get("talk") or s.get("item") for s in _st] == ["Жаба", "Зерно", "Миша"], "кроки агента доповнюють кроки сцен")

_sh = _plc.share([(False, _sc)], 2)
ok([len(v) for _k, v in _sh] == [2, 3] and _sh[0][1] + _sh[1][1] == _sc and _plc.share(_sp, 2) == [], "сцени діляться між рівнями без повторів")
ok(_plc.time_of([{"action": "Вночі жаба краде дівчинку"}, {"action": "Пливе"}, {"action": "Плаче"}]) == "night"
   and _plc.time_of([{"action": "Ранок"}, {"action": "Грає"}, {"action": "Увечері спить"}]) == "day"
   and _plc.time_of([]) == "", "пору доби вирішує твір")

_lay = [{"id": "p", "role": "player", "position": [0, 1, 0]}, {"id": "kamin", "role": "obstacle", "size": [1, 1, 1], "position": [0.2, 0.5, 0]},
        {"id": "stil", "role": "obstacle", "size": [1, 0.75, 1], "position": [5, 0.4, 0]}, {"id": "k", "role": "item", "position": [5, 0.95, 0]}]
ok(_plc.clear_spots(_lay) == 1 and abs(_lay[1]["position"][0]) >= 1.1 and _lay[2]["position"][0] == 5, "річ відсунуто з героя, стіл під предметом на місці")
ok(_plc.clear_spots([_lay[0], dict(_lay[1], position=[0, 0.5, 0])], {"kamin"}) == 0, "поставлене людиною не рухаємо")
from haviton.core import events as _evt
ok(_evt.events([{"who": "Жаба", "action": "Жаба хапає дівчинку"}], [{"role": "npc", "name": "Жаба"}], ["Миша", "Жаба"]) == []
   and _evt.events([{"who": "Жаба, Дюймовочка", "action": "Жаба хапає дівчинку"}], [{"role": "npc", "name": "Жаба"}], ["Миша", "Жаба"])[0]["step"] == 1,
   "подія чекає свого кроку")
ok(_evt.missing_things([{"name": "Горщик", "en": "pot"}, {"name": "Свічка", "en": "candle"}], [{"id": "pot_1"}]) == ["немає речі «Свічка»"],
   "речі з характеристики звіряються")

# --- за аудитом ---
for _t in ("Жінка ставить горщик на стіл", "Горить свічка в кімнаті", "Морква на кухні", "Жінка садить зернятко в горщик"):
    ok(_plc.indoor({"place": _t}), "у домі: " + _t)
ok(_plc.time_of([{"action": "Через місяць вона виросла"}]) == "day" and _plc.time_of([{"action": "Захід солдатів"}]) == "day"
   and _plc.time_of([{"action": "На заході сонця"}]) == "evening" and _plc.time_of([{"action": "Місяць зійшов"}]) == "night", "пора доби")
ok(not any(_evt.same(a, b) for a, b in (("стара жаба", "стара миша"), ("Кіт", "Кітель"), ("Миша", "Мишко"), ("Пані Миша", "пан Кріт"))), "різні персонажі")
ok(all(_evt.same(a, b) for a, b in (("Жаба", "стара жаба"), ("дівчинка", "дівчинці"), ("Миша", "Миші"))), "той самий персонаж")
ok(_evt.act_of("Дівчинка не прийшла") == "" and _evt.events([{"who": "Миша", "action": "Миша несе зерно"}], [{"role": "npc", "name": "Миша"}]) == [], "зайвих подій нема")
_br = [{"id": "p", "role": "player", "position": [0, 1, 0]}, {"id": "skhody", "role": "obstacle", "size": [2, 0.6, 2], "position": [0, 0.3, 0]}]
ok(_plc.clear_spots(_br) == 0, "сходи з-під героя не їдуть")
from haviton.core import script_guard as _sg
for _c in ('var o = OS', 'OS.call("execute")', 'Engine.get_singleton("OS")', 'ConfigFile.new()', 'img.save_png("x")',
           'ZIPPacker.new()', 'load(p)', 'load("res://a" + p)', 'var l = load', 'print("#"); OS.execute("x", [])'):
    ok(_sg.problems("extends Node\nfunc f():\n\t" + _c), "фільтр не пускає: " + _c)
ok(not _sg.problems('extends Node\nvar a = preload("res://a.tres")\nfunc f():\n\tvar t = Time.get_ticks_msec() + OS.get_ticks_msec() # OS.execute\n\tload("res://b.png")'),
   "звичайний скрипт проходить")

# --- кіно й поїздки з твору ---
from haviton.core import extras as _ex  # noqa: E402
_o = [{"role": "player", "position": [0, 1, 0]}, {"role": "goal", "position": [0, 1, -20]}]
ok([o.get("ride") for o in _ex.rides([{"action": "Ластівка летить на південь"}], _o) if o.get("ride")] == ["bird"], "летить — ластівка")
ok([o["role"] for o in _ex.rides([{"action": "Листок пливе річкою"}], _o)] == ["ride", "water"], "пливе — листок і вода")
ok(not _ex.rides([{"action": "Жінка садить зерно, а на столі плита"}], _o), "без польоту й плавання — без поїздки")
ok(_ex.shots([{"action": "Жаба краде", "who": ["Жаба"]}]) == [{"text": "Жаба краде", "who": "Жаба"}], "кадр зі сцени")

# --- події за сценарієм і звірка ---
from haviton.core import demo as _dm, events as _ev  # noqa: E402
_eo = [{"role": "npc", "name": "Жаба"}, {"role": "npc", "name": "Миша"}]
_es = [{"who": "Жаба, Дюймовочка", "action": "Жаба краде дівчинку"}, {"who": "Миша", "action": "Миша тікає в нору"},
       {"who": "Кріт", "action": "Кріт приходить у гості"}]
_em = _ev.events(_es, _eo)
ok([(e["who"], e["act"], e["when"]) for e in _em] == [("Жаба", "grab", "near"), ("Миша", "leave", "talk")], "дії зі сцен")
_gap = _ev.missing(_es, _eo, _em, "Дюймовочка")
ok(any("Кріт" in g for g in _gap) and not any("Дюймовочка" in g for g in _gap), "звірка: немає крота, героїню не рахуємо")
ok(len(_dm.level()["levels"]) == 2 and all(any(o["role"] == "goal" for o in l["objects"]) for l in _dm.level()["levels"]),
   "демо: два рівні з ціллю")

# --- різні твори: люди, звірі, місця, події, час (щоб програма не була «лише про хату й звірят») ---
from haviton.core import casting as _csw  # noqa: E402


def _who(name, role="npc"):
    lv = {"title": "Т", "look": {"world": "meadow"}, "objects": [{"id": "o1", "name": name, "role": role, "shape": "character", "size": [1, 1.5, 1], "position": [3, .75, -5]}]}
    _csw.recast(lv, None, None, None, "")
    o = lv["objects"][0]
    return o.get("kind") if o["shape"] == "animal" else "людина"


for _n in ("Козак Мамай", "Козак", "Козачка", "Гусар", "Конюх", "Котляр", "Мишко", "Мишко Тарасенко", "Лев Толстой", "Людина-павук", "Тугар Вовк", "Захар Беркут", "Джек Горобець",
           "Олена", "Марта Вовк", "Котигорошко", "Кощій", "Дядько Лев", "Шерлок Голмс", "Капітан Немо", "Фродо", "Гаррі Поттер", "Кайдашиха", "Одіссей", "Робінзон Крузо",
           "Дон Кіхот", "Мисливець на вовків", "Ведмежатник", "Конотопська відьма", "Гусениця"):
    ok(_who(_n) == "людина", f"не звір: {_n} → {_who(_n)}")
from haviton.core import human as _hmn  # noqa: E402
ok(_hmn.features("Козак Мамай").get("sex") == "m" or "sex" not in _hmn.features("Козак Мамай"), "Мамай — не мама")
ok(_hmn.features("мама")["sex"] == "f" and _hmn.features("dido")["sex"] == "m" if "sex" in _hmn.features("dido") else True, "мама — жінка")
ok("age" not in _hmn.features("Soldier"), "soldier — не old")
for _n, _k in (("Вовчик-братик", "wolf"), ("Сірий Вовк", "wolf"), ("Чеширський Кіт", "cat"), ("Кіт у чоботях", "cat"), ("Білий Кролик", "rabbit"), ("Пані Курка", "chicken"), ("Заєць", "rabbit"),
               ("Зайчик-побігайчик", "rabbit"), ("Лисичка-сестричка", "fox"), ("Коза-дереза", "goat"), ("Стара Миша", "mouse"), ("Ведмідь", "bear"), ("Кінь", "horse"), ("Пес Патрон", "dog"),
               ("Їжачок", "hedgehog"), ("Качур Дональд", "duck"), ("Король Вовк", "wolf"), ("Півник", "chicken"), ("Ворона", "bird"), ("Козеня", "goat"), ("Цап", "goat")):
    ok(_who(_n) == _k, f"{_n} → {_who(_n)}, а мав бути {_k}")
for _t, _k in (("Тронна зала", "castle"), ("Вежа чаклунки", "castle"), ("Церква", "castle"), ("Каюта капітана", "ship"), ("Космічна станція", "space"), ("Школа чарів", "modern"),
               ("Кабінет детектива", "modern"), ("Вагон потяга", "modern"), ("Підвал", "house"), ("Кухня", "house"), ("Хата діда й баби", "house"), ("Корчма", "house")):
    ok(_plc.indoor({"place": _t}) and _plc.room_kind([{"place": _t}]) == _k, f"приміщення: {_t} → {_plc.indoor({'place': _t})}, {_plc.room_kind([{'place': _t}])}")
for _t in ("Ліс біля хати", "Двір перед хатою", "Стежка до дому", "Поріг хати", "Біля замку", "Площа перед церквою", "Палуба корабля", "Пустеля", "Дно моря", "Полонина", "Печера дракона",
           "Вулиця Бейкер-стріт", "Острів", "Міст через річку", "Степ"):
    ok(not _plc.indoor({"place": _t}), "надворі: " + _t)
ok(_plc.cave([{"place": "Печера дракона"}]) and not _plc.cave([{"place": "Ліс"}]) and "cave" in _plc.brief(False, [{"place": "Підземелля"}]), "печера — окреме місце")
_st1 = [{"id": "stina_1", "role": "obstacle", "size": [8, 3, .3], "position": [0, 1.5, 0]}]
ok(len(_plc.walls(_st1, False, keep=True)) == 1 and _plc.walls(_st1, False) == [], "у печері стіни лишаються")
ok([(k, len(v)) for k, v in _plc.places([{"place": "Ліс"}, {"place": "Печера"}, {"place": "Галявина"}])] == [(False, 1)] * 3
   and len(_plc.places([{"place": "Ліс"}, {"place": "Печера"}], 1)) == 1, "ліс і печера — різні місця, але не понад масштаб")
ok([k for k, _v in _plc.places([{"place": "Тронна зала"}, {"action": "Король мовчить"}, {"place": "Ліс"}])] == [True, False], "місце не назване — там само")
for _a, _h in (("Дід тягне ріпку", "Дід"), ("Баба забирає яйце", "Баба"), ("Іван забрав меч із каменя", "Іван"), ("Дракон забирає її скарб", "Дракон")):
    ok(_evt.events([{"who": f"{_h}, Ріпка, Яйце, Меч", "action": _a}], [{"role": "player", "name": "Оленка"}, {"role": "npc", "name": _h}]) == [], "героя не несуть: " + _a)
for _a, _w, _h in (("Лисиця схопила Колобка", "Лисиця", "Колобок"), ("Вовк несе Івасика до лісу", "Вовк", "Івасик"), ("Жаба хапає дівчинку", "Жаба", "Дюймовочка"), ("Дракон схопив її й поніс", "Дракон", "Принцеса Ія")):
    ok([e["act"] for e in _evt.events([{"who": f"{_w}, {_h}", "action": _a}], [{"role": "player", "name": _h}, {"role": "npc", "name": _w}])] == ["grab"], "героя схопили: " + _a)
ok(_evt.act_of("Вона пішла спати") == "" and _evt.act_of("Ватсон пішов до аптеки") == "leave", "пішла спати — не зникає")
from haviton.core import extras as _ex0  # noqa: E402
_og = [{"role": "player", "position": [0, 1, 0]}, {"role": "goal", "position": [0, 1, -20]}]
for _a in ("Летить сніг", "Час летить", "Сльози пливуть", "Літак стоїть", "Крила млина", "Повз пливуть хмари"):
    ok(_ex0.rides([{"action": _a}], _og) == [], "без поїздки: " + _a)
ok(_ex0.rides([{"action": "Летить над лісом на килимі"}], _og) and _ex0.rides([{"action": "Івасик пливе човном"}], _og), "герой летить і пливе")
for _a, _h in (("Опівночі скрипнули двері", "night"), ("Сонце зайшло за обрій", "evening"), ("Надворі стемніло", "night"), ("Настав світанок", "day"), ("Опівдні спека", "day"), ("Сонце зійшло", "day")):
    ok(_plc.time_of([{"action": _a}]) == _h, f"час: {_a} → {_plc.time_of([{'action': _a}])}")
from haviton.core import palette as _pl2  # noqa: E402
for _sky, _want in (("night", "moon"), ("evening", "sunset"), ("day", "morning")):
    _ln = {"sky": _sky, "sky_set": True, "look": {"world": "forest"}}
    _pl2.direct(_ln, "Т", "", lambda t: (True, '{"fx": {"light": "morning"}}'))
    ok(_ln["look"]["fx"]["light"] == _want, f"пору доби вирішує твір: {_sky}")

# --- паспорт: за замовчуванням детальний режим ---
from haviton.core.passport import Passport as _PP
ok(_PP().mode == "detailed", "новий паспорт — детальний режим за замовчуванням")
import inspect as _insp
_lsrc = _insp.getsource(_PP.load)
ok('data.get("mode", "detailed")' in _lsrc, "паспорт без збереженого режиму відкривається детальним")

# --- паспорт: падаючі списки варіантів + «Джерело» з «Джерела задуму» ---
from haviton.core.passport import SECTIONS as _SECT, CHOICE as _CH, SOURCE as _SRC, TEXT as _TXT, LONG as _LNG
_byk = {f.key: f for s in _SECT for f in s.fields}
ok(_byk["source"].kind == _SRC, "«Джерело» підтягує з «Джерела задуму» (тип SOURCE)")
for _k in ("emotion", "audience", "forbidden", "music", "fps", "visual_style", "health", "combat", "saving", "language"):
    ok(_byk[_k].kind == _CH and len(_byk[_k].choices) >= 3, f"поле {_k} — список варіантів")
ok(_byk["idea"].kind == _LNG and _byk["title"].kind == _TXT and _byk["owner"].kind == _TXT,
   "вільні описи лишаються текстом")
ok(_byk["genre"].kind == _CH and len(_byk["genre"].choices) > 0, "наявні списки (жанр) не зламані")
_pd = Path("haviton/ui/passport_dialog.py").read_text(encoding="utf-8")
ok("w.setEditable(True)        # вибрати назву з «Джерела задуму»" in _pd, "SOURCE редагований (вибрати або вписати)")

# --- оновлення: стара/зайнята .part не ламає завантаження ---
import hashlib as _hl
from haviton.core import updater as _upd
_data = b"HAVITON-INSTALLER-BYTES"
class _Resp(_io.BytesIO):
    headers = {"Content-Length": str(len(_data))}
    def __enter__(self): return self
    def __exit__(self, *a): self.close()
_u = _upd.Update(build=999, tag="build-999", title="Haviton 999", url="http://example/HavitonSetup.exe",
                 size=len(_data), sha256=_hl.sha256(_data).hexdigest())
import tempfile as _tf
from pathlib import Path as _P
_folder = _P(_tf.mkdtemp())
(_folder / "HavitonUpdate").mkdir()
(_folder / "HavitonUpdate" / "HavitonSetup_build-999.part").write_bytes(b"stale-leftover")  # залишок
_orig_open = _upd.urlopen
_upd.urlopen = lambda *a, **k: _Resp(_data)
try:
    _got = _upd.download(_u, folder=_folder)
    ok(_got.read_bytes() == _data, "стара .part прибирається, завантаження завершується")
finally:
    _upd.urlopen = _orig_open
_us = (_P(_upd.__file__)).read_text(encoding="utf-8")
ok("part.unlink(missing_ok=True)" in _us and "{os.getpid()}.part" in _us, "завантажувач: прибирання + унікальне ім'я при блокуванні")
_mws = Path("haviton/ui/main_window.py").read_text(encoding="utf-8")
ok("self._update_busy = True" in _mws and 'getattr(self, "_update_busy", False)' in _mws, "захист від двох перевірок оновлення")

# --- сценарій: кольоровий вигляд, редагований текст, round-trip, промпт перевірки ---
_bS = {"scenes": [
 {"id": "s1", "chapter": 1, "place": "В хаті", "look": "дід та баба", "action": "спекли колобка",
  "player": "", "lines": [{"who": "Баба", "text": "спечемо колобок"}, {"who": "Колобок", "text": "я втечу"}]},
 {"id": "s2", "chapter": 2, "place": "Галявина", "look": "", "action": "зустріч із лисицею", "player": "", "lines": []}]}
_h = _bsc.scenario_html(_bS)
ok("Розділ 1" in _h and "Розділ 2" in _h, "кольоровий сценарій: розділи")
ok(_bsc.SCENARIO_SCENE in _h and _bsc.SCENARIO_EVENT in _h and _bsc.SCENARIO_DIALOG in _h, "три кольори: опис/подія/діалог")
_t = _bsc.scenario_text(_bS)
ok("## Розділ 1" in _t and "[опис]" in _t and "[подія]" in _t and "[діалог] Баба: спечемо колобок" in _t,
   "редагований текст із мітками")
_rt = _bsc.parse_scenario_text(_t)
ok(len(_rt) == 2 and [x["chapter"] for x in _rt] == [1, 2], "round-trip: текст → сцени зберігає розділи")
ok([(l["who"], l["text"]) for l in _rt[0]["lines"]] == [("Баба", "спечемо колобок"), ("Колобок", "я втечу")],
   "round-trip зберігає діалоги з мовцями")
ok(_bsc.scenario_html({"scenes": []}).strip() != "" and "Сценарію ще нема" in _bsc.scenario_html({"scenes": []}),
   "порожній сценарій — підказка")
_rp = _bsc.scenario_review_prompt("## Розділ 1\n[опис] тест", "Назва: Х", "казка")
ok("scenario_review" in _rp and "ВІДРЕДАГОВАНИЙ СЦЕНАРІЙ" in _rp and "JSON" in _rp, "промпт перевірки сценарію")
_bd = Path("haviton/ui/bible_dialog.py").read_text(encoding="utf-8")
ok("def _show_scenario" in _bd and "def _set_scenes" in _bd and "scen_btn.clicked.connect(self._show_scenario)" in _bd,
   "вікно сценарію з кнопкою")

# --- зупинка «Характеристика»: вікно спливає само на етапі дизайну ---
_mw = Path("haviton/ui/main_window.py").read_text(encoding="utf-8")
ok("def _maybe_design_gate" in _mw and '"bible": self.open_bible, "scenario": self.open_scenario' in _mw
   and '"characters": self.open_characters, "map": self.open_map' in _mw,
   "авто-відкриття всіх чотирьох зупинок (Характеристика, Сценарій, Персонажі, Карта)")
ok('self.act_stop_stages' in _mw and '"stop_at_stages"' in _mw, "перемикач «Зупинятись на етапах»")
ok("self._maybe_design_gate(run)" in _mw, "зупинка підключена до оновлення панелі агента")

# --- світ за твором: розпізнавання об'єктів, дорога, розворот старих рівнів ---
from haviton.core import casting as _cs  # noqa: E402

ok(_cs.words({"id": "lava_bilia_kolodiazia"}) == ["lava"], "лава біля колодязя — це лава")
ok(_cs.animal_of({"id": "zaiets", "name": "Зайчик"}) == "rabbit" and _cs.animal_of({"name": "Лисичка"}) == "fox", "звірі за іменем")
ok(_cs.animal_of({"id": "koshyk", "name": "Кошик"}) == "" and _cs.animal_of({"id": "kurnyk"}) == "", "кошик — не кішка, курник — не курка")
_old = {"title": "т", "zones": [{"c": [0, 14], "r": 10, "env": "home"}, {"c": [0, 38], "r": 10, "env": "forest"}], "objects": [
    {"id": "kolobok", "name": "Колобок", "role": "player", "asset": "res://a/Burger.glb", "size": [.5, .5, .5], "position": [0, 1, 0]},
    {"id": "khata", "name": "Хата", "role": "obstacle", "shape": "box", "size": [6, 4, 5], "position": [-7, 2, 2]},
    {"id": "did", "name": "Дід", "role": "npc", "shape": "character", "size": [.6, 1.7, .6], "position": [-6, .85, 14]},
    {"id": "vovk", "name": "Вовк", "role": "npc", "shape": "animal", "size": [.6, 1, 1.4], "position": [6, .5, 38]},
    {"id": "derevo", "role": "decor", "shape": "tree", "size": [2, 5, 2], "position": [0.5, 2.5, -20]},
    {"id": "tyn_1", "role": "obstacle", "shape": "box", "size": [12, 1, .1], "position": [0, .5, -30]},
    {"id": "tsil", "role": "goal", "shape": "box", "size": [1, 1, 1], "position": [0, .5, 62]}]}
_cs.recast(_old)
_by = {o["id"]: o for o in _old["objects"]}
ok(_by["kolobok"]["shape"] == "kolobok" and "asset" not in _by["kolobok"], "Колобок — Колобок, а не булка від бургера")
ok(_by["khata"]["shape"] == "house" and _by["vovk"]["kind"] == "wolf" and _by["did"]["human"].get("beard"), "хата, вовк і дід із бородою")
ok(all(z["c"][1] < 0 for z in _old["zones"]) and _by["tsil"]["position"][2] == -62 and _by["did"]["position"][2] == -14,
   "старий рівень розвернуто: сцени там, де світ")
_road = next(o for o in _old["objects"] if o.get("points"))
ok(_road["points"][0] == [0.0, 0.0] and _road["points"][-2][1] == -62, "дорога — від старту до цілі")
ok(abs(_by["derevo"]["position"][0] - _cs.road_x(-_by["derevo"]["position"][2], 62)) > 2, "дерево не росте посеред дороги")
ok(_by["tyn_1"].get("gap") and any(o["id"] == "tyn_1_2" for o in _old["objects"]), "тин розступається перед дорогою")
_snap = _json.dumps(_old, sort_keys=True)
_cs.recast(_old)
ok(_json.dumps(_old, sort_keys=True) == _snap, "повторне переосмислення нічого не міняє")
_man = {"objects": [{"id": "did", "name": "Дід", "role": "npc", "asset": "res://a/my.glb", "size": [1, 1.7, 1], "position": [0, 1, 0]}]}
_cs.recast(_man, {"did"})
ok(_man["objects"][0].get("asset") == "res://a/my.glb", "модель, яку вибрала людина, не чіпаємо")
from haviton.bridge import level_view as _lvw  # noqa: E402

ok(any(c["cmd"] == "world" for c in _lvw.view_commands(_old, Path("."))), "«Карта» показує той самий світ, що й гра")
ok((Path("haviton/bridge/kit/figures.bin")).stat().st_size > 1_000_000, "файл виліплених фігур на місці")
_lk = Path("haviton/bridge/link.py").read_text(encoding="utf-8")
ok("for item in self._restore():" in _lk and "view_commands(levels[0], godot_dir)" in _lk, "після перезапуску Godot сцена — зі світом, а не зі старого відбитка")
for _wf in ("build-windows.yml",):
    ok(Path(f".github/workflows/{_wf}").read_text(encoding="utf-8").count("haviton/bridge/kit/*.bin") == 2, "фігури йдуть в обидві збірки: Windows і Mac")

# --- будь-який твір: світ за словами, скульптор, рецепти, костюми ---
from haviton.core import look as _lk2, recipes as _rc, sculpt as _sc2  # noqa: E402

for _t, _w in (("Острів скарбів: пірати, корабель, капітан", "sea"), ("Детектив у місті, вулиця, школа", "city"), ("Маленький принц: планета, ракета, космос", "space"),
               ("Лицар і дракон у замку короля", "castle"), ("Снігова королева: зима, мороз", "winter"), ("Аладдін у пустелі, султан, верблюд", "desert"), ("Русалонька на дні моря", "underwater"),
               ("Гноми в печері шукають самоцвіти", "cave"), ("Мауглі в джунглях, тигр", "jungle"), ("Колобок: хата діда й баби", "village")):
    ok(_lk2.world_of(_t) == _w, f"світ твору «{_t}» — {_w}")
ok(_lk2.culture_of("Колобок: хата діда й баби") == "ua" and not _lk2.culture_of("Лицар і дракон у замку"), "українське село — лише де воно є у творі")
ok(all(_sc2.clean(_f()) and len(_f()["colors"]) <= 16 for _k, _f, _a in _rc.LIBRARY), "усі рецепти бібліотеки ліпляться")
ok(_rc.find(["рибалка"]) is None and _rc.find(["місто"]) is None and _rc.find(["дракон"])[1], "рибалка — не риба, місто — не міст, дракон — істота")
ok(_sc2.clean({"parts": [{"s": "import os"}]}) is None and _sc2.clean("x") is None and _sc2.clean({"parts": [{"s": "ball", "at": ["a", None, 1e99], "size": "z"}]}) is not None,
   "рецепт ШІ: чуже відкидається, криві числа не ламають")
with _tf.TemporaryDirectory() as _d:
    _lv = {"title": "Лицар і дракон", "objects": [
        {"id": "r", "name": "Лицар", "role": "player", "shape": "character", "size": [.6, 1.7, .6], "position": [0, 1, 0]},
        {"id": "d", "name": "Дракон", "role": "npc", "shape": "box", "size": [4, 4, 5], "position": [3, 2, -14]},
        {"id": "h", "name": "Будинок", "role": "obstacle", "shape": "house", "size": [6, 4, 5], "position": [-9, 2, -4]},
        {"id": "m", "name": "Машина часу", "role": "obstacle", "shape": "box", "size": [2, 2, 2], "position": [6, 1, -9]},
        {"id": "g", "name": "Замок", "role": "goal", "shape": "box", "size": [1, 1, 1], "position": [0, 1, -40]}]}
    _cs.recast(_lv, None, None, _P(_d), "замок короля, лицар, дракон")
    _q = {o["id"]: o for o in _lv["objects"]}
    ok(_lv["scatter"] == "castle" and _q["d"]["shape"] == "sculpt" and (_P(_d) / _q["d"]["file"][6:]).stat().st_size > 5000, "дракона виліплено у файл гри")
    ok(_q["r"]["human"]["outfit"] == "knight" and _q["h"]["shape"] == "sculpt" and _q["g"]["size"][1] > 6, "лицар в обладунку, будинок не під стріхою, замок — справжній замок")
_pb = _agent_mod._sculpt_prompt({"title": "Т"}, "рівень", [{"key": "телескоп", "name": "Телескоп", "role": "decor", "size": [1, 2, 1]}])
_ans = _json.loads(_fm.answer("", _pb))
ok(_sc2.clean(_ans["recipes"]["телескоп"]) is not None, "річ, якої немає в бібліотеці, описує ШІ, а ліпить програма")

_vb = {"title": "Колобок", "objects": [{"id": "vovchyk", "name": "Вовчик-братик", "role": "npc", "shape": "character", "human": {"sex": "m"}, "size": [.6, 1.7, .6], "position": [3, .85, -9]},
                                    {"id": "mys", "name": "Мисливець на вовків", "role": "npc", "shape": "character", "size": [.6, 1.7, .6], "position": [3, .85, -20]}]}
_cs.recast(_vb)
ok(_vb["objects"][0]["shape"] == "animal" and _vb["objects"][0]["kind"] == "wolf" and _vb["objects"][0]["size"][1] < 1.2, "Вовчик-братик — вовк, а не чоловічок")
ok(_vb["objects"][1]["shape"] == "character", "мисливець на вовків — людина")

# --- скульптор-агент: замовлення, перевірка числами, друга спроба, зір, «Переліпити» ---
from haviton.core import sculptor as _sr  # noqa: E402

ok(all(not _sr.problem(_f()) for _f in (_rc.telescope, _rc.giraffe, _rc.time_machine, _rc.hedgehog, _rc.dragon)), "добрі рецепти перевірку проходять")
ok("проста фігура" in _sr.problem({"colors": {"a": "#aa5533"}, "parts": [{"s": "box", "color": "a"}]}), "коробка — не фігура")
_fl = _json.loads(_json.dumps(_rc.telescope()))
_fl["parts"].append({"s": "ball", "at": [6, 6, 6], "size": [.2, .2, .2], "color": "b"})
ok("не торкаються" in _sr.problem(_fl), "частина в повітрі — видно")
with _tf.TemporaryDirectory() as _d:
    _r = _P(_d)
    (_r / "godot" / "haviton").mkdir(parents=True)
    _objs = [{"id": "h", "role": "player", "shape": "character", "size": [.6, 1.7, .6], "position": [0, .85, 2]},
             {"id": "arfa", "name": "Арфа", "role": "decor", "shape": "box", "size": [1, 2, 1], "position": [4, 1, -6]},
             {"id": "platforma", "role": "obstacle", "shape": "box", "size": [3, .4, 3], "position": [0, .2, -8]},
             {"id": "pr", "name": "Пральна машина", "role": "decor", "shape": "box", "size": [1, 1, 1], "position": [5, .5, -9]},
             {"id": "g", "role": "goal", "shape": "box", "size": [1, 1, 1], "position": [0, .5, -20], "name": "Ворота"}]
    _lvf = _r / "godot" / "haviton" / "level.json"
    _lvf.write_text(_json.dumps({"levels": [{"title": "Р", "objects": _objs}], "objects": _objs}, ensure_ascii=False), encoding="utf-8")
    _cs.recast_file(_r / "godot")
    _un = _sr.unresolved(_r)
    ok(sorted(x["id"] for x in _un) == ["arfa", "pr"], f"«Карта» бачить, що ще не зліплено: {_un}")
    ok(next(o for o in _json.loads(_lvf.read_text("utf-8"))["levels"][0]["objects"] if o["id"] == "platforma").get("mat"), "платформа — з матеріалом, а не гола")
    _seen = []

    def _ask1(t):
        if "[[stage:sculpt_know]]" in t:
            return True, '{"things": {"арфа": {"know": true, "look": "велика рама зі струнами", "search": []}}}'
        _seen.append(t)
        _bad = {"colors": {"a": "#aa5533"}, "parts": [{"s": "box", "color": "a"}]}
        return True, _json.dumps({"recipes": {"Арфа": _bad if len(_seen) == 1 else _rc.telescope()}}, ensure_ascii=False)
    _okr, _msg = _sr.redo(_r, "arfa", 1, "Т", "золота", _ask1)
    ok(_okr and len(_seen) == 2 and "золота" in _seen[0] and "проста фігура" in _seen[1] and "ЗРАЗКИ" in _seen[0], f"погане — просимо ще раз із причиною: {_msg}")
    _ar = next(o for o in _json.loads(_lvf.read_text("utf-8"))["levels"][0]["objects"] if o["id"] == "arfa")
    ok(_ar["shape"] == "sculpt" and abs(_ar["position"][1] - _ar["size"][1] / 2) < .01 and _ar["position"][0] == 4, "переліплене стоїть на тому самому місці, на землі")
    ok([x["id"] for x in _sr.unresolved(_r)] == ["pr"], "зліплене зникає зі списку")
    _okr, _msg = _sr.redo(_r, "pr", 1, "Т", "", lambda t: (False, "немає"))
    ok(not _okr and _sr.unresolved(_r)[0]["why"], "без ШІ — чесна відмова з причиною")
    _own, _g, _b = _sr.make(_r, "Т", "", [{"key": "робот", "name": "Робот", "role": "npc", "size": [1, 2, 1]}] * 6, lambda t: (False, ""))
    ok(not _g and len(_b) == 6, "ШІ недоступний — перелік того, що не вийшло")
    _snap, _sr.snapshot = _sr.snapshot, lambda root, figs: _P("x.png")
    _n = []

    def _look1(t, shot):
        _n.append(t)
        return True, _json.dumps({"figures": [{"n": 1, "ok": len(_n) > 1, "why": "немає струн"}], "recipes": {} if len(_n) > 1 else {"арфа": _rc.giraffe()}}, ensure_ascii=False)
    _okr, _msg = _sr.redo(_r, "arfa", 1, "Т", "", lambda t: (True, _json.dumps({"recipes": {"арфа": _rc.telescope()}})), _look1)
    _sr.snapshot = _snap
    ok(_okr and len(_n) == 2 and "h" in _json.loads((_r / _sr.RECIPES).read_text("utf-8"))["арфа"]["colors"], "агент подивився, виправив і глянув ще раз")
    # довідник: твір + стаття + світлина → замовлення; невідоме ніде — вигадка; звичайна людина лишається людиною
    from haviton.core import lore as _lo
    _png = b"\x89PNG" + b"0" * 64
    _urls = []

    def _get1(url, timeout=0, raw=False):
        _urls.append(url)
        if raw:
            return _png
        if "commons" in url:
            return {}
        if "uk.wikipedia" in url and "%D1%82%D1%80%D0%B5%D0%BC%D0%B1%D1%96%D1%82%D0%B0" in url:
            return {"query": {"pages": [{"index": 1, "title": "Трембіта", "extract": "Трембіта — дерев'яна труба завдовжки до чотирьох метрів, обмотана берестою.",
                                        "fullurl": "https://uk.wikipedia.org/wiki/Т", "thumbnail": {"source": "https://upload.wikimedia.org/x.png"}},
                                       {"index": 3, "title": "Трембіта (ралі)", "extract": "Ралі «Трембіта» — традиційне змагання з автомобільного ралі на Івано-Франківщині."},
                                       {"index": 2, "title": "Футбол", "extract": "Футбол — командна гра з м'ячем, де беруть участь дві команди гравців."}]}}
        return {"query": {"pages": [{"index": 1, "title": "Інше", "extract": "Зовсім інша стаття про щось геть не пов'язане із запитом людини."}]}}
    _book = "Іван узяв стару трембіту, довгу, берестою обмотану, й засурмив. Потім прийшов Марко. Гелгудзик блимнув зеленим оком."
    _nd = [{"key": k, "name": n, "role": "npc" if mb else "decor", "size": [1, 1, 1], **({"maybe": True} if mb else {})}
           for k, n, mb in (("трембіта", "Трембіта", 0), ("гелгудзик", "Гелгудзик", 0), ("марко", "Марко", 1), ("чугайстер", "Чугайстер", 1))]
    _know = _json.dumps({"things": {"трембіта": {"know": False, "search": ["трембіта"]}, "гелгудзик": {"know": False, "search": []},
                                    "марко": {"know": True, "human": True}, "чугайстер": {"know": True, "human": False, "look": "волохатий лісовий велет", "search": []}}}, ensure_ascii=False)
    _asks = []
    _st = _lo.study(_r, "Т", [dict(m) for m in _nd], lambda t: (_asks.append(t), (True, _know))[1], _book, get=_get1)
    _by = {m["key"]: m for m in _st}
    ok("берестою" in _by["трембіта"]["facts"] and "Футбол" not in _by["трембіта"]["facts"] and len(_by["трембіта"]["pics"]) == 1 and "Ралі" not in _by["трембіта"]["facts"] and "берестою" in _by["трембіта"]["quote"],
       "річ: уривок твору + стаття + світлина, чуже відсіяно")
    ok(_by["гелгудзик"]["invent"] and "зеленим оком" in _by["гелгудзик"]["quote"] and "ВИГАДАЙ" in _sr.prompt("Т", "", [_by["гелгудзик"]]), "ніде немає — вигадує, але з тим, що каже твір")
    ok("марко" not in _by and "чугайстер" in _by and not _by["чугайстер"]["invent"], "Марко — людина, Чугайстер — ні")
    _n0 = len(_urls)
    _lo.study(_r, "Т", [dict(m) for m in _nd], lambda t: (_asks.append(t), (True, _know))[1], _book, get=_get1)
    ok(len(_asks) == 1 and len(_urls) == _n0, "удруге не питаємо й не шукаємо")
    _sh = []
    _sr.make(_r, "Т", "", [_by["трембіта"]], lambda t: (True, "{}"), lambda t, p: (_sh.append((t, p)), (True, _json.dumps({"recipes": {"трембіта": _rc.telescope()}})))[1])
    ok(_sh and len(_sh[0][1]) == 1 and "Світлини цієї речі: №1" in _sh[0][0], "агент бачить світлину, коли ліпить")
    ok(_lo.links("мідна https://uk.wikipedia.org/wiki/Арфа велика") == (["https://uk.wikipedia.org/wiki/Арфа"], "мідна велика"), "посилання в побажанні — джерело")
    ok(_lo.picture("https://evil.example/x.png", _r / "x", _get1) is None, "світлини — лише з Вікімедіа")
    _wq = []
    _pl = _lo.world(_r, "Т", "Карпати", lambda t: (_wq.append(t), (True, '{"search": ["трембіта"]}' if "world_know" in t else "зелені полонини #3a7a2c"))[1], None, _book, get=_get1)
    ok("полонини" in _pl and len(_wq) == 2 and _lo.world(_r, "Т", "Карпати", None, get=_get1) == _pl, "місце дії: довідка один раз на розділ")
    _sv = {"title": "Т", "objects": [{"id": "mech", "name": "Меч", "role": "item", "item": "Меч", "shape": "box", "size": [.2, 1, .2], "position": [1, .5, -4]},
                                      {"id": "drakon", "name": "Дракон", "role": "npc", "shape": "box", "size": [3, 3, 3], "position": [3, 1.5, -9]}]}
    _cs.recast(_sv, None, None, _r / "godot", "")
    ok([m["name"] for m in _cs.simple(_sv)] == ["Меч"] and not _cs.missing(_sv), "простенький меч агент зліпить кращим, а запасний уже стоїть")
    _sv["objects"][0].update(shape="box")
    _cs.recast(_sv, None, None, _r / "godot", "", {"меч": _sr.sculpt.clean(_rc.telescope())})
    ok(not _cs.simple(_sv), "після власного рецепта — вже не простенький")
    ok(_agent_mod.own_design(_r, "# Д\n\n## Моделі\n- hare | заєць\n\n## Звуки\n- x\n") == "# Д\n\n## Звуки\n- x\n", "бібліотечні моделі без вибору людини не замовляємо")

# --- крок 1: джерело задуму перед паспортом ---
from haviton.core import idea_source as _iso  # noqa: E402
from haviton.core.sources import SourceLibrary as _SL2  # noqa: E402

with _tf.TemporaryDirectory() as _d:
    _r = _P(_d)
    _lb = _SL2(_r)
    ok(not _iso.measure(_lb)["ok"] and not _iso.measure(None)["ok"], "без джерела — стоп")
    _n1 = _lb.add_note("Казка", "Коротко.")
    ok("бракує ще" in _iso.measure(_lb)["text"], "замало — скільки бракує")
    _lb.update_note(_n1.id, "", "ла ла ла " * 400)
    ok(not _iso.measure(_lb)["ok"] and "повторюється" in _iso.measure(_lb)["text"], "повтори не рахуються")
    _tale = " ".join(f"Пригода{chr(1072 + i % 32)}{chr(1072 + i // 32)} чекала на Івася за горою." for i in range(110))
    _lb.update_note(_n1.id, "", _tale)
    ok(_iso.measure(_lb)["ok"] and _lb.sources[0].title == "Казка", "досить тексту")
    _asked = []
    _got, _nt2 = _iso.fill("Гра", {"hero": "Мій герой", "title": "Гра"}, _lb,
                          lambda t: (_asked.append(t), (True, '{"hero": "Інший", "idea": "Івась шукає пригоди", "levels": ["Гора", "Ліс"], "camera": "Згори", "boss": "немає", "xx": "1"}'))[1])
    ok(_got == {"source": "Казка", "idea": "Івась шукає пригоди", "levels": "Гора\nЛіс"} and not _nt2, f"порожні поля — з джерела, людське й технічне не чіпаємо: {_got}")
    ok("Івася" in _asked[0] and '"hero"' not in _asked[0] and '"camera"' not in _asked[0], "питаємо лише про порожні поля з твору")
    _got, _nt2 = _iso.fill("Гра", {}, _lb, lambda t: (True, '{"idea": "Х", "_missing": ["кінець", "щось"]}'))
    ok(_nt2.startswith("❓") and "закінчується" in _nt2 and "щось" not in _nt2 and "_missing" not in _got, "задум неповний — підказуємо, але не зупиняємо")
    _rip = " ".join(f"Посадив дід ріпку, виросла вона велика. Кличе {w} на поміч: тягнуть вони, тягнуть, витягти не можуть." for w in ("бабу", "внучку", "собачку", "кицьку", "мишку", "сусіда", "онука", "коня", "вола", "козу", "гусака"))
    _rl = _SL2(_r / "ripka")
    _rl.add_note("Ріпка", _rip)
    ok(_iso.measure(_rl)["ok"], "коротка казка з повторами проходить")
    _got, _nt2 = _iso.fill("Гра", {}, _lb, lambda t: (False, "ліміт"))
    ok(_got == {"source": "Казка"} and "ліміт" in _nt2, "ШІ не відповів — паспорт заповнює людина")
    _oo = type("O", (), {})()
    _oo.project = type("G", (), {"root": _r})()
    _oo.passport, _oo.sources = type("Pp", (), {"approved": False})(), _lb
    _oo.corridor = type("C", (), {"version": 0, "lap": 1, "current": lambda s: type("S", (), {"id": "idea"})()})()
    ok(_iso.needed(_oo), "джерело ще не підтверджено — спершу воно")
    _iso.save_state(_r, confirmed=True)
    ok(not _iso.needed(_oo), "підтверджено — далі паспорт")
    _lb.remove(_n1.id)
    ok(_iso.needed(_oo), "джерело видалили — знову крок 1")
    _oo.passport.approved = True
    ok(not _iso.needed(_oo), "затверджений паспорт — старі ігри не зупиняємо")

# --- палітра прийомів і дозволи людини ---
from haviton.core import agent_settings as _as, palette as _pl  # noqa: E402

ok(all(set(_pl.default(w)) == set(_pl.fits(w)) and _pl.clean({}, w) == _pl.balance(_pl.default(w)) for w in _lk2.WORLDS), "кожен світ має палітру")
_c = _pl.clean({"light": "ракета", "haze": 7, "waves": "0.4", "wind": None, "xx": 1, "city": "old"}, "sea")
ok(_c["light"] == "day" and _c["haze"] == 1.0 and _c["waves"] == 0.4 and "xx" not in _c and "city" not in _c, f"дурниці відкинуто: {_c}")
_v = {"world": "sea", "fx": _pl.clean({"waves": 0.9, "light": "sunset"}, "sea")}
ok(_pl.mask(_v, {"waves": False}) and _v["fx"]["waves"] == 0 and _v["fx"]["light"] == "sunset", "без галочки прийому немає")
ok(_pl.mask(_v, {}) and _v["fx"]["waves"] == 0.9 and "fx_want" not in _v, "галочку повернули — повернувся й вибір агента")
_lv = {"sky": "night", "look": {"world": "forest"}}
_ask = []
_told = _pl.direct(_lv, "Т", "Ліс", lambda t: (_ask.append(t), (True, '{"mood": "тривога", "fx": {"light": "storm", "rays": 0.9, "haze": 0.7}}'))[1], allowed={"rays": False})
ok('"rays"' not in _ask[0] and '"haze"' in _ask[0] and _lv["look"]["fx"]["rays"] == 0 and _lv["look"]["fx"]["light"] == "storm" and "тривога" in _told, "забороненого агентові навіть не показуємо")
ok(_pl.adjust(_lv, {"haze": 0.0, "rays": 1, "light": "day"}, {"rays": False}) and _lv["look"]["fx"]["haze"] == 0.3 and _lv["look"]["fx"]["rays"] == 0, "після знімка — м'яка поправка")
_lv2 = {"sky": "evening", "look": {"world": "village"}}
_pl.direct(_lv2, "Т", "", lambda t: (False, ""))
ok(_lv2["look"]["fx"]["light"] == "sunset", "ШІ мовчить — типова палітра")
with _tf.TemporaryDirectory() as _d:
    _r = _P(_d)
    (_r / "godot/haviton").mkdir(parents=True)
    (_r / "godot/haviton/level.json").write_text(_json.dumps({"levels": [{"title": "М", "objects": [{"id": "h", "role": "player", "shape": "character", "size": [.6, 1.7, .6], "position": [0, .85, 2]}], "look": {"world": "sea"}}]}), encoding="utf-8")
    _cs.recast_file(_r / "godot")
    _get = lambda: _json.loads((_r / "godot/haviton/level.json").read_text("utf-8"))["levels"][0]["look"]  # noqa: E731
    ok(_get()["fx"]["waves"] == 0.6, "давніша гра отримує палітру свого світу")
    ok(_as.save(_r, {**_as.recommended(), "waves": False}) == 1 and _get()["fx"]["waves"] == 0, "галочка діє на готові рівні одразу")
    ok(_pl.set_human(_r, 1, {"haze": 0.8}) and _get()["fx"]["haze"] == 0.8 and _get()["fx"]["waves"] == 0 and _pl.human_choice(_r, 1)["waves"] == 0.6, "людина підкрутила сама")
    ok(not _pl.adjust_file(_r / "godot", 1, {"haze": 0.1}), "вибір людини агент не чіпає")
    ok(_as.confirmed(_r) and _as.save(_r, _as.recommended()) == 1 and _get()["fx"]["waves"] == 0.6, "усе дозволено — хвилі повернулися")

# --- арени, клуби, зорельоти: складніші книги ---
from haviton.core import places as _pz  # noqa: E402

for _n, _in, _kd in (("Підпільна арена", True, "arena"), ("Підземна арена", True, "arena"), ("Арена під землею", True, "arena"), ("Ринг", True, "arena"),
                     ("Нічний клуб", True, "modern"), ("Роздягальня бійців", True, "modern"), ("Ангар", True, "modern"), ("Зореліт", True, "space"),
                     ("Палуба зорельота", True, "space"), ("Арена космічної станції", True, "space"), ("Камера в'язниці", True, "castle"), ("Підземна станція метро", True, None),
                     ("Арена Колізею", False, None), ("Біля арени", False, None), ("Чужа планета", False, None), ("Стадіон", False, None), ("Підземелля замку", False, "cave"),
                     ("Підземне озеро", False, "cave"), ("Палуба корабля", False, None), ("Дах хмарочоса", False, None), ("Хата діда", True, "house")):
    ok(_pz.indoor({"place": _n}) is _in and (_kd is None or _pz.room_kind([{"place": _n}]) == _kd), f"місце: {_n}")
_fight = [{"place": "Підпільна арена", "who": "Кай, Гром", "action": "Кай виходить на бій проти Грома"}]
ok(_pz.duel(_fight) and "ПОЄДИНОК" in _pz.brief(True, _fight) and "не більше двох" not in _pz.brief(True, _fight), "поєдинок: суперник навпроти героя")
ok(not _pz.duel([{"place": "Ліс", "action": "Колобок боїться вовка"}]) and "не більше двох" in _pz.brief(False, [{"place": "Ліс"}]), "звичайна сцена — без бою")
for _n in ("Гладіатор", "Рефері", "Охоронець", "Прибулець", "Андроїд", "Боєць"):
    ok(_cs.is_person({"name": _n}), f"людина: {_n}")
ok(_cs.people_features({"name": "Капітан"}, world="space")["outfit"] == "space" and _cs.people_features({"name": "Капітан"}, world="sea")["outfit"] == "pirate", "капітан — за світом")
ok(_cs.people_features({"name": "Охоронець"}, world="city")["outfit"] == "modern" and _cs.people_features({"name": "Лицар"}, world="city")["outfit"] == "knight", "охоронець — за світом")
ok("hat" not in _cs.people_features({"name": "Кай"}, world="space", culture="", indoors=True) and _cs.people_features({"name": "Кай"}, world="space", culture="")["hat"] == "space_helmet", "шолом — лише надворі")

from haviton.core import events as _evz  # noqa: E402

_got = _evz.missing_things([{"name": "Дерев'яні балки"}, {"name": "Кам'яні стіни"}, {"name": "Срібна чаша"}], [{"id": "balka_1"}, {"id": "stina_pivnich"}])
ok(_got == ["немає речі «Срібна чаша»"], f"звірка речей без хибних тривог: {_got}")

from haviton.bridge import godot_files as _gfz  # noqa: E402

with _tf.TemporaryDirectory() as _d:                 # голос Windows валив Godot на старті (код 3)
    _g = _gfz.ensure_viewer(_P(_d) / "godot", "Нова")
    _t = (_g / "project.godot").read_text("utf-8")
    ok("text_to_speech=false" in _t and "text_to_speech.macos=true" in _t, "нова гра: голос системи у Windows вимкнено")
    (_g / "project.godot").write_text(_t.replace(_gfz.TTS, "general/text_to_speech=true"), "utf-8")
    _t = (_gfz.ensure_viewer(_g, "Нова") / "project.godot").read_text("utf-8")
    ok("text_to_speech=true" not in _t and _t.count("text_to_speech=false") == 1, "давня гра: виправлено")

# --- герой не стоїть по пояс у підлозі ---
from haviton.core import char_edit as _cez  # noqa: E402

for _rl in ("player", "boss", "npc"):
    _hz = {"id": "h", "name": "Рейн Варр", "role": _rl, "shape": "character", "size": [.6, 1.8, .6], "position": [0, .1, 2]}
    _lz = {"title": "Арена", "objects": [_hz, {"id": "pidloha", "role": "ground", "shape": "box", "size": [14, .2, 14], "position": [0, -.1, 0]}]}
    _cs.recast(_lz)
    ok(abs(_hz["position"][1] - .9) < .02, f"{_rl}: ноги на підлозі ({_hz['position']})")
    _cs.recast(_lz)
    ok(abs(_hz["position"][1] - .9) < .02, f"{_rl}: повторно — без змін")
_hz = {"size": [.6, 1.8, .6], "position": [3, .9, 2], "lift": .4}
_cez.resize(_hz, [.9, 2.4, .9])
ok(_hz["position"] == [3, 1.2, 2] and _cez.standing(_hz)["position"] == [0.0, 1.2, 0.0], "вищий герой — ноги на місці")

# --- множина: гурт замість однієї людини ---
from haviton.core import groups as _grz  # noqa: E402

for _n, _c in (("Букмекери", 3), ("Натовп", 8), ("Натовп глядачів", 8), ("Троє вартових", 3), ("Двоє охоронців", 2), ("Люди Брока", 3), ("Бійці", 3), ("Загін варти", 5), ("Вовки", 3), ("Старі букмекери", 3),
               ("Рейн Варр", 1), ("Брок Реммер", 1), ("Гаррі", 1), ("Мауглі", 1), ("Мисливець на вовків", 1), ("Командир", 1), ("Бандит", 1), ("Дружина", 1), ("Стара миша", 1), ("Тугар Вовк", 1)):
    ok(_grz.count_of(_n) == _c, f"гурт: {_n} — {_grz.count_of(_n)}")
_ch = lambda i, n, r, x, z: {"id": i, "name": n, "role": r, "shape": "character", "color": "#3d3a30", "size": [.6, 1.7, .6], "position": [x, .85, z]}  # noqa: E731
_lz = {"title": "Арена", "objects": [_ch("h", "Рейн", "player", 0, 5), _ch("nat", "Натовп", "npc", -4, -3), _ch("buk", "Букмекери", "npc", 4, -2), _ch("b", "Брок Реммер", "boss", 0, -1),
                                     {"id": "stina_1", "role": "obstacle", "shape": "box", "size": [14, 3, .3], "position": [0, 1.5, -6]}]}
_cs.recast(_lz)
_gr = {k: _grz.members(_lz, k) for k in ("nat", "buk", "b")}
ok([len(v) for v in _gr.values()] == [7, 2, 0], f"натовп 8, букмекери 3, бос один: {[len(v) for v in _gr.values()]}")
_all = [o for o in _lz["objects"] if o.get("shape") == "character"]
ok(all((a["position"][0] - b["position"][0]) ** 2 + (a["position"][2] - b["position"][2]) ** 2 > .5 for i, a in enumerate(_all) for b in _all[:i]), "ніхто ні в кому не стоїть")
ok(all(o["position"][2] > -5.9 for o in _gr["nat"]) and len({o["color"] for o in _gr["nat"]}) > 4, "не за стіною й не близнюки")
_was = _json.dumps(_lz, sort_keys=True)
_cs.recast(_lz)
ok(_json.dumps(_lz, sort_keys=True) == _was, "повторно — той самий гурт")
ok(len(_cez.standing_group(_lz, "buk")) == 3 and _cez.standing_group(_lz, "buk")[0]["position"][0] == 0, "показ гурту цілком")

_lz = {"title": "Підпільна арена", "room_kind": "house", "objects": [_ch("h", "Рейн", "player", 0, 2), {"id": "stelia_1", "role": "obstacle", "shape": "box", "size": [14, .3, 12], "position": [5, 4, 3]}]
       + [{"id": f"stina_{i}", "role": "obstacle", "shape": "box", "size": s, "position": p} for i, (s, p) in enumerate((([14, 3, .3], [0, 1.5, -6]), ([14, 3, .3], [0, 1.5, 6]), ([.3, 3, 12], [-7, 1.5, 0]), ([.3, 3, 12], [7, 1.5, 0])))]}
_cs.recast(_lz, moved={"stelia_1"})
ok(_lz["room_kind"] == "arena" and _lz["objects"][1]["position"] == [0, 4, 0], "давня арена — без хатніх вікон, зсунута стеля — на місці")

# --- сцени з кількома учасниками не губляться ---
from haviton.core import voice as _vo  # noqa: E402

_ln = lambda *a: [{"who": w, "text": t} for w, t in a]  # noqa: E731
_scs = [{"chapter": 1, "who": "Рейн Варр", "action": "Рейн виходить", "lines": _ln(("Рейн Варр", "Ще бій."))},
        {"chapter": 1, "who": "Рейн Варр, букмекери", "action": "Ставки", "lines": _ln(("Букмекери", "На Брока!"), ("Рейн Варр", "Дарма."))},
        {"chapter": 1, "who": "Рейн Варр, Брок Реммер і натовп", "action": "Бій", "lines": _ln(("Брок Реммер", "Ну?"))},
        {"chapter": 1, "who": "Рейн Варр та Брок Реммер", "action": "Перемога", "lines": _ln(("Рейн Варр", "Лежи."))}]
_obs = [_ch("h", "Рейн Варр", "player", 0, 5), _ch("b", "Брок Реммер", "boss", 0, 0), _ch("n", "Натовп", "npc", 4, 0), _ch("k", "Букмекери", "npc", -4, 0)]
_st, _ = _bsc.story_steps(_scs, _obs, [{"text": "Збий Брока", "defeat": "Брок Реммер"}])
ok([(x.get("talk"), x.get("defeat")) for x in _st] == [("Букмекери", None), (None, "Брок Реммер")], f"кроки зі сцен: {_st}")
ok(_st[0]["before"][0]["text"] == "Ще бій." and len(_st[0]["lines"]) == 2 and _st[1]["after"][0]["text"] == "Лежи.", "репліки всіх сцен на місці")
ok(len(_bsc.exchange_for({"scenes": _scs}, 1, "Букмекери")) == 2, "розмова — і коли учасники одним рядком")
_jb = _vo._jobs({"levels": [{"quest_steps": _st, "objects": [{"role": "npc", "name": "Жаба", "dialog": [{"who": "Миша", "text": "Ква?"}, "Так"]}]}]}, "")
ok(sum(len(x[2]) for x in _jb) == 7 and _jb[0][2] == [(_vo.voice_for("Миша"), "Ква?"), (_vo.voice_for("Жаба"), "Так")], "озвучення: кожен своїм голосом")

# --- приміщення: агент шукає інтер'єр, а не природу ---
from haviton.core import lore as _lz2  # noqa: E402

with _tf.TemporaryDirectory() as _d:
    _seen: list = []
    def _askz(t):
        _seen.append(t)
        return True, '{"search": ["boxing ring interior", "fight crowd", "ring ropes", "brick cellar"]}' if "world_know" in t else "ЦЕНТР: ринг 6×6. Лави — 2 м — 6 — уздовж стін"
    _got = _lz2.world(_P(_d), "Т", "Підпільна арена", _askz, None, "", True, None, lambda *a, **k: {}, tag="розділ 1 · зсередини",
                      web=lambda t: (_seen.append(t), (True, "У центрі помост із канатами, довкола лави, лампи на ланцюгах. https://example.org/ring"))[1], inside=True, wish="як боксерська")
    ok("ринг" in _got and "ПРИМІЩЕННЯ" in _seen[0] and "як боксерська" in _seen[0] and "природа" not in _seen[0], "запит — про інтер'єр і побажання")
    ok("fight crowd" in _seen[1] and "помост із канатами" in _seen[2] and "12–18 речей" in _seen[2], "вебпошук потрапляє в план обстановки")

# --- другий тунель: Unity ---
import re as _reu  # noqa: E402

from haviton.bridge import unity_project as _up  # noqa: E402
from haviton.connectors import unity as _un  # noqa: E402
from haviton.core.connector import Status as _Stu  # noqa: E402
from haviton.core.workspace import GameProject as _GPu  # noqa: E402

ok([_up.latin(x) for x in ("Рідне село", "Червона Шапочка: шлях!", "☺", "Їжак-2")] == ["ridne_selo", "chervona_shapochka_shliakh", "game", "izhak_2"], "назва папки Unity — латинкою")
with _tf.TemporaryDirectory() as _d:
    _g = _GPu.create(_d, "Проба")
    ok(_g.engine == "godot", "стара й нова гра — на Godot, доки людина не вибрала інше")
    _g.set_engine("unity")
    ok(_GPu.create(_d, "Проба").engine == "unity" and _GPu.display_name(_d, _g.root.name) == "Проба", "вибір рушія зберігся, назва на місці")
    _r = _up.create(_g.root, "Проба", _P(_d) / "u", "2022.3.61f1")
    ok(not _r["ok"] and "Рівня ще немає" in _r["report"] and not (_P(_d) / "u").exists(), "без рівнів проєкт Unity не створюється")
    (_g.root / "godot" / "haviton").mkdir(parents=True, exist_ok=True)
    (_g.root / "godot" / "haviton" / "level.json").write_text('{"levels": [{"title": "А", "objects": []}]}', encoding="utf-8")
    _r = _up.create(_g.root, "Проба", _P(_d) / "u", "")
    ok(not _r["ok"] and "немає героя" in _r["report"] and not any((_P(_d) / "u").iterdir()), f"порожній рівень — зрозуміла причина, сміття не лишається: {_r}")
    _one = _P(_d) / "u" / "proba"
    (_one / "Assets").mkdir(parents=True)
    _up._remember(_g.root, _one)
    _up._remember(_g.root, _P(_d) / "u" / "nema")
    ok(_up.projects(_g.root) == [_one] and _up._free(_P(_d) / "u", "proba").name == "proba_2" and _g.engine == "unity", "наявний проєкт не переписується")
    _ext = "Unity.app/Contents/MacOS/Unity" if sys.platform == "darwin" else "Editor/Unity.exe"
    for _v in ("2022.3.9f1", "2022.3.61f1", "6000.0.5f1", "2021.3.1f1"):
        _f = _P(_d) / "ed" / _v / _ext
        _f.parent.mkdir(parents=True)
        _f.write_text("", encoding="utf-8")
    _es = [_un.version_of(x) for x in _un.editors([_P(_d) / "ed"])]
    ok(_es == ["6000.0.5f1", "2022.3.61f1", "2022.3.9f1", "2021.3.1f1"], f"редактори Unity — найновіший перший: {_es}")
    _u = _un.UnityConnector()
    _u.values["unity_path"] = str(_P(_d) / "ed" / "2022.3.61f1" / _ext)
    ok(_u.check().status == _Stu.READY and _u.version() == "2022.3.61f1" and not _u.enabled and not _u.core, "роз'єм Unity: готовий, але не обов'язковий")
    _u.values["unity_path"] = str(_P(_d) / "ed" / "2021.3.1f1" / _ext)
    ok(_u.check().status == _Stu.ERROR and "застара" in _u.check().message, "стара Unity — пояснення")
_hvu = _up.TEMPLATE / "Assets" / "Haviton"
_gdx = (_up.TEMPLATE / "export_unity.gd").read_text(encoding="utf-8")
_csb = (_hvu / "Editor" / "HvBuild.cs").read_text(encoding="utf-8")
_kinds = set(_reu.findall(r'"kind": "(\w+)"', _gdx))
ok(_kinds >= {"ground", "grass", "leaf", "stuff", "figure", "glow", "water", "plain"} and all(f'case "{k}"' in _csb for k in _kinds - {"plain"}), f"Unity знає всі матеріали генератора: {_kinds}")
_need = set(_reu.findall(r'"(Haviton/\w+)"', _csb))
_have = set(_reu.findall(r'Shader "(Haviton/\w+)"', "".join(f.read_text(encoding="utf-8") for f in (_hvu / "Shaders").glob("*.shader"))))
ok(_need <= _have, f"шейдери на місці: {_need - _have}")
ok(all(f"class {f.stem}" in f.read_text(encoding="utf-8") for f in (_hvu / "Scripts").glob("*.cs")), "назва файла C# = назва компонента")
ok(all(t in (_up.HERE / "world.gd").read_text(encoding="utf-8") for t in ("GROUND_SHADER", "GRASS_SHADER", "LEAF_SHADER", "STUFF_SHADER")) and "postprocessing" in _up._manifest(), "генератор і переносник говорять однаковими назвами")

# --- тунель Unity без Godot: генератор світу виконує сама станція ---
from haviton import worldgen as _wg  # noqa: E402
from haviton.worldgen import engine as _G  # noqa: E402

_rg = _G.RandomNumberGenerator()
_rg.seed = 5
ok([round(_rg.randf(), 6) for _ in range(4)] == [0.560776, 0.835052, 0.281092, 0.980703] and [_rg.randi_range(0, 9) for _ in range(5)] == [9, 7, 3, 5, 8]
   and _rg.randi() == 1336421663, "випадкові числа ті самі, що в Godot")
_ns = _G.FastNoiseLite()
_ns.seed, _ns.frequency, _ns.fractal_octaves = 18, 0.011, 3
ok([round(_ns.get_noise_2d(*q), 5) for q in ((0, 0), (12.3, -40), (300, 77), (-55, -91.5))] == [0.0, 0.42733, -0.0177, 0.43438], "шум рельєфу той самий, що в Godot")
_eu = _G.Basis(_G.Vector3(0.1, 0.9, 0.3).normalized(), 0.7).scaled(_G.Vector3(1, 2, 3)).get_euler()
ok(max(abs(a - b) for a, b in zip((_eu.x, _eu.y, _eu.z), (-0.004479, 0.254695, 0.227821))) < 1e-5 and _G.STR["hash"]("колобок") == 2442809855, "повороти й хеш рядка ті самі, що в Godot")
ok(_G.path("res://../../x").name == "_" and isinstance(_G.load_script("res://scripts/x.gd"), _G.Stub), "рівень не читає чужих файлів і не виконує код гри в станції")
with _tf.TemporaryDirectory() as _d:
    _g = _GPu.create(_d, "Казка")
    _g.set_engine("unity")
    (_g.root / "godot" / "haviton").mkdir(parents=True, exist_ok=True)
    _obj = [{"id": "hero", "role": "player", "shape": "character", "position": [0, 1, 3], "size": [0.6, 1.6, 0.6], "color": "#3a6ea5"},
            {"id": "khata", "role": "obstacle", "shape": "house", "position": [6, 2, -4], "size": [5, 4, 5], "color": "#eeeeee"},
            {"id": "lys", "role": "npc", "shape": "animal", "animal": "fox", "position": [-2, 0.5, -3], "size": [0.6, 0.7, 1.2], "script": "scripts/x.gd"},
            {"id": "dub", "role": "decor", "shape": "tree", "position": [-6, 2, -8], "size": [2, 4, 2]},
            {"id": "kin", "role": "goal", "shape": "cylinder", "position": [0, 1, -16], "size": [1.5, 2, 1.5]}]
    (_g.root / "godot" / "haviton" / "level.json").write_text(json.dumps({"levels": [{"title": w, "objects": _obj, "look": {"world": w}} for w in ("village", "winter")]}), encoding="utf-8")
    _before = [o["id"] for o in _obj]
    _before0 = sorted(str(f.relative_to(_g.root / "godot")) for f in (_g.root / "godot").rglob("*"))
    _lines = []
    _r = _up.create(_g.root, "Казка", _P(_d) / "u", "2022.3.61f1", _lines.append)
    _dat = _P(_r.get("folder", _d)) / "Assets" / "Haviton" / "Data"
    ok(_r["ok"] and len(_lines) == 2 and (_dat / "level_2" / "world.bytes").stat().st_size > 1e6 and (_dat / "noise.png").is_file(), f"проєкт Unity зібрано без Godot: {_r['report']}")
    _new = {str(f.relative_to(_g.root / "godot")) for f in (_g.root / "godot").rglob("*") if f.is_file() and "sculpt" not in str(f)} - set(_before0)
    _ids = [[o.get("id") for o in x["objects"]] for x in json.loads((_g.root / "godot" / "haviton" / "level.json").read_text(encoding="utf-8"))["levels"]]
    ok(not any(f.endswith(".gd") for f in _new) and all(set(_before) <= set(x) for x in _ids), f"тунель Unity не кладе в гру файлів Godot, об'єкти на місці: {_new}")
    _w1 = _wg.read_level(_dat / "level_1")
    _nm = {n["name"] for n in _w1["nodes"]}
    ok({"Player", "GroundMesh", "Rig"} <= _nm and len(_w1["insts"]) > 10 and len(_w1["cols"]) > 20 and _w1["hero"]["pos"][2] == 3.0, "у світі є земля, герой, ліс і перешкоди")
    _sz = (_dat / "level_1" / "world.bytes").stat().st_size
    ok(all(s[k][0] + s[k][1] <= _sz and s[k][0] % 4 == 0 for q in _w1["meshes"] for s in q["subs"] for k in ("v", "nn", "u", "c", "i") if k in s), "усі форми лежать у файлі цілими")
    ok(all(0 <= n["p"] < i or n["p"] == -1 for i, n in enumerate(_w1["nodes"])) and all(n.get("mesh", 0) < len(_w1["meshes"]) for n in _w1["nodes"]), "вузли й форми посилаються на наявне")
    ok("x.gd" in (_g.root / "logs" / "unity_level_1.txt").read_text(encoding="utf-8"), "скрипт Godot у грі на Unity — пояснення в журналі, а не збій")

    class _OrU:
        project = _g
    from haviton.core.corridor import default_stages as _dst
    from haviton.core.orchestrator import Orchestrator as _Orx
    ok([_Orx.stage_needs(_OrU, x) for x in _dst() if x.id in ("build", "check")] == [["ai_model"], []], "гра на Unity не вимагає Godot")
    _g.set_engine("godot")
    ok([_Orx.stage_needs(_OrU, x) for x in _dst() if x.id in ("build", "check")] == [["ai_model", "godot"], ["godot"]], "гра на Godot — як раніше")
    # модель із бібліотеки (.glb): трикутник із кольором
    import struct as _st
    _bin = _st.pack("<9f3H2x", 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 2)
    _doc = json.dumps({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "T", "mesh": 0, "translation": [0, 2, 0]}],
                       "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}], "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [1, 0, 0, 1]}}],
                       "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"}, {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"}],
                       "bufferViews": [{"buffer": 0, "byteLength": 36}, {"buffer": 0, "byteOffset": 36, "byteLength": 6}], "buffers": [{"byteLength": len(_bin)}]}).encode()
    _doc += b" " * (-len(_doc) % 4)
    (_P(_d) / "t.glb").write_bytes(_st.pack("<4sII", b"glTF", 2, 28 + len(_doc) + len(_bin)) + _st.pack("<II", len(_doc), 0x4E4F534A) + _doc + _st.pack("<II", len(_bin), 0x004E4942) + _bin)
    from haviton.worldgen import gltf as _gl
    _sc = _gl.load(_P(_d) / "t.glb", _G)
    _ms = _sc.get_child(0)
    ok(_ms.mesh.get_aabb().size == _G.Vector3(1, 1, 0) and _ms.global_position.y == 2.0 and list(_ms.mesh.surface_get_arrays(0)[12]) == [0, 2, 1]
       and _ms.mesh.surface_get_material(0).albedo_color.to_html(False) == "ff0000", "модель .glb із бібліотеки читається без Godot")
    (_P(_d) / "bad.glb").write_bytes(b"glTF" + b"\x02" * 40)
    ok(_gl.load(_P(_d) / "bad.glb", _G) is None, "зіпсована модель не зупиняє будівництво")

print(f"ЯДРО OK: перевірок {checks}")
