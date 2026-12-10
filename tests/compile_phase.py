"""Діагностика компілятора по кроках (для GitHub): pack | test | iscc. Кожен крок пише ::notice:: з результатом."""

import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from haviton.connectors.compiler import PACKER_GD, CompilerConnector  # noqa: E402
from haviton.core import proc  # noqa: E402

phase = sys.argv[1]
job = json.loads(Path(ROOT, "screenshots", "build_job.json").read_text(encoding="utf-8"))
work = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "phase"
work.mkdir(exist_ok=True)
pck = work / "Game" / "Game.pck"
t0 = time.monotonic()


def notice(text):
    print(f"::notice title=компілятор {phase}::{text} ({time.monotonic() - t0:.0f} с)", flush=True)


if phase == "pack":
    godot_dir = Path(job["root"]) / "godot"
    files = [f"res://{f.relative_to(godot_dir).as_posix()}\t{f.resolve().as_posix()}" for f in sorted(godot_dir.rglob("*"))
             if f.is_file() and not f.relative_to(godot_dir).as_posix().startswith(".godot/")]
    (work / "files.txt").write_text("\n".join(files), encoding="utf-8")
    (work / "pack.gd").write_text(PACKER_GD, encoding="utf-8")
    pck.parent.mkdir(exist_ok=True)
    code, out = proc.run([job["godot"], "--headless", "--script", (work / "pack.gd").as_posix(), "--",
                          (work / "files.txt").as_posix(), pck.as_posix()], timeout=120)
    notice(f"код {code}, файлів {len(files)}, pck {'є ' + str(pck.stat().st_size) if pck.exists() else 'НЕМАЄ'}; "
           + " | ".join(out.strip().splitlines()[-3:])[:300])
elif phase == "test":
    code, out = proc.run([job["godot"], "--headless", "--main-pack", str(pck), "--", "--haviton-autotest"], timeout=120)
    notice(f"код {code}; " + " | ".join(ln for ln in out.splitlines() if "HAVITON" in ln or "ERROR" in ln)[:300])
elif phase == "iscc":
    gui = job["godot"].replace("_console.exe", ".exe")
    shutil.copy2(gui, pck.with_suffix(".exe"))
    c = CompilerConnector()
    iss = work / "t.iss"
    iss.write_text(c._iss("Game", "Game", "01", pck.parent, work), encoding="utf-8-sig")
    code, out = proc.run([c.find_iscc(), str(iss)], cwd=str(work), timeout=240)
    found = list(work.glob("Game_Setup_*.exe"))
    notice(f"код {code}; інсталятор {'є ' + str(found[0].stat().st_size) if found else 'НЕМАЄ'}; "
           + " | ".join(out.strip().splitlines()[-2:])[:300])
