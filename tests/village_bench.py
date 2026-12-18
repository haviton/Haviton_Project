"""Еталон картинки «село»: та сама хата Колобка до і після оздоблення — знімки Godot у screenshots/.

До: голі фігури, одна підлога на весь світ. Після: матеріали за назвами, підлога лише в хаті, трава й квіти
довкола, обрій із дерев, дід-модель зі скелетом (масштаб 0.01 у кістках) правильного росту.
Запуск: python tests/village_bench.py (Godot — з HAVITON_TEST_GODOT або /tmp/godot)."""
import glob
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageFilter  # noqa: E402

from haviton.bridge.godot_files import ensure_viewer  # noqa: E402
from haviton.core import agent as A, dressing  # noqa: E402

G = os.environ.get("HAVITON_TEST_GODOT") or (glob.glob("/tmp/godot/Godot_v*") or [""])[0]
OUT = Path(__file__).resolve().parents[1] / "screenshots"
OUT.mkdir(exist_ok=True)
GIANT = """extends SceneTree
func _init():
	var r2 := Node3D.new(); r2.name = "Did"
	var sk := Skeleton3D.new(); sk.name = "Sk"; r2.add_child(sk); sk.owner = r2
	sk.add_bone("root"); sk.set_bone_rest(0, Transform3D(Basis().scaled(Vector3(0.01, 0.01, 0.01)), Vector3.ZERO))
	sk.reset_bone_poses()
	var cm := CapsuleMesh.new(); cm.radius = 30; cm.height = 180
	var arr := cm.get_mesh_arrays()
	var bones := PackedInt32Array(); var w := PackedFloat32Array()
	for i in arr[Mesh.ARRAY_VERTEX].size():
		arr[Mesh.ARRAY_VERTEX][i] += Vector3(0, 90, 0)
		bones.append_array([0, 0, 0, 0]); w.append_array([1, 0, 0, 0])
	arr[Mesh.ARRAY_BONES] = bones; arr[Mesh.ARRAY_WEIGHTS] = w
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var mat := StandardMaterial3D.new(); mat.albedo_color = Color(0.45, 0.3, 0.2); am.surface_set_material(0, mat)
	var smi := MeshInstance3D.new(); smi.name = "Body"; smi.mesh = am
	sk.add_child(smi); smi.owner = r2
	var skin := Skin.new(); skin.add_bind(0, Transform3D.IDENTITY); smi.skin = skin; smi.skeleton = NodePath("..")
	var d := GLTFDocument.new(); var st := GLTFState.new()
	d.append_from_scene(r2, st)
	d.write_to_filesystem(st, OS.get_cmdline_user_args()[0])
	quit()
"""


def tex(root, folder, base, var, stripes=None):
    d = root / "assets" / "textures" / folder
    d.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (256, 256))
    px = img.load()
    for x in range(256):
        for y in range(256):
            v = random.randint(-var, var)
            if stripes == "h" and y % 32 < 2:
                v -= 45
            if stripes == "v" and x % 6 < 2:
                v -= 25
            px[x, y] = tuple(max(0, min(255, c + v)) for c in base)
    img.filter(ImageFilter.GaussianBlur(0.8)).save(d / f"{folder}_Color.png")
    return f"assets/textures/{folder}/{folder}_Color.png"


def build(root: Path, dressed: bool) -> Path:
    random.seed(1)
    texs = {"Plaster001": ("plaster", (226, 220, 205), 14, None), "WoodFloor041": ("wood floor", (150, 105, 62), 18, "h"),
            "Planks023": ("wood planks", (120, 82, 50), 20, "h"), "Thatch002": ("thatch", (190, 160, 90), 30, "v"),
            "Grass004": ("grass", (70, 120, 50), 26, None), "Ground054": ("ground", (120, 96, 70), 22, None),
            "Rock030": ("rock", (128, 126, 120), 28, None)}
    files, notes = [], {}
    for f, (q, b, v, st) in texs.items():
        files.append(tex(root, f, b, v, st))
        notes[f] = {"query": q, "why": q}
    godot = root / "godot"
    ensure_viewer(godot, "Колобок")
    s = {"root": str(root), "textures": files, "texture_notes": notes}
    w = 2.4
    objs = [
        {"id": "kolobok", "role": "player", "shape": "sphere", "size": [0.4, 0.4, 0.4], "position": [0, 0.2, 1.5]},
        {"id": "stina_liva", "role": "obstacle", "shape": "box", "size": [0.3, w, 8], "position": [-4, w / 2, 0]},
        {"id": "stina_prava", "role": "obstacle", "shape": "box", "size": [0.3, w, 8], "position": [4, w / 2, 0]},
        {"id": "stina_zadnia", "role": "obstacle", "shape": "box", "size": [8, w, 0.3], "position": [0, w / 2, -4]},
        {"id": "stina_peredn_l", "role": "obstacle", "shape": "box", "size": [3, w, 0.3], "position": [-2.5, w / 2, 4]},
        {"id": "stina_peredn_r", "role": "obstacle", "shape": "box", "size": [3, w, 0.3], "position": [2.5, w / 2, 4]},
        {"id": "pich", "role": "obstacle", "shape": "box", "size": [1.8, 1.6, 1.8], "position": [-2.8, 0.8, -2.8]},
        {"id": "stil", "role": "obstacle", "shape": "box", "size": [1.4, 0.75, 0.8], "position": [2, 0.375, -2]},
        {"id": "lava", "role": "obstacle", "shape": "box", "size": [2, 0.45, 0.4], "position": [2, 0.225, -1.2]},
        {"id": "pryzba", "role": "obstacle", "shape": "box", "size": [8, 0.5, 1.0], "position": [0, 0.25, 4.7]},
        {"id": "tyn_1", "role": "obstacle", "shape": "box", "size": [16, 1.1, 0.12], "position": [0, 0.55, 10]},
        {"id": "vorota", "role": "goal", "shape": "box", "size": [2, 1.6, 0.2], "position": [0, 0.8, 10]},
    ]
    if G:
        mdl = godot / "assets" / "models" / "did"
        mdl.mkdir(parents=True, exist_ok=True)
        gd = root / "giant.gd"
        gd.write_text(GIANT, encoding="utf-8")
        subprocess.run([G, "--headless", "--path", str(godot), "-s", str(gd), "--", str(mdl / "did.glb")],
                       capture_output=True, timeout=120)
        if (mdl / "did.glb").exists():
            objs.append({"id": "did", "role": "npc", "asset": "res://assets/models/did/did.glb", "size": [0.6, 1.7, 0.6],
                         "fit": True, "position": [1, 0.85, -0.5], "dialog": ["Ой!"]})
    ag = A.Agent.__new__(A.Agent)
    lvl = {"title": "Хата", "objects": objs, "floor": ag._texture_ref(s, godot, "WoodFloor041")}
    if dressed:
        print("оздоблення:", dressing.dress_level(ag, s, godot, lvl, objs, "Колобок у хаті діда й баби, двір, село"))
    (godot / "haviton" / "level.json").write_text(json.dumps({"title": "Т", "levels": [lvl]}, ensure_ascii=False),
                                                  encoding="utf-8")
    return godot


def shoot(godot: Path, base: Path) -> list[Path]:
    cmd = [G, "--path", str(godot), "--resolution", "960x540", "res://haviton/game.tscn", "--",
           f"--haviton-shot={base.as_posix()}", "--haviton-level=1"]
    if sys.platform.startswith("linux"):
        cmd = ["xvfb-run", "-a", "-s", "-screen 0 1280x720x24"] + cmd
    subprocess.run(cmd, capture_output=True, timeout=240)
    return [p for p in (Path(str(base) + "_hero.png"), Path(str(base) + "_top.png")) if p.exists()]


if __name__ == "__main__":
    if not G:
        print("БЕНЧ: немає Godot — пропускаю")
        sys.exit(0)
    names = {False: ("46_selo_do_geroi.png", "47_selo_do_zgory.png"), True: ("48_selo_pislia_geroi.png",
                                                                          "49_selo_pislia_zgory.png")}
    got = 0
    for dressed in (False, True):
        with tempfile.TemporaryDirectory() as d:
            shots = shoot(build(Path(d), dressed), Path(d) / "shot")
            for src, name in zip(shots, names[dressed]):
                shutil.copy(src, OUT / name)
                got += 1
    print(f"БЕНЧ села: знімків {got} з 4")
