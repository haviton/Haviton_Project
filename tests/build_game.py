"""Перевірка компілятора Haviton: збирає .exe та інсталятор з проєкту, який залишив tests/smoke_ui.py,
і запускає зібрану гру з автотестом."""

import json
import os
import sys
import time
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from haviton.connectors.compiler import CompilerConnector  # noqa: E402
from haviton.core import proc  # noqa: E402

T0 = time.monotonic()


def say(*a):
    print(f"[{time.monotonic() - T0:5.0f} с]", *a, flush=True)


job = json.loads(Path(ROOT, "screenshots", "build_job.json").read_text(encoding="utf-8"))
say("проєкт:", job["root"])
res = CompilerConnector().build(Path(job["root"]), job["godot"], job["title"], log=say)
say("результат:", res.get("report"))
assert res.get("ok"), res.get("report")
say("exe:", res["exe"], f"{Path(res['exe']).stat().st_size / 1e6:.1f} МБ")
say("інсталятор:", res.get("installer") or "—")

pck = str(Path(res["exe"]).with_suffix(".pck"))
code, out = proc.run([job["godot"], "--headless", "--main-pack", pck, "--", "--haviton-autotest"], timeout=180)
say("пакет гри (.pck):", [ln for ln in out.splitlines() if "HAVITON" in ln][-2:])
assert "HAVITON_AUTOTEST_OK" in out, "пакет гри не пройшов автотест"
code, out = proc.run([res["exe"], "--headless", "--", "--haviton-autotest"], timeout=180)
say("зібрана гра (.exe):", code, [ln for ln in out.splitlines() if "HAVITON" in ln][-2:])
if os.environ.get("HAVITON_EXPECT_INSTALLER"):
    assert res.get("installer"), "інсталятор гри не створено"
if res.get("installer"):
    Path(ROOT, "screenshots", "game_installer.txt").write_text(res["installer"], encoding="utf-8")
say("КОМПІЛЯТОР OK")
