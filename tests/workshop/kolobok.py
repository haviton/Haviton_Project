# Скрипт агента: «Колобок — круглий хлібчик з личком» — ЖИВИЙ, котиться.
import os
import sys

sys.path.insert(0, os.environ["HV_LIB"])
from hv_blender import *  # noqa: E402,F403

reset(seed=41)
living("котиться")
blob("bun", 0.22, (0, 0, 0.22), material("охра", 0.03), scale=(1, 1, 0.95), detail=2, wobble=0.04)
blob("crust", 0.18, (0, 0.04, 0.33), material((0.7, 0.45, 0.2)), scale=(1.1, 1.0, 0.5), wobble=0.05)
for x in (0.07, -0.07):
    blob(f"eye{x}", 0.03, (x, -0.2, 0.27), material("білий"), wobble=0)
    blob(f"pupil{x}", 0.015, (x, -0.225, 0.27), material("скло"), wobble=0)
    blob(f"cheek{x}", 0.035, (x * 1.4, -0.19, 0.19), material((0.9, 0.5, 0.4)), scale=(1, 0.5, 0.7), wobble=0)
box("mouth", (0.09, 0.02, 0.02), (0, -0.215, 0.17), material("дерево_темне"), rot=(0, 0, 0))
finish("kolobok", os.environ["HV_OUT"])
