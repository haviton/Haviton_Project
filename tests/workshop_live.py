"""Жива перевірка Майстерні зі справжнім Blender: повний цикл workshop.build — скрипт з помилкою → Blender
повідомляє → «ШІ» виправляє → модель .glb + знімки → бібліотека → тека гри. ШІ тут підставна (скрипти — з
tests/workshop/), щоб перевірка не залежала від ключа; усе інше — справжнє.
Запуск: BLENDER=/шлях/до/blender python tests/workshop_live.py"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from haviton.core import workshop  # noqa: E402

BLENDER = os.environ.get("BLENDER", "")
HERE = Path(__file__).resolve().parent / "workshop"
OUT = Path(__file__).resolve().parents[1] / "workshop_out"

if not BLENDER:
    print("WORKSHOP LIVE: немає Blender — пропускаю")
    sys.exit(0)
fails = 0
with tempfile.TemporaryDirectory() as d:
    os.environ["APPDATA"] = d
    for name in ("krynytsia", "tyn", "mazanka"):
        good = (HERE / f"{name}.py").read_text(encoding="utf-8")
        replies = [f"```python\n{good.replace('reset(', 'boxx(1)\nreset(', 1)}```", f"```python\n{good}```"]
        asked = []

        def ask(system, messages, replies=replies, asked=asked):
            asked.append(messages[-1]["content"])
            return replies[min(len(asked) - 1, len(replies) - 1)]

        res = workshop.build(ask, BLENDER, name, "проба Майстерні", OUT / "live", say=print)
        healed = len(asked) >= 2 and ("boxx" in asked[1] or "Error" in asked[1])
        print(f"WORKSHOP {name}: ok={res.ok} спроб={len(asked)} виправлено_після_помилки={healed} "
              f"трикутників={res.triangles} розмір={res.size_m} за {res.seconds} с")
        if not (res.ok and healed and len(res.shots) == 3):
            fails += 1
            continue
        item = workshop.save_to_library(res, name, "проба")
        rel = workshop.to_game(workshop.find_in_library(name), Path(d) / "game")
        print(f"  бібліотека: {item.name}, у грі: {rel}")
print(f"WORKSHOP LIVE: {'OK' if not fails else f'ПОМИЛОК {fails}'}")
sys.exit(1 if fails else 0)
