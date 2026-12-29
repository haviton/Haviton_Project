"""Скульптор: ліпить будь-яку річ чи героя за коротким рецептом — корабель, замок, дракона, робота, ракету.

Рецепт — JSON, який для частих речей лежить у recipes.py, а для решти його пише ШІ («яка це фігура, з яких частин»):
{"colors": {"a": "#8a5a2b", …}, "parts": [{"s": "box", "at": [0,1,0], "size": [2,1,1], "color": "a"}, …]}
Метри; y = 0 — земля; перед — у бік −z. М'які частини з однаковим "join" зливаються без шва, як глина.
Результат — двійковий файл того ж виду, що й kit/figures.bin; його малює гра (props.gd → sculpted).
Нічого не виконує: рецепт — лише числа, усе зайве відкидається.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import zlib
from pathlib import Path

import numpy as np

SHAPES = ("box", "ball", "cylinder", "cone", "tube", "prism", "pyramid", "torus", "plate")
BONES = ("torso", "arm_l", "arm_r", "leg_l", "leg_r")
MAX_PARTS = 90
VERSION = 2


# ------------------------------------------------------------------ перевірка рецепта
def _num(v, d=0.0, lo=-80.0, hi=80.0) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return d
    return float(min(max(v, lo), hi))


def _vec(v, d=(0.0, 0.0, 0.0), lo=-80.0, hi=80.0) -> list[float]:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        v = [v, v, v]
    if not isinstance(v, (list, tuple)) or len(v) < 3:
        return list(d)
    return [_num(x, d[i], lo, hi) for i, x in enumerate(v[:3])]


def clean(recipe) -> dict | None:
    """Лишає тільки зрозумілі частини з розумними числами. None — ліпити нема з чого."""
    if not isinstance(recipe, dict) or not isinstance(recipe.get("parts"), list):
        return None
    colors = {}
    for k, v in (recipe.get("colors") or {}).items() if isinstance(recipe.get("colors"), dict) else []:
        if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v.strip()) and len(colors) < 16:
            colors[str(k)] = v.strip()
    parts = []
    for p in recipe["parts"][:MAX_PARTS]:
        if not isinstance(p, dict) or p.get("s") not in SHAPES:
            continue
        c = str(p.get("color", ""))
        if re.fullmatch(r"#[0-9a-fA-F]{6}", c) and c not in colors.values() and len(colors) < 16:
            colors[c] = c
        if c not in colors:
            c = next((k for k, v in colors.items() if v == c), "") or next(iter(colors), "")
        if not c:
            colors["a"] = "#9a8f80"
            c = "a"
        q = {"s": p["s"], "at": _vec(p.get("at")), "rot": _vec(p.get("rot"), lo=-360, hi=360), "color": c,
             "size": [max(0.01, x) for x in _vec(p.get("size"), (1, 1, 1), 0.0, 80.0)],
             "r": _num(p.get("r"), 0.25, 0.005, 40), "bevel": _num(p.get("bevel"), 0.03, 0.0, 5),
             "bone": p.get("bone") if p.get("bone") in BONES else "torso", "mirror": bool(p.get("mirror")),
             "join": str(p.get("join", ""))[:20], "glow": bool(p.get("glow"))}
        q["r2"] = _num(p.get("r2"), q["r"], 0.0, 40)
        if p["s"] == "tube":
            pts = p.get("path") if isinstance(p.get("path"), list) else [p.get("at"), p.get("to")]
            q["path"] = [_vec(x) for x in pts[:16] if isinstance(x, (list, tuple))]
            if len(q["path"]) < 2:
                continue
        if p["s"] == "plate":
            pts = [[_num(x[0]), _num(x[1])] for x in p.get("points", [])[:32] if isinstance(x, (list, tuple)) and len(x) >= 2] \
                if isinstance(p.get("points"), list) else []
            if len(pts) < 3:
                continue
            q["points"], q["thick"] = pts, _num(p.get("thick"), 0.05, 0.005, 10)
        rp = p.get("repeat")
        if isinstance(rp, dict):
            n = int(_num(rp.get("n"), 1, 1, 48))
            q["repeat"] = {"n": n, "ring": bool(rp.get("ring")), "step": _vec(rp.get("step")), "arc": _num(rp.get("arc"), 360, -360, 360)}
        parts.append(q)
    return {"colors": colors, "parts": parts} if parts else None


# ------------------------------------------------------------------ тверді форми (з гранями)
def _rot(r) -> np.ndarray:
    x, y, z = (math.radians(a) for a in r)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return (np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
            @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]))


class _Soup:
    """Трикутники з власними нормалями: полігон → віяло."""

    def __init__(self):
        self.v, self.n = [], []

    def poly(self, pts, nrm=None, normals=None):
        pts = [np.asarray(p, float) for p in pts]
        if nrm is None and normals is None:
            nrm = np.zeros(3)
            for i in range(len(pts)):                    # нормаль Ньюелла — стійка й для вироджених кутів
                a, b = pts[i], pts[(i + 1) % len(pts)]
                nrm = nrm + np.cross(a, b)
            ln = np.linalg.norm(nrm)
            if ln < 1e-12:
                return
            nrm = nrm / ln
        for i in range(1, len(pts) - 1):
            for k in (0, i, i + 1):
                self.v.append(pts[k])
                self.n.append(normals[k] if normals is not None else nrm)

    def done(self):
        return np.array(self.v).reshape(-1, 3), np.array(self.n).reshape(-1, 3)


def _box(size, bevel):
    h = np.array(size) / 2
    b = min(bevel, float(h.min()) * 0.45)
    s = _Soup()
    ax = np.eye(3)
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for d in (-1, 1):
            c = ax[i] * d * h[i]
            q = [c + ax[j] * a * (h[j] - b) + ax[k] * e * (h[k] - b) for a, e in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            s.poly(q, ax[i] * d)
    if b > 1e-4:
        for i in range(3):                               # 12 скошених ребер
            j, k = (i + 1) % 3, (i + 2) % 3
            for a in (-1, 1):
                for e in (-1, 1):
                    p = [ax[i] * t * (h[i] - b) + ax[j] * a * (h[j] - (b if m else 0)) + ax[k] * e * (h[k] - (0 if m else b))
                         for t, m in ((-1, 0), (1, 0), (1, 1), (-1, 1))]
                    s.poly(p, (ax[j] * a + ax[k] * e) / math.sqrt(2))
        for a in (-1, 1):                                # 8 кутиків
            for e in (-1, 1):
                for g in (-1, 1):
                    sg = np.array([a, e, g], float)
                    s.poly([sg * (h - b) + ax[i] * sg[i] * b for i in range(3)], sg / math.sqrt(3))
    return s.done()


def _frustum(r, r2, h, seg, sx=1.0, sz=1.0, smooth=True, turn=0.0):
    s = _Soup()
    an = [2 * math.pi * i / seg + turn for i in range(seg + 1)]
    sl = (r - r2) / max(h, 1e-6)
    ring = [np.array([math.cos(a) * sx, 0, math.sin(a) * sz]) for a in an]
    nn = [np.array([math.cos(a) / sx, sl, math.sin(a) / sz]) for a in an]
    nn = [x / np.linalg.norm(x) for x in nn]
    up = np.array([0, h / 2, 0])
    for i in range(seg):
        q = [ring[i] * r - up, ring[i + 1] * r - up, ring[i + 1] * r2 + up, ring[i] * r2 + up]
        if smooth:
            s.poly(q, normals=[nn[i], nn[i + 1], nn[i + 1], nn[i]])
        else:
            m = nn[i] + nn[i + 1]
            s.poly(q, m / np.linalg.norm(m))
    s.poly([x * r - up for x in ring[:-1]], np.array([0, -1.0, 0]))
    if r2 > 1e-4:
        s.poly([x * r2 + up for x in ring[:-1]], np.array([0, 1.0, 0]))
    return s.done()


def _sphere(size, seg=18, rings=11):
    r = np.array(size) / 2
    s = _Soup()

    def at(i, j):
        t, p = math.pi * j / rings, 2 * math.pi * i / seg
        return np.array([math.sin(t) * math.cos(p), math.cos(t), math.sin(t) * math.sin(p)])
    for j in range(rings):
        for i in range(seg):
            q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
            nn = [x / r / np.linalg.norm(x / r) for x in q]
            s.poly([x * r for x in q], normals=nn)
    return s.done()


def _prism(size):
    """Двосхилий дах: гребінь уздовж x."""
    x, y, z = np.array(size) / 2
    s = _Soup()
    a, b, c, d = (-x, -y, -z), (x, -y, -z), (x, -y, z), (-x, -y, z)
    e, f = (-x, y, 0), (x, y, 0)
    s.poly([a, b, f, e], np.array([0, z, -2 * y]) / math.hypot(z, 2 * y))
    s.poly([d, c, f, e], np.array([0, z, 2 * y]) / math.hypot(z, 2 * y))
    s.poly([a, d, e], np.array([-1.0, 0, 0]))
    s.poly([b, c, f], np.array([1.0, 0, 0]))
    s.poly([a, b, c, d], np.array([0, -1.0, 0]))
    return s.done()


def _torus(r, r2, seg=26, tube=10):
    """Кільце лежить у площині XZ; r — радіус кільця, r2 — товщина."""
    s = _Soup()

    def at(i, j):
        a, b = 2 * math.pi * i / seg, 2 * math.pi * j / tube
        n = np.array([math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)])
        return np.array([math.cos(a) * r, 0, math.sin(a) * r]) + n * r2, n
    for i in range(seg):
        for j in range(tube):
            q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
            s.poly([a for a, _ in q], normals=[n for _, n in q])
    return s.done()


def _ears(pts):
    """Тріангуляція простого многокутника (відрізання вух)."""
    idx = list(range(len(pts)))
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area < 0:
        idx.reverse()

    def cr(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    out, guard = [], 0
    while len(idx) > 3 and guard < 400:
        guard += 1
        for k in range(len(idx)):
            i, j, m = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i], pts[j], pts[m]
            if cr(a, b, c) <= 1e-9:
                continue
            if any(cr(a, b, pts[q]) > 0 and cr(b, c, pts[q]) > 0 and cr(c, a, pts[q]) > 0 for q in idx if q not in (i, j, m)):
                continue
            out.append((i, j, m))
            idx.pop(k)
            break
        else:
            break
    if len(idx) >= 3:
        out += [(idx[0], idx[k], idx[k + 1]) for k in range(1, len(idx) - 1)]
    return out


def _plate(pts, thick):
    """Пласка деталь (крило, вітрило, прапор): контур у площині XY, товщина вздовж z."""
    s = _Soup()
    h = thick / 2
    for a, b, c in _ears(pts):
        for z, nz in ((h, 1.0), (-h, -1.0)):
            s.poly([(*pts[a], z), (*pts[b], z), (*pts[c], z)], np.array([0, 0, nz]))
    cw = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) < 0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n = np.array([b[1] - a[1], a[0] - b[0], 0.0]) * (-1 if cw else 1)
        ln = np.linalg.norm(n)
        if ln > 1e-9:
            s.poly([(*a, -h), (*b, -h), (*b, h), (*a, h)], n / ln)
    return s.done()


# ------------------------------------------------------------------ м'які форми: злиті об'єми → сітка
def _sd_cone(p, a, b, ra, rb):
    ba = b - a
    t = np.clip(((p - a) @ ba) / max(float(ba @ ba), 1e-9), 0, 1)
    return np.sqrt(((p - a - t[..., None] * ba) ** 2).sum(-1)) - (ra + (rb - ra) * t)


def _sd_ell(p, c, r, m):
    q = (p - c) @ m
    k0 = np.sqrt(((q / r) ** 2).sum(-1))
    k1 = np.sqrt(((q / (r * r)) ** 2).sum(-1))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def nets(d, lo, h):
    """Сітка поверхні d = 0 (surface nets) — без сторонніх бібліотек, лише numpy."""
    s = d < 0
    nx, ny, nz = d.shape
    mask = np.zeros((nx - 1, ny - 1, nz - 1), bool)
    cnt = np.zeros(mask.shape)
    acc = np.zeros((*mask.shape, 3))
    corner = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]

    def at(a, c):
        return a[c[0]:nx - 1 + c[0], c[1]:ny - 1 + c[1], c[2]:nz - 1 + c[2]]
    for a in corner:
        for ax in range(3):
            if a[ax]:
                continue
            b = tuple(v + (i == ax) for i, v in enumerate(a))
            da, db = at(d, a), at(d, b)
            x = at(s, a) != at(s, b)
            t = np.where(x, da / np.where(x, da - db, 1), 0)
            for i in range(3):
                acc[..., i] += np.where(x, a[i] + (t if i == ax else 0), 0)
            cnt += x
            mask |= x
    ids = np.full(mask.shape, -1)
    cells = np.argwhere(mask)
    ids[mask] = np.arange(len(cells))
    v = lo + (cells + acc[mask] / cnt[mask][:, None]) * h
    tris = []
    for ax in range(3):
        u, w = (ax + 1) % 3, (ax + 2) % 3
        sl0, sl1 = [slice(1, -1)] * 3, [slice(1, -1)] * 3
        sl0[ax], sl1[ax] = slice(0, -1), slice(1, None)
        e = np.argwhere(s[tuple(sl0)] != s[tuple(sl1)])
        if not len(e):
            continue
        off = np.ones(3, int)
        off[ax] = 0
        c = e + off
        du, dw = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[w]
        q = [ids[tuple((c - x).T)] for x in (du * 0, du, du + dw, dw)]
        ok = np.min(q, 0) >= 0
        q = [a[ok] for a in q]
        tris += [np.stack([q[0], q[1], q[2]], -1), np.stack([q[0], q[2], q[3]], -1)]
    return v, (np.concatenate(tris) if tris else np.zeros((0, 3), int))


def _soft(group):
    """Злиті кулі й трубки однієї групи: [(форма, номер кольору)…] → вершини, нормалі, трикутники, колір, суміш."""
    prims, lo, hi, small = [], [], [], 9.0
    for p, col in group:
        if p["s"] == "ball":
            r, c, m = np.array(p["size"]) / 2, np.array(p["at"]), _rot(p["rot"])
            ext = np.abs(m) @ r
            prims.append((lambda q, c=c, r=r, m=m: _sd_ell(q, c, r, m), col))
            lo.append(c - ext)
            hi.append(c + ext)
            small = min(small, float(r.min()))
        else:
            pts, n = [np.array(x) for x in p["path"]], len(p["path"]) - 1
            rs = [p["r"] + (p["r2"] - p["r"]) * i / n for i in range(n + 1)]

            def f(q, pts=pts, rs=rs):
                return np.min([_sd_cone(q, pts[i], pts[i + 1], rs[i], rs[i + 1]) for i in range(len(pts) - 1)], 0)
            prims.append((f, col))
            m = max(rs)
            lo.append(np.min(pts, 0) - m)
            hi.append(np.max(pts, 0) + m)
            small = min(small, max(min(rs), max(rs) * 0.35))
    lo, hi = np.min(lo, 0), np.max(hi, 0)
    big = float((hi - lo).max())
    h = max(big / 64, min(big / 26, small / 2.0), 0.002)
    k = max(min(small * 0.9, big * 0.09), h)
    lo, hi = lo - 2.5 * h, hi + 2.5 * h
    ax = [np.arange(lo[i], hi[i] + h, h) for i in range(3)]

    def field(q):
        d = prims[0][0](q)
        for f, _c in prims[1:]:
            e = f(q)
            t = np.clip(0.5 + 0.5 * (e - d) / k, 0, 1)
            d = e + (d - e) * t - k * t * (1 - t)
        return d
    v, t = nets(field(np.stack(np.meshgrid(*ax, indexing="ij"), -1)), lo, h)
    e = np.eye(3) * h * 0.4
    n = np.stack([field(v + e[i]) - field(v - e[i]) for i in range(3)], -1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    ds = np.stack([f(v) for f, _c in prims])             # колір — від найближчої частини, на межі м'яко змішується
    cols = np.array([c for _f, c in prims])
    order = np.argsort(ds, 0)
    a = cols[order[0]]
    b = np.where(len(prims) > 1, cols[order[min(1, len(prims) - 1)]], a)
    gap = np.take_along_axis(ds, order[min(1, len(prims) - 1)][None], 0)[0] - np.take_along_axis(ds, order[0][None], 0)[0]
    mix = np.where(a == b, 0, np.clip(0.5 - gap / (2.2 * h), 0, 0.5))
    return v, n, t, a, b, mix


def _copies(p):
    """Дзеркало й повтори: по колу навколо осі y або з кроком."""
    rp = p.get("repeat") or {"n": 1, "ring": False, "step": [0, 0, 0], "arc": 360}
    n = rp["n"]
    for i in range(n):
        m, off = np.eye(3), np.zeros(3)
        if rp["ring"]:
            m = _rot([0, rp["arc"] * i / (n if abs(rp["arc"]) >= 360 else max(n - 1, 1)), 0])
        else:
            off = np.array(rp["step"]) * i
        yield m, off, False
        if p["mirror"]:
            yield m, off, True


def build(recipe: dict) -> dict:
    """Рецепт → сітки за «кістками». Повертає {"groups": {(кістка, світиться): [v, n, uv, uv2, t]}, "size": […], "colors": […]}."""
    keys = list(recipe["colors"])
    groups: dict[tuple, list] = {}

    def add(bone, glow, v, n, t, a, b, mix):
        g = groups.setdefault((bone, glow), [[], [], [], [], [], 0])
        fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        t = np.where(((fn * n[t[:, 0]]).sum(1) > 0)[:, None], t[:, ::-1], t)      # лицьовий бік Godot — за годинниковою
        g[0].append(v)
        g[1].append(n)
        g[2].append(np.stack([a, b], -1).astype(float))
        g[3].append(np.stack([mix, np.ones(len(v))], -1).astype(float))
        g[4].append(t + g[5])
        g[5] += len(v)
    soft: dict[tuple, list] = {}
    for i, p in enumerate(recipe["parts"]):
        col = keys.index(p["color"])
        if p["s"] == "tube" or (p["s"] == "ball" and p["join"]):
            soft.setdefault((p["bone"], p["glow"], p["join"] or f"#{i}"), []).append((p, col))
            continue
        sz = p["size"]
        if p["s"] == "box":
            v, n = _box(sz, p["bevel"])
        elif p["s"] == "ball":
            v, n = _sphere(sz)
        elif p["s"] == "cylinder":
            v, n = _frustum(1, (p["r2"] / p["r"]) if p.get("r2") != p["r"] else 1, sz[1], 20, sz[0] / 2, sz[2] / 2)
        elif p["s"] == "cone":
            v, n = _frustum(1, 0, sz[1], 20, sz[0] / 2, sz[2] / 2)
        elif p["s"] == "pyramid":
            v, n = _frustum(math.sqrt(2), 0, sz[1], 4, sz[0] / 2, sz[2] / 2, smooth=False, turn=math.pi / 4)
        elif p["s"] == "prism":
            v, n = _prism(sz)
        elif p["s"] == "torus":
            v, n = _torus(p["r"], min(p["r2"], p["r"] * 0.9) if p["r2"] != p["r"] else p["r"] * 0.2)
        else:
            v, n = _plate(p["points"], p["thick"])
        m = _rot(p["rot"])
        v, n = v @ m.T + np.array(p["at"]), n @ m.T
        t = np.arange(len(v)).reshape(-1, 3)
        c = np.full(len(v), col)
        for rm, off, flip in _copies(p):
            f = np.array([-1.0, 1, 1]) if flip else np.ones(3)
            bone = p["bone"]
            if flip:
                bone = {"arm_l": "arm_r", "arm_r": "arm_l", "leg_l": "leg_r", "leg_r": "leg_l"}.get(bone, bone)
            add(bone, p["glow"], (v @ rm.T + off) * f, n @ rm.T * f, t, c, c, np.zeros(len(v)))
    for (bone, glow, _j), group in soft.items():
        one = []
        solo: dict[str, list] = {}
        for p, col in group:
            for rm, off, flip in _copies(p):
                f = np.array([-1.0, 1, 1]) if flip else np.ones(3)

                def mv(x, rm=rm, off=off, f=f):
                    return ((rm @ np.array(x) + off) * f).tolist()
                q = dict(p, at=mv(p["at"]))
                if "path" in p:
                    q["path"] = [mv(x) for x in p["path"]]
                elif flip:
                    q["rot"] = [p["rot"][0], -p["rot"][1], -p["rot"][2]]
                side = {"arm_l": "arm_r", "arm_r": "arm_l", "leg_l": "leg_r", "leg_r": "leg_l"}.get(bone, bone) if flip else bone
                (one if side == bone else solo.setdefault(side, [])).append((q, col))
        batches = [(bone, one)] + list(solo.items())
        for bn, items in batches:
            chunks = [items] if group[0][0]["join"] else [[x] for x in items]
            for ch in chunks:
                if ch:
                    v, n, t, a, b, mix = _soft(ch)
                    if len(t):
                        add(bn, glow, v, n, t, a, b, mix)
    lo = np.min([np.min(np.concatenate(g[0]), 0) for g in groups.values()], 0)
    hi = np.max([np.max(np.concatenate(g[0]), 0) for g in groups.values()], 0)
    for g in groups.values():                            # тінь біля землі й під виступами — річ «стоїть», а не висить
        for v, n, u in zip(g[0], g[1], g[3], strict=True):
            y = np.clip((v[:, 1] - lo[1]) / max((hi[1] - lo[1]) * 0.35, 0.05), 0, 1)
            u[:, 1] = np.clip(0.72 + 0.28 * y - 0.22 * np.clip(-n[:, 1], 0, 1), 0.3, 1)
    return {"groups": groups, "lo": lo, "hi": hi, "colors": [recipe["colors"][k] for k in keys]}


def pack(recipe: dict) -> bytes:
    """Рецепт → двійковий файл для гри (той самий формат, що й kit/figures.bin)."""
    b = build(recipe)
    lo, hi = b["lo"], b["hi"]
    c = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    tops = {}
    for (bone, _g), g in b["groups"].items():            # шарнір руки чи ноги — вгорі посередині її форми
        v = np.concatenate(g[0])
        if bone != "torso":
            y = float(v[:, 1].max())
            near = v[v[:, 1] > y - 0.12 * max(float(np.ptp(v[:, 1])), 0.01)]
            tops[bone] = np.array([near[:, 0].mean(), y, near[:, 2].mean()])
    out, blob, off = [], [], 0
    for (bone, glow), g in b["groups"].items():
        piv = tops.get(bone, c)
        v = np.round((np.concatenate(g[0]) - piv) * 2048) / 2048
        raw = [v.astype("<f4").tobytes(), (np.round(np.concatenate(g[1]) * 100) / 100).astype("<f4").tobytes(),
               np.concatenate(g[2]).astype("<f4").tobytes(), (np.round(np.concatenate(g[3]) * 64) / 64).astype("<f4").tobytes(),
               np.concatenate(g[4]).astype("<i4").tobytes()]
        offs = []
        for r in raw:
            offs.append([off, len(r)])
            blob.append(r)
            off += len(r)
        out.append({"bone": bone, "when": "", "glow": glow, "o": offs})
    data = b"".join(blob)
    head = {"size": len(data), "pal": b["colors"], "dim": [round(float(x), 3) for x in hi - lo],
            "models": {"it": {"groups": out, "pivots": {k: [float(x) for x in p - c] for k, p in tops.items()}}}}
    h = json.dumps(head).encode()
    return len(h).to_bytes(4, "little") + h + zlib.compress(data, 6)


def store(godot_dir: Path, name: str, recipe: dict) -> tuple[str, list[float]] | None:
    """Ліпить і кладе у гру. Повертає (res://…, [ширина, висота, глибина]); те саме двічі не ліпить."""
    r = clean(recipe)
    if r is None:
        return None
    mark = hashlib.sha1((str(VERSION) + json.dumps(r, sort_keys=True)).encode()).hexdigest()[:8]
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:24] or "rich"
    rel = f"haviton/sculpt/{slug}_{mark}.bin"
    path = Path(godot_dir) / rel
    if not path.exists():
        try:
            data = pack(r)
        except (ValueError, IndexError, MemoryError, np.linalg.LinAlgError):
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    raw = path.read_bytes()
    dim = json.loads(raw[4:4 + int.from_bytes(raw[:4], "little")])["dim"]
    return "res://" + rel, dim
