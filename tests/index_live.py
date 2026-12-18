"""Жива перевірка покажчиків: справжній Sketchfab (пошук без ключа) і Poly Haven → тека → назви → результат.

Запуск: python -u tests/index_live.py  (потрібен інтернет). Звіт — screenshots/index_live.txt.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("APPDATA", tempfile.mkdtemp())

from haviton.connectors.free_libs import SketchfabConnector  # noqa: E402
from haviton.connectors.library import PolyHavenConnector, license_ok  # noqa: E402
from haviton.core import agent as A  # noqa: E402

NEEDS = [("hare", "заєць — герой"), ("fox", "лисиця — ворог"), ("pine tree", "ялинка"), ("kitchen table", "стіл"),
         ("knight", "лицар"), ("treasure chest", "скриня"), ("wooden chair", "стілець"), ("owl", "сова"),
         ("mushroom", "гриб"), ("wooden fence", "паркан")]
lines: list[str] = []


def say(t=""):
    print(t, flush=True)
    lines.append(t)


ag = A.Agent.__new__(A.Agent)
ag._say = lambda t: None
idx_dir = Path(tempfile.mkdtemp())
s = {"root": tempfile.mkdtemp(), "title": "Перевірка", "index_dir": str(idx_dir)}
sk = SketchfabConnector()
sk.set_enabled(True)
ph = PolyHavenConnector()
ph.set_enabled(True)

for lib in (sk, ph):
    say(f"===== {lib.name} =====")
    for q, why in NEEDS:
        log: list = []
        try:
            cands = ag._find(s, "models", q, why, [lib], log)
        except Exception as exc:  # noqa: BLE001
            say(f"✗ «{q}»: {exc}")
            continue
        ok = [c for c in cands if license_ok(c[1].license)]
        head = next((m for _k, m in log if m.startswith("Пошук")), "")
        say(f"\n«{q}» ({why})")
        say(f"   {head[:220]}")
        for m in [m for _k, m in log if not m.startswith("Пошук")]:
            say(f"   · {m[:200]}")
        for lib_, a, score, how in cands[:5]:
            lic = "✓" if license_ok(a.license) else "✗ ліцензія"
            say(f"   {score:5.1f}  {a.name[:50]:50} | {a.license[:18]:18} {lic} | {how} | теги: {a.tags[:60]}")
        say(f"   → придатних за ліцензією: {len(ok)} з {len(cands)}")
    from haviton.core.asset_index import AssetIndex
    say("\n" + AssetIndex(lib.id, idx_dir).describe() + "\n")

out = Path("screenshots")
out.mkdir(exist_ok=True)
(out / "index_live.txt").write_text("\n".join(lines), encoding="utf-8")
print("INDEX LIVE DONE")
