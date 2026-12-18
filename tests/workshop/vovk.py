# Скрипт агента: «сірий вовк з казки» — ЖИВИЙ чотирилапий: скелет і рухи робить бібліотека.
import os
import sys

sys.path.insert(0, os.environ["HV_LIB"])
from hv_blender import *  # noqa: E402,F403

reset(seed=31)
living("чотирилапе")
GREY, DARK, LIGHT = (0.45, 0.46, 0.5), (0.3, 0.3, 0.34), (0.75, 0.74, 0.72)
blob("body", 0.32, (0, 0.05, 0.62), material(GREY, 0.03), scale=(0.8, 1.7, 0.85), wobble=0.06)
blob("chest", 0.2, (0, -0.32, 0.62), material(LIGHT, 0.03), scale=(0.9, 0.8, 1.0), wobble=0.05)
for name, x, y in (("leg_fl", 0.14, -0.35), ("leg_fr", -0.14, -0.35), ("leg_bl", 0.15, 0.4), ("leg_br", -0.15, 0.4)):
    cyl(name, 0.055, 0.5, (x, y, 0.3), material(GREY, 0.03), 8, radius_top=0.07)
    box(f"{name}_paw", (0.1, 0.13, 0.05), (x, y - 0.02, 0.025), material(DARK), bevel=0.015)
blob("head", 0.17, (0, -0.62, 0.86), material(GREY, 0.02), scale=(0.9, 1.1, 0.9), wobble=0.05)
cyl("head_snout", 0.07, 0.22, (0, -0.8, 0.82), material(LIGHT), 8, rot=(90, 0, 0), radius_top=0.05)
blob("head_nose", 0.035, (0, -0.92, 0.84), material(DARK), wobble=0)
for x in (0.08, -0.08):
    cyl(f"head_ear{x}", 0.05, 0.14, (x, -0.58, 1.04), material(DARK), 4, radius_top=0.005)
    blob(f"head_eye{x}", 0.02, (x * 0.8, -0.76, 0.92), material("охра"), wobble=0)
cyl("tail", 0.07, 0.45, (0, 0.62, 0.66), material(GREY, 0.04), 8, rot=(-60, 0, 0), radius_top=0.03)
finish("vovk", os.environ["HV_OUT"])
