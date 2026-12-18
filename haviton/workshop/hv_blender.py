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
        bpy.context.scene.collection.objects.link(c)
        _made.append(c)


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


def render_views(prefix: str, res=None, ground: bool = True) -> list[str]:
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
    for tag, direction in (("front", (0.9, -1.4, 0.75)), ("side", (1.6, 0.25, 0.45)), ("top", (0.25, -0.5, 1.6))):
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


def export_glb(path: str) -> str:
    """Модель у формат гри: модифікатори (фаски) застосовано, лише сітки, без камер і світла."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH" and not ob.name.startswith("hv_"):
            ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True)
    return path


def finish(name: str, out_dir: str, views: bool = True) -> dict:
    """Кінець скрипту агента: .glb + знімки + коротка довідка (розмір, кількість трикутників)."""
    glb = export_glb(os.path.join(out_dir, f"{name}.glb"))
    lo, hi = _bounds()
    tris = sum(len(p.vertices) - 2 for ob in bpy.context.scene.objects if ob.type == "MESH" for p in ob.data.polygons)
    shots = render_views(os.path.join(out_dir, name)) if views else []
    info = {"name": name, "glb": glb, "size_m": [round(v, 2) for v in (hi - lo)], "triangles": tris, "shots": shots}
    print("HV_WORKSHOP", info)
    return info
