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

print(f"ЯДРО OK: перевірок {checks}")
