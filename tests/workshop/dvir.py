# Скрипт агента: «двір Шапочки» — Blender складає світ: хата, криниця, тин навколо, дерева, кущі, соняшники.
import math
import os
import sys

sys.path.insert(0, os.environ["HV_LIB"])
from hv_blender import *  # noqa: E402,F403
import bpy  # noqa: E402

out = os.environ["HV_OUT"]
reset(seed=11)


def place(path, loc, rot_z=0.0):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    for ob in set(bpy.context.scene.objects) - before:
        if ob.parent is None:
            ob.location = loc
            ob.rotation_euler[2] = math.radians(rot_z)


place(f"{out}/mazanka.glb", (0, 2.5, 0))
place(f"{out}/krynytsia.glb", (-5.5, -3.0, 0))
for i in range(4):                                              # тин уздовж двору
    place(f"{out}/tyn.glb", (-6 + i * 4, -7.5, 0))
for i in range(3):
    place(f"{out}/tyn.glb", (-8.0, -5.5 + i * 4, 0), 90)
box("path", (1.6, 8.5, 0.03), (0, -3.2, 0.015), material("глина", 0.05))   # стежка до воріт
tree("apple", (5.5, -2.0, 0), 4.2)
tree("pear", (-5.0, 5.5, 0), 4.8)
tree("pine", (7.5, 6.0, 0), 6.0, "ялинка")
for i in range(9):                                              # кущі й соняшники біля хати
    x = -2.8 + i * 0.7
    blob(f"bush{i}", 0.35, (x, -0.25, 0.25), material("листя", 0.15), scale=(1.2, 1, 0.8))
for i in range(5):
    x = 3.6 + i * 0.5
    rod(f"sf_stem{i}", (x, -5.5, 0), (x, -5.5, 1.7 + 0.15 * (i % 2)), 0.03, material("зелений"))
    cyl(f"sf_head{i}", 0.22, 0.06, (x, -5.62, 1.75 + 0.15 * (i % 2)), material("охра"), 12, rot=(80, 0, 0))
    cyl(f"sf_seed{i}", 0.11, 0.07, (x, -5.66, 1.75 + 0.15 * (i % 2)), material("дерево_темне"), 10, rot=(80, 0, 0))
render_views(f"{out}/dvir", res=(960, 600))
