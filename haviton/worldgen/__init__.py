"""Генератор світу без Godot: ті самі файли bridge/*.gd, виконані тут. Результат — world.json + world.bytes для Unity."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import numpy as np

from . import engine as G
from .gdscript import translate

BRIDGE = Path(__file__).resolve().parent.parent / "bridge"
UNITY = BRIDGE.parent / "unity"
_code: dict = {}
_LOCK = threading.Lock()                # рушій тримає стан у модулі: рівні будуються по одному


def compile_script(name: str):
    """bridge/<name>.gd → клас Python."""
    src = (UNITY if name == "export_unity" else BRIDGE) / f"{name}.gd"
    key = (str(src), src.stat().st_mtime_ns)
    if key not in _code:
        _code[key] = compile(translate(src.read_text(encoding="utf-8"), name), f"{name}.gd", "exec")
    ns = {"G": G, "__name__": name}
    exec(_code[key], ns)  # noqa: S102 — виконуються лише власні файли Haviton, не код гри
    return ns["K"]


def _mesh_of(self, mesh, pal):
    """Те саме, що mesh_of у export_unity.gd, але цілими масивами: у фігур десятки тисяч вершин."""
    key = str(id(mesh)) + ("" if pal is None else str(hash(tuple(pal))))
    if self.mesh_ids.has(key):
        return self.mesh_ids[key]
    subs = G.Array()
    for s in range(mesh.get_surface_count()):
        a = mesh.surface_get_arrays(s)
        if not len(a[0]):
            continue
        d = G.Dictionary({"n": len(a[0]), "v": self.put(a[0].to_byte_array())})
        if a[1] is not None:
            d["nn"] = self.put(a[1].to_byte_array())
        if a[4] is not None:
            d["u"] = self.put(a[4].to_byte_array())
        c = a[3]
        if pal is not None:
            uv, uv2 = (x.a if isinstance(x, G.NpArray) else np.array([(p.x, p.y) for p in x]) for x in (a[4], a[5]))
            lin = np.array([(q.r, q.g, q.b) for q in (k.srgb_to_linear() for k in pal)])
            i, j = (uv[:, 0] + 0.5).astype(int), (uv[:, 1] + 0.5).astype(int)
            t, ao = uv2[:, :1], uv2[:, 1:2]
            x = (lin[i] * (1 - t) + lin[j] * t) * (np.array([0.60, 0.50, 0.54]) * (1 - ao) + ao)
            x = np.where(x < 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-9), 1 / 2.4) - 0.055)
            c = G.NpArray(np.hstack([np.clip(x, 0, 1), np.ones((len(x), 1))]).astype("<f4"), None)
        if c is not None and len(c):
            d["c"] = self.put(c.to_byte_array())
        if a[12] is not None and len(a[12]):
            d["i"] = self.put(a[12].to_byte_array())
        d["mat"] = s
        subs.append(d)
    self.meshes.append(G.Dictionary({"subs": subs}))
    self.mesh_ids[key] = self.meshes.size() - 1
    return self.mesh_ids[key]


def export(godot_dir: Path, number: int, out: Path) -> dict:
    """Будує рівень number гри й записує його форми в out. Godot не потрібен.

    godot_dir — тека гри з haviton/level.json та assets; повертає {"ok", "why", "log"}.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    G._scripts.clear()
    G.LOG.clear()
    G.Engine.meta.clear()
    G.ROOT.update(game=Path(godot_dir), kit=BRIDGE / "kit", args=[f"--haviton-level={number}", "--haviton-weak=0", f"--haviton-out={out.as_posix()}"])
    Game, Export = G.load_script("res://haviton/game.gd"), compile_script("export_unity")
    Export.mesh_of = _mesh_of
    Game._wav = lambda *_a: G.Stub()                  # звуки у форми світу не входять
    game = Game()
    game._load_info()
    game.state = "menu"
    game.level_index = number - 1
    game._build_world()
    game._build_level()
    if game.player is None:
        return {"ok": False, "why": "у рівні немає героя", "log": list(G.LOG)}
    game._animate_rigs(1 / 60)                        # хто стоїть — повертається до героя чи стежки
    if game.air_fx:
        game.air_fx.global_position = game.player.global_position + G.Vector3(0, 2.4, 0)
    if game.weather:
        game.weather.global_position = game.player.global_position + G.Vector3(0, 9, 0)
    ex = Export()
    ex.OUT, ex.W, ex.P = out.as_posix() + "/", G.load_script("res://haviton/world.gd"), G.load_script("props.gd")
    ok = ex.write(game)
    G._scripts.clear()                                # звільнити пам'ять: форми вже у файлі
    return {"ok": bool(ok), "why": "" if ok else "форми не записано", "log": list(G.LOG)}


def build(godot_dir: Path, number: int, out: Path) -> dict:
    """export, який не кидає винятків: причина невдачі — словами, подробиці — у logs гри."""
    with _LOCK:
        try:
            r = export(godot_dir, number, out)
        except Exception as exc:  # noqa: BLE001 — рівень пише ШІ: зіпсоване місце має стати поясненням, а не збоєм вікна
            import traceback
            text = traceback.format_exc()
            at = [ln.strip() for ln in text.splitlines() if '.gd"' in ln]
            r = {"ok": False, "why": f"{type(exc).__name__}: {exc}"[:200] + (f" ({at[-1]})" if at else ""), "log": [*G.LOG, text]}
        finally:
            G._scripts.clear()
        try:
            logs = Path(godot_dir).parent / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            (logs / f"unity_level_{number}.txt").write_text("\n".join(r["log"]) + "\n" + r["why"], encoding="utf-8")
        except OSError:
            pass
        return r


def read_level(folder: Path) -> dict:
    return json.loads((Path(folder) / "world.json").read_text(encoding="utf-8"))
