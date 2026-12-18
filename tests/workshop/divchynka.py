# Скрипт агента: «маленька дівчинка в червоному каптурі з кошиком» — ЖИВА: скелет і рухи робить бібліотека.
import os
import sys

sys.path.insert(0, os.environ["HV_LIB"])
from hv_blender import *  # noqa: E402,F403

reset(seed=21)
living("людина")
# ноги (від стегна до землі) з черевиками
for side, x in (("l", 0.08), ("r", -0.08)):
    cyl(f"leg_{side}", 0.045, 0.42, (x, 0, 0.27), material("білий"), 8)
    box(f"leg_{side}_shoe", (0.09, 0.15, 0.07), (x, -0.02, 0.035), material("дерево_темне"), bevel=0.02)
# сукня й фартушок (тулуб)
cyl("dress", 0.25, 0.45, (0, 0, 0.62), material("синій", 0.02), 10, radius_top=0.13)
box("apron", (0.22, 0.03, 0.3), (0, -0.2, 0.6), material("білий"), rot=(-12, 0, 0), bevel=0.01)
cyl("bodice", 0.13, 0.2, (0, 0, 0.94), material("червоний", 0.02), 10)
cyl("cape", 0.2, 0.22, (0, 0.02, 0.96), material("червоний", 0.04), 10, radius_top=0.1)
# руки вздовж тіла; кошик — у правій руці
for side, x in (("l", 0.17), ("r", -0.17)):
    cyl(f"arm_{side}", 0.035, 0.32, (x, 0, 0.86), material("червоний"), 8)
    blob(f"arm_{side}_hand", 0.04, (x, 0, 0.68), material((0.96, 0.8, 0.68)), wobble=0.02)
cyl("arm_r_basket", 0.1, 0.12, (-0.2, -0.04, 0.58), material("солома", 0.04), 10, radius_top=0.12)
rod("arm_r_handle", (-0.29, -0.04, 0.64), (-0.2, -0.04, 0.74), 0.01, material("солома_темна"))
rod("arm_r_handle2", (-0.2, -0.04, 0.74), (-0.11, -0.04, 0.64), 0.01, material("солома_темна"))
blob("arm_r_apple", 0.04, (-0.2, -0.06, 0.66), material("червоний"), wobble=0.02)
# голова з волоссям і каптуром
blob("head", 0.12, (0, 0, 1.17), material((0.96, 0.8, 0.68)), wobble=0.02)
blob("head_hair", 0.125, (0, 0.03, 1.2), material("охра"), scale=(1, 0.9, 0.9), wobble=0.03)
blob("head_hood", 0.15, (0, 0.03, 1.21), material("червоний", 0.02), scale=(1.05, 1.0, 1.0), wobble=0.02)
blob("head_eye_l", 0.015, (0.04, -0.11, 1.18), material("скло"), wobble=0)
blob("head_eye_r", 0.015, (-0.04, -0.11, 1.18), material("скло"), wobble=0)
finish("divchynka", os.environ["HV_OUT"])
