# Скрипт агента: «хата-мазанка, побілена, солом'яний чотирисхилий дах, сині віконниці, призьба, комин».
import os
import sys

sys.path.insert(0, os.environ["HV_LIB"])
from hv_blender import *  # noqa: E402,F403

reset(seed=7)
W, D, H = 6.0, 4.4, 2.5
box("plinth", (W + 0.2, D + 0.2, 0.35), (0, 0, 0.175), material("охра", 0.03), bevel=0.04)       # підмурок
box("walls", (W, D, H), (0, 0, H / 2), material("побілка", 0.02), bevel=0.08)
box("pryzba", (W - 0.6, 0.55, 0.42), (0, -D / 2 - 0.28, 0.21), material("глина", 0.05), bevel=0.06)  # призьба
hip_roof("roof", W, D, 2.6, (0, 0, H), material("солома", 0.03), overhang=0.6, ridge=0.3, thickness=0.35)
hip_roof("roof_cap", W * 0.32, D * 0.08, 0.35, (0, 0, H + 2.45), material("солома_темна", 0.03), overhang=0.25,
         ridge=0.6, thickness=0.1)                              # гребінь з темнішої соломи
for i in range(4):                                              # підв'язані пучки по краю стріхи
    box(f"eave_band{i}", (W + 1.25 - i * 0.02, 0.08, 0.06), (0, -D / 2 - 0.62 + i * 0.001, H - 0.05 - i * 0.07),
        material("солома_темна", 0.05))
box("chimney", (0.45, 0.45, 1.6), (1.3, 0.6, H + 1.9), material("глина", 0.03), bevel=0.04)
box("chimney_cap", (0.6, 0.6, 0.1), (1.3, 0.6, H + 2.72), material("побілка"), bevel=0.02)
# двері посередині фасаду
box("door", (0.95, 0.1, 1.85), (0, -D / 2 - 0.04, 0.35 + 0.93), material("дерево_темне", 0.05), bevel=0.02)
box("door_frame", (1.15, 0.08, 2.05), (0, -D / 2 - 0.01, 0.35 + 1.0), material("синій"), bevel=0.02)
box("door_handle", (0.06, 0.06, 0.06), (0.32, -D / 2 - 0.12, 1.3), material("залізо"))
# вікна з віконницями (ліве — дзеркалиться праворуч)
win = []
x, z = 1.9, 1.45
win.append(box("win_frame", (0.95, 0.08, 0.95), (x, -D / 2 - 0.02, z), material("білий"), bevel=0.02))
win.append(box("win_glass", (0.75, 0.06, 0.75), (x, -D / 2 - 0.05, z), material("скло")))
win.append(box("win_cross_v", (0.06, 0.04, 0.75), (x, -D / 2 - 0.08, z), material("білий")))
win.append(box("win_cross_h", (0.75, 0.04, 0.06), (x, -D / 2 - 0.08, z), material("білий")))
win.append(box("shutter_l", (0.42, 0.06, 0.95), (x - 0.72, -D / 2 - 0.05, z), material("синій", 0.03), bevel=0.02))
win.append(box("shutter_r", (0.42, 0.06, 0.95), (x + 0.72, -D / 2 - 0.05, z), material("синій", 0.03), bevel=0.02))
win.append(box("sill", (1.1, 0.18, 0.06), (x, -D / 2 - 0.08, z - 0.52), material("дерево"), bevel=0.01))
mirror_x(win)
# вікно збоку
box("side_glass", (0.06, 0.7, 0.7), (W / 2 + 0.03, 0.4, 1.45), material("скло"))
box("side_frame", (0.05, 0.9, 0.9), (W / 2 + 0.01, 0.4, 1.45), material("білий"))
# синя смуга внизу стін — як на справжніх мазанках
box("stripe", (W + 0.02, D + 0.02, 0.12), (0, 0, 0.42), material("синій", 0.02))
finish("mazanka", os.environ["HV_OUT"])
