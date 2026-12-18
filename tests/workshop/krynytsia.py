# Скрипт агента: «криниця з каменю, дерев'яний дашок, корба з відром».
import math
import os
import sys

sys.path.insert(0, os.environ["HV_LIB"])
from hv_blender import *  # noqa: E402,F403

reset(seed=3)
R = 0.75
for layer in range(3):                                          # кам'яний зруб — три ряди кругляків
    n = 13
    for i in range(n):
        a = 2 * math.pi * (i + 0.5 * (layer % 2)) / n
        blob(f"stone{layer}_{i}", 0.2, (R * math.cos(a), R * math.sin(a), 0.16 + layer * 0.26),
             material("камінь" if (i + layer) % 3 else "камінь_темний", 0.08), scale=(1.15, 0.9, 0.75), wobble=0.15)
cyl("water", R - 0.15, 0.05, (0, 0, 0.45), material("вода"), 14)
for side in (-1, 1):                                            # стовпи
    box(f"post{side}", (0.14, 0.14, 2.0), (side * (R + 0.1), 0, 1.0), material("дерево", 0.06), bevel=0.02)
cyl("axle", 0.07, 2 * R + 0.5, (0, 0, 1.45), material("дерево_світле"), 8, rot=(0, 90, 0))
rod("crank1", (R + 0.25, 0, 1.45), (R + 0.25, 0, 1.15), 0.025, material("залізо"))
rod("crank2", (R + 0.25, 0, 1.15), (R + 0.45, 0, 1.15), 0.025, material("залізо"))
rod("rope", (0, 0, 1.42), (0, 0, 0.95), 0.012, material("солома_темна"))
cyl("bucket", 0.14, 0.24, (0, 0, 0.82), material("дерево", 0.05), 10, radius_top=0.17)
cyl("bucket_band", 0.165, 0.03, (0, 0, 0.9), material("залізо"), 10)
gable_roof("roof", 2 * R + 0.5, 1.1, 0.55, (0, 0, 2.0), material("дерево_темне", 0.04), overhang=0.12)
finish("krynytsia", os.environ["HV_OUT"])
