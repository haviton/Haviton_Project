# Скрипт агента: «тин — плетений з лози паркан, 4 метри, кілки, глечики на кілках».
import math
import os
import sys

sys.path.insert(0, os.environ["HV_LIB"])
from hv_blender import *  # noqa: E402,F403

reset(seed=5)
L, H = 4.0, 1.1
posts = [-L / 2 + i * 0.8 for i in range(6)]
for i, x in enumerate(posts):                                    # кілки, трохи нахилені — «рукотворні»
    cyl(f"post{i}", 0.045, H + 0.25, (x, 0, (H + 0.25) / 2), material("дерево_темне", 0.08), 7,
        rot=(0, (i % 3 - 1) * 2.5, 0))
rows = 7
for r in range(rows):                                           # лозини плетуться: то перед кілком, то за ним
    z = 0.18 + r * (H - 0.25) / (rows - 1)
    pts = []
    for k in range(len(posts) * 4 + 1):
        x = -L / 2 + k * (L / (len(posts) * 4))
        phase = (k / 4 + r) * math.pi
        pts.append((x, 0.055 * math.sin(phase), z + 0.015 * math.sin(k * 1.7)))
    for k in range(len(pts) - 1):
        rod(f"wicker{r}_{k}", pts[k], pts[k + 1], 0.028, material("лоза", 0.07), 5)
for i, x in ((0, posts[1]), (1, posts[4])):                     # глечики догори дном на кілках
    cyl(f"jug{i}", 0.11, 0.2, (x, 0, H + 0.3), material("глина", 0.06), 9, radius_top=0.06)
    blob(f"jug{i}_body", 0.13, (x, 0, H + 0.42), material("глина", 0.06), scale=(1, 1, 0.9), wobble=0.03)
finish("tyn", os.environ["HV_OUT"])
