"""Жива перевірка безкоштовних бібліотек (без ключів): пошук і завантаження по-справжньому, через інтернет.

Запускається в аудиті на GitHub. Результат — screenshots/library_live.txt.
"""

import json
import os
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.makedirs(os.path.join(ROOT, "screenshots"), exist_ok=True)
OUT = open(os.path.join(ROOT, "screenshots", "library_live.txt"), "w", encoding="utf-8")

from haviton.connectors import free_libs  # noqa: E402
from haviton.connectors.library import PolyHavenConnector  # noqa: E402
from haviton.core.agent import texture_files  # noqa: E402


def say(*a):
    t = " ".join(str(x) for x in a)
    print(t)
    OUT.write(t + "\n")
    OUT.flush()


raw_get = free_libs._get


def spy(url, timeout=40, raw=False, headers=None):
    data = raw_get(url, timeout, raw, headers)
    if not raw:
        say("   відповідь", url[:110], "→", json.dumps(data, ensure_ascii=False)[:600])
    return data


free_libs._get = spy
root = Path(tempfile.mkdtemp())
ok = 0
cases = [(PolyHavenConnector(), "wood", "textures"), (free_libs.AmbientCGConnector(), "wood", "textures"),
         (free_libs.AmbientCGConnector(), "sky", "hdris"), (free_libs.OpenverseConnector(), "brick wall", "textures"),
         (free_libs.OpenverseConnector(), "footsteps", "sounds")]
for conn, q, kind in cases:
    say(f"\n== {conn.name} · {kind} · «{q}»")
    try:
        found = conn.search(q, kind)
        say(f"   знайдено: {len(found)}", "· перший:", found[0].name if found else "—",
            "·", found[0].license if found else "", "·", found[0].thumb_url[:80] if found else "")
        if not found:
            continue
        files = conn.download(found[0], root)
        say("   завантажено:", [(f.name, f.stat().st_size) for f in files][:5])
        ok += 1
    except Exception:  # noqa: BLE001
        say("   ⛔", traceback.format_exc()[-900:])
say("\nтекстури для агента:", texture_files(root))
say(f"\nLIBRARY LIVE: успішно {ok} з {len(cases)}")
