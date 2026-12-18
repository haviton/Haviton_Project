# Скрипт агента: «півень з казки» — ЖИВИЙ птах: крила, лапки, голова, хвіст.
import os
import sys

sys.path.insert(0, os.environ["HV_LIB"])
from hv_blender import *  # noqa: E402,F403

reset(seed=51)
living("птах")
blob("body", 0.16, (0, 0.02, 0.36), material("охра", 0.03), scale=(0.85, 1.25, 0.95), wobble=0.05)
blob("head", 0.08, (0, -0.15, 0.56), material("охра", 0.03), wobble=0.04)
cyl("head_beak", 0.025, 0.07, (0, -0.24, 0.55), material("охра"), 6, rot=(90, 0, 0), radius_top=0.003)
blob("head_comb", 0.045, (0, -0.15, 0.65), material("червоний"), scale=(0.4, 1.2, 0.8), wobble=0.05)
blob("head_wattle", 0.025, (0, -0.21, 0.5), material("червоний"), scale=(0.5, 0.6, 1), wobble=0)
for x in (0.04, -0.04):
    blob(f"head_eye{x}", 0.012, (x, -0.21, 0.58), material("скло"), wobble=0)
blob("wing_l", 0.11, (0.13, 0.04, 0.38), material("червоний", 0.04), scale=(0.35, 1.1, 0.7), wobble=0.05)
blob("wing_r", 0.11, (-0.13, 0.04, 0.38), material("червоний", 0.04), scale=(0.35, 1.1, 0.7), wobble=0.05)
for side, x in (("l", 0.05), ("r", -0.05)):
    cyl(f"leg_{side}", 0.012, 0.22, (x, 0.02, 0.12), material("охра"), 6)
    box(f"leg_{side}_foot", (0.05, 0.08, 0.015), (x, -0.01, 0.008), material("охра"))
for i, (c, ang) in enumerate((("зелений", 20), ("синій", 40), ("дерево_темне", 60))):
    blob(f"tail{i}", 0.08, (0, 0.22 + i * 0.02, 0.5 + i * 0.04), material(c, 0.03), scale=(0.3, 0.7, 1.4), wobble=0.05)
finish("piven", os.environ["HV_OUT"])
