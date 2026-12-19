"""Перша гра наскрізь зі справжнім Claude (без людини): задум → паспорт → дизайн → будівництво → перевірка → оцінка →
вкладка «Гра» → збирання .exe та інсталятора.

Потрібні змінні середовища: ANTHROPIC_API_KEY, HAVITON_TEST_GODOT. Ліміт витрат — HAVITON_BUDGET (типово $4).
Знімки й журнал — у screenshots/real_*.
"""

import faulthandler
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)
LOG = open(os.path.join(SHOTS, "real_log.txt"), "w", encoding="utf-8", buffering=1)
faulthandler.dump_traceback_later(3000, exit=True, file=LOG)
T0 = time.monotonic()


def say(*a):
    line = f"[{time.monotonic() - T0:6.0f} с] " + " ".join(str(x) for x in a)
    print(line, flush=True)
    LOG.write(line + "\n")


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = tmp

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
from haviton.core.corridor import BUDGET, DONE, STUCK, WAITING  # noqa: E402
from haviton.ui import theme  # noqa: E402
from haviton.ui.main_window import MainWindow  # noqa: E402

theme.apply(app)


def shot(widget, name):
    widget.show()
    app.processEvents()
    widget.grab().save(os.path.join(SHOTS, name))


os.environ["HAVITON_NO_READINESS"] = "1"     # вікно готовності перевіряємо окремо
win = MainWindow()
win.resize(1600, 900)
win.orc.connector("storage").values["folder"] = os.path.join(tmp, "store")
ai = win.orc.connector("ai_model")
ai.values.update({"provider": "Anthropic (Claude)", "api_key": os.environ["ANTHROPIC_API_KEY"],
                  "model": os.environ.get("HAVITON_MODEL", "claude-opus-5-5"),
                  "budget_usd": os.environ.get("HAVITON_BUDGET", "4")})
g = win.orc.connector("godot")
g.values["godot_path"] = os.environ["HAVITON_TEST_GODOT"]
g.values["render_driver"] = "opengl3_angle"
win.orc.save_settings()
win.orc.open_project("Маяк")
win.refresh_all()

# людина пише лише ідею — решту паспорта доповнює агент
p = win.orc.passport
p.values.update({"idea": "Доглядач маяка вночі збирає три загублені ліхтарі на скелястому острові й "
                         "оминає краба-вартового, щоб знову запалити маяк.",
                 "title": "Маяк", "audience": "Діти 10+, новачки", "forbidden": "Без крові й жорстокості"})
win.orc.save_passport(p)
win.refresh_all()


def run_agent(label, limit_s=1500):
    win.agent.start()
    t = time.monotonic()
    while time.monotonic() - t < limit_s:
        QTest.qWait(500)
        if not win.agent.busy and win.orc.corridor.status in (WAITING, STUCK, DONE, BUDGET):
            break
    run = win.orc.corridor
    say(f"[{label}] {run.label()} · етап {run.current().title if run.current() else '—'} · {run.status} · "
        f"витрачено ${win.orc.spent_usd():.2f}")
    for e in run.events[-12:]:
        say("    ", e.kind, "|", e.stage, "|", e.text.splitlines()[0][:160])
    return run


run = run_agent("задум")
assert run.status == WAITING, f"агент мав запропонувати паспорт: {run.status}"
say("паспорт:", {k: v[:60] for k, v in win.orc.passport.values.items() if v and k in
                 ("genre", "camera", "scale", "setting", "levels", "enemies")})
win.approve_passport_and_continue()
run = run_agent("коло 1")
from haviton.core import bible as _bb  # noqa: E402
if run.status == WAITING and run.current().id == "idea" and _bb.is_pending(run.root):
    say("характеристика:", _bb.summary(_bb.load(run.root)))
    win.approve_bible()
    run = run_agent("коло 1 після характеристики")
win.refresh_all()
win.tabs.setCurrentIndex(0)
shot(win, "real_1_ohliad.png")
win.tabs.setCurrentWidget(win.scene_tab)
QTest.qWait(3000)
shot(win.scene_tab, "real_2_scena.png")
assert run.status == WAITING and run.current().id == "review", f"агент мав дійти до оцінки: {run.status}"

win.tabs.setCurrentWidget(win.game_tab)
win.game_tab._play(hidden=True)
for _ in range(120):
    QTest.qWait(500)
    if win.game_link.connected and win.game_view.image is not None:
        break
QTest.qWait(1500)
win.game_link.key("forward", True)
QTest.qWait(1500)
win.game_link.key("forward", False)
QTest.qWait(1000)
shot(win, "real_3_hra.png")
win.game_link.stop()

win._quiet_build = True                 # без вікна «Гру зібрано» (тест без людини)
win.game_tab.btn_build.click()
t = time.monotonic()
while win.builder.busy and time.monotonic() - t < 1500:
    QTest.qWait(500)
say("збірка:", win.builder.last.get("report"), win.builder.last.get("installer") or win.builder.last.get("exe"))
win.tabs.setCurrentIndex(0)
win.refresh_all()
shot(win, "real_4_pidsumok.png")
win.godot.stop()
say(f"ГОТОВО · витрачено ${win.orc.spent_usd():.2f} · токенів {run.tokens_in}/{run.tokens_out}")
LOG.flush()
os._exit(0)
