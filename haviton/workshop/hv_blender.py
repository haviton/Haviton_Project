"""Майстерня Haviton — бібліотека, якою агент керує Blender: з неї він збирає моделі світу в стилі гри.

Агент пише короткий скрипт («стіни такі, дах такий, вікна тут»), а все складне — матеріали в палітрі гри,
фаски, низькополігональний вигляд, експорт у формат гри (.glb) і знімки з трьох боків — робить ця бібліотека.
Запуск: blender -b --factory-startup --python <скрипт агента>   (скрипт робить: from hv_blender import *)

Координати: метри, Z — угору, земля на z = 0 (у грі Godot сам переверне на Y-угору).
"""
from __future__ import annotations

import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Vector

# Палітра стилю «казкове українське село» — агент бере кольори звідси, тож усі моделі пасують одна до одної.
PALETTE = {
    "побілка": (0.93, 0.91, 0.84), "глина": (0.72, 0.52, 0.36), "охра": (0.80, 0.60, 0.30),
    "солома": (0.80, 0.66, 0.38), "солома_темна": (0.62, 0.48, 0.26),
    "дерево": (0.52, 0.35, 0.20), "дерево_темне": (0.34, 0.22, 0.13), "дерево_світле": (0.68, 0.50, 0.32),
    "лоза": (0.50, 0.38, 0.24), "камінь": (0.56, 0.55, 0.52), "камінь_темний": (0.40, 0.40, 0.39),
    "синій": (0.22, 0.38, 0.72), "червоний": (0.78, 0.16, 0.14), "зелений": (0.30, 0.55, 0.25),
    "листя": (0.28, 0.52, 0.22), "листя_темне": (0.18, 0.38, 0.17), "скло": (0.18, 0.26, 0.38),
    "залізо": (0.25, 0.25, 0.27), "вода": (0.25, 0.45, 0.60), "білий": (0.95, 0.95, 0.93),
}
_rng = random.Random(1)
_made: list = []


def reset(seed: int = 1) -> None:
    """Порожня сцена: агент починає кожну модель з чистого аркуша."""
    global _rng
    _rng = random.Random(seed)
    _made.clear()
    _mats.clear()
    _living.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)


def color(name_or_rgb, jitter: float = 0.0) -> tuple:
    c = PALETTE.get(name_or_rgb, (0.8, 0.8, 0.8)) if isinstance(name_or_rgb, str) else tuple(name_or_rgb)
    if jitter:
        k = 1.0 + _rng.uniform(-jitter, jitter)
        c = tuple(max(0.0, min(1.0, v * k)) for v in c)
    return c


_mats: dict = {}


def material(name_or_rgb, jitter: float = 0.0, rough: float = 0.85, metal: float = 0.0):
    """Матеріал з палітри (за назвою) з легким розкидом відтінку — щоб дошки й камені не були однакові."""
    rgb = color(name_or_rgb, jitter)
    key = (tuple(round(v, 3) for v in rgb), rough, metal)
    if key in _mats and _mats[key].name in bpy.data.materials:
        return _mats[key]
    m = bpy.data.materials.new(f"hv_{len(_mats)}")
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    _mats[key] = m
    return m


def _obj(name, mesh, loc, rot, mat, bevel):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = Euler(tuple(math.radians(a) for a in rot))
    if mat is not None:
        ob.data.materials.append(mat if not isinstance(mat, (str, tuple)) else material(mat))
    if bevel:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 1
        mod.limit_method = "ANGLE"
    for p in ob.data.polygons:
        p.use_smooth = False
    _made.append(ob)
    return ob


def _from_bm(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def box(name, size, loc, mat="дерево", rot=(0, 0, 0), bevel=0.0):
    """Брусок size=(x, y, z) з центром у loc."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    return _obj(name, _from_bm(bm, name), loc, rot, mat, bevel)


def cyl(name, radius, height, loc, mat="дерево", verts=10, rot=(0, 0, 0), radius_top=None, bevel=0.0):
    """Циліндр (або зрізаний конус, якщо radius_top) з центром у loc, вісь — Z."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=radius,
                          radius2=radius if radius_top is None else radius_top, depth=height)
    return _obj(name, _from_bm(bm, name), loc, rot, mat, bevel)


def blob(name, radius, loc, mat="листя", scale=(1, 1, 1), detail=1, wobble=0.12):
    """Кругляк (крона, камінь, кущ): ікосфера з легкою нерівністю — низькополігональна, «рукотворна»."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=radius)
    for v in bm.verts:
        v.co *= 1.0 + _rng.uniform(-wobble, wobble)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    return _obj(name, _from_bm(bm, name), loc, (0, 0, 0), mat, 0.0)


def rod(name, a, b, radius, mat="лоза", verts=6):
    """Палиця від точки a до точки b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    ob = cyl(name, radius, d.length, (a + b) / 2, mat, verts)
    ob.rotation_euler = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_euler()
    return ob


def hip_roof(name, width, depth, height, loc, mat="солома", overhang=0.35, ridge=0.45, thickness=0.18):
    """Чотирисхилий дах (як у мазанки): основа width×depth (+звис), гребінь — частка ridge від ширини."""
    w, d = width / 2 + overhang, depth / 2 + overhang
    r = max(0.0, width * ridge / 2)
    bm = bmesh.new()
    outer = [bm.verts.new(p) for p in ((-w, -d, 0), (w, -d, 0), (w, d, 0), (-w, d, 0))]
    top = [bm.verts.new((-r, 0, height)), bm.verts.new((r, 0, height))]
    low = [bm.verts.new((x, y, -thickness)) for x, y, _ in ((-w, -d, 0), (w, -d, 0), (w, d, 0), (-w, d, 0))]
    f = bm.faces.new
    f((outer[0], outer[1], top[1], top[0]))          # схили
    f((outer[2], outer[3], top[0], top[1]))
    f((outer[1], outer[2], top[1]))
    f((outer[3], outer[0], top[0]))
    for i in range(4):                               # товщина стріхи по краю
        j = (i + 1) % 4
        f((low[i], low[j], outer[j], outer[i]))
    f((low[3], low[2], low[1], low[0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, _from_bm(bm, name), loc, (0, 0, 0), mat, 0.0)


def gable_roof(name, width, depth, height, loc, mat="дерево", overhang=0.15, thickness=0.08):
    """Двосхилий дашок (колодязь, хлів): гребінь уздовж осі X."""
    w, d = width / 2 + overhang, depth / 2 + overhang
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in ((-w, -d, 0), (w, -d, 0), (w, 0, height), (-w, 0, height), (w, d, 0), (-w, d, 0))]
    lo = [bm.verts.new((x, y, z - thickness)) for x, y, z in
          ((-w, -d, 0), (w, -d, 0), (w, 0, height), (-w, 0, height), (w, d, 0), (-w, d, 0))]
    f = bm.faces.new
    f((v[0], v[1], v[2], v[3]))
    f((v[3], v[2], v[4], v[5]))
    f((lo[3], lo[2], lo[1], lo[0]))
    f((lo[5], lo[4], lo[2], lo[3]))
    for a, b in ((0, 1), (1, 2), (2, 4), (4, 5), (5, 3), (3, 0)):
        f((v[a], v[b], lo[b], lo[a]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, _from_bm(bm, name), loc, (0, 0, 0), mat, 0.0)


def tree(name, loc, height=4.0, kind="листяне"):
    """Низькополігональне дерево: стовбур і 3–4 крони (або ялинка ярусами)."""
    x, y, z = loc
    cyl(f"{name}_trunk", height * 0.06, height * 0.5, (x, y, z + height * 0.25), material("дерево_темне", 0.1), 7)
    if kind == "ялинка":
        for i in range(4):
            h = height * (0.35 - i * 0.05)
            cyl(f"{name}_tier{i}", height * (0.28 - i * 0.055), h, (x, y, z + height * (0.38 + i * 0.17)),
                material("листя_темне", 0.12), 8, radius_top=0.02)
        return
    for i in range(4):
        r = height * _rng.uniform(0.17, 0.24)
        off = (_rng.uniform(-0.2, 0.2) * height, _rng.uniform(-0.2, 0.2) * height)
        blob(f"{name}_crown{i}", r, (x + off[0], y + off[1], z + height * _rng.uniform(0.62, 0.82)),
             material("листя", 0.15), detail=1)


def place(path: str, loc, rot_z: float = 0.0, scale: float = 1.0):
    """Поставити готову модель (.glb з Майстерні чи бібліотеки) у світ — уся модель цілком, а не по частинах."""
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    holder = bpy.data.objects.new(os.path.basename(path), None)
    bpy.context.scene.collection.objects.link(holder)
    for ob in set(bpy.context.scene.objects) - before - {holder}:
        if ob.parent is None:
            ob.parent = holder
    holder.location = loc
    holder.rotation_euler[2] = math.radians(rot_z)
    holder.scale = (scale, scale, scale)
    return holder


def mirror_x(objs) -> None:
    """Дзеркальна копія частин (вікна, віконниці) — агентові не треба писати двічі."""
    for ob in list(objs):
        c = ob.copy()
        c.data = ob.data.copy()
        c.location.x = -ob.location.x
        for a, b in (("_l", "_r"), ("_fl", "_fr"), ("_bl", "_br")):     # ліва рука → права рука (для скелета)
            if a in ob.name:
                c.name = ob.name.replace(a, b, 1)
                break
        bpy.context.scene.collection.objects.link(c)
        _made.append(c)


# ------------------------------------------------------------------ живі моделі: скелет і рухи
# Агент називає частини з префіксами — бібліотека сама ставить кістки, «пришиває» частини й робить рухи:
#   людина:     head…, arm_l…, arm_r…, leg_l…, leg_r…  (усе інше — тулуб)
#   чотирилапі: head…, tail…, leg_fl…, leg_fr…, leg_bl…, leg_br…
# Анімації з назвами idle / walk / run / jump / attack — гра сама вмикає їх, коли персонаж стоїть, іде, біжить…
HUMAN_PARTS = ("head", "arm_l", "arm_r", "leg_l", "leg_r")
BEAST_PARTS = ("head", "tail", "leg_fl", "leg_fr", "leg_bl", "leg_br")
BIRD_PARTS = ("head", "tail", "wing_l", "wing_r", "leg_l", "leg_r")
PARTS = {"human": HUMAN_PARTS, "beast": BEAST_PARTS, "bird": BIRD_PARTS, "roll": (), "hop": ()}
_living: dict = {}


def _part_of(name: str, parts) -> str:
    low = name.lower()
    for p in sorted(parts, key=len, reverse=True):
        if low.startswith(p):
            return p
    return "body"


def _box_of(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in objs:
        ev = ob.evaluated_get(dg)
        pts += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def living(kind: str = "людина") -> None:
    """Позначка: модель жива — finish() додасть скелет і рухи. Види: людина, чотирилапе, птах,
    котиться (Колобок, м'ячик), стрибає (без рук і ніг: ожила піч, лялька, грибок)."""
    k = kind.lower()
    _living["kind"] = ("beast" if k.startswith(("чотири", "звір", "тварин", "beast", "quad")) else
                       "bird" if k.startswith(("птах", "bird")) else
                       "roll" if k.startswith(("котит", "roll")) else
                       "hop" if k.startswith(("стриба", "інше", "hop", "без")) else "human")


def _rig(name: str) -> None:
    kind = _living.get("kind", "human")
    parts = PARTS.get(kind, HUMAN_PARTS)
    meshes = [ob for ob in bpy.context.scene.objects if ob.type == "MESH" and not ob.name.startswith("hv_")]
    if not meshes:
        return
    # фаски — застосувати, щоб частини стали звичайними сітками
    bpy.ops.object.select_all(action="DESELECT")
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.convert(target="MESH")
    groups: dict = {}
    for ob in meshes:
        groups.setdefault(_part_of(ob.name, parts), []).append(ob)
    lo, hi = _box_of(meshes)
    height = hi.z - lo.z
    piv = {}
    for part, obs in groups.items():
        a, b = _box_of(obs)
        cx, cy = (a.x + b.x) / 2, (a.y + b.y) / 2
        if part.startswith(("wing",)):
            inner = a.x if abs(a.x) < abs(b.x) else b.x                         # крило від плеча назовні
            outer = b.x if inner == a.x else a.x
            piv[part] = (Vector((inner, cy, (a.z + b.z) / 2)), Vector((outer, cy, (a.z + b.z) / 2)))
        elif part.startswith(("leg", "arm")):
            piv[part] = (Vector((cx, cy, b.z)), Vector((cx, cy, a.z)))          # плече/стегно → кисть/стопа
        elif part == "head":
            piv[part] = (Vector((cx, cy, a.z)), Vector((cx, cy, b.z)))          # шия → маківка
        elif part == "tail":
            near, far = (a.y, b.y) if abs(a.y) < abs(b.y) else (b.y, a.y)      # корінь хвоста — ближче до тулуба
            piv[part] = (Vector((cx, near, (a.z + b.z) / 2)), Vector((cx, far, (a.z + b.z) / 2)))
    arm_data = bpy.data.armatures.new(f"{name}_skeleton")
    arm = bpy.data.objects.new(f"{name}_skeleton", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    root = eb.new("body")
    hip = lo.z + height * {"human": 0.45, "roll": 0.5, "hop": 0.0}.get(kind, 0.5)
    root.head = Vector((0, 0, hip))
    root.tail = Vector((0, 0, hip + height * 0.25))
    for part, (h, t) in piv.items():
        if (t - h).length < 0.01:
            t = h + Vector((0, 0, -0.1))
        b = eb.new(part)
        b.head, b.tail = h, t
        b.roll = 0.0
        b.parent = root
    bpy.ops.object.mode_set(mode="OBJECT")
    # кожна частина цілком належить своїй кістці (жорстке «пришивання» — як у іграшки на шарнірах)
    for part, obs in groups.items():
        bone = part if part in piv else "body"
        for ob in obs:
            vg = ob.vertex_groups.new(name=bone)
            vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = name
    mod = body.modifiers.new("skeleton", "ARMATURE")
    mod.object = arm
    body.parent = arm
    _animate(arm, kind, height)


def _key(arm, frame, rots: dict, lift: float = 0.0, squash: float = 1.0):
    for bone, (rx, ry, rz) in rots.items():
        pb = arm.pose.bones.get(bone)
        if pb is None:
            continue
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)))
        pb.keyframe_insert("rotation_euler", frame=frame)
    pb = arm.pose.bones.get("body")
    if pb is not None:
        pb.location = Vector((0, lift, 0))          # Y кістки тулуба дивиться вгору
        pb.keyframe_insert("location", frame=frame)
        pb.scale = Vector((1 / squash ** 0.5, squash, 1 / squash ** 0.5))   # сплющити/витягнути (Y — угору)
        pb.keyframe_insert("scale", frame=frame)


def _clip(arm, name, frames: list, linear: bool = False) -> None:
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = act
    for fr in frames:
        _key(arm, fr[0], fr[1], fr[2], fr[3] if len(fr) > 3 else 1.0)
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR" if linear else "BEZIER"
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, int(frames[0][0]), act)
    arm.animation_data.action = None


def _animate(arm, kind: str, height: float) -> None:
    """Рухи: idle (дихає), walk (кроки), run (біг), jump (стрибок), attack (замах рукою)."""
    z = {b.name: (0, 0, 0) for b in arm.pose.bones}
    b = 0.012 * height
    if kind == "human":
        def pose(leg, arm_sw, head=0, arm_up=0, lift=0.0):
            return {**z, "leg_l": (leg, 0, 0), "leg_r": (-leg, 0, 0), "arm_l": (-arm_sw - arm_up, 0, 0),
                    "arm_r": (arm_sw - arm_up, 0, 0), "head": (head, 0, 0)}, lift
        _clip(arm, "idle", [(1, *pose(0, 3, -2, 0, 0)), (20, *pose(0, -3, 2, 0, b)), (40, *pose(0, 3, -2, 0, 0))])
        _clip(arm, "walk", [(1, *pose(28, 22)), (9, *pose(0, 0, 0, 0, b * 2)), (17, *pose(-28, -22)),
                            (25, *pose(0, 0, 0, 0, b * 2)), (33, *pose(28, 22))])
        _clip(arm, "run", [(1, *pose(48, 40, 6)), (6, *pose(0, 0, 6, 0, b * 4)), (11, *pose(-48, -40, 6)),
                           (16, *pose(0, 0, 6, 0, b * 4)), (21, *pose(48, 40, 6))])
        _clip(arm, "jump", [(1, *pose(-20, 0, 0, 0)), (6, *pose(25, 0, 0, 150, b * 3)), (14, *pose(10, 0, 0, 120))])
        atk = {**z, "arm_r": (-120, 0, 0)}
        _clip(arm, "attack", [(1, z, 0.0), (5, atk, 0.0), (9, {**z, "arm_r": (40, 0, 0)}, 0.0), (14, z, 0.0)])
    elif kind == "bird":
        def bird(leg=0, flap=0, head=0, tail=0, lift=0.0):
            return {**z, "leg_l": (leg, 0, 0), "leg_r": (-leg, 0, 0), "wing_l": (0, flap, 0),
                    "wing_r": (0, -flap, 0), "head": (head, 0, 0), "tail": (tail, 0, 0)}, lift
        _clip(arm, "idle", [(1, *bird(0, 0, -6, 4)), (14, *bird(0, 5, 10, -4, b)), (28, *bird(0, 0, -6, 4))])
        _clip(arm, "walk", [(1, *bird(30, 5, 10)), (7, *bird(0, 0, -10, 0, b * 2)), (13, *bird(-30, 5, 10)),
                            (19, *bird(0, 0, -10, 0, b * 2)), (25, *bird(30, 5, 10))])
        _clip(arm, "run", [(1, *bird(40, 50, 5)), (4, *bird(0, -30, 5, 0, b * 6)), (7, *bird(-40, 50, 5)),
                           (10, *bird(0, -30, 5, 0, b * 6)), (13, *bird(40, 50, 5))])
        _clip(arm, "jump", [(1, *bird(0, 60)), (4, *bird(0, -40, 0, 0, b * 4)), (7, *bird(0, 60, 0, 0, b * 6)),
                            (10, *bird(0, -40))])
        _clip(arm, "attack", [(1, *bird()), (4, *bird(0, 20, 45)), (8, *bird(0, 0, -10)), (12, *bird())])
    elif kind == "roll":
        def roll(turn=0.0, lift=0.0, sq=1.0):
            return {**z, "body": (turn, 0, 0)}, lift, sq
        _clip(arm, "idle", [(1, *roll(0, 0, 1.0)), (15, *roll(-4, b, 0.94)), (30, *roll(0, 0, 1.0))])
        _clip(arm, "walk", [(1, *roll(0)), (9, *roll(-90, b)), (17, *roll(-180)), (25, *roll(-270, b)),
                            (33, *roll(-360))], linear=True)
        _clip(arm, "run", [(1, *roll(0)), (5, *roll(-90, b * 2)), (9, *roll(-180)), (13, *roll(-270, b * 2)),
                           (17, *roll(-360))], linear=True)
        _clip(arm, "jump", [(1, *roll(0, 0, 0.8)), (5, *roll(-30, b * 6, 1.15)), (12, *roll(0, 0, 1.0))])
        _clip(arm, "attack", [(1, *roll()), (5, *roll(-25, 0, 0.85)), (9, *roll(15, 0, 1.1)), (13, *roll())])
    elif kind == "hop":
        def hop(lean=0.0, lift=0.0, sq=1.0, sway=0.0):
            return {**z, "body": (lean, 0, sway)}, lift, sq
        _clip(arm, "idle", [(1, *hop(0, 0, 1.0, -3)), (18, *hop(0, 0, 0.95, 3)), (36, *hop(0, 0, 1.0, -3))])
        _clip(arm, "walk", [(1, *hop(-6, 0, 0.85)), (6, *hop(-8, b * 8, 1.1)), (12, *hop(-6, 0, 0.85)),
                            (17, *hop(-8, b * 8, 1.1)), (23, *hop(-6, 0, 0.85))])
        _clip(arm, "run", [(1, *hop(-12, 0, 0.8)), (4, *hop(-14, b * 12, 1.15)), (8, *hop(-12, 0, 0.8))])
        _clip(arm, "jump", [(1, *hop(0, 0, 0.7)), (5, *hop(0, b * 14, 1.25)), (12, *hop(0, 0, 1.0))])
        _clip(arm, "attack", [(1, *hop()), (5, *hop(-25, 0, 0.9)), (9, *hop(15, 0, 1.1)), (13, *hop())])
    else:
        def gait(a, tail=0, head=0, lift=0.0):
            return {**z, "leg_fl": (a, 0, 0), "leg_br": (a, 0, 0), "leg_fr": (-a, 0, 0), "leg_bl": (-a, 0, 0),
                    "tail": (0, 0, tail), "head": (head, 0, 0)}, lift
        _clip(arm, "idle", [(1, *gait(0, 8, -3)), (20, *gait(0, -8, 3, b)), (40, *gait(0, 8, -3))])
        _clip(arm, "walk", [(1, *gait(25, 12)), (9, *gait(0, 0, 0, b * 2)), (17, *gait(-25, -12)),
                            (25, *gait(0, 0, 0, b * 2)), (33, *gait(25, 12))])
        _clip(arm, "run", [(1, *gait(45, 20, 5)), (5, *gait(0, 0, 5, b * 5)), (9, *gait(-45, -20, 5)),
                           (13, *gait(0, 0, 5, b * 5)), (17, *gait(45, 20, 5))])
        _clip(arm, "jump", [(1, *gait(-15)), (6, *gait(35, 25, -10, b * 4)), (14, *gait(10))])
        _clip(arm, "attack", [(1, *gait(0)), (5, *gait(-20, 0, -25)), (9, *gait(10, 0, 15)), (14, *gait(0))])


def _bounds():
    pts = []
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH":
            ev = ob.evaluated_get(dg)
            pts += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def _setup_render(res):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(os.environ.get("HV_SAMPLES", "24"))
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"     # кольори як у грі (без «кіношного» вицвітання)
    world = bpy.data.worlds.new("hv_world") if not sc.world else sc.world
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.72, 0.82, 0.95, 1.0)
    bg.inputs[1].default_value = 0.9
    sun_data = bpy.data.lights.new("hv_sun", "SUN")
    sun_data.energy = 3.2
    sun_data.angle = math.radians(8)
    sun = bpy.data.objects.new("hv_sun", sun_data)
    sun.rotation_euler = Euler((math.radians(50), math.radians(10), math.radians(35)))
    sc.collection.objects.link(sun)
    return sun


VIEWS = (("front", (0.9, -1.4, 0.75)), ("side", (1.6, 0.25, 0.45)), ("top", (0.25, -0.5, 1.6)))


def render_views(prefix: str, res=None, ground: bool = True, views=VIEWS) -> list[str]:
    """Знімки з трьох боків (спереду-збоку, збоку, згори) — їх бачить і агент, і розробник."""
    if res is None:
        w, _, h = os.environ.get("HV_RES", "640x480").partition("x")
        res = (int(w), int(h))
    lo, hi = _bounds()
    center = (lo + hi) / 2
    size = max((hi - lo).length, 0.5)
    extra = []
    if ground:
        g = box("hv_ground", (size * 4, size * 4, 0.02), (center.x, center.y, lo.z - 0.011), material((0.45, 0.6, 0.32)))
        extra.append(g)
    sun = _setup_render(res)
    cam_data = bpy.data.cameras.new("hv_cam")
    cam_data.lens = 40
    cam = bpy.data.objects.new("hv_cam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    out = []
    for tag, direction in views:
        dvec = Vector(direction).normalized()
        cam.location = center + dvec * size * 1.35
        cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
        path = f"{prefix}_{tag}.png"
        bpy.context.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        out.append(path)
    for ob in extra + [cam, sun]:
        bpy.data.objects.remove(ob, do_unlink=True)
    return out


def _render_step(prefix: str) -> str:
    """Живу модель показуємо ще й у кроці: видно, що ноги й руки справді рухаються."""
    arm = next((ob for ob in bpy.context.scene.objects if ob.type == "ARMATURE"), None)
    act = bpy.data.actions.get("walk")
    if arm is None or act is None:
        return ""
    for tr in arm.animation_data.nla_tracks:
        tr.mute = True
    arm.animation_data.action = act
    bpy.context.scene.frame_set(1)
    path = render_views(prefix + "_step", views=(("walk", (0.25, -1.6, 0.45)),))[0]
    arm.animation_data.action = None
    for tr in arm.animation_data.nla_tracks:
        tr.mute = False
    return path


def export_glb(path: str) -> str:
    """Модель у формат гри: модифікатори (фаски) застосовано, лише сітки (і скелет живої), без камер і світла."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    alive = any(ob.type == "ARMATURE" for ob in bpy.context.scene.objects)
    for ob in bpy.context.scene.objects:
        if ob.type in ("MESH", "ARMATURE") and not ob.name.startswith("hv_"):
            ob.select_set(True)
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_yup=True)
    if alive:
        kw.update(export_apply=False, export_animations=True, export_animation_mode="NLA_TRACKS",
                  export_skins=True, export_force_sampling=True)
    else:
        kw.update(export_apply=True, export_animations=False)
    bpy.ops.export_scene.gltf(**kw)
    return path


def finish(name: str, out_dir: str, views: bool = True) -> dict:
    """Кінець скрипту агента: .glb + знімки + коротка довідка (розмір, кількість трикутників)."""
    if _living:
        _rig(name)                                   # жива модель — скелет і рухи перед експортом
    glb = export_glb(os.path.join(out_dir, f"{name}.glb"))
    lo, hi = _bounds()
    tris = sum(len(p.vertices) - 2 for ob in bpy.context.scene.objects if ob.type == "MESH" for p in ob.data.polygons)
    shots = render_views(os.path.join(out_dir, name)) if views else []
    if views and _living:
        step = _render_step(os.path.join(out_dir, name))
        if step:
            shots.append(step)
    info = {"name": name, "glb": glb, "size_m": [round(v, 2) for v in (hi - lo)], "triangles": tris, "shots": shots}
    print("HV_WORKSHOP", info)
    return info
