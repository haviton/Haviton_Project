"""Ліпить фігури Haviton (люди, тварини, Колобок) із гладких об'ємів і зберігає їх у haviton/bridge/kit/figures.bin.

Кожна частина — «глиняна» форма (signed distance field): кулі й конуси плавно зливаються, тому тіло
обтічне, без швів. Кольори — палітра (шкіра, волосся, одяг…): гра підставляє їх під опис персонажа.
Запуск: python3 tools/bake_figures.py [figures.bin]    (потрібні numpy і scikit-image; на комп'ютері гравця — ні)
"""
from __future__ import annotations

import json
import sys
import zlib
from pathlib import Path

import numpy as np
from skimage.measure import marching_cubes

# палітра: номер кольору, який підставляє гра (props.gd → PAL)
KEYS = ["skin", "hair", "cloth", "dark", "accent", "boots", "white", "black", "iris", "blush", "main", "light",
        "deep", "nose", "horn", "trim", "hat", "metal", "stitch"]
K = {k: i for i, k in enumerate(KEYS)}
DETAIL = 0.48          # густота сітки: більше — гладкіше й важче


# ------------------------------------------------------------- форми
def V(*a):
    return np.array(a, dtype=np.float64)


def length(p):
    return np.sqrt((p * p).sum(-1))


def ell(c, r):
    c, r = V(*c), V(*r)

    def f(p):
        q = p - c
        k0 = length(q / r)
        k1 = length(q / (r * r))
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
    f.box = (c - r, c + r)
    return f


def ball(c, r):
    return ell(c, (r, r, r))


def cone(a, b, ra, rb):
    """Округлий конус (капсула з різними радіусами)."""
    a, b = V(*a), V(*b)
    ba = b - a

    def f(p):
        t = np.clip(((p - a) @ ba) / max(ba @ ba, 1e-9), 0, 1)
        return length(p - a - t[..., None] * ba) - (ra + (rb - ra) * t)
    m = max(ra, rb)
    f.box = (np.minimum(a, b) - m, np.maximum(a, b) + m)
    return f


def scaled(f, s, c=(0, 0, 0)):
    """Стиснути форму вздовж осей (плаский тулуб тощо)."""
    s, c = V(*s), V(*c)

    def g(p):
        return f((p - c) / s + c) * s.min()
    g.box = tuple((b - c) * s + c for b in f.box)
    return g


def turned(f, ax, ang, c=(0, 0, 0)):
    c = V(*c)
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[ax]
    co, si = np.cos(ang), np.sin(ang)

    def rot(q, s):
        o = q.copy()
        o[..., i] = q[..., i] * co - s * q[..., j] * si
        o[..., j] = s * q[..., i] * si + q[..., j] * co
        return o

    def g(p):
        return f(rot(p - c, -1.0) + c)
    lo, hi = f.box
    cs = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    w = rot(cs - c, 1.0) + c
    g.box = (w.min(0), w.max(0))
    return g


def join(*fs, k=0.03):
    def g(p):
        d = fs[0](p)
        for f in fs[1:]:
            e = f(p)
            h = np.clip(0.5 + 0.5 * (e - d) / k, 0, 1)
            d = e + (d - e) * h - k * h * (1 - h)
        return d
    g.box = (np.min([f.box[0] for f in fs], 0), np.max([f.box[1] for f in fs], 0))
    return g


def cut(f, tool, k=0.01):
    def g(p):
        d, e = f(p), -tool(p)
        h = np.clip(0.5 - 0.5 * (e - d) / k, 0, 1)
        return e + (d - e) * h + k * h * (1 - h)
    g.box = f.box
    return g


def bumpy(f, amp, fn):
    def g(p):
        return f(p) + amp * fn(p)
    g.box = (f.box[0] - amp, f.box[1] + amp)
    return g


def lathe(pts, sx=1.0, sz=1.0, folds=0, amp=0.0, c=(0.0, 0.0), r_round=0.008):
    """Тіло обертання за профілем [(y, r)…] — спідниця, сорочка, бриль. folds — складки тканини."""
    ys = np.array([a for a, _ in pts])
    rs = np.array([b for _, b in pts])
    y0, y1 = ys[0], ys[-1]
    slope = np.max(np.abs(np.diff(rs) / np.maximum(np.diff(ys), 1e-6)))
    norm = 1.0 / np.sqrt(1 + min(slope, 3.0) ** 2)

    def f(p):
        x, y, z = (p[..., 0] - c[0]) / sx, p[..., 1], (p[..., 2] - c[1]) / sz
        r = np.sqrt(x * x + z * z)
        rad = np.interp(y, ys, rs)
        if folds:
            w = np.clip((y1 - y) / (y1 - y0), 0, 1)
            rad = rad + amp * w * np.cos(np.arctan2(x, z) * folds)
        d = (r - rad) * norm * min(sx, sz, 1.0)
        dy = np.maximum(y0 - y, y - y1)
        return np.minimum(np.maximum(d, dy), 0) + np.sqrt(np.maximum(d, 0) ** 2 + np.maximum(dy, 0) ** 2) - r_round
    m = rs.max() + amp
    f.box = (V(c[0] - m * sx, y0, c[1] - m * sz) - r_round, V(c[0] + m * sx, y1, c[1] + m * sz) + r_round)
    return f


# ------------------------------------------------------------- модель
class Model:
    def __init__(self, name):
        self.name, self.parts, self.pivots = name, [], {}

    def add(self, f, key, bone="torso", when="", key2=None, mix=None, res=30, ao=1.0):
        self.parts.append(dict(f=f, key=K[key], key2=K[key2 or key], mix=mix, bone=bone, when=when, res=res, ao=ao))

    def mirror(self, make, *a, **kw):
        for s in (-1.0, 1.0):
            self.add(make(s), *a, **kw)


def mesh(part, solid):
    lo, hi = part["f"].box
    size = hi - lo
    h = max(size.max() / max(part["res"] * DETAIL, 7), 0.0015)
    lo, hi = lo - 2.2 * h, hi + 2.2 * h
    ax = [np.arange(lo[i], hi[i] + h, h) for i in range(3)]
    g = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    d = part["f"](g)
    v, t, _n, _ = marching_cubes(d, 0.0, spacing=(h, h, h))
    v = v + lo
    e = h * 0.35
    f = part["f"]
    n = np.stack([f(v + V(*(e if i == j else 0 for j in range(3)))) - f(v - V(*(e if i == j else 0 for j in range(3))))
                  for i in range(3)], -1)
    n /= np.maximum(length(n)[:, None], 1e-9)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]      # Godot: лицьовий бік — за годинниковою стрілкою
    fn = np.cross(b - a, c - a)
    if (fn * n[t[:, 0]]).sum() > 0:
        t = t[:, ::-1]
    occ = np.ones(len(v))                             # м'які тіні в западинах (під підборіддям, під пахвами)
    for dist, w in ((0.03, 0.35), (0.08, 0.45)):
        occ -= w * np.clip(1 - np.clip(solid(v + n * dist), 0, None) / dist, 0, 1)
    occ = 1 - part["ao"] * (1 - np.clip(occ, 0.25, 1))
    mix = np.clip(part["mix"](v, n), 0, 1) if part["mix"] else np.zeros(len(v))
    return v, n, t, occ, mix


def bake(models):
    head, blob = {}, []
    off = 0
    total = 0
    for m in models:
        groups = {}
        solids = {}
        for p in m.parts:
            solids.setdefault(p["when"], []).append(p["f"])

        def solid(q, fs=solids.get("", [])):
            return np.min([f(q) for f in fs], 0)
        for p in m.parts:
            v, n, t, occ, mix = mesh(p, solid)
            piv = V(*m.pivots.get(p["bone"], (0, 0, 0)))
            g = groups.setdefault((p["bone"], p["when"]), [[], [], [], [], [], 0])
            g[0].append(v - piv)
            g[1].append(n)
            g[2].append(np.tile([p["key"], p["key2"]], (len(v), 1)))
            g[3].append(np.stack([mix, occ], -1))
            g[4].append(t + g[5])
            g[5] += len(v)
        out = []
        for (bone, when), g in groups.items():
            v = np.round(np.concatenate(g[0]) * 4096) / 4096
            n = np.round(np.concatenate(g[1]) * 100) / 100
            uv = np.concatenate(g[2])
            uv2 = np.round(np.concatenate(g[3]) * 64) / 64
            t = np.concatenate(g[4])
            raw = [v.astype("<f4").tobytes(), n.astype("<f4").tobytes(), uv.astype("<f4").tobytes(),
                   uv2.astype("<f4").tobytes(), t.astype("<i4").tobytes()]
            offs = []
            for r in raw:
                offs.append([off, len(r)])
                blob.append(r)
                off += len(r)
            total += len(v)
            out.append({"bone": bone, "when": when, "o": offs})
        head[m.name] = {"groups": out, "pivots": {k: [float(x) for x in v] for k, v in m.pivots.items()}}
        print(f"{m.name:12s} {sum(g[5] for g in groups.values()):6d} вершин")
    raw = b"".join(blob)
    z = zlib.compress(raw, 9)
    h = json.dumps({"size": len(raw), "models": head}).encode()
    print("разом", total, "вершин;", len(raw) // 1024, "КБ →", len(z) // 1024, "КБ")
    return len(h).to_bytes(4, "little") + h + z


# ------------------------------------------------------------- обличчя
def on_skin(surface, line, out=.004, half=.006):
    """Тонка стрічка, що точно лежить на поверхні обличчя (усмішка не ховається під шкіру)."""
    def f(p):
        return np.maximum(line(p), np.abs(surface(p) - out) - half) * .7
    f.box = line.box
    return f


def face(m, c, s, eye=0.036, gap=0.075, z=-0.17, y=0.0, old=False, fem=False, mouth=True, brow="hair", skull=None):
    """Очі (білок, райдужка, зіниця, блиск), брови, усмішка, рум'янець. c — центр голови, s — масштаб."""
    cx, cy, cz = c

    def at(x, yy, zz):
        return (cx + x * s, cy + yy * s, cz + zz * s)
    for k in (-1.0, 1.0):
        m.add(ell(at(k * gap, y, z), (eye * .95 * s, eye * 1.2 * s, eye * .55 * s)), "white", res=12, ao=.3)
        m.add(ell(at(k * (gap - .004), y - .003, z - eye * .33), (eye * .66 * s, eye * .82 * s, eye * .36 * s)), "iris",
              res=12, ao=0)
        m.add(ell(at(k * (gap - .005), y - .003, z - eye * .5), (eye * .38 * s, eye * .5 * s, eye * .24 * s)), "black",
              res=10, ao=0)
        m.add(ball(at(k * gap - .010, y + .014, z - eye * .72), eye * .16 * s), "white", res=7, ao=0)
        b0, b1 = at(k * (gap - .036), y + .062, z - .012), at(k * (gap + .036), y + (.050 if old else .058), z + .008)
        if brow:
            m.add(cone(b0, b1, (.011 if not fem else .007) * s, (.008 if not fem else .005) * s), brow, res=14, ao=0)
    if mouth:
        def smile(p):
            q = (p - V(*at(0, y - .078, z - .004))) / s
            x = q[..., 0]
            yy = q[..., 1] - x * x * 5.5
            return (np.sqrt(yy ** 2 + np.maximum(np.abs(x) - .05, 0) ** 2) - .0085 * (1 - np.abs(x) * 6)) * s
        smile.box = (V(*at(-.07, y - .10, z - .06)), V(*at(.07, y - .045, z + .08)))
        m.add(on_skin(skull, smile, .002 * s, .007 * s), "blush", key2="black", mix=lambda v, n: np.full(len(v), .5), res=56, ao=0)


def human(name, H=1.6, head=1.0, fem=False, old=False, child=False):
    """Людина у два-три кольори одягу. Стоїть на y=0, дивиться в −Z; потім зсуваємо центр на половину зросту."""
    m = Model(name)
    leg = .62 if not child else .50
    sh = leg + (.42 if not child else .34)             # висота плечей
    w = .235 if not fem else .20
    if child:
        w = .17
    lean = -.045 if old else 0.0                       # старі трохи сутуляться вперед
    hs = head
    hc = (0, sh + .045 + .20 * hs, lean - .01)
    m.pivots = {"arm_l": (-w, sh - .03, lean * .6), "arm_r": (w, sh - .03, lean * .6),
                "leg_l": (-.095 if not child else -.075, leg, 0), "leg_r": (.095 if not child else .075, leg, 0)}

    # --- голова: череп, щоки, ніс, вуха — одна гладка форма
    def hp(x, y, z):
        return (hc[0] + x * hs, hc[1] + y * hs, hc[2] + z * hs)
    skull = join(ell(hp(0, .03, .005), (.188 * hs, .198 * hs, .188 * hs)),
                 ell(hp(0, -.07, -.03), (.145 * hs, .125 * hs, .145 * hs)),
                 ball(hp(-.085, -.055, -.095), .062 * hs), ball(hp(.085, -.055, -.095), .062 * hs), k=.06)
    nose_r = .034 if old else (.022 if child or fem else .029)
    skull = join(skull, ell(hp(0, -.022, -.192), (nose_r * hs, nose_r * hs * .95, nose_r * hs * 1.1)), k=.022)
    skull = join(skull, ell(hp(-.187, -.01, .005), (.024 * hs, .046 * hs, .032 * hs)),
                 ell(hp(.187, -.01, .005), (.024 * hs, .046 * hs, .032 * hs)), k=.012)
    neck = cone((0, sh - .04, lean * .7), hp(0, -.1, .02), .06, .062 * hs)
    hx = V(*hc)

    def blush(v, n):
        q = (v - hx) / hs
        a = np.exp(-(((np.abs(q[:, 0]) - .1) / .042) ** 2 + ((q[:, 1] + .062) / .034) ** 2)) * (q[:, 2] < -.05)
        tip = np.exp(-((q[:, 0] / .03) ** 2 + ((q[:, 1] + .02) / .03) ** 2)) * (q[:, 2] < -.17)
        return a * .75 + tip * (.5 if old else .3)
    m.add(join(skull, neck, k=.03), "skin", key2="blush", mix=blush, res=52)
    face(m, hc, hs, old=old, fem=fem, skull=skull, eye=.034 if not child else .04)

    # --- одяг
    def embroid(y0, y1, front=True):
        """Вишивка: ромби вздовж пазухи й рукавів (мішаний колір «accent»)."""
        def f(v, n):
            r = np.zeros(len(v))
            if front:
                q = np.abs(v[:, 0]) < .042
                cell = np.abs(((v[:, 1] / .05) % 1) - .5) * 2
                r = np.where(q & (n[:, 2] < -.2) & (v[:, 1] > y0) & (v[:, 1] < y1),
                             (np.abs(v[:, 0]) / .042 + cell < 1.05).astype(float), 0)
            return r
        return f
    if fem:
        bod = join(cone((0, leg + .16, lean * .4), (0, sh - .08, lean * .8), .125, .145),
                   cone((-w * .62, sh - .055, lean * .8), (w * .62, sh - .055, lean * .8), .078, .078),
                   *( () if child else (ell((0, sh - .17, lean - .07), (.125, .07, .085)),)), k=.05)
        bod = scaled(bod, (1, 1, .84))
        m.add(bod, "white", key2="stitch", mix=embroid(leg + .2, sh + .02), res=44)
        hem = .13 if not child else .24
        top = leg + .20
        rr = .30 if not child else .22
        prof = [(hem, rr), (hem + .16, rr * .93), (leg, rr * .72), (top - .05, .155 if not child else .125),
                (top, .135 if not child else .115)]

        def rows(v, n):
            b = np.abs(v[:, 1] - hem - .055) < .017
            return b.astype(float) * .9
        m.add(lathe(prof, sz=.9, folds=11, amp=.014, c=(0, lean * .4)), "cloth", key2="accent", mix=rows, res=50)
        # фартух
        ap = [(hem + .09, rr * .93 + .014), (leg, rr * .72 + .016), (top - .02, .155 if not child else .135)]
        slab = lathe(ap, sz=.9, folds=11, amp=.014, c=(0, lean * .4))
        keep = ell((0, (hem + top) / 2 + .02, -.3), (.135 if not child else .1, (top - hem) / 2, .3))

        def apron(p):
            return np.maximum(slab(p), keep(p))
        apron.box = (V(-.14, hem + .05, -.32), V(.14, top, -.02))

        def ap_rows(v, n):
            y = v[:, 1]
            z = np.abs(((v[:, 0] / .045) % 1) - .5) * 2
            return ((np.abs(y - hem - .16) < .012 + .014 * z) | (np.abs(y - hem - .22) < .006)).astype(float)
        m.add(apron, "trim", key2="accent", mix=ap_rows, res=46, when="apron")
        m.add(lathe([(top - .035, .145 if not child else .125), (top + .005, .142 if not child else .122)], sz=.88,
                    c=(0, lean * .5)), "accent", res=30)
    else:
        # сорочка навипуск із поясом-крайкою
        bod = join(cone((0, leg + .08, 0), (0, sh - .09, lean * .8), .152 if not child else .115,
                        .165 if not child else .118),
                   cone((-w * .66, sh - .06, lean * .8), (w * .66, sh - .06, lean * .8), .085 if not child else .066,
                        .085 if not child else .066), k=.06)
        if old:
            bod = join(bod, ell((0, leg + .15, -.055), (.13, .13, .12)), k=.06)
        bod = scaled(bod, (1, 1, .84))
        m.add(bod, "cloth", key2="stitch", mix=embroid(leg + .16, sh + .03), res=46)
        r0 = .19 if not child else .14
        m.add(lathe([(leg - .10, r0 + .026), (leg + .03, r0), (leg + .1, r0 - .018)], sz=.86, folds=9, amp=.006),
              "cloth", key2="accent",
              mix=lambda v, n, y=leg - .075: (np.abs(v[:, 1] - y) < .016).astype(float), res=40)
        m.add(lathe([(leg + .065, r0 - .004), (leg + .115, r0 - .006)], sz=.87, folds=0), "accent", res=34)
        tail = cone((.09, leg + .08, -r0 * .84), (.115, leg - .12, -r0 * .95), .018, .026)
        m.add(tail, "accent", res=16)
    m.add(lathe([(sh - .012, .083), (sh + .022, .078)], c=(0, lean * .8)), "white" if fem else "cloth", key2="accent",
          mix=lambda v, n: np.full(len(v), .85), res=22)

    # --- руки: рукав, манжет, долоня з великим пальцем
    al = (.36 if not child else .27)
    for s, b in ((-1.0, "arm_l"), (1.0, "arm_r")):
        px, py, pz = m.pivots[b]
        ex, ey = px + s * .035, py - al * .52
        hx_, hy = px + s * .045, py - al
        slv = join(cone((px, py, pz), (ex, ey, pz), .066 if not child else .05, .058 if not child else .044),
                   cone((ex, ey, pz), (hx_, hy + .05, pz - .03), .058 if not child else .044,
                        .062 if not child else .046), k=.03)

        def cuff(v, n, y=hy + .05, yt=py):
            z = np.abs(((v[:, 2] / .036) % 1) - .5) * 2
            return ((v[:, 1] < y + .012) | (np.abs(v[:, 1] - y - .045) < .010 * (.4 + z)) |
                    (np.abs(v[:, 1] - yt + .085) < .012 * (.4 + z))).astype(float)
        m.add(slv, "white" if fem else "cloth", key2="accent", mix=cuff, bone=b, res=36)
        hand = join(ell((hx_, hy - .015, pz - .035), (.034, .05, .042)),
                    cone((hx_ - s * .012, hy + .01, pz - .06), (hx_ - s * .018, hy - .02, pz - .083), .015, .013), k=.02)
        m.add(hand, "skin", bone=b, res=18)
    # --- ноги: шаровари / панчохи, чоботи з халявою
    for s, b in ((-1.0, "leg_l"), (1.0, "leg_r")):
        px, py, _ = m.pivots[b]
        if not fem:
            t = 1.0 if not child else .76
            pant = join(cone((px, py, 0), (px + s * .012, py * .55, 0), .092 * t, .10 * t),
                        cone((px + s * .012, py * .55, 0), (px + s * .008, py * .36, 0), .10 * t, .07 * t), k=.04)
            m.add(pant, "dark", bone=b, res=30)
        else:
            m.add(cone((px, py, 0), (px, .15, 0), .058, .045), "white", bone=b, res=22)
        t = 1.0 if not child else .8
        boot = join(cone((px, .30 * t, .0), (px, .08 * t, .005), .068 * t, .055 * t),
                    ell((px + s * .006, .045 * t, -.055 * t), (.056 * t, .046 * t, .105 * t)), k=.035)
        under = ell((px, -.30, 0), (3, .30, 3))
        m.add(cut(boot, under, .008), "boots", bone=b, res=30)

    # --- волосся й головні убори (вмикає гра за описом)
    shell = ell(hp(0, .045, .018), (.207 * hs, .206 * hs, .203 * hs))
    strands = lambda p: np.sin(np.arctan2(p[..., 0] - hc[0], p[..., 2] - hc[2] + .05) * 17 + p[..., 1] * 9)  # noqa: E731
    facecut = ell(hp(0, -.09, -.23), (.158 * hs, .185 * hs, .20 * hs))
    low = ell(hp(0, -.36, 0), (.5 * hs, .27 * hs, .5 * hs))
    short = cut(cut(bumpy(shell, .0035, strands), facecut, .02), low, .02)
    m.add(short, "hair", when="hair", res=48)
    bald = ell(hp(0, .16, -.03), (.165 * hs, .15 * hs, .2 * hs))
    m.add(cut(short, bald, .02), "hair", when="hair_bald", res=48)
    if fem:
        longer = join(short, cone(hp(-.165, -.02, .03), hp(-.15, -.2, .055), .05 * hs, .036 * hs),
                      cone(hp(.165, -.02, .03), hp(.15, -.2, .055), .05 * hs, .036 * hs),
                      ell(hp(0, -.09, .11), (.165 * hs, .17 * hs, .085 * hs)), k=.05)
        m.add(bumpy(longer, .003, strands), "hair", when="hair_long", res=50)
        br = []                                        # коса
        for i in range(8):
            a = i / 7
            br.append(ell(hp(.012 * (-1) ** i, -.06 - a * .36, .195 - .05 * a), (.046 * hs * (1 - .35 * a),) * 3))
        m.add(join(short, *br, k=.02), "hair", when="hair_braid", res=60)
        m.add(ell(hp(0, -.44, .145), (.05 * hs, .03 * hs, .03 * hs)), "accent", when="hair_braid", res=16)
    # хустка: щільно на голові, вузол під підборіддям, ріжок ззаду
    ks = ell(hp(0, .02, .012), (.222 * hs, .226 * hs, .215 * hs))
    kf = ell(hp(0, -.035, -.24), (.142 * hs, .168 * hs, .20 * hs))
    kk = cut(join(ks, cone(hp(0, -.05, .16), hp(0, -.27, .2), .12 * hs, .03 * hs),
                  ell(hp(0, -.13, -.02), (.165 * hs, .1 * hs, .16 * hs)), k=.05), kf, .02)

    def dots(v, n):
        q = (v - hx) / hs
        a = np.arctan2(q[:, 0], q[:, 2]) * 3.2
        r = ((a % 1) - .5) ** 2 + (((q[:, 1] * 11 + np.floor(a) * .5) % 1) - .5) ** 2
        rim = kf(v) < .016 * hs
        return np.where(rim, 1.0, (r < .045).astype(float) * .9)
    m.add(kk, "accent", key2="trim", mix=dots, when="kerchief", res=64)
    m.add(join(ball(hp(0, -.205, -.135), .032 * hs), cone(hp(0, -.21, -.14), hp(-.08, -.275, -.15), .02 * hs, .03 * hs),
               cone(hp(0, -.21, -.14), hp(.08, -.275, -.15), .02 * hs, .03 * hs), k=.015), "accent", when="kerchief", res=26)
    # каптур із пелериною (Червона Шапочка)
    hood = cut(join(ell(hp(0, .035, .02), (.236 * hs, .245 * hs, .232 * hs)), cone(hp(0, .16, .1), hp(0, .23, .25), .1 * hs, .02 * hs),
                    ell(hp(0, -.14, .02), (.17 * hs, .1 * hs, .16 * hs)), k=.07),
               ell(hp(0, -.03, -.25), (.158 * hs, .19 * hs, .22 * hs)), .02)
    m.add(hood, "accent", when="hood", res=56)
    cape = lathe([(sh - .30, w + .10), (sh - .1, w + .075), (sh + .0, w * .72), (sh + .035, .09)], sz=.86, folds=9,
                 amp=.012, c=(0, lean * .7 + .012))
    m.add(cape, "accent", when="hood", res=48)
    m.add(ball((0, sh + .0, -.125), .022), "trim", when="hood", res=12)
    # солом'яний бриль
    brim = lathe([(hc[1] + .115 * hs, .35 * hs), (hc[1] + .128 * hs, .355 * hs), (hc[1] + .145 * hs, .2 * hs)], c=(0, lean + .01))
    crown_h = lathe([(hc[1] + .12 * hs, .207 * hs), (hc[1] + .25 * hs, .175 * hs), (hc[1] + .285 * hs, .11 * hs)], c=(0, lean + .01),
                    r_round=.015)

    def straw(v, n):
        r = np.sqrt(v[:, 0] ** 2 + (v[:, 2] - lean) ** 2)
        return .5 + .5 * np.sin(r * 260 + v[:, 1] * 200)
    m.add(join(brim, crown_h, k=.02), "horn", key2="trim", mix=lambda v, n: straw(v, n) * .35, when="straw_hat", res=60)
    m.add(lathe([(hc[1] + .143 * hs, .212 * hs), (hc[1] + .175 * hs, .206 * hs)], c=(0, lean + .01)), "accent", when="straw_hat", res=34)
    # корона
    cr = lathe([(hc[1] + .13 * hs, .2 * hs), (hc[1] + .27 * hs, .225 * hs)], c=(0, lean + .01))
    crin = lathe([(hc[1] + .1 * hs, .185 * hs), (hc[1] + .4 * hs, .21 * hs)], c=(0, lean + .01))

    def crown(p):
        a = np.arctan2(p[..., 0], p[..., 2] - lean)
        top = hc[1] + (.20 + .07 * np.abs(np.sin(a * 3.5))) * hs
        return np.maximum(np.maximum(cr(p), -crin(p)), (p[..., 1] - top) * .7)
    crown.box = cr.box
    m.add(crown, "horn", when="crown", res=64)
    # убори інших епох і країн
    hy = hc[1]
    hz = lean + .01
    tri = lathe([(hy + .10 * hs, .30 * hs), (hy + .125 * hs, .31 * hs), (hy + .15 * hs, .2 * hs)], c=(0, hz))

    def tricorne(p):                                    # трикутка: криси загнуті трьома хвилями
        a = np.arctan2(p[..., 0], -(p[..., 2] - hz))
        r = np.sqrt(p[..., 0] ** 2 + (p[..., 2] - hz) ** 2)
        q = p.copy()
        q[..., 1] = p[..., 1] - .15 * hs * np.clip((r - .19 * hs) / (.12 * hs), 0, 1) * (.55 - .45 * np.cos(a * 3))
        return tri(q) * .6
    tricorne.box = (tri.box[0], tri.box[1] + V(0, .17 * hs, 0))
    m.add(tricorne, "hat", key2="horn", mix=lambda v, n: (np.sqrt(v[:, 0] ** 2 + (v[:, 2] - hz) ** 2) > .295 * hs).astype(float), when="tricorne", res=80)
    dome_ = ell(hp(0, .13, .01), (.212 * hs, .165 * hs, .212 * hs))
    m.add(cut(dome_, ell(hp(0, -.30, 0), (2, .36 * hs, 2)), .01), "hat", when="tricorne", res=40)
    hel = cut(cut(ell(hp(0, .045, .01), (.232 * hs, .25 * hs, .228 * hs)), ell(hp(0, -.05, -.24), (.125 * hs, .15 * hs, .16 * hs)), .012), ell(hp(0, -.42, 0), (2, .27 * hs, 2)), .02)
    m.add(hel, "metal", when="helmet", res=56)
    m.add(lathe([(hy + .055 * hs, .238 * hs), (hy + .085 * hs, .236 * hs)], c=(0, hz)), "horn", when="helmet", res=36)
    m.add(join(cone(hp(0, .28, .02), hp(0, .43, .06), .022 * hs, .05 * hs), cone(hp(0, .43, .06), hp(0, .36, .26), .06 * hs, .03 * hs), k=.05), "accent", when="helmet", res=28)
    wb = lathe([(hy + .115 * hs, .37 * hs), (hy + .13 * hs, .375 * hs), (hy + .15 * hs, .21 * hs)], c=(0, hz))
    wc = join(cone(hp(0, .13, .01), hp(0, .44, .03), .195 * hs, .085 * hs), cone(hp(0, .44, .03), hp(.05, .66, .14), .08 * hs, .012 * hs), k=.05)
    m.add(join(wb, wc, k=.03), "hat", key2="horn", mix=lambda v, n: (np.sin(v[:, 0] * 46 + 1) * np.sin(v[:, 1] * 46) * np.sin(v[:, 2] * 46 + 2) > .52).astype(float), when="wizard_hat", res=74)
    m.add(lathe([(hy + .148 * hs, .212 * hs), (hy + .185 * hs, .2 * hs)], c=(0, hz)), "accent", when="wizard_hat", res=32)
    cp = cut(ell(hp(0, .075, .01), (.217 * hs, .2 * hs, .217 * hs)), ell(hp(0, -.30, 0), (2, .365 * hs, 2)), .01)
    m.add(cp, "hat", when="cap", res=44)
    m.add(cut(ell(hp(0, .075, -.2), (.155 * hs, .02 * hs, .15 * hs)), ell(hp(0, .075, 0), (.18 * hs,) * 3), .01), "black", when="cap", res=30)
    m.add(ball(hp(0, .278, .01), .022 * hs), "hat", when="cap", res=10)
    m.add(join(lathe([(hy + .12 * hs, .30 * hs), (hy + .14 * hs, .30 * hs)], c=(0, hz)), lathe([(hy + .13 * hs, .196 * hs), (hy + .42 * hs, .205 * hs)], c=(0, hz)), k=.015), "hat", when="top_hat", res=52)
    m.add(lathe([(hy + .15 * hs, .203 * hs), (hy + .19 * hs, .204 * hs)], c=(0, hz)), "accent", when="top_hat", res=32)
    for i in range(3):
        m.add(turned(lathe([(hy + (.075 + i * .062) * hs, (.225 - .022 * i) * hs), (hy + (.135 + i * .062) * hs, (.225 - .03 * i) * hs)], c=(0, hz), r_round=.022), "z", (.16, -.13, .08)[i], hp(0, .1, 0)), "white", when="turban", res=44)
    m.add(ell(hp(0, .15, -.225), (.034 * hs, .042 * hs, .02 * hs)), "accent", when="turban", res=14)
    sph = cut(ell(hp(0, .02, .01), (.27 * hs, .275 * hs, .265 * hs)), ell(hp(0, -.0, -.27), (.19 * hs, .185 * hs, .2 * hs)), .015)
    m.add(sph, "white", when="space_helmet", res=60)
    m.add(lathe([(sh - .01, .175 * hs), (sh + .04, .18 * hs)], c=(0, lean * .8)), "accent", when="space_helmet", res=34)
    pack_ = join(ell((0, sh - .17, .20), (.14, .17, .075)), k=.01)
    m.add(pack_, "white", key2="dark", mix=lambda v, n: (np.abs(v[:, 1] - sh + .17) < .02).astype(float), when="space_helmet", res=30)
    # довга мантія чарівника й королівський плащ
    rob = lathe([(.05, .27 if not child else .2), (leg * .6, .235 if not child else .17), (sh - .16, .185 if not child else .135), (sh - .02, .10)], sz=.9, folds=10, amp=.013, c=(0, lean * .5))
    m.add(rob, "cloth", key2="horn", mix=lambda v, n: ((np.abs(v[:, 1] - .1) < .022) | ((np.abs(v[:, 0]) < .02) & (n[:, 2] < 0))).astype(float), when="robe", res=60)
    cl = lathe([(.10, .34 if not child else .24), (leg, .285 if not child else .2), (sh - .08, w + .03), (sh + .02, .105)], sz=.86, folds=8, amp=.016, c=(0, lean * .5 + .035))
    front = ell((0, sh * .5, -.42), (.36, sh * .8, .42))
    m.add(cut(cl, front, .02), "accent", key2="white", mix=lambda v, n: (v[:, 1] < .15).astype(float), when="cape", res=64)
    # вінок із квітів
    if fem:
        for i in range(11):
            a = np.pi * 2 * i / 11
            m.add(ell((hc[0] + np.sin(a) * .2 * hs, hc[1] + .135 * hs, hc[2] + .015 + np.cos(a) * .2 * hs), (.042 * hs,) * 3),
                  ["accent", "trim", "horn"][i % 3], when="wreath", res=10)
    # борода й вуса
    if not fem:
        hair_n = lambda p: np.sin(p[..., 0] * 95 + np.sin(p[..., 1] * 18) * 1.6)   # noqa: E731
        bl = .20 if old else .1
        bd = join(ell(hp(0, -.135, -.115), (.125 * hs, .075 * hs, .085 * hs)),
                  cone(hp(0, -.14, -.13), hp(0, -.14 - bl, -.165), .088 * hs, .022 * hs),
                  cone(hp(-.13, -.02, -.07), hp(-.095, -.12, -.1), .028 * hs, .05 * hs),
                  cone(hp(.13, -.02, -.07), hp(.095, -.12, -.1), .028 * hs, .05 * hs), k=.05)
        m.add(bumpy(bd, .005, hair_n), "hair", when="beard", res=54)
    m_y = -.058
    for s in (-1, 1):
        m.add(bumpy(join(cone(hp(s * .008, m_y, -.197), hp(s * .062, m_y - .02, -.18), .02 * hs, .017 * hs),
                         cone(hp(s * .062, m_y - .02, -.18), hp(s * .105, m_y - .004, -.15), .017 * hs, .005 * hs), k=.012),
                    .002, lambda p: np.sin(p[..., 1] * 260)), "hair", when="moustache", res=26)
    tot = hc[1] + .225 * hs
    m.shift = tot
    return finish(m, tot)


def finish(m, tot):
    """Нормалізувати: зріст 1, ноги на y=0."""
    for p in m.parts:
        f0, k = p["f"], tot

        def g(q, f0=f0, k=k):
            return f0(q * k) / k
        g.box = (f0.box[0] / k, f0.box[1] / k)
        p["f"] = g
        if p["mix"]:
            mx = p["mix"]
            p["mix"] = lambda v, n, mx=mx, k=k: mx(v * k, n)
    m.pivots = {a: tuple(x / tot for x in b) for a, b in m.pivots.items()}
    return m


# ------------------------------------------------------------- Колобок
def kolobok():
    m = Model("kolobok")

    def bumps(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        return (np.sin(x * 9 + 1) * np.sin(y * 8 + 2) * np.sin(z * 9) + .5 * np.sin(x * 21) * np.sin(y * 19 + 1) * np.sin(z * 20 + 2))
    body = bumpy(ell((0, .48, 0), (.5, .475, .5)), .012, bumps)

    def crust(v, n):
        q = v - V(0, .48, 0)
        b = bumps(v)
        top = np.clip((q[:, 1] - .16) * 2.2, 0, 1) * .75
        spots = np.clip(b * .8, 0, 1) * .5
        under = np.clip((-q[:, 1] - .22) * 2.4, 0, 1) * .7
        front = np.exp(-((q[:, 0] / .3) ** 2 + ((q[:, 1] - .02) / .22) ** 2)) * (q[:, 2] < 0)
        return np.clip(top + spots + under, 0, 1) * (1 - .8 * front)
    m.add(body, "main", key2="deep", mix=crust, res=64, ao=.4)
    face(m, (0, .50, 0), 2.35, eye=.04, gap=.066, z=-.200, y=.030, brow="", mouth=False)
    for s in (-1, 1):                                   # брови — привітні дужки
        a, b, c = V(s * .080, .785, -.405), V(s * .155, .800, -.385), V(s * .235, .752, -.368)
        m.add(join(cone(a, b, .013, .017), cone(b, c, .017, .010), k=.01), "deep", res=26, ao=0)

    def grin(p):
        q = p - V(0, .365, -.47)
        x = q[..., 0]
        top = q[..., 1] - x * x * 1.6
        bot = -(q[..., 1] + .10 - x * x * 5.5)
        return np.maximum(np.maximum(top, bot) * .6, np.abs(body(p) - .001) - .009)
    grin.box = (V(-.17, .24, -.52), V(.17, .42, -.38))
    m.add(grin, "black", key2="blush", mix=lambda v, n: np.clip((.325 - v[:, 1]) * 40, 0, 1) * .9, res=44, ao=0)
    for s in (-1, 1):
        m.add(ell((s * .27, .40, -.385), (.075, .05, .035)), "blush", key2="main", mix=lambda v, n: np.full(len(v), .35), res=18, ao=0)
    m.add(ell((0, .462, -.505), (.045, .038, .04)), "main", key2="deep", mix=lambda v, n: np.full(len(v), .35), res=16, ao=.3)
    return m


# ------------------------------------------------------------- тварини (висота спини = 1)
ANIMALS = {
    "rabbit": dict(leg=.24, ln=1.0, rf=.33, rb=.42, head=.36, hy=.42, hz=-.12, snout=(.18, .16), ears="long", tail="puff", bibs=1, thick=.10, hind=1),
    "fox": dict(leg=.44, ln=1.35, rf=.27, rb=.25, head=.31, hy=.36, hz=-.26, snout=(.40, .10), ears="point", tail="bush", bibs=1, socks=1, thick=.075, white_tip=1),
    "wolf": dict(leg=.48, ln=1.45, rf=.31, rb=.25, head=.31, hy=.30, hz=-.32, snout=(.36, .125), ears="point", tail="bush", bibs=1, thick=.085, ruff=1),
    "dog": dict(leg=.46, ln=1.3, rf=.28, rb=.24, head=.33, hy=.36, hz=-.26, snout=(.27, .14), ears="flop", tail="up", bibs=1, thick=.085),
    "cat": dict(leg=.42, ln=1.2, rf=.24, rb=.24, head=.36, hy=.34, hz=-.20, snout=(.10, .12), ears="point", tail="long", bibs=1, thick=.075, stripes=1),
    "bear": dict(leg=.34, ln=1.25, rf=.40, rb=.42, head=.36, hy=.20, hz=-.34, snout=(.26, .16), ears="round", tail="puff", thick=.15, muzzle=1),
    "deer": dict(leg=.58, ln=1.25, rf=.23, rb=.21, head=.23, hy=.56, hz=-.34, snout=(.24, .085), ears="deer", tail="puff", bibs=1, thick=.055, neck=.13, spots=1),
    "horse": dict(leg=.56, ln=1.4, rf=.25, rb=.25, head=.23, hy=.50, hz=-.42, snout=(.36, .115), ears="small", tail="mane", thick=.075, neck=.17, mane=1),
    "cow": dict(leg=.42, ln=1.45, rf=.31, rb=.32, head=.27, hy=.14, hz=-.36, snout=(.26, .16), ears="horn", tail="thin", thick=.09, patches=1, muzzle=1),
    "pig": dict(leg=.26, ln=1.25, rf=.38, rb=.38, head=.35, hy=.06, hz=-.30, snout=(.22, .15), ears="flop2", tail="curl", thick=.10, disc=1),
    "sheep": dict(leg=.36, ln=1.1, rf=.36, rb=.38, head=.26, hy=.22, hz=-.36, snout=(.18, .13), ears="flop2", tail="puff", thick=.07, wool=1),
    "mouse": dict(leg=.16, ln=1.15, rf=.34, rb=.44, head=.40, hy=.08, hz=-.24, snout=(.34, .08), ears="disc", tail="long", bibs=1, thick=.07),
    "squirrel": dict(leg=.24, ln=.85, rf=.27, rb=.36, head=.36, hy=.44, hz=-.10, snout=(.16, .13), ears="tuft", tail="plume", bibs=1, thick=.08, hind=1),
    "hedgehog": dict(leg=.12, ln=1.05, rf=.40, rb=.46, head=.30, hy=-.08, hz=-.34, snout=(.34, .08), ears="tiny", tail="", bibs=1, thick=.08, spikes=1),
    "goat": dict(leg=.46, ln=1.2, rf=.27, rb=.28, head=.25, hy=.38, hz=-.30, snout=(.26, .11), ears="goat", tail="puff", thick=.065, neck=.13, goatee=1),
}


def animal(name, d):
    m = Model(name)
    leg, ln, rf, rb = d["leg"], d["ln"], d["rf"], d["rb"]
    yb = 1.0 - rb
    yf = 1.0 - rf + .02
    zf, zb = -ln * .5 + rf * .75, ln * .5 - rb * .75
    hr = d["head"]
    hc = V(0, yf + d["hy"] + rf * .45, zf - rf * .55 + d["hz"] * .8)
    body = join(ell((0, yf, zf), (rf * .92, rf, rf * 1.08)), ell((0, yb, zb), (rb * .92, rb, rb * 1.05)),
                cone((0, yf, zf), (0, yb, zb), min(rf, rb) * .93, min(rf, rb) * .93), k=.16)
    nr = d.get("neck", min(rf * .62, hr * .72))
    nk = cone((0, yf + rf * .25, zf - rf * .2), hc + V(0, -hr * .12, hr * .25), nr * 1.35, nr)
    sl, sr = d["snout"]
    sn = cone(hc + V(0, -hr * .22, -hr * .5), hc + V(0, -hr * .36, -hr * .72 - sl), sr * 1.55, sr)
    skull = ell(hc, (hr * .98, hr * .92, hr * .95))
    cheeks = [ball(hc + V(s * hr * .5, -hr * .3, -hr * .42), hr * .42) for s in (-1, 1)]
    whole = join(body, nk, k=.16)
    whole = join(whole, skull, k=.10)
    whole = join(whole, *cheeks, sn, k=.09)
    if d.get("ruff"):
        whole = join(whole, ell((0, yf + .12, zf - rf * .45), (rf * 1.05, rf * 1.0, rf * .7)), k=.12)
    tail_tip = None
    T = V(0, yb + rb * .35, zb + rb * .85)
    if d["tail"] == "bush":
        t = join(cone(T, T + V(0, -.12, .28), .075, .15), cone(T + V(0, -.12, .28), T + V(0, -.30, .66), .15, .035), k=.06)
        whole, tail_tip = join(whole, t, k=.06), T + V(0, -.30, .66)
    elif d["tail"] == "plume":
        t = join(cone(T + V(0, -.1, 0), T + V(0, .12, .30), .1, .19), cone(T + V(0, .12, .30), T + V(0, .62, .30), .19, .22),
                 cone(T + V(0, .62, .30), T + V(0, .82, .52), .22, .10), k=.10)
        whole = join(whole, t, k=.05)
    elif d["tail"] in ("long", "thin", "up"):
        r0 = .05 if d["tail"] != "thin" else .032
        a, b, c = {"long": (V(0, .05, .3), V(0, .32, .52), V(0, .62, .48)), "thin": (V(0, -.02, .12), V(0, -.3, .2), V(0, -.52, .18)),
                   "up": (V(0, .14, .16), V(0, .34, .2), V(0, .46, .08))}[d["tail"]]
        if name == "mouse":
            a, b, c = V(0, -.2, .3), V(0, -.24, .62), V(0, -.1, .95)
        whole = join(whole, cone(T, T + a, r0 * 1.3, r0), cone(T + a, T + b, r0, r0 * .9), cone(T + b, T + c, r0 * .9, r0 * .6), k=.05)
        if d["tail"] == "thin":
            m.add(ell(T + c, (.05, .09, .05)), "deep", res=14)
    elif d["tail"] == "curl":
        def curl(p):
            q = p - T - V(0, 0, .02)
            a = np.arctan2(q[..., 1], q[..., 0])
            zz = (q[..., 2] - .06 - a * .02)
            return (np.sqrt((np.sqrt(q[..., 0] ** 2 + q[..., 1] ** 2) - .065) ** 2 + zz ** 2) - .024) * .8
        curl.box = (T + V(-.1, -.1, -.05), T + V(.1, .1, .2))
        m.add(curl, "main", res=26)
    m.pivots = {}
    # ріг/вуха — частиною голови
    for s in (-1, 1):
        e = d["ears"]
        o = hc + V(s * hr * .5, hr * .62, hr * .12)
        if e == "long":
            ear = turned(ell(o + V(0, hr * .95, .02), (hr * .24, hr * 1.02, hr * .13)), "z", -s * .16, o)
            whole = join(whole, ear, k=.04)
            m.add(turned(ell(o + V(0, hr * 1.0, .02 - hr * .085), (hr * .13, hr * .78, hr * .07)), "z", -s * .16, o), "blush", key2="light",
                  mix=lambda v, n: np.full(len(v), .35), res=26, ao=.2)
        elif e in ("point", "tuft", "small"):
            q = {"point": 1.0, "tuft": .9, "small": .75}[e] * (.85 if name == "cat" else 1)
            ear = turned(scaled(cone(o, o + V(0, hr * .78 * q, 0), hr * .33 * q, hr * .04), (1, 1, .5), o), "z", -s * .22, o)
            whole = join(whole, ear, k=.04)
            m.add(turned(scaled(cone(o + V(0, .02, -hr * .10), o + V(0, hr * .58 * q, -hr * .06), hr * .2 * q, hr * .03), (1, 1, .5), o),
                         "z", -s * .22, o), "blush" if name in ("cat", "horse") else "deep", res=20, ao=.2)
            if e == "tuft":
                m.add(turned(cone(o + V(0, hr * .7, 0), o + V(0, hr * 1.15, .02), hr * .1, hr * .015), "z", -s * .22, o), "deep", res=16)
        elif e in ("round", "disc"):
            q = 1.0 if e == "round" else 1.75
            c = hc + V(s * hr * .72, hr * .72, hr * .1)
            whole = join(whole, ell(c, (hr * .32 * q, hr * .32 * q, hr * .16)), k=.04)
            m.add(ell(c + V(0, 0, -hr * .1), (hr * .2 * q, hr * .2 * q, hr * .09)), "blush" if e == "disc" else "light", res=18, ao=.2)
        elif e in ("flop", "flop2"):
            c = hc + V(s * hr * .82, hr * .42, hr * .05)
            m.add(join(ball(c, hr * .2), cone(c, c + V(s * hr * .28, -hr * (.85 if e == "flop" else .45), -hr * .1), hr * .2, hr * .22), k=.05),
                  "deep" if e == "flop" else "main", res=24)
        elif e in ("deer", "goat", "horn"):
            c = hc + V(s * hr * .8, hr * .35, hr * .15)
            whole = join(whole, cone(c, c + V(s * hr * .72, hr * (.18 if e != "goat" else -.25), .02), hr * .2, hr * .07), k=.04)
            h0 = hc + V(s * hr * .36, hr * .8, hr * .05)
            if e == "deer":
                a = h0 + V(s * .10, .34, .10)
                m.add(join(cone(h0, a, .034, .028), cone(a, a + V(s * .02, .34, -.10), .028, .012), cone(h0 + V(s * .04, .14, .04), h0 + V(s * .10, .30, -.14), .024, .010),
                           cone(a, a + V(s * .20, .20, .02), .024, .010), k=.02), "horn", res=44)
            elif e == "goat":
                m.add(join(cone(h0, h0 + V(s * .03, .24, .10), .05, .036), cone(h0 + V(s * .03, .24, .10), h0 + V(s * .06, .32, .30), .036, .012), k=.02), "horn", res=30)
            else:
                m.add(join(cone(h0 + V(s * .06, 0, 0), h0 + V(s * .22, .06, -.02), .05, .038), cone(h0 + V(s * .22, .06, -.02), h0 + V(s * .26, .22, -.04), .038, .012), k=.02), "horn", res=26)
        elif e == "tiny":
            whole = join(whole, ball(hc + V(s * hr * .6, hr * .6, .0), hr * .2), k=.03)
    if d.get("wool"):
        rng = np.random.default_rng(3)
        fluff = []
        for _ in range(46):
            q = rng.normal(size=3)
            q /= np.linalg.norm(q)
            if q[1] < -.55:
                continue
            fluff.append(ball(V(q[0] * rf * .84, (yf + yb) / 2 + .02 + q[1] * rf * .82, q[2] * ln * .42), rf * .33))
        fluff.append(ell(hc + V(0, hr * .7, hr * .15), (hr * .75, hr * .5, hr * .7)))
        m.add(join(*fluff, k=.03), "light", res=60)
    if d.get("mane"):
        a, b = hc + V(0, hr * .85, hr * .1), V(0, yf + rf * .9, zf + .02)
        ms = [ell(a + (b - a) * t + V(0, .05 + .06 * np.sin(t * 3.1), .06), (.05, .13, .12)) for t in np.linspace(0, 1, 6)]
        m.add(bumpy(join(*ms, ell(hc + V(0, hr * .7, -hr * .5), (.05, .12, .1)), k=.05), .008, lambda p: np.sin(p[..., 1] * 60 + p[..., 2] * 25)), "deep", res=50)
        m.add(bumpy(join(cone(T, T + V(0, -.1, .16), .05, .09), cone(T + V(0, -.1, .16), T + V(0, -.62, .22), .09, .04), k=.06), .008,
                    lambda p: np.sin(p[..., 0] * 80)), "deep", res=36)
    if d["tail"] == "puff":
        m.add(bumpy(ball(T + V(0, .0, .06), .13 if name != "deer" else .09), .008, lambda p: np.sin(p[..., 0] * 70) * np.sin(p[..., 1] * 70)),
              "light" if name in ("rabbit", "deer", "goat") else "main", res=22)
    if d.get("spikes"):
        rng = np.random.default_rng(5)
        n_s = 150
        pts = []
        for i in range(n_s):
            y = 1 - (i + .5) / n_s * 1.15
            a = i * 2.39996
            r = np.sqrt(max(0, 1 - y * y))
            q = V(np.cos(a) * r, y, np.sin(a) * r)
            if q[1] < -.08 or (q[2] < -.62 and q[1] < .5):
                continue
            pts.append(q)
        spk = []
        for q in pts:
            c = V(q[0] * rb * .92, (yf + yb) / 2 + q[1] * rb * .95, .04 + q[2] * ln * .46)
            spk.append((c, c + (q + V(0, .15, .55)) * .2))
        A = np.array([a for a, _ in spk])
        B = np.array([b for _, b in spk])

        def quills(p):
            out = np.full(p.shape[:-1], 9.0)
            for a, b in zip(A, B, strict=True):
                ba = b - a
                t = np.clip(((p - a) @ ba) / (ba @ ba), 0, 1)
                out = np.minimum(out, length(p - a - t[..., None] * ba) - (.045 - .038 * t))
            return out
        quills.box = (np.minimum(A.min(0), B.min(0)) - .05, np.maximum(A.max(0), B.max(0)) + .05)
        m.add(quills, "deep", key2="light", mix=lambda v, n: np.clip((np.min([length(v - b) for b in B], 0) < .055).astype(float), 0, 1) * .4, res=84, ao=.6)
        whole = join(whole, ell((0, (yf + yb) / 2 + .02, .05), (rb * .97, rb * .98, ln * .48)), k=.05)

    # --- забарвлення: світле черево й груди, темні шкарпетки, кінчик хвоста, плями
    def coat(v, n):
        q = np.zeros(len(v))
        if d.get("bibs"):
            belly = np.clip((-n[:, 1] - .25) * 1.8, 0, 1) * (v[:, 1] < yf + .05)
            chest = np.clip(-n[:, 2] * 1.6 - .35, 0, 1) * (v[:, 1] < hc[1] - hr * .35) * (v[:, 2] < zf + .05)
            muz = np.clip(1.25 - length((v - (hc + V(0, -hr * .62, -hr * .75))) / V(hr * .72, hr * .42, hr * .85)), 0, 1) * 2.2
            q = np.clip(np.maximum(np.maximum(belly, chest), np.clip(muz, 0, 1)), 0, 1)
        if d.get("muzzle"):
            q = np.maximum(q, np.clip((1.3 - length((v - (hc + V(0, -hr * .36, -hr * .72 - sl * .8))) / V(sr * 1.7, sr * 1.6, sr * 1.9))) * 3, 0, 1))
        if tail_tip is not None and d.get("white_tip"):
            q = np.maximum(q, np.clip((.27 - length(v - tail_tip)) * 9, 0, 1))
        if d.get("spots"):
            s = np.sin(v[:, 2] * 27) * np.sin(v[:, 1] * 27 + v[:, 0] * 9)
            q = np.maximum(q, np.clip((s - .62) * 7, 0, 1) * (n[:, 1] > -.1) * (v[:, 1] > yb - .02) * (v[:, 2] > zf))
        return q
    m.add(whole, "main", key2="light", mix=coat, res=74)
    if d.get("patches"):
        sk = whole

        def pat(p):
            s = np.sin(p[..., 2] * 4.4 + 1) + np.sin(p[..., 1] * 5.2 + p[..., 0] * 5 + 2)
            return np.maximum(sk(p) - .006, (.55 - s) * .12)
        pat.box = whole.box
        m.add(pat, "black", res=64)
    if d.get("stripes"):
        sk2 = whole

        def strp(p):
            s = np.sin(p[..., 2] * 26 + np.abs(p[..., 0]) * 4)
            return np.maximum(np.maximum(sk2(p) - .004, (.55 - s) * .02), (yb + .02 - p[..., 1]))
        strp.box = whole.box
        m.add(strp, "deep", res=84)
    if d.get("goatee"):
        c = hc + V(0, -hr * .7, -hr * .6 - sl * .5)
        m.add(cone(c, c + V(0, -.2, .02), .06, .015), "light", res=18)
    # ніс, очі, усмішка
    nz = hc + V(0, -hr * .36 + sr * .42, -hr * .72 - sl - sr * .72)
    if d.get("disc"):
        c = hc + V(0, -hr * .36, -hr * .72 - sl - sr * .75)
        m.add(ell(c, (sr * .95, sr * .82, sr * .35)), "nose", res=22, ao=.2)
        for s in (-1, 1):
            m.add(ell(c + V(s * sr * .34, 0, -sr * .3), (sr * .16, sr * .26, sr * .1)), "deep", res=10, ao=0)
    else:
        m.add(ell(nz, (sr * .52, sr * .38, sr * .36)), "nose", res=16, ao=.2)
    er = hr * (.185 if name not in ("horse", "deer", "cow", "goat") else .2)
    for s in (-1, 1):
        side = .47 if name not in ("horse", "deer", "cow", "goat", "sheep") else .66
        dirv = V(s * side, .16, -np.sqrt(max(0, 1 - side ** 2 - .16 ** 2)))
        c = hc + dirv * V(hr * .98, hr * .92, hr * .95) * .93
        side_dir = dirv / np.linalg.norm(dirv)
        m.add(ell(c, (er, er * 1.15, er * .9)), "white", res=14, ao=.2)
        m.add(ell(c + side_dir * er * .28 + V(-s * er * .1, 0, -er * .12), (er * .78, er * .92, er * .74)), "iris", res=14, ao=0)
        m.add(ell(c + side_dir * er * .55 + V(-s * er * .12, 0, -er * .12), (er * .52, er * .66, er * .5)), "black", res=12, ao=0)
        m.add(ball(c + side_dir * er * .95 + V(-s * er * .05, er * .32, -er * .1), er * .17), "white", res=7, ao=0)
        if name in ("wolf", "bear", "fox"):
            b = c + V(0, er * 1.45, -er * .1)
            m.add(cone(b + V(-s * er * .9, -er * (.35 if name == "wolf" else .05), -er * .35), b + V(s * er * .8, er * .1, er * .2), er * .2, er * .12), "deep", res=12, ao=0)

    # --- лапи з шарнірами
    for bone, s, front in (("arm_l", -1, 1), ("arm_r", 1, 1), ("leg_l", -1, 0), ("leg_r", 1, 0)):
        r = rf if front else rb
        z = zf + .02 if front else zb + .02
        th = d["thick"]
        x = s * r * .52
        top = V(x, leg + r * .55, z)
        m.pivots[bone] = tuple(top)
        if not front:
            hip = V(x, leg + r * .5, z)
            kne = V(x + s * .015, leg * .55, z + .06 + (.05 if d.get("hind") else 0))
            f = join(ell(hip, (r * .42, r * .62, r * .55)), cone(hip, kne, th * 1.35, th), cone(kne, V(x, th * .75, z), th, th * .92),
                     ell((x, th * .62, z - th * (1.4 if d.get("hind") else .45)), (th * 1.05, th * .66, th * (2.4 if d.get("hind") else 1.45))), k=.06)
        else:
            f = join(cone(top, (x, leg * .5, z), th * 1.45, th), cone((x, leg * .5, z), (x, th * .75, z - .01), th, th * .92),
                     ell((x, th * .62, z - th * .5), (th * 1.05, th * .66, th * 1.45)), k=.06)
        f = cut(f, ell((x, -.4, z), (4, .4, 4)), .01)
        sock = d.get("socks")
        key2 = "deep"
        hoof = name in ("horse", "cow", "deer", "sheep", "goat", "pig")
        lim = (leg * .62 if sock else (th * .9 if hoof else -1))
        m.add(f, "deep" if d.get("wool") else "main", key2=key2, bone=bone, res=38,
              mix=lambda v, n, lim=lim, sock=sock: np.clip((lim - v[:, 1]) * (9 if sock else 40), 0, 1))
    return m


def bird(name, d):
    m = Model(name)
    n, bk = d["neck"], d["beak"]
    b = join(ell((0, .50, .02), (.27, .27, .36)), cone((0, .56, .22), (0, .74 if d["tail"] else .60, .50), .15, .05), k=.10)
    hc = V(0, .78 + n, -.24 - n * .15)
    hr = d["head"]
    w = join(b, cone((0, .56, -.12), hc, .17, hr * .8), ball(hc, hr), k=.09)

    def bib(v, nn):
        q = np.clip(-nn[:, 1] * 1.3 - .1, 0, 1) * .8
        return np.maximum(q, np.clip((-nn[:, 2] - .3) * 1.8, 0, 1) * (v[:, 1] < hc[1] - hr * .7)) if d["bib"] else q * .4
    m.add(w, "main", key2="light", mix=bib, res=56)
    if d["tail"]:                                       # пишний хвіст
        fs = [cone((x * .5, .62, .28), (x, .98 - abs(x) * .6, .56), .06, .045) for x in (-.14, -.07, 0, .07, .14)]
        m.add(join(*fs, k=.03), "deep", res=36)
    if bk == "flat":
        m.add(join(ell(hc + V(0, -hr * .22, -hr - .06), (.075, .028, .12)), k=.01), "horn", res=20)
    else:
        m.add(cone(hc + V(0, -hr * .12, -hr * .8), hc + V(0, -hr * .3, -hr - .12), .055, .008), "horn", res=18)
    for s in (-1, 1):
        c = hc + V(s * hr * .62, hr * .18, -hr * .66)
        m.add(ball(c, hr * .24), "black", res=12, ao=0)
        m.add(ball(c + V(s * hr * .06, hr * .09, -hr * .2), hr * .07), "white", res=7, ao=0)
    if d.get("comb"):
        m.add(join(*[ball(hc + V(0, hr * (.95 + .18 * (i == 1)), hr * (i - 1) * .55 - .02), hr * .3) for i in range(3)], k=.03), "accent", res=22)
        m.add(ell(hc + V(0, -hr * .85, -hr * .75), (.035, .06, .035)), "accent", res=14)
    for bone, s in (("arm_l", -1), ("arm_r", 1)):
        pv = V(s * .24, .60, -.05)
        m.pivots[bone] = tuple(pv)
        wing = join(ell(pv + V(s * .025, -.08, .10), (.05, .16, .24)), ell(pv + V(s * .02, -.08, .30), (.03, .08, .14)), k=.05)
        m.add(wing, "main", key2="deep", mix=lambda v, nn: np.clip((v[:, 2] - .08) * 3.5, 0, 1), bone=bone, res=30)
    for bone, s in (("leg_l", -1), ("leg_r", 1)):
        pv = V(s * .1, .30, .03)
        m.pivots[bone] = tuple(pv)
        toes = [cone((s * .1, .02, .03), (s * .1 + x, .016, -.10), .018, .012) for x in (-.05, 0, .05)]
        m.add(join(cone(pv, (s * .1, .02, .03), .026, .018), *toes, k=.015), "horn", bone=bone, res=26)
    return m


def frog():
    m = Model("frog")
    b = join(ell((0, .46, .10), (.42, .34, .46)), ell((0, .62, -.28), (.40, .27, .32)), k=.16)
    for s in (-1, 1):
        b = join(b, ball((s * .22, .86, -.32), .14), k=.06)
    m.add(b, "main", key2="light", mix=lambda v, n: np.clip((-n[:, 1] + .05) * 2, 0, 1) * (v[:, 1] < .56), res=56)
    for s in (-1, 1):
        m.add(ell((s * .23, .88, -.40), (.10, .115, .085)), "white", res=14, ao=.2)
        m.add(ell((s * .235, .88, -.45), (.06, .075, .055)), "black", res=12, ao=0)

    def grin(p):
        x = p[..., 0]
        q = np.sqrt((p[..., 1] - .54 - x * x * .8) ** 2 + (p[..., 2] + .595 - x * x * 1.0) ** 2 + np.maximum(np.abs(x) - .27, 0) ** 2)
        return (q - .016) * .7
    grin.box = (V(-.3, .5, -.63), V(.3, .66, -.45))
    m.add(grin, "deep", res=36, ao=0)
    for bone, s, z in (("arm_l", -1, -.30), ("arm_r", 1, -.30), ("leg_l", -1, .28), ("leg_r", 1, .28)):
        pv = V(s * .32, .42, z)
        m.pivots[bone] = tuple(pv)
        if z < 0:
            f = join(cone(pv, (s * .40, .08, z - .05), .08, .055), ell((s * .42, .04, z - .13), (.11, .035, .11)), k=.05)
        else:
            f = join(ell((s * .42, .30, z), (.13, .17, .28)), cone((s * .46, .2, z + .2), (s * .46, .06, z - .05), .07, .055), ell((s * .48, .035, z - .22), (.12, .03, .2)), k=.05)
        m.add(f, "main", key2="deep", mix=lambda v, n: np.full(len(v), .12), bone=bone, res=34)
    return m


def everything():
    ms = [human("man"), human("oldman", old=True), human("woman", fem=True), human("oldwoman", fem=True, old=True),
          human("boy", child=True, head=.98), human("girl", child=True, fem=True, head=.98), kolobok(), frog()]
    ms += [animal(k, d) for k, d in ANIMALS.items()]
    ms += [bird("bird", dict(neck=-.02, head=.19, beak="cone", tail=0, bib=1)),
           bird("duck", dict(neck=.12, head=.17, beak="flat", tail=0, bib=0)),
           bird("chicken", dict(neck=.10, head=.155, beak="cone", tail=1, bib=0, comb=1))]
    return ms


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[1] / "haviton/bridge/kit/figures.bin"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(bake(everything()))
