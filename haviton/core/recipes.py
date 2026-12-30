"""Готові рецепти скульптора: речі й герої, що часто трапляються у творах різних жанрів (море, замок, місто, космос…).

Чого тут немає — рецепт пише ШІ під час будівництва (agent.py → _sculpt_missing). Перед — у бік −z, y = 0 — земля.
"""
from __future__ import annotations

import math


def box(at, size, color, **k):
    return {"s": "box", "at": at, "size": size, "color": color, **k}


def ball(at, size, color, **k):
    return {"s": "ball", "at": at, "size": size, "color": color, **k}


def cyl(at, size, color, **k):
    return {"s": "cylinder", "at": at, "size": size, "color": color, **k}


def cone(at, size, color, **k):
    return {"s": "cone", "at": at, "size": size, "color": color, **k}


def tube(path, r, color, r2=None, **k):
    return {"s": "tube", "path": path, "r": r, "r2": r if r2 is None else r2, "color": color, **k}


def plate(points, at, color, thick=0.05, **k):
    return {"s": "plate", "points": points, "at": at, "color": color, "thick": thick, **k}


def ring(r, r2, at, color, **k):
    return {"s": "torus", "r": r, "r2": r2, "at": at, "color": color, **k}


def eyes(x, y, z, d, white="#fbfaf5", black="#14110f"):
    return [ball([x, y, z], [d, d * 1.15, d * .8], white, mirror=True), ball([x * 1.02, y, z - d * .32], [d * .55, d * .7, d * .35], black, mirror=True),
            ball([x * 1.0 + d * .1, y + d * .22, z - d * .5], [d * .18] * 3, white, mirror=True)]


def R(*parts):
    flat = []

    def walk(x):
        for q in x:
            walk(q) if isinstance(q, list) else flat.append(q)
    walk(parts)
    names = {}
    for p in flat:                                       # кольори можна писати прямо у частинах
        names.setdefault(p["color"], p["color"])
    return {"colors": names, "parts": flat}


# ------------------------------------------------------------------ море
def ship():
    hull, deck, sail, dark, gold = "#6b4423", "#a87b4a", "#efe6d0", "#3a2616", "#d9a93a"
    side = [[-4.6, 1.9], [-4.2, .3], [-3.2, -.5], [2.6, -.5], [4.2, .6], [5.4, 2.3], [3.6, 1.7], [-2.2, 1.5], [-2.4, 2.4]]
    pr = [plate([[x, y] for x, y in side], [w, .9, 0], hull, .22, rot=[0, 90, 0], mirror=True) for w in (1.25,)]
    keel = [box([0, .75, .3], [2.4, 1.0, 7.2], hull, bevel=.3), box([0, .55, -3.7], [1.5, .8, 2.0], hull, bevel=.3)]
    decks = [box([0, 2.25, .2], [2.5, .12, 6.6], deck), box([0, 2.95, 3.7], [2.6, 1.2, 1.9], hull, bevel=.08), box([0, 3.6, 3.7], [2.8, .1, 2.1], deck),
             box([0, 2.45, -3.6], [1.7, .5, 1.6], deck)]
    masts = []
    for z, h in ((-1.9, 7.6), (1.2, 8.8)):
        masts += [cyl([0, 2 + h / 2, z], [.26, h, .26], dark), cyl([0, 2.2 + h * .62, z], [4.4, .12, .12], dark), cyl([0, 2.2 + h * .30, z], [4.8, .12, .12], dark),
                  cyl([0, 2.2 + h * .90, z], [3.4, .1, .1], dark)]
        for y0, y1, w0 in ((.31, .61, 2.25), (.64, .89, 2.0)):
            masts.append({"s": "ball", "at": [0, 2.2 + h * (y0 + y1) / 2, z - .22], "size": [w0 * 1.95, h * (y1 - y0) * 1.16, .55], "color": sail})
        masts.append(plate([[0, 0], [1.1, .22], [0, .5]], [0, 2 + h - .5, z], "#a3202a", .03, rot=[0, 90, 0]))
    bits = [tube([[0, 2.5, -4.4], [0, 3.5, -6.6]], .1, dark, .05), box([.75, 3.0, 4.68], [.5, .5, .06], gold, mirror=True), box([0, 3.0, 4.68], [.5, .5, .06], gold),
            cyl([1.32, 1.75, -1.8], [.3, .3, .3], dark, rot=[0, 0, 90], repeat={"n": 4, "step": [0, 0, 1.15]}, mirror=True),
            box([1.33, 2.62, .2], [.08, .1, 6.6], deck, mirror=True), box([1.33, 2.42, -2.9], [.08, .4, .08], deck, repeat={"n": 8, "step": [0, 0, .9]}, mirror=True),
            tube([[1.3, 2.4, -1.4], [0, 8.4, -1.9]], .03, dark, mirror=True), tube([[1.3, 2.4, 1.8], [0, 9.4, 1.2]], .03, dark, mirror=True)]
    return R(pr, keel, decks, masts, bits)


def boat():
    w, d = "#8a5c33", "#5b3a1f"
    return R({"s": "ball", "at": [0, .42, 0], "size": [1.3, .9, 3.4], "color": w}, box([0, .66, 0], [1.0, .5, 2.6], d, bevel=.2), ring(.62, .06, [0, .82, 0], w),
             box([0, .74, .5], [1.1, .07, .32], w), box([0, .74, -.6], [1.0, .07, .32], w), tube([[.55, .85, .1], [1.7, .35, .4]], .04, w, mirror=True),
             ball([1.75, .33, .42], [.5, .06, .24], w, mirror=True))


def lighthouse():
    a, b, g = "#f2efe8", "#b8322e", "#33363c"
    p = [cyl([0, .4, 0], [4.4, .8, 4.4], "#8b8780")]
    for i in range(6):
        r0 = 3.0 - i * .24
        p.append(cyl([0, 1.5 + i * 1.4, 0], [r0, 1.4, r0], a if i % 2 else b, r=1, r2=(r0 - .24) / r0))
    return R(p, cyl([0, 9.35, 0], [2.5, .2, 2.5], g), cyl([0, 9.95, 0], [1.2, 1.1, 1.2], "#ffd873", glow=True), cone([0, 10.95, 0], [2.0, 1.0, 2.0], b), ball([0, 11.5, 0], [.25] * 3, g),
             tube([[1.15, 9.4, 0], [1.15, 10.0, 0]], .03, g, repeat={"n": 12, "ring": True}), ring(1.15, .035, [0, 10.0, 0], g), box([0, 1.7, -1.42], [.9, 1.8, .2], "#5a3b22"),
             box([0, 4.6, -1.22], [.45, .7, .2], "#7fb4d6"), box([0, 7.0, -1.0], [.4, .6, .2], "#7fb4d6"))


def dock():
    w, d = "#8d6a45", "#5a4028"
    return R(box([0, .55, -3], [2.2, .08, .36], w, repeat={"n": 17, "step": [0, 0, .4]}), box([.95, .45, .2], [.14, .14, 6.8], d, mirror=True),
             cyl([1.0, .35, -2.9], [.2, 1.5, .2], d, repeat={"n": 4, "step": [0, 0, 2.0]}, mirror=True))


def anchor():
    c = "#4a4f57"
    return R(cyl([0, .9, 0], [.14, 1.5, .14], c), ring(.16, .045, [0, 1.75, 0], c, rot=[90, 0, 0]), cyl([0, 1.4, 0], [.9, .1, .1], c), tube([[0, .15, 0], [.4, .25, 0], [.62, .62, 0]], .08, c, .05, mirror=True),
             cone([.64, .72, 0], [.24, .26, .1], c, mirror=True))


def cannon():
    c, w = "#33363b", "#7a5230"
    return R(tube([[0, .62, .55], [0, .72, -.95]], .24, c, .17), ring(.19, .05, [0, .73, -.95], c, rot=[86, 0, 0]), ball([0, .6, .78], [.18] * 3, c), box([.2, .36, .2], [.1, .36, 1.2], w, mirror=True),
             cyl([.34, .26, -.2], [.5, .1, .5], w, rot=[0, 0, 90], mirror=True), cyl([.34, .2, .6], [.38, .1, .38], w, rot=[0, 0, 90], mirror=True))


def shark():
    a, b = "#64788c", "#e8edf0"
    return R(ball([0, .8, 0], [.85, .8, 2.8], a, join="b"), ball([0, .62, -.2], [.72, .55, 2.2], b, join="b"), tube([[0, .8, 1.0], [0, .85, 1.9]], .26, a, .08, join="b"),
             plate([[0, 0], [.7, 0], [.62, .62]], [0, 1.1, -.35], a, .07, rot=[0, -90, 0]), plate([[0, 0], [.55, .85], [.2, .05], [.45, -.55]], [0, .85, 1.75], a, .06, rot=[0, -90, 0]),
             plate([[0, 0], [.85, -.35], [.25, .3]], [.3, .6, -.3], a, .05, rot=[70, 0, 0], mirror=True), eyes(.3, .92, -1.02, .13), box([0, .56, -1.12], [.42, .05, .16], "#7a2a30"))


def fish():
    a, b = "#f08a24", "#fbe3bd"
    return R(ball([0, .45, 0], [.34, .56, .9], a, join="b"), ball([0, .36, -.05], [.28, .34, .6], b, join="b"), plate([[0, 0], [.38, .3], [.28, 0], [.38, -.3]], [0, .45, .36], a, .04, rot=[0, -90, 0]),
             plate([[-.2, 0], [.25, 0], [.12, .22]], [0, .68, 0], a, .03, rot=[0, -90, 0]), eyes(.13, .52, -.3, .11))


def mermaid():
    sk, hr, t, d = "#f2c9a5", "#b5472a", "#2f9e94", "#1f6f7a"
    return R(ball([0, 1.36, 0], [.36, .4, .37], sk, join="h"), ball([0, 1.27, -.06], [.27, .22, .26], sk, join="h"), eyes(.075, 1.38, -.155, .075), ball([0, 1.31, -.19], [.045] * 3, sk), ball([0, 1.245, -.175], [.09, .025, .03], "#c2504a"),
             ball([0, 1.45, .035], [.42, .38, .4], hr, join="v"), tube([[.17, 1.42, .06], [.21, 1.15, .1], [.17, .9, .13]], .085, hr, .035, join="v", mirror=True), ball([0, 1.2, .16], [.34, .55, .2], hr, join="v"), ball([.13, 1.56, -.1], [.12, .1, .06], "#f0b83a"),
             tube([[0, 1.18, .02], [0, 1.0, 0], [0, .78, 0]], .1, sk, .115, join="t"), tube([[-.12, 1.09, 0], [.12, 1.09, 0]], .055, sk, join="t"), ball([.065, 1.01, -.085], [.13, .12, .09], "#d76aa0", mirror=True),
             tube([[0, .78, 0], [0, .55, -.02], [0, .3, .06], [0, .16, .26]], .15, t, .05, join="f"), ring(.13, .022, [0, .79, 0], "#f0b83a"), plate([[0, 0], [.34, .16], [.3, .0], [.12, -.06]], [0, .15, .3], d, .035, rot=[62, 0, 0], mirror=True),
             tube([[.14, 1.09, 0], [.27, .93, -.04], [.3, .78, -.14]], .043, sk, .033, bone="arm_r", mirror=True), ball([.3, .755, -.16], [.07] * 3, sk, bone="arm_r", mirror=True))


def octopus():
    a, b = "#a8456b", "#e6a3b6"
    arms = [tube([[.25, .35, 0], [.6, .16, 0], [1.0, .1, .12], [1.35, .3, .1]], .15, a, .04, repeat={"n": 8, "ring": True}, join="b")]
    return R(ball([0, .95, .1], [1.0, 1.15, 1.05], a, join="b"), ball([0, .45, 0], [.7, .5, .7], a, join="b"), arms, eyes(.25, .75, -.4, .26), ball([0, .5, -.38], [.2, .08, .1], b))


# ------------------------------------------------------------------ замок і чари
def tower(x=0.0, z=0.0, h=7.0, w=2.6, roof="#7a2f38", stone="#a8a297", dark="#6f6a62", flag=True):
    p = [cyl([x, h / 2, z], [w, h, w], stone, r=1, r2=.92), cyl([x, h + .15, z], [w * 1.16, .7, w * 1.16], stone), cyl([x, .3, z], [w * 1.14, .6, w * 1.14], dark)]
    p += [box([x + math.cos(a) * w * .53, h + .72, z + math.sin(a) * w * .53], [.42, .5, .42], stone, rot=[0, -math.degrees(a), 0]) for a in (i * math.pi / 4 for i in range(8))]
    p += [cone([x, h + 1.9, z], [w * 1.12, 2.8, w * 1.12], roof), box([x, h * .62, z - w * .47], [.34, .95, .2], "#2a2f3a"), box([x, h * .3, z - w * .485], [.3, .7, .2], "#2a2f3a")]
    if flag:
        p += [tube([[x, h + 3.1, z], [x, h + 4.4, z]], .035, dark), plate([[0, 0], [1.0, .2], [0, .5]], [x, h + 3.85, z], "#d9a93a", .03)]
    return p


def castle():
    s, d, r = "#aaa499", "#6f6a62", "#7a2f38"
    p = []
    for x, z, h in ((-5, -4, 6.5), (5, -4, 6.5), (-5, 4, 6.5), (5, 4, 6.5)):
        p += tower(x, z, h, 2.5, r, s, d, flag=z < 0)
    for at, sz in (([-3.3, 2.2, -4], [2.6, 4.4, .9]), ([3.3, 2.2, -4], [2.6, 4.4, .9]), ([0, 2.2, 4], [8, 4.4, .9]), ([-5, 2.2, 0], [.9, 4.4, 6]), ([5, 2.2, 0], [.9, 4.4, 6])):
        p.append(box(at, sz, s, bevel=.04))
    p += [box([x, 4.65, -4], [.5, .5, .9], s) for x in (-4, -3, -2, 2, 3, 4)] + [box([x, 4.65, 4], [.5, .5, .9], s) for x in (-3.5, -2.1, -.7, .7, 2.1, 3.5)]
    p += [box([0, 4.1, -4], [4.2, 1.7, 1.5], s, bevel=.05), box([0, 1.7, -4.05], [2.6, 3.4, 1.1], "#4a3020"), cyl([0, 3.3, -4.05], [2.6, 1.1, 2.6], "#4a3020", rot=[90, 0, 0]),
          box([0, 4.0, 1.2], [5.4, 8.0, 4.0], s, bevel=.08), {"s": "prism", "at": [0, 9.4, 1.2], "size": [6.2, 2.8, 4.8], "color": r}]
    p += [box([x, y, -.85], [.6, 1.1, .15], "#e9c46a", glow=True) for x in (-1.6, 0, 1.6) for y in (5.6,)]
    p += tower(0, 1.6, 10.5, 2.2, r, s, d)
    return R(p[:90])


def dragon():
    a, b, h, w = "#3f7a46", "#d9c27a", "#e9dcc0", "#2f5a36"
    wing = [[0, 0], [.6, 1.3], [2.6, 1.9], [2.35, 1.1], [2.75, .3], [1.9, .25], [1.65, -.45], [.9, -.05], [.3, -.5]]
    p = [ball([0, 1.35, .2], [1.35, 1.35, 2.3], a, join="b"), ball([0, 1.15, .0], [1.05, 1.1, 1.8], b, join="b"),
         tube([[0, 1.7, -.7], [0, 2.4, -1.25], [0, 3.0, -1.35]], .42, a, .26, join="b"), ball([0, 3.15, -1.55], [.72, .6, .8], a, join="b"), ball([0, 3.02, -2.0], [.5, .38, .75], a, join="b"),
         tube([[0, 1.2, 1.1], [.1, .75, 2.0], [.5, .4, 2.8], [1.1, .35, 3.4]], .45, a, .08, join="b"),
         tube([[.5, 1.1, -.45], [.58, .55, -.6], [.58, .1, -.75]], .24, a, .15, bone="arm_r", mirror=True), tube([[.55, 1.1, .9], [.68, .6, 1.0], [.66, .1, .85]], .34, a, .18, bone="leg_r", mirror=True)]
    p += [cone([x, .1, z], [.1, .1, .3], h, rot=[-90, 0, 0], mirror=True, bone=bn) for bn, zz, xs in (("arm_r", -1.0, (.46, .58, .7)), ("leg_r", .55, (.52, .66, .8))) for x in xs for z in (zz,)]
    p += [plate(wing, [.4, 1.75, .1], w, .05, rot=[0, 12, 18], mirror=True), tube([[.45, 1.75, .05], [.9, 3.1, .0], [2.6, 4.25, -.4]], .09, a, .03, mirror=True),
          tube([[.2, 3.38, -1.35], [.32, 3.75, -1.05], [.3, 3.95, -.75]], .09, h, .02, mirror=True), eyes(.25, 3.27, -1.8, .2, white="#ffd23f")]
    p += [cone([0, y, z], [.12, .34, .3], b, rot=[rx, 0, 0]) for y, z, rx in ((3.45, -1.15, 40), (2.95, -.95, 50), (2.35, -.65, 45), (2.1, -.1, 10), (2.08, .45, 0), (1.9, .95, -15), (1.45, 1.55, -30), (1.0, 2.1, -30))]
    p += [ball([.13, 3.1, -2.36], [.09] * 3, "#1b1b1b", mirror=True)]
    return R(p)


def throne():
    r, g = "#8f1f2b", "#d9a93a"
    return R(box([0, .3, 0], [1.3, .6, 1.2], g, bevel=.05), box([0, .66, -.05], [1.05, .16, 1.0], r, bevel=.06), box([0, 1.5, .5], [1.3, 1.9, .2], g, bevel=.05), box([0, 1.4, .39], [1.0, 1.4, .1], r, bevel=.05),
             box([.6, .9, -.05], [.16, .14, 1.1], g, mirror=True), ball([.6, 1.0, -.6], [.24] * 3, g, mirror=True), cone([.55, 2.65, .5], [.24, .45, .24], g, mirror=True), cone([0, 2.75, .5], [.3, .65, .3], g))


def cauldron():
    k = "#2c2f34"
    return R(ball([0, .62, 0], [1.2, 1.0, 1.2], k), cyl([0, 1.0, 0], [1.0, .12, 1.0], k), cyl([0, 1.05, 0], [.86, .05, .86], "#58c24a", glow=True), ball([.2, 1.1, .1], [.2] * 3, "#8ff07a", glow=True), ball([-.2, 1.09, -.1], [.14] * 3, "#8ff07a", glow=True),
             tube([[.4, .4, 0], [.52, 0, 0]], .06, k, repeat={"n": 3, "ring": True}), tube([[.7, .05, .2], [-.7, .12, -.2]], .09, "#6b4423"), tube([[.6, .1, -.35], [-.6, .05, .35]], .09, "#6b4423"), cone([.15, .2, -.55], [.24, .4, .2], "#ff8a1f", glow=True), cone([-.25, .18, -.5], [.2, .34, .18], "#ffb52e", glow=True))


def chicken_hut():
    w, d, r = "#8a6038", "#5b3c22", "#6e5a3a"
    p = [box([0, 3.6 + i * .3, 0], [3.4 + .12 * (i % 2), .28, 3.0 + .12 * (i % 2)], w, bevel=.1) for i in range(8)]
    p += [{"s": "prism", "at": [0, 6.75, 0], "size": [4.4, 2.0, 4.2], "color": r}, box([0, 4.4, -1.58], [.9, 1.7, .1], d), box([1.1, 4.7, -1.58], [.6, .6, .1], "#ffcf5a", glow=True, mirror=True), box([1.0, 7.4, .4], [.5, 1.2, .5], "#8d8a84"), box([0, 3.35, 0], [3.7, .22, 3.3], d)]
    p += [tube([[.8, 3.3, 0], [.95, 1.9, .5], [.85, .5, -.1]], .26, "#d9a33a", .13, mirror=True)] + [tube([[.85, .4, -.1], [.85 + x, .06, -.1 + z]], .11, "#d9a33a", .05, mirror=True) for x, z in ((-.35, -.6), (0, -.75), (.35, -.6), (0, .5))]
    return R(p)


def statue():
    s, d = "#b9b5ab", "#8a867c"
    return R(box([0, .35, 0], [1.5, .7, 1.5], d, bevel=.06), box([0, .8, 0], [1.2, .25, 1.2], s, bevel=.05), tube([[0, 1.0, 0], [0, 2.1, 0]], .32, s, .24, join="b"), ball([0, 2.55, 0], [.42, .5, .44], s, join="h"),
             tube([[.28, 2.1, 0], [.5, 1.6, -.1], [.25, 1.45, -.4]], .11, s, .08, mirror=True, join="b"), tube([[0, 2.2, 0], [0, 2.4, 0]], .12, s, join="b"))


def ghost():
    a = "#eef3fb"
    return R(ball([0, 1.15, 0], [.9, 1.1, .8], a, join="b"), tube([[0, .9, 0], [0, .35, .12]], .4, a, .3, join="b"), ball([.24, .2, .05], [.34, .4, .34], a, join="b", mirror=True), ball([0, .15, .25], [.34, .4, .34], a, join="b"),
             tube([[.4, 1.05, 0], [.75, 1.15, -.3]], .12, a, .07, join="b", mirror=True), ball([.17, 1.28, -.36], [.15, .22, .1], "#1d2230", mirror=True), ball([0, 1.0, -.38], [.16, .2, .08], "#1d2230"))


def skeleton():
    b = "#ece6d6"
    return R(ball([0, 1.55, 0], [.34, .38, .36], b), box([0, 1.36, -.06], [.2, .1, .2], b), ball([.075, 1.57, -.15], [.1, .11, .08], "#1b1b1b", mirror=True), tube([[0, .85, 0], [0, 1.35, 0]], .045, b),
             ring(.17, .025, [0, 1.22, 0], b), ring(.18, .025, [0, 1.12, 0], b), ring(.16, .025, [0, 1.02, 0], b), ball([0, .84, 0], [.36, .16, .2], b), tube([[-.24, 1.3, 0], [.24, 1.3, 0]], .035, b),
             tube([[.25, 1.28, 0], [.3, 1.0, 0], [.3, .74, -.08]], .035, b, bone="arm_r", mirror=True), tube([[.1, .82, 0], [.11, .45, -.02], [.11, .05, 0]], .045, b, bone="leg_r", mirror=True), box([.11, .03, -.06], [.1, .06, .24], b, bone="leg_r", mirror=True))


def monster():
    a, b = "#5d7f45", "#c9d48a"
    return R(ball([0, 1.25, 0], [1.5, 1.6, 1.2], a, join="b"), ball([0, 1.05, -.22], [1.1, 1.15, .95], b, join="b"), ball([0, 2.15, -.05], [1.0, .85, .9], a, join="b"), eyes(.24, 2.28, -.42, .26, white="#ffe15a"),
             box([0, 1.95, -.46], [.5, .12, .14], "#3a1518"), cone([.14, 1.96, -.53], [.08, .14, .06], "#fbfaf5", mirror=True), tube([[.35, 2.5, 0], [.55, 2.85, .05]], .11, "#e9dcc0", .02, mirror=True), ball([0, 2.08, -.52], [.26, .2, .2], a),
             tube([[.7, 1.7, 0], [1.0, 1.1, -.1], [.95, .6, -.25]], .24, a, .2, bone="arm_r", mirror=True), tube([[.36, .7, 0], [.4, .15, -.05]], .3, a, .24, bone="leg_r", mirror=True), ball([.4, .1, -.18], [.5, .22, .66], a, bone="leg_r", mirror=True))


def snowman():
    w = "#f7fafd"
    return R(ball([0, .5, 0], [1.15, 1.05, 1.15], w), ball([0, 1.25, 0], [.85, .8, .85], w), ball([0, 1.82, 0], [.6, .58, .6], w), cone([0, 1.82, -.42], [.12, .36, .12], "#ef7d1a", rot=[-90, 0, 0]), ball([.11, 1.92, -.26], [.08] * 3, "#17181a", mirror=True),
             ball([0, 1.4, -.4], [.09] * 3, "#17181a"), ball([0, 1.2, -.42], [.09] * 3, "#17181a"), tube([[.38, 1.3, 0], [.95, 1.65, -.1]], .035, "#5a4028", .02, mirror=True), cyl([0, 2.1, 0], [.72, .05, .72], "#23262b"), cyl([0, 2.3, 0], [.46, .4, .46], "#23262b"),
             ring(.33, .07, [0, 1.56, 0], "#c22b2f"), tube([[.2, 1.55, -.28], [.24, 1.1, -.42]], .07, "#c22b2f"))


# ------------------------------------------------------------------ місто
def building(h=12.0, w=7.0, d=6.0, wall="#c9b8a2", trim="#efe8da", glass="#5d86a6", floors=4, roof="#5a4a44", shop=True):
    fl = h / floors
    p = [box([0, h / 2, 0], [w, h, d], wall, bevel=.05), box([0, h + .15, 0], [w + .5, .35, d + .5], trim, bevel=.05), box([0, h + .5, 0], [w * .5, .5, d * .4], roof)]
    n = max(2, int(w / 1.7))
    st = w / n
    for f in range(1 if shop else 0, floors):
        y = fl * (f + .52)
        for z, s in ((-d / 2 - .02, 1), (d / 2 + .02, -1)):
            p += [box([-w / 2 + st / 2, y, z], [st * .56, fl * .56, .12], trim, repeat={"n": n, "step": [st, 0, 0]}), box([-w / 2 + st / 2, y, z - .05 * s], [st * .44, fl * .46, .12], glass, repeat={"n": n, "step": [st, 0, 0]})]
        m = max(2, int(d / 1.9))
        p += [box([w / 2 + .02, y, -d / 2 + d / m / 2], [.12, fl * .5, d / m * .46], glass, repeat={"n": m, "step": [0, 0, d / m]}, mirror=True)]
    if shop:
        p += [box([0, fl * .42, -d / 2 - .04], [w * .84, fl * .6, .12], glass), box([w * .22, fl * .38, -d / 2 - .1], [.95, fl * .7, .1], "#4a3324"), box([0, fl * .88, -d / 2 - .45], [w * .9, .1, .95], "#b8443a", rot=[14, 0, 0]), box([0, fl * .99, -d / 2 - .06], [w * 1.0, .14, .2], trim)]
    return R(p)


def facade(seed=0, modern=False):
    """Граматика форм: будинок складається за правилами — цоколь, поверхи, ритм вікон, балкони, карниз, дах. seed — який саме."""
    import random
    rnd = random.Random(seed * 7919 + (17 if modern else 3))
    w, d = rnd.choice([7.0, 8.5, 10.0, 12.0]), rnd.choice([6.5, 7.5, 8.5])
    if modern:
        floors, fh = rnd.randint(8, 15), 2.9
        wall, trim, glass = rnd.choice([("#7f8a94", "#aeb8c0", "#3f5f7a"), ("#d9dcdc", "#f3f4f2", "#4a7391"), ("#6a5148", "#8d7467", "#54788f"), ("#8c3f34", "#b86a5b", "#6b8ea6")])
    else:
        floors, fh = rnd.randint(3, 6), 3.0
        wall, trim, glass = rnd.choice([("#d8b27a", "#f7efdf", "#53788f"), ("#b9705a", "#f1e2cc", "#4f7186"), ("#9fb0a0", "#f4f1e6", "#547b8c"), ("#d7a5a0", "#fbf3ea", "#5a7f94"), ("#c9c0ae", "#ffffff", "#587d92")])
    base, h = 3.6, 3.6 + floors * fh
    n = max(2, int(w / 2.0))
    st, m = w / n, max(2, int(d / 2.2))
    p = [box([0, h / 2, 0], [w, h, d], wall, bevel=.05), box([0, base - .1, 0], [w + .35, .28, d + .35], trim, bevel=.04), box([0, .3, 0], [w + .2, .6, d + .2], "#6d6863")]
    # цоколь: вітрини, двері, навіс
    p += [box([-w * .24, 1.75, -d / 2 - .05], [w * .38, 2.1, .12], "#c9a06a"), box([-w * .24, 1.75, -d / 2 - .1], [.09, 2.1, .1], trim), box([-w * .24, 2.25, -d / 2 - .1], [w * .38, .08, .1], trim), box([-w * .24, .75, -d / 2 - .1], [w * .4, .16, .22], trim), box([w * .3, 1.75, -d / 2 - .05], [w * .28, 2.1, .12], glass), box([w * .05, 1.45, -d / 2 - .08], [1.15, 2.4, .12], "#4a3324"),
          box([-w * .24, 3.0, -d / 2 - .5], [w * .42, .1, 1.0], rnd.choice(["#b8443a", "#2f6b5a", "#d49a3a", "#3a5a8c"]), rot=[14, 0, 0])]
    up = {"n": floors, "step": [0, fh, 0]}
    y = base + fh * .52
    if modern and rnd.random() < .5:             # скляні стрічки від краю до краю
        for z in (-d / 2 - .04, d / 2 + .04):
            p.append(box([0, y, z], [w * .94, fh * .52, .1], glass, repeat=up))
        p += [box([w / 2 + .04, y, 0], [.1, fh * .52, d * .92], glass, repeat=up, mirror=True), box([-w / 2 + st, h / 2 + base / 2, -d / 2 - .1], [.12, h - base, .12], trim, repeat={"n": max(1, n - 1), "step": [st, 0, 0]})]
    else:                                        # окремі вікна з лиштвою, ритм за шириною
        tall = .62 if rnd.random() < .5 else .5
        for i in range(n):
            x = -w / 2 + st * (i + .5)
            p += [box([x, y, -d / 2 - .03], [st * .56, fh * (tall + .1), .1], trim, repeat=up), box([x, y, -d / 2 - .08], [st * .42, fh * tall, .08], glass, repeat=up), box([x, y, d / 2 + .04], [st * .42, fh * tall, .08], glass, repeat=up)]
        for i in range(m):
            p.append(box([w / 2 + .04, y, -d / 2 + d / m * (i + .5)], [.08, fh * tall, d / m * .42], glass, repeat=up, mirror=True))
        lit = rnd.sample(range(n * floors), min(5, n * floors))       # кілька вікон світиться
        p += [box([-w / 2 + st * (k % n + .5), y + fh * (k // n), -d / 2 - .1], [st * .42, fh * tall, .08], "#ffdc8f", glow=True) for k in lit]
    if rnd.random() < .7:                        # балкони
        x = -w / 2 + st * (rnd.randrange(n) + .5)
        k = {"n": max(1, floors - 1), "step": [0, fh, 0]}
        p += [box([x, base + fh * 1.12, -d / 2 - .55], [st * .92, .12, 1.0], trim, repeat=k), box([x, base + fh * 1.42, -d / 2 - 1.0], [st * .92, .09, .07], "#3a3d42", repeat=k), box([x, base + fh * 1.27, -d / 2 - 1.0], [st * .92, .05, .05], "#3a3d42", repeat=k)]
    if not modern:
        p.append(box([0, base + fh, 0], [w + .16, .14, d + .16], trim, repeat={"n": max(1, floors - 1), "step": [0, fh, 0]}))
    p.append(box([0, h + .15, 0], [w + .55, .32, d + .55], trim, bevel=.05))
    kind = rnd.choice(["flat", "garden", "tower"] if modern else ["gable", "mansard", "flat", "corner"])
    red = rnd.choice(["#8a4236", "#6b4a3e", "#59616b"])
    if kind == "gable":
        p += [{"s": "prism", "at": [0, h + 1.5, 0], "size": [w + .7, 2.6, d + .7], "color": red}, box([w * .28, h + 2.4, d * .15], [.7, 1.8, .7], "#9a5a48")]
    elif kind == "mansard":
        p += [box([0, h + 1.0, 0], [w * .94, 1.7, d * .94], red, bevel=.35), box([0, h + 1.95, 0], [w * .7, .25, d * .7], "#4a4542")]
        p += [box([-w / 2 + st * (i + .5), h + 1.05, -d * .47 - .05], [st * .4, .95, .3], trim) for i in range(n)] + [box([-w / 2 + st * (i + .5), h + 1.05, -d * .47 - .21], [st * .28, .7, .06], glass) for i in range(n)]
    elif kind == "corner":
        p += [cyl([w / 2 - .6, h / 2 + .8, -d / 2 + .6], [2.4, h + 1.6, 2.4], wall), cone([w / 2 - .6, h + 2.8, -d / 2 + .6], [3.0, 2.6, 3.0], red), box([0, h + .5, 0], [w * .5, .5, d * .5], "#4a4542")]
    elif kind == "garden":
        p += [box([0, h + .45, 0], [w * .9, .25, d * .9], "#5d7f45")] + [ball([rnd.uniform(-w * .36, w * .36), h + .95, rnd.uniform(-d * .34, d * .34)], [1.5, 1.2, 1.5], rnd.choice(["#4c7a35", "#5f8f3f"])) for _ in range(5)]
    elif kind == "tower":
        p += [box([0, h + 1.7, 0], [w * .6, 3.2, d * .6], wall, bevel=.05), box([0, h + 1.8, -d * .3 - .04], [w * .5, 1.6, .08], glass), box([0, h + 3.4, 0], [w * .66, .25, d * .66], trim), cyl([0, h + 5.4, 0], [.12, 4.0, .12], "#50555c"), ball([0, h + 7.4, 0], [.24] * 3, "#ff5a4a", glow=True)]
    else:
        p += [box([0, h + .55, 0], [w * .3, .7, d * .35], "#4f5257"), cyl([-w * .3, h + 1.1, d * .2], [1.5, 1.7, 1.5], "#7c6a58"), cone([-w * .3, h + 2.2, d * .2], [1.7, .6, 1.7], "#5a4a3e")]
    return R(p)


def house_modern():
    return R(box([0, 1.5, 0], [7, 3, 5.4], "#e9dfcc", bevel=.05), {"s": "prism", "at": [0, 4.0, 0], "size": [7.9, 2.1, 6.4], "color": "#8a4236"}, box([0, 1.1, -2.72], [1.0, 2.1, .1], "#6b3f26"), box([2.1, 1.65, -2.72], [1.4, 1.2, .1], "#6f9dbd", mirror=True),
             box([2.1, 1.65, -2.70], [1.62, 1.42, .1], "#ffffff", mirror=True), box([2.1, 1.65, -2.78], [.06, 1.2, .06], "#ffffff", mirror=True), box([3.52, 1.65, 0], [.1, 1.2, 1.5], "#6f9dbd", mirror=True), box([1.9, 4.8, .8], [.6, 1.4, .6], "#9a5a48"), box([0, .12, -3.2], [1.6, .24, 1.0], "#b5b0a6"))


def cottage():
    w, b, r = "#efe4cc", "#5a3a24", "#9a4a34"
    beams = [box([x, 1.5, -2.42], [.16, 3.0, .1], b, mirror=x != 0) for x in (2.9, 1.0)] + [box([0, 2.95, -2.42], [6.0, .16, .1], b), box([0, .1, -2.42], [6.0, .2, .1], b), box([1.95, 1.0, -2.42], [2.2, .14, .1], b, rot=[0, 0, 32], mirror=True)]
    beams += [box([2.92, 1.5, z], [.1, 3.0, .16], b, mirror=True) for z in (-2.3, 0, 2.3)] + [box([2.92, 1.6, 0], [.1, .14, 4.8], b, mirror=True)]
    return R(box([0, 1.5, 0], [5.8, 3, 4.8], w, bevel=.04), box([0, .2, 0], [6.1, .4, 5.1], "#8f8a80", bevel=.06), {"s": "prism", "at": [0, 4.25, 0], "size": [6.8, 2.6, 6.0], "color": r}, box([0, 3.5, -2.75], [6.8, .1, .5], "#7c3a28", rot=[41, 0, 0]), beams,
             box([0, 1.15, -2.46], [1.0, 2.0, .1], "#4a6b4a"), box([1.95, 1.85, -2.47], [1.0, .95, .1], "#ffd98a", glow=True, mirror=True), box([1.95, 1.85, -2.53], [.07, .95, .05], b, mirror=True), box([1.95, 1.85, -2.53], [1.0, .07, .05], b, mirror=True),
             box([1.7, 5.3, .7], [.7, 1.7, .7], "#8f8a80", bevel=.05), box([1.95, 1.28, -2.6], [1.2, .2, .3], b, mirror=True), ball([1.75, 1.45, -2.62], [.22] * 3, "#d8434a", mirror=True), ball([2.1, 1.46, -2.62], [.22] * 3, "#f0b83a", mirror=True))


def car(c="#c43a34"):
    g, k = "#8fc1dc", "#1e2024"
    wheel = [cyl([.78, .34, z], [.68, .26, .68], k, rot=[0, 0, 90], mirror=True) for z in (-1.25, 1.25)] + [cyl([.92, .34, z], [.36, .04, .36], "#c9ccd1", rot=[0, 0, 90], mirror=True) for z in (-1.25, 1.25)]
    return R(box([0, .66, 0], [1.75, .56, 4.0], c, bevel=.16), box([0, 1.16, .2], [1.5, .62, 2.0], g, bevel=.2), box([0, 1.46, .22], [1.34, .1, 1.5], c, bevel=.04), wheel, box([.6, .72, -2.0], [.34, .2, .1], "#fff3c4", glow=True, mirror=True), box([.62, .74, 2.0], [.32, .16, .1], "#ff4a3a", glow=True, mirror=True),
             box([0, .45, -2.02], [1.6, .16, .12], "#c9ccd1"), box([0, .45, 2.02], [1.6, .16, .12], "#c9ccd1"), box([.74, 1.12, .2], [.05, .66, .1], c, mirror=True))


def bus():
    y, g, k = "#e8b52c", "#8fc1dc", "#1e2024"
    return R(box([0, 1.5, 0], [2.3, 2.3, 7.4], y, bevel=.16), box([1.16, 1.95, -2.4], [.05, .85, .95], g, repeat={"n": 6, "step": [0, 0, 1.12]}, mirror=True), box([0, 1.9, -3.7], [1.9, 1.1, .06], g), box([1.17, 1.1, 0], [.04, .14, 7.0], k, mirror=True),
             cyl([1.02, .45, -2.3], [.9, .3, .9], k, rot=[0, 0, 90], mirror=True), cyl([1.02, .45, 2.3], [.9, .3, .9], k, rot=[0, 0, 90], mirror=True), box([.8, .75, -3.72], [.3, .22, .06], "#fff3c4", glow=True, mirror=True))


def lamp():
    k = "#2e3a3a"
    return R(cyl([0, .15, 0], [.4, .3, .4], k), tube([[0, .2, 0], [0, 3.3, 0]], .07, k, .05), box([0, 3.6, 0], [.3, .5, .3], "#ffdf8a", glow=True), {"s": "pyramid", "at": [0, 3.98, 0], "size": [.52, .28, .52], "color": k}, box([0, 3.32, 0], [.4, .06, .4], k), tube([[-.3, 3.0, 0], [.3, 3.0, 0]], .025, k))


def bench():
    w, k = "#8a5a33", "#2f3438"
    return R(box([0, .46, -.18], [1.7, .05, .13], w, repeat={"n": 3, "step": [0, 0, .16]}), box([0, .72, .27], [1.7, .12, .04], w, repeat={"n": 2, "step": [0, .17, .03]}), tube([[.7, .02, -.2], [.7, .43, -.18], [.7, .44, .22], [.7, .98, .32]], .03, k, mirror=True), tube([[.7, .02, .28], [.7, .44, .2]], .03, k, mirror=True))


def fountain():
    s, w = "#bdb7ab", "#6cc0e0"
    return R(cyl([0, .3, 0], [4.4, .6, 4.4], s), cyl([0, .6, 0], [3.9, .06, 3.9], w), ring(2.1, .12, [0, .62, 0], s), cyl([0, 1.0, 0], [.5, 1.1, .5], s), cyl([0, 1.6, 0], [1.9, .22, 1.9], s, r=.6, r2=1), cyl([0, 1.73, 0], [1.6, .04, 1.6], w), cyl([0, 2.0, 0], [.26, .6, .26], s), ball([0, 2.4, 0], [.36] * 3, s),
             tube([[.1, 2.5, 0], [.4, 2.75, 0], [.75, 2.3, 0], [.85, 1.75, 0]], .04, w, .02, repeat={"n": 8, "ring": True}))


def desk():
    w = "#a9743f"
    return R(box([0, .74, 0], [1.3, .06, .7], w), box([.55, .36, 0], [.06, .72, .62], w, mirror=True), box([0, .5, .3], [1.05, .4, .04], w), box([.2, .8, -.05], [.32, .05, .24], "#b8322e"), box([-.3, .785, .05], [.24, .02, .3], "#f3efe2"))


def shelf():
    w = "#7a5230"
    cols = ["#b8322e", "#2f5f8f", "#d9a93a", "#3f7a46", "#6b3f7a"]
    p = [box([0, .05 + i * .52, 0], [1.6, .06, .4], w) for i in range(5)] + [box([.8, 1.07, 0], [.06, 2.14, .4], w, mirror=True), box([0, 1.07, .19], [1.6, 2.14, .03], w)]
    p += [box([-.66 + k * .13, .28 + i * .52, -.02], [.09, .34 + .05 * ((k + i) % 3), .26], cols[(k * 3 + i) % 5]) for i in range(4) for k in range(11)]
    return R(p)


# ------------------------------------------------------------------ космос
def rocket():
    w, r, g = "#eef0f3", "#d2392f", "#8f98a3"
    return R(tube([[0, 1.9, 0], [0, 5.2, 0]], 1.0, w, .86), cone([0, 6.75, 0], [1.6, 2.0, 1.6], r), cyl([0, 1.0, 0], [1.3, .7, 1.3], g, r=.75, r2=1), cyl([0, 2.1, 0], [2.04, .22, 2.04], r), plate([[0, 0], [1.1, -1.3], [1.1, -.3], [0, 1.7]], [.85, 1.9, 0], r, .12, repeat={"n": 4, "ring": True}),
             cyl([0, 4.3, -.9], [.8, .16, .8], g, rot=[90, 0, 0]), cyl([0, 4.3, -.98], [.58, .1, .58], "#7fd0ef", rot=[90, 0, 0], glow=True), cyl([0, 3.0, -.95], [.5, .1, .5], g, rot=[90, 0, 0]), cone([0, .35, 0], [.8, .8, .8], "#ff9a2e", rot=[180, 0, 0], glow=True))


def ufo():
    g = "#aab4c0"
    return R(ball([0, 1.4, 0], [4.2, .95, 4.2], g), ball([0, 1.85, 0], [1.9, 1.5, 1.9], "#8fe3d4"), ring(1.75, .12, [0, 1.42, 0], "#6d7784"), ball([1.85, 1.38, 0], [.24] * 3, "#ffe15a", glow=True, repeat={"n": 10, "ring": True}), tube([[.7, 1.05, 0], [1.1, .05, 0]], .06, "#6d7784", repeat={"n": 3, "ring": True}))


def robot():
    a, b, k = "#7fa3b8", "#e8893a", "#33404a"
    return R(box([0, 1.0, 0], [.72, .72, .5], a, bevel=.08), box([0, 1.02, -.27], [.44, .36, .05], k), ball([-.1, 1.06, -.31], [.09] * 3, "#ff5a4a", glow=True), ball([.1, 1.06, -.31], [.09] * 3, "#5aff8a", glow=True), cyl([0, 1.42, 0], [.18, .14, .18], k), box([0, 1.72, 0], [.6, .46, .5], a, bevel=.08),
             ball([.14, 1.76, -.26], [.17, .17, .08], "#ffe88a", glow=True, mirror=True), box([0, 1.58, -.26], [.26, .05, .04], k), tube([[0, 1.95, 0], [0, 2.18, 0]], .02, k), ball([0, 2.22, 0], [.1] * 3, b, glow=True), cyl([.33, 1.72, 0], [.2, .08, .2], b, rot=[0, 0, 90], mirror=True),
             tube([[.44, 1.26, 0], [.52, .95, 0], [.5, .68, -.08]], .075, k, bone="arm_r", mirror=True), ball([.44, 1.26, 0], [.22] * 3, b, bone="arm_r", mirror=True), box([.5, .6, -.1], [.14, .18, .18], a, bone="arm_r", mirror=True), tube([[.2, .66, 0], [.2, .16, 0]], .09, k, bone="leg_r", mirror=True), box([.2, .09, -.06], [.26, .18, .42], a, bevel=.05, bone="leg_r", mirror=True))


def alien():
    a, b = "#7fc46a", "#4a5a8a"
    return R(ball([0, 1.3, 0], [.72, .68, .6], a, join="h"), ball([0, 1.05, -.05], [.4, .3, .36], a, join="h"), ball([.17, 1.3, -.24], [.24, .3, .14], "#10131a", rot=[0, 0, 22], mirror=True), ball([.14, 1.38, -.32], [.06] * 3, "#ffffff", mirror=True), tube([[.14, 1.58, 0], [.24, 1.86, 0]], .025, a, mirror=True), ball([.25, 1.9, 0], [.11] * 3, "#ffe15a", glow=True, mirror=True),
             tube([[0, .48, 0], [0, .9, 0]], .2, b, .15), tube([[.17, .86, 0], [.32, .55, -.05]], .055, b, .045, bone="arm_r", mirror=True), ball([.33, .5, -.06], [.12] * 3, a, bone="arm_r", mirror=True), tube([[.09, .45, 0], [.1, .1, 0]], .075, b, bone="leg_r", mirror=True), ball([.1, .06, -.05], [.16, .12, .26], "#2b3450", bone="leg_r", mirror=True))


def dome():
    g, m = "#a9dcec", "#8f98a3"
    return R(cyl([0, .3, 0], [6.4, .6, 6.4], m), ball([0, .6, 0], [6.0, 5.6, 6.0], g), ring(3.02, .1, [0, .62, 0], "#e8893a"), box([0, .95, -3.1], [1.5, 1.9, 1.2], m, bevel=.1), box([0, .9, -3.72], [.9, 1.5, .06], "#3a4550"), *[tube([[3.03 * math.cos(a), .6, 3.03 * math.sin(a)], [2.2 * math.cos(a), 2.6, 2.2 * math.sin(a)], [0, 3.42, 0]], .06, m) for a in (0, 1.05, 2.1, 3.14, 4.19, 5.24)])


def planet():
    return R(ball([0, 5, 0], [10, 10, 10], "#d58a4e"), ring(7.4, .5, [0, 5, 0], "#e6cfa0", rot=[18, 0, 12]), ball([0, 5.9, 0], [9.9, 2.0, 9.9], "#b96a3a"))


# ------------------------------------------------------------------ пустеля й світ
def pyramid():
    s = "#d8b36a"
    p = []
    for i in range(9):
        w = 14 - i * 1.5
        p.append(box([0, .55 + i * 1.05, 0], [w, 1.08, w], s if i % 2 else "#cda659", bevel=.06))
    return R(p, {"s": "pyramid", "at": [0, 10.2, 0], "size": [1.4, 1.2, 1.4], "color": "#e9c46a"}, box([0, 1.1, -7.05], [1.8, 2.2, .5], "#3a2a18"), box([0, 2.35, -7.1], [2.6, .5, .6], "#b98f48"))


def camel():
    a, b = "#c99a5c", "#a87b42"
    return R(ball([0, 1.65, 0], [.8, .85, 1.7], a, join="b"), ball([0, 2.15, -.05], [.55, .75, .7], a, join="b"), tube([[0, 1.75, -.75], [0, 1.65, -1.25], [0, 2.35, -1.5]], .24, a, .15, join="b"), ball([0, 2.5, -1.68], [.34, .34, .62], a, join="b"), eyes(.14, 2.6, -1.72, .1),
             ball([.13, 2.72, -1.5], [.08, .16, .08], a, mirror=True), tube([[.24, 1.35, -.55], [.25, .7, -.55], [.25, .05, -.55]], .12, a, .07, bone="arm_r", mirror=True), tube([[.24, 1.35, .6], [.26, .7, .66], [.25, .05, .6]], .14, a, .07, bone="leg_r", mirror=True), tube([[0, 1.7, .8], [0, 1.1, 1.0]], .04, b, .06),
             box([0, 2.05, .02], [.84, .06, .7], "#b8322e", bevel=.02), box([.42, 1.75, .02], [.05, .5, .66], "#b8322e", mirror=True))


def elephant():
    a = "#8d949c"
    return R(ball([0, 1.75, .2], [1.7, 1.7, 2.4], a, join="b"), ball([0, 2.15, -1.15], [1.2, 1.25, 1.1], a, join="b"), tube([[0, 2.0, -1.6], [0, 1.3, -1.95], [0, .6, -1.9], [0, .35, -2.15]], .26, a, .11, join="b"), ball([.78, 2.2, -.95], [.95, 1.2, .16], "#a5abb3", rot=[0, 30, 0], mirror=True), eyes(.4, 2.3, -1.6, .13),
             tube([[.28, 1.75, -1.6], [.34, 1.4, -2.0], [.3, 1.45, -2.35]], .08, "#f3ecd8", .03, mirror=True), tube([[.5, 1.2, -.5], [.5, .1, -.5]], .29, a, .27, bone="arm_r", mirror=True), tube([[.5, 1.2, 1.0], [.5, .1, 1.0]], .31, a, .27, bone="leg_r", mirror=True), tube([[0, 1.9, 1.35], [0, 1.1, 1.6]], .05, a))


def lion():
    a, m = "#d9a24a", "#9a5a24"
    return R(ball([0, .95, .15], [.65, .68, 1.5], a, join="b"), ball([0, 1.35, -.72], [1.05, 1.1, .6], m), ball([0, 1.36, -.95], [.6, .6, .55], a, join="h"), ball([0, 1.22, -1.22], [.34, .26, .3], "#f0d6a0", join="h"), ball([0, 1.32, -1.38], [.14, .1, .08], "#3a1f18"), eyes(.14, 1.46, -1.17, .12), ball([.3, 1.78, -.78], [.2, .22, .12], a, mirror=True),
             tube([[.2, .8, -.4], [.2, .06, -.42]], .13, a, .09, bone="arm_r", mirror=True), ball([.2, .07, -.5], [.2, .14, .3], a, bone="arm_r", mirror=True), tube([[.2, .8, .7], [.2, .06, .72]], .15, a, .09, bone="leg_r", mirror=True), ball([.2, .07, .64], [.2, .14, .3], a, bone="leg_r", mirror=True), tube([[0, 1.05, .85], [0, .8, 1.3], [0, 1.2, 1.55]], .05, a, .035), ball([0, 1.26, 1.58], [.18, .24, .18], m))


def tiger():
    a, k = "#e8892f", "#1f1a18"
    return R(ball([0, .95, .1], [.62, .66, 1.6], a, join="b"), ball([0, .8, .05], [.5, .5, 1.3], "#fbeed8", join="b"), ball([0, 1.32, -.85], [.62, .58, .56], a, join="b"), ball([0, 1.2, -1.12], [.34, .26, .28], "#fbeed8", join="b"), ball([0, 1.28, -1.27], [.13, .1, .08], "#c25a5a"), eyes(.14, 1.42, -1.08, .12, white="#ffe88a"), ball([.22, 1.62, -.8], [.18, .2, .1], a, mirror=True),
             *[ring(.31, .035, [0, .95, z], k, rot=[90, 0, 0]) for z in (-.35, -.08, .2, .48)], tube([[.2, .8, -.45], [.2, .06, -.47]], .12, a, .09, bone="arm_r", mirror=True), ball([.2, .07, -.54], [.2, .13, .28], "#fbeed8", bone="arm_r", mirror=True), tube([[.2, .8, .65], [.2, .06, .67]], .14, a, .09, bone="leg_r", mirror=True), ball([.2, .07, .6], [.2, .13, .28], "#fbeed8", bone="leg_r", mirror=True), tube([[0, 1.05, .85], [0, .9, 1.3], [0, 1.3, 1.6]], .055, a, .05))


def monkey():
    a, f = "#7a4e2c", "#e3b88a"
    return R(ball([0, .62, .05], [.46, .62, .42], a, join="b"), ball([0, 1.08, 0], [.46, .44, .42], a, join="b"), ball([0, 1.04, -.14], [.34, .3, .24], f, join="b"), eyes(.08, 1.12, -.22, .09), ball([.25, 1.08, .02], [.2, .22, .1], f, mirror=True), tube([[.2, .82, 0], [.4, .55, -.1], [.36, .3, -.22]], .065, a, .05, bone="arm_r", mirror=True), tube([[.13, .42, 0], [.18, .06, -.02]], .08, a, .06, bone="leg_r", mirror=True), ball([.18, .05, -.08], [.12, .09, .24], f, bone="leg_r", mirror=True), tube([[0, .42, .2], [0, .35, .6], [0, .8, .8], [0, .95, .6]], .04, a, .03))


def parrot():
    r, b, y = "#d8322c", "#2f6fc4", "#f0b83a"
    return R(ball([0, .42, 0], [.3, .48, .32], r, join="b"), ball([0, .72, -.03], [.26, .26, .28], r, join="b"), cone([0, .69, -.2], [.12, .18, .12], "#33302c", rot=[-115, 0, 0]), eyes(.09, .76, -.12, .07), ball([.16, .42, .04], [.08, .4, .26], b, bone="arm_r", mirror=True), plate([[-.08, 0], [.08, 0], [.04, -.5], [-.04, -.5]], [0, .28, .14], y, .03, rot=[-20, 0, 0]), tube([[.07, .2, 0], [.07, .02, -.03]], .025, "#5a5148", bone="leg_r", mirror=True))


def snake():
    a, b = "#5a8f3c", "#d9d08a"
    pts = [[math.sin(i * .9) * .45, .12, 1.4 - i * .3] for i in range(9)] + [[0.2, .35, -1.25], [.1, .62, -1.35]]
    return R(tube(pts, .07, a, .13, join="b"), ball([.1, .7, -1.5], [.28, .2, .42], a, join="b"), ball([.1, .62, -1.45], [.2, .1, .34], b, join="b"), ball([.19, .78, -1.58], [.07] * 3, "#ffe15a"), ball([.01, .78, -1.58], [.07] * 3, "#ffe15a"), tube([[.1, .66, -1.7], [.1, .64, -1.92]], .012, "#d8322c"))


def spider():
    k = "#2a2428"
    return R(ball([0, .5, .35], [.8, .7, .95], k), ball([0, .48, -.25], [.5, .42, .5], k), *[tube([[.15, .5, z0], [.6, .85, z0 * 2.2], [1.05, .02, z0 * 3.2]], .05, k, .025, mirror=True) for z0 in (-.35, -.15, .06, .25)], ball([.09, .58, -.48], [.11] * 3, "#ff4a3a", glow=True, mirror=True), ball([.18, .62, -.4], [.07] * 3, "#ff4a3a", glow=True, mirror=True), ball([0, .84, .4], [.24, .06, .34], "#c22b2f"))


def tent():
    c, d = "#d9c39a", "#a33a34"
    return R(cone([0, 1.6, 0], [4.2, 3.2, 4.2], c), cone([0, 2.9, 0], [.9, .8, .9], d), plate([[-.55, 0], [.55, 0], [0, 1.9]], [0, .02, -1.98], "#4a3426", .05, rot=[33, 0, 0]), ring(2.05, .07, [0, .06, 0], d), tube([[0, 3.1, 0], [0, 3.7, 0]], .04, "#6b4423"), plate([[0, 0], [.6, .15], [0, .3]], [0, 3.4, 0], d, .02))


def campfire():
    w = "#6b4423"
    return R(ball([.55, .1, 0], [.3, .22, .26], "#8b8780", repeat={"n": 9, "ring": True}), tube([[.45, .08, 0], [0, .42, 0]], .07, w, repeat={"n": 6, "ring": True}), cone([0, .5, 0], [.5, .85, .5], "#ff7a1f", glow=True), cone([.08, .42, -.06], [.3, .6, .3], "#ffd23f", glow=True))


def windmill():
    w, d = "#e6dcc6", "#6b4a2e"
    return R(cyl([0, 2.6, 0], [4.0, 5.2, 4.0], w, r=1, r2=.66), cone([0, 5.95, 0], [3.0, 1.6, 3.0], d), box([0, 1.0, -1.95], [1.0, 2.0, .3], d), box([0, 3.4, -1.6], [.6, .8, .3], "#7fb4d6"), cyl([0, 5.2, -1.75], [.35, .8, .35], d, rot=[90, 0, 0]),
             *[box([math.sin(a) * 1.9, 5.2 + math.cos(a) * 1.9, -2.15], [.14, 3.8, .1], d, rot=[0, 0, -math.degrees(a)]) for a in (.5, 2.07, 3.64, 5.21)], *[box([math.sin(a) * 2.2 + math.cos(a) * .42, 5.2 + math.cos(a) * 2.2 - math.sin(a) * .42, -2.12], [.75, 2.9, .04], "#f3ecdc", rot=[0, 0, -math.degrees(a)]) for a in (.5, 2.07, 3.64, 5.21)])


def bridge():
    s = "#9a958a"
    p = []
    for i in range(9):
        x = -3.2 + i * .8
        y = 1.0 - (x / 3.6) ** 2 * .75
        p += [box([0, y, x], [2.6, .3, .84], s, rot=[-math.degrees(math.atan(2 * x / 12.96 * .75)), 0, 0]), box([1.25, y + .45, x], [.2, .7, .84], "#b3aea2", rot=[-math.degrees(math.atan(2 * x / 12.96 * .75)), 0, 0], mirror=True)]
    return R(p, box([0, .3, 3.0], [2.4, .7, 1.0], s), box([0, .3, -3.0], [2.4, .7, 1.0], s))


def cart():
    w, d = "#9a6b3c", "#5b3c22"
    return R(box([0, .85, 0], [1.4, .1, 2.4], w), box([.68, 1.12, 0], [.07, .5, 2.4], w, mirror=True), box([0, 1.12, 1.18], [1.4, .5, .07], w), box([0, 1.12, -1.18], [1.4, .5, .07], w), *[x for z in (-.7, .7) for x in (ring(.46, .06, [.85, .5, z], d, rot=[0, 0, 90], mirror=True), box([.85, .5, z], [.05, .9, .07], d, mirror=True), box([.85, .5, z], [.05, .07, .9], d, mirror=True), cyl([0, .5, z], [.09, 1.7, .09], d, rot=[0, 0, 90]))], tube([[.35, .8, -1.2], [.35, .6, -2.7]], .05, d, mirror=True))


def barrel():
    w, k = "#8a5a33", "#4a4f57"
    return R(cyl([0, .24, 0], [.66, .48, .66], w, r=.86, r2=1), cyl([0, .72, 0], [.66, .48, .66], w, r=1, r2=.86), ring(.315, .025, [0, .2, 0], k), ring(.315, .025, [0, .76, 0], k), ring(.335, .025, [0, .48, 0], k), cyl([0, .965, 0], [.5, .02, .5], "#6b4423"))


def crate():
    w, d = "#a9773f", "#7a5230"
    return R(box([0, .5, 0], [.94, .94, .94], w, bevel=.02), *[box([x, .5, z], [.12, 1.0, .12], d) for x in (-.44, .44) for z in (-.44, .44)], *[box([0, y, z], [1.0, .12, .1], d) for y in (.06, .94) for z in (-.46, .46)], *[box([x, y, 0], [.1, .12, 1.0], d) for y in (.06, .94) for x in (-.46, .46)], box([0, .5, -.48], [.1, 1.05, .05], d, rot=[0, 0, 45]))


def treasure():
    w, g = "#7a4a26", "#e3b23c"
    return R(box([0, .3, 0], [1.1, .6, .7], w, bevel=.03), cyl([0, .82, .4], [.7, 1.1, .7], w, rot=[0, 0, 90]), box([.42, .3, 0], [.1, .62, .74], g, mirror=True), box([0, .42, -.37], [.2, .24, .06], g), ball([0, .62, 0], [.95, .3, .6], g), ball([.25, .76, -.1], [.12] * 3, "#d8322c"), ball([-.2, .78, .05], [.13] * 3, "#3a8fd8"), cyl([.05, .78, -.12], [.18, .03, .18], "#ffd95a", rot=[25, 0, 20]))


def crystal():
    c, d = "#7ad0f0", "#8b8780"
    return R(ball([0, .12, 0], [1.3, .4, 1.1], d), *[x for a, b, r, h, t in ((0, 0, .26, 1.7, 0), (.35, .1, .18, 1.1, -18), (-.35, .15, .2, 1.2, 20), (.05, -.35, .15, .8, 5)) for x in (cyl([a, h / 2, b], [r * 2, h, r * 2], c, rot=[0, 0, t], glow=True),)], cone([0, 1.85, 0], [.52, .4, .52], c, glow=True))


def gravestone():
    s = "#8f8d86"
    return R(box([0, .1, 0], [1.0, .2, .5], s, bevel=.04), box([0, .6, 0], [.75, .9, .18], s, bevel=.03), cyl([0, 1.05, 0], [.75, .18, .75], s, rot=[90, 0, 0]), box([0, .85, -.1], [.08, .5, .03], "#5f5d57"), box([0, .95, -.1], [.3, .08, .03], "#5f5d57"))


def sword():
    m, g = "#cfd6dd", "#d9a93a"
    return R(plate([[-.05, 0], [.05, 0], [.045, .95], [0, 1.08], [-.045, .95]], [0, .35, 0], m, .025), box([0, .33, 0], [.34, .05, .07], g), tube([[0, .06, 0], [0, .31, 0]], .025, "#5a3020"), ball([0, .04, 0], [.08] * 3, g))


def key():
    g = "#e3b23c"
    return R(ring(.2, .045, [0, .82, 0], g, rot=[90, 0, 0]), cyl([0, .35, 0], [.08, .72, .08], g), box([.12, .1, 0], [.2, .08, .06], g), box([.1, .26, 0], [.16, .08, .06], g))


def book():
    return R(box([0, .06, 0], [.62, .12, .84], "#f3ecd8"), box([0, .13, 0], [.68, .03, .9], "#7a2433"), box([0, .0, 0], [.68, .03, .9], "#7a2433"), box([-.33, .065, 0], [.03, .16, .9], "#5f1a28"), box([0, .148, 0], [.3, .01, .3], "#d9a93a"))


def lantern():
    k = "#3a3a38"
    return R(cyl([0, .05, 0], [.3, .1, .3], k), cyl([0, .24, 0], [.22, .28, .22], "#ffd060", glow=True), cone([0, .46, 0], [.34, .16, .34], k), ring(.09, .015, [0, .6, 0], k, rot=[90, 0, 0]), *[tube([[x, .08, z], [x, .4, z]], .012, k) for x in (-.12, .12) for z in (-.12, .12)])


def flower_magic():
    return R(tube([[0, 0, 0], [.03, .5, 0], [0, .95, 0]], .03, "#3f7a36", .02), plate([[0, 0], [.3, .12], [.42, .32], [.12, .22]], [0, .3, 0], "#4f9a42", .02, mirror=True), ball([.16, 1.0, 0], [.3, .1, .2], "#e8452e", rot=[0, 0, 25], repeat={"n": 7, "ring": True}, glow=True), ball([0, 1.03, 0], [.17] * 3, "#ffd95a", glow=True))


def train():
    a, k, g = "#2f6b4a", "#23262b", "#d9a93a"
    return R(cyl([0, 1.5, -.7], [1.4, 3.4, 1.4], a, rot=[90, 0, 0]), box([0, 1.9, 1.7], [1.9, 2.2, 1.7], a, bevel=.08), box([0, 3.08, 1.7], [2.2, .16, 2.1], k), box([.96, 2.3, 1.7], [.05, .8, 1.0], "#8fc1dc", mirror=True), cyl([0, 2.5, -1.8], [.42, 1.0, .42], k, r=.7, r2=1), ball([0, 2.25, -.7], [.6, .6, .6], g), box([0, .75, .2], [1.5, .3, 4.8], k), *[cyl([.8, .55, z], [1.05, .14, 1.05], "#a3302a", rot=[0, 0, 90], mirror=True) for z in (-1.6, -.4, .8, 2.0)], ball([0, 1.6, -2.45], [.4, .4, .16], "#ffe9a0", glow=True), {"s": "prism", "at": [0, .4, -2.6], "size": [1.6, .6, .8], "color": k}, *[ring(.71, .03, [0, 1.5, z], g, rot=[90, 0, 0]) for z in (-2.2, -1.2, -.2)])


def plane():
    a, b = "#e9edf1", "#c43a34"
    return R(tube([[0, 1.5, -2.2], [0, 1.55, .6], [0, 1.75, 2.9]], .62, a, .2), box([0, 1.35, -.3], [8.2, .12, 1.3], b, bevel=.05), box([0, 1.8, 2.7], [2.8, .08, .7], b, bevel=.03), plate([[0, 0], [.9, 0], [1.0, 1.2], [.5, 1.2]], [0, 1.8, 2.1], b, .08, rot=[0, -90, 0]), ball([0, 2.05, -.7], [.7, .7, 1.3], "#8fc1dc"), box([0, 1.5, -2.95], [.16, 2.0, .06], "#33363b", rot=[0, 0, 25]), ball([0, 1.5, -2.95], [.3] * 3, b), tube([[.5, 1.2, -.8], [.75, .4, -.9]], .05, "#33363b", mirror=True), cyl([.78, .32, -.9], [.6, .16, .6], "#1e2024", rot=[0, 0, 90], mirror=True))


# (початки слів) → рецепт. Порядок важливий: точніше — раніше. True — істота (може бути героєм чи персонажем)
def telescope():
    return {"colors": {"w": "#8a5a33", "d": "#5c3a20", "b": "#d9a441", "m": "#7a5a24", "g": "#9fd3e8"}, "parts": [
        {"s": "tube", "path": [[0, 1.02, 0], [0.42, 0.02, 0.24]], "r": 0.055, "r2": 0.035, "color": "w", "mirror": True},
        {"s": "tube", "path": [[0, 1.02, 0], [0, 0.02, -0.48]], "r": 0.055, "r2": 0.035, "color": "w"},
        {"s": "ball", "at": [0.42, 0.04, 0.24], "size": [0.12, 0.08, 0.12], "color": "b", "mirror": True},
        {"s": "ball", "at": [0, 0.04, -0.48], "size": [0.12, 0.08, 0.12], "color": "b"},
        {"s": "torus", "at": [0, 0.5, -0.02], "r": 0.2, "r2": 0.022, "color": "b"},
        {"s": "cylinder", "at": [0, 1.08, 0], "size": [0.24, 0.16, 0.24], "color": "d"},
        {"s": "ball", "at": [0, 1.22, 0], "size": [0.2, 0.2, 0.2], "color": "b"},
        {"s": "cylinder", "at": [0, 1.47, -0.2], "size": [0.3, 0.95, 0.3], "rot": [-65, 0, 0], "color": "w"},
        {"s": "cylinder", "at": [0, 1.7, -0.7], "size": [0.38, 0.3, 0.38], "rot": [-65, 0, 0], "color": "b"},
        {"s": "cylinder", "at": [0, 1.77, -0.85], "size": [0.32, 0.04, 0.32], "rot": [-65, 0, 0], "color": "g", "glow": True},
        {"s": "cylinder", "at": [0, 1.29, 0.2], "size": [0.34, 0.08, 0.34], "rot": [-65, 0, 0], "color": "b"},
        {"s": "cylinder", "at": [0, 1.21, 0.37], "size": [0.2, 0.34, 0.2], "rot": [-65, 0, 0], "color": "m"},
        {"s": "cylinder", "at": [0, 1.13, 0.55], "size": [0.26, 0.1, 0.26], "rot": [-65, 0, 0], "color": "b"},
        {"s": "cylinder", "at": [0, 1.56, -0.4], "size": [0.34, 0.06, 0.34], "rot": [-65, 0, 0], "color": "b"},
        {"s": "cylinder", "at": [0.17, 1.62, 0.0], "size": [0.09, 0.42, 0.09], "rot": [-65, 0, 0], "color": "m"},
        {"s": "ball", "at": [0.17, 1.22, 0], "size": [0.12, 0.12, 0.12], "color": "b", "mirror": True},
    ]}


def giraffe():
    return {"colors": {"y": "#eab64f", "s": "#b5682c", "c": "#fbeac6", "k": "#1b1512", "w": "#ffffff", "h": "#5b3a22", "p": "#e58f7c"}, "parts": [
        {"s": "ball", "at": [0, 1.15, 0.15], "size": [0.72, 0.68, 1.05], "color": "y", "join": "b"},
        {"s": "tube", "path": [[0, 1.3, -0.2], [0, 1.9, -0.42], [0, 2.55, -0.5]], "r": 0.24, "r2": 0.17, "color": "y", "join": "b"},
        {"s": "ball", "at": [0, 2.72, -0.56], "size": [0.5, 0.48, 0.5], "color": "y", "join": "b"},
        {"s": "ball", "at": [0, 2.6, -0.86], "size": [0.38, 0.3, 0.4], "color": "c", "join": "m"},
        {"s": "ball", "at": [0, 1.0, 0.1], "size": [0.56, 0.5, 0.8], "color": "c", "join": "t"},
        {"s": "tube", "path": [[0.22, 1.0, -0.2], [0.24, 0.12, -0.22]], "r": 0.12, "r2": 0.1, "color": "y", "bone": "arm_r", "mirror": True},
        {"s": "cylinder", "at": [0.24, 0.08, -0.23], "size": [0.24, 0.16, 0.26], "color": "h", "bone": "arm_r", "mirror": True},
        {"s": "tube", "path": [[0.22, 1.0, 0.5], [0.24, 0.12, 0.52]], "r": 0.13, "r2": 0.1, "color": "y", "bone": "leg_r", "mirror": True},
        {"s": "cylinder", "at": [0.24, 0.08, 0.51], "size": [0.24, 0.16, 0.26], "color": "h", "bone": "leg_r", "mirror": True},
        {"s": "tube", "path": [[0.09, 2.9, -0.48], [0.11, 3.12, -0.46]], "r": 0.035, "color": "y", "mirror": True},
        {"s": "ball", "at": [0.11, 3.15, -0.46], "size": [0.11, 0.11, 0.11], "color": "h", "mirror": True},
        {"s": "ball", "at": [0.32, 2.82, -0.42], "size": [0.28, 0.13, 0.1], "rot": [0, 0, 20], "color": "y", "mirror": True},
        {"s": "ball", "at": [0.17, 2.8, -0.76], "size": [0.15, 0.18, 0.1], "rot": [0, -25, 0], "color": "w", "mirror": True},
        {"s": "ball", "at": [0.18, 2.8, -0.8], "size": [0.09, 0.12, 0.06], "rot": [0, -25, 0], "color": "k", "mirror": True},
        {"s": "ball", "at": [0.17, 2.83, -0.835], "size": [0.035, 0.035, 0.02], "color": "w", "mirror": True},
        {"s": "ball", "at": [0.07, 2.66, -1.03], "size": [0.045, 0.05, 0.04], "color": "h", "mirror": True},
        {"s": "tube", "path": [[-0.1, 2.53, -1.0], [0, 2.5, -1.04], [0.1, 2.53, -1.0]], "r": 0.013, "color": "h"},
        {"s": "ball", "at": [0.31, 1.28, -0.05], "size": [0.1, 0.24, 0.26], "color": "s", "mirror": True},
        {"s": "ball", "at": [0.33, 1.18, 0.28], "size": [0.1, 0.26, 0.24], "color": "s", "mirror": True},
        {"s": "ball", "at": [0.24, 1.38, 0.42], "size": [0.14, 0.16, 0.2], "color": "s", "mirror": True},
        {"s": "ball", "at": [0.2, 1.62, -0.33], "size": [0.08, 0.2, 0.18], "color": "s", "mirror": True},
        {"s": "ball", "at": [0.17, 1.95, -0.42], "size": [0.08, 0.2, 0.16], "color": "s", "mirror": True},
        {"s": "ball", "at": [0.15, 2.28, -0.46], "size": [0.07, 0.17, 0.14], "color": "s", "mirror": True},
        {"s": "tube", "path": [[0, 2.85, -0.32], [0, 2.3, -0.28], [0, 1.7, -0.12]], "r": 0.05, "r2": 0.06, "color": "h"},
        {"s": "tube", "path": [[0, 1.3, 0.62], [0, 1.1, 0.82], [0, 0.82, 0.86]], "r": 0.04, "r2": 0.025, "color": "y"},
        {"s": "ball", "at": [0, 0.76, 0.86], "size": [0.13, 0.2, 0.13], "color": "h"},
    ]}


def time_machine():
    return {"colors": {"b": "#c98a35", "d": "#6e4a24", "r": "#9c2f35", "g": "#6fe0d2", "s": "#e9d7a6", "k": "#3a2c22"}, "parts": [
        {"s": "box", "at": [0, 0.14, 0], "size": [1.3, 0.14, 2.0], "bevel": 0.05, "color": "d"},
        {"s": "box", "at": [0.56, 0.24, 0], "size": [0.1, 0.1, 2.1], "bevel": 0.04, "color": "b", "mirror": True},
        {"s": "cylinder", "at": [0.5, 0.05, 0.75], "size": [0.22, 0.1, 0.22], "color": "k", "mirror": True, "repeat": {"n": 2, "step": [0, 0, -1.5]}},
        {"s": "box", "at": [0, 0.45, 0.15], "size": [0.72, 0.42, 0.6], "bevel": 0.12, "color": "r"},
        {"s": "box", "at": [0, 0.95, 0.42], "size": [0.72, 0.85, 0.18], "rot": [10, 0, 0], "bevel": 0.09, "color": "r"},
        {"s": "tube", "path": [[0.42, 0.5, 0.4], [0.42, 0.8, 0.35], [0.42, 0.8, -0.1], [0.42, 0.4, -0.15]], "r": 0.05, "color": "b", "mirror": True},
        {"s": "ball", "at": [0.0, 1.42, 0.5], "size": [0.2, 0.2, 0.2], "color": "b"},
        {"s": "cylinder", "at": [0, 1.0, 0.85], "size": [1.9, 0.08, 1.9], "rot": [90, 0, 0], "color": "b"},
        {"s": "cylinder", "at": [0, 1.0, 0.8], "size": [1.6, 0.08, 1.6], "rot": [90, 0, 0], "color": "s"},
        {"s": "box", "at": [0, 1.0, 0.76], "size": [0.05, 0.7, 0.05], "color": "k"},
        {"s": "box", "at": [0.2, 1.0, 0.76], "size": [0.5, 0.05, 0.05], "color": "k"},
        {"s": "ball", "at": [0.86, 1.0, 0.8], "size": [0.13, 0.13, 0.13], "color": "g", "glow": True, "mirror": True},
        {"s": "ball", "at": [0, 1.86, 0.8], "size": [0.13, 0.13, 0.13], "color": "g", "glow": True},
        {"s": "box", "at": [0, 0.6, -0.72], "size": [0.8, 0.8, 0.24], "rot": [-18, 0, 0], "bevel": 0.07, "color": "d"},
        {"s": "cylinder", "at": [0.2, 0.78, -0.6], "size": [0.22, 0.06, 0.22], "rot": [72, 0, 0], "color": "s", "mirror": True},
        {"s": "tube", "path": [[0.3, 0.95, -0.7], [0.34, 1.25, -0.62]], "r": 0.03, "color": "b"},
        {"s": "ball", "at": [0.34, 1.3, -0.61], "size": [0.13, 0.13, 0.13], "color": "r"},
        {"s": "cylinder", "at": [0, 1.15, -0.8], "size": [0.24, 0.4, 0.24], "color": "g", "glow": True},
        {"s": "cylinder", "at": [0, 0.98, -0.8], "size": [0.32, 0.08, 0.32], "color": "b"},
        {"s": "cylinder", "at": [0, 1.37, -0.8], "size": [0.32, 0.08, 0.32], "color": "b"},
    ]}


def hedgehog():
    return {"colors": {"q": "#6b4a33", "c": "#f2d6b0", "k": "#1b1512", "w": "#ffffff", "r": "#d8322c", "l": "#5f9a3a"}, "parts": [
        {"s": "ball", "at": [0, 0.36, 0.08], "size": [0.62, 0.6, 0.72], "color": "q", "join": "b"},
        {"s": "ball", "at": [0, 0.34, -0.22], "size": [0.46, 0.44, 0.38], "color": "c", "join": "f"},
        {"s": "ball", "at": [0, 0.29, -0.42], "size": [0.2, 0.18, 0.24], "color": "c", "join": "f"},
        {"s": "ball", "at": [0, 0.31, -0.55], "size": [0.1, 0.09, 0.08], "color": "k"},
        {"s": "ball", "at": [0.12, 0.42, -0.36], "size": [0.13, 0.15, 0.09], "color": "w", "mirror": True},
        {"s": "ball", "at": [0.12, 0.42, -0.4], "size": [0.08, 0.1, 0.05], "color": "k", "mirror": True},
        {"s": "ball", "at": [0.135, 0.445, -0.428], "size": [0.03, 0.03, 0.02], "color": "w", "mirror": True},
        {"s": "ball", "at": [0.21, 0.55, -0.2], "size": [0.13, 0.13, 0.07], "color": "c", "mirror": True},
        {"s": "tube", "path": [[-0.07, 0.235, -0.51], [0, 0.215, -0.53], [0.07, 0.235, -0.51]], "r": 0.01, "color": "k"},
        {"s": "ball", "at": [0.17, 0.05, -0.16], "size": [0.15, 0.1, 0.2], "color": "c", "bone": "arm_r", "mirror": True},
        {"s": "ball", "at": [0.18, 0.05, 0.24], "size": [0.15, 0.1, 0.2], "color": "c", "bone": "leg_r", "mirror": True},
        {"s": "cone", "at": [0, 0.72, 0.02], "size": [0.11, 0.24, 0.11], "color": "q"},
        {"s": "cone", "at": [0, 0.68, 0.2], "size": [0.11, 0.24, 0.11], "rot": [25, 0, 0], "color": "q"},
        {"s": "cone", "at": [0, 0.56, 0.38], "size": [0.11, 0.24, 0.11], "rot": [55, 0, 0], "color": "q"},
        {"s": "cone", "at": [0, 0.38, 0.5], "size": [0.11, 0.24, 0.11], "rot": [88, 0, 0], "color": "q"},
        {"s": "cone", "at": [0.17, 0.67, 0.02], "size": [0.11, 0.24, 0.11], "rot": [0, 0, -28], "color": "q", "mirror": True},
        {"s": "cone", "at": [0.3, 0.53, 0.04], "size": [0.11, 0.24, 0.11], "rot": [0, 0, -60], "color": "q", "mirror": True},
        {"s": "cone", "at": [0.17, 0.62, 0.24], "size": [0.11, 0.24, 0.11], "rot": [32, 0, -28], "color": "q", "mirror": True},
        {"s": "cone", "at": [0.28, 0.47, 0.27], "size": [0.11, 0.24, 0.11], "rot": [40, 0, -60], "color": "q", "mirror": True},
        {"s": "cone", "at": [0.17, 0.46, 0.42], "size": [0.11, 0.24, 0.11], "rot": [66, 0, -30], "color": "q", "mirror": True},
        {"s": "cone", "at": [0.36, 0.36, 0.1], "size": [0.11, 0.24, 0.11], "rot": [10, 0, -88], "color": "q", "mirror": True},
        {"s": "ball", "at": [0.0, 0.86, 0.08], "size": [0.24, 0.22, 0.24], "color": "r"},
        {"s": "plate", "points": [[0, 0], [0.1, 0.05], [0.16, 0.02], [0.09, -0.02]], "at": [0, 0.97, 0.08], "thick": 0.015, "color": "l"},
    ]}


LIBRARY: list[tuple[tuple[str, ...], object, bool]] = [
    (("телескоп", "teleskop", "telescope"), telescope, False), (("жираф", "zhyraf", "giraffe"), giraffe, True),
    (("корабел", "корабл", "шхун", "фрегат", "вітрильник", "каравел", "korabel", "korabl", "shkhun", "ship!", "schooner", "galleon"), ship, False),
    (("човен", "човн", "шлюпк", "гондол", "choven", "shliupk", "boat", "canoe"), boat, False), (("маяк", "maiak", "mayak", "lighthouse"), lighthouse, False),
    (("причал", "пристан", "пірс", "prychal", "prystan", "dock", "pier"), dock, False), (("якір", "якор", "yakir", "anchor"), anchor, False), (("гармат", "harmat", "cannon"), cannon, False),
    (("акул", "akul", "shark"), shark, True), (("восьминіг", "восьмин", "спрут", "кракен", "octopus", "kraken", "vosmyn"), octopus, True), (("риба!", "рибка", "рибк", "рибин", "ryba!", "rybk", "fish!"), fish, True),
    (("дракон", "змій!", "змія горинича!", "ящер", "динозавр", "drakon", "zmii!", "zmiy!", "dragon", "dino"), dragon, True), (("замок", "замк", "палац", "фортец", "zamok", "palats", "castle", "palace", "fortress"), castle, False),
    (("вежа", "вежі", "башт", "vezha", "basht", "tower"), lambda: R(tower()), False), (("трон", "tron", "throne"), throne, False), (("казан", "котел", "kazan", "kotel", "cauldron"), cauldron, False),
    (("статуя", "статуї", "пам'ятник", "памятник", "statuia", "statue", "monument"), statue, False), (("привид", "примар", "pryvyd", "ghost"), ghost, True), (("скелет", "skelet", "skeleton"), skeleton, True),
    (("чудовис", "монстр", "троль", "огр", "велетень", "циклоп", "monstr", "chudov", "trol", "ogre", "monster", "troll"), monster, True), (("сніговик", "снігов", "snihovyk", "snowman"), snowman, True),
    (("хмарочос", "багатоповерх", "контор", "khmaroch", "skyscraper", "office"), lambda: building(24, 8, 8, "#8fa3b3", "#dfe6ea", "#4f7fa3", 9, shop=True), False),
    (("магазин", "крамниц", "школ", "готель", "банк", "лікарн", "кафе", "бібліотек", "mahazyn", "shkol", "hotel", "bank", "shop", "school", "hospital"), lambda: building(8, 9, 6, floors=2), False),
    (("автобус", "avtobus", "bus"), bus, False), (("машина", "авто!", "таксі", "автомоб", "mashyna", "avto!", "car!", "taxi"), car, False), (("ліхтарн", "ліхтарик", "likhtaryk", "lantern"), lantern, False), (("ліхтар", "ліхтарі", "likhtar", "lamp", "streetlight"), lamp, False),
    (("фонтан", "fontan", "fountain"), fountain, False), (("парта!", "парти!", "desk", "стіл учня"), desk, False), (("полиц", "книжков", "стелаж", "polyts", "bookshelf", "shelf"), shelf, False),
    (("ракет", "зореліт", "зорельот", "космічн", "raket", "zorelit", "rocket", "spaceship"), rocket, False), (("тарілк", "нло", "ufo", "saucer"), ufo, False), (("робот", "андроїд", "дроїд", "robot", "android", "droid"), robot, True), (("прибул", "іншоплан", "інопланет", "марсіан", "prybul", "alien", "martian"), alien, True),
    (("купол", "станці", "модуль", "kupol", "stantsi", "dome", "station"), dome, False), (("планет", "planet"), planet, False), (("пірамід", "piramid", "pyramid"), pyramid, False), (("верблюд", "verbliud", "camel"), camel, True),
    (("слон", "слоник", "слонен", "slon!", "elephant"), elephant, True), (("лев!", "левен", "левик", "lev!", "lion"), lion, True), (("тигр", "tyhr", "tygr", "tiger"), tiger, True), (("мавп", "mavp", "monkey"), monkey, True), (("папуг", "papuh", "parrot"), parrot, True),
    (("змія!", "змії!", "змійк", "гадюк", "пітон", "zmiia", "zmiya", "snake"), snake, True), (("павук", "pavuk", "spider"), spider, True), (("намет", "шатр", "вігвам", "namet", "shatr", "tent"), tent, False),
    (("вогнищ", "багатт", "ватр", "vohnyshch", "bahattia", "campfire", "bonfire"), campfire, False), (("млин!", "вітряк", "mlyn", "vitriak", "windmill"), windmill, False), (("міст!", "місток", "mist!", "mistok", "bridge"), bridge, False),
    (("віз!", "возик", "візок", "viz!", "vizok", "cart", "wagon"), cart, False), (("діжк", "бочк", "dizhk", "bochk", "barrel"), barrel, False), (("ящик", "yashchyk", "crate"), crate, False), (("скарб", "скарби", "скрин", "skarb", "skryn", "treasure", "chest!"), treasure, False),
    (("кристал", "самоцвіт", "krystal", "crystal", "gem"), crystal, False), (("могил", "надгроб", "mohyl", "grave", "tomb"), gravestone, False), (("меч", "шабл", "mech", "shabl", "sword"), sword, False), (("ключ", "kliuch", "key!"), key, False), (("книг", "книж", "knyh", "book!"), book, False),
    (("квітк", "kvitk", "flower"), flower_magic, False), (("потяг", "паровоз", "поїзд", "potiah", "parovoz", "train"), train, False), (("літак", "litak", "airplane", "plane"), plane, False), (("лавк", "лавочк", "lavochk"), bench, False),
]
# будівлі, які гра ставить сама довкола рівня чи замість «будинку», — за стилем світу
CITY = {"plain": ["city1", "city2", "city3", "city4"], "old": ["cityo1", "cityo2", "cityo3", "cityo4", "cityo5", "cityo6"], "modern": ["citym1", "citym2", "citym3", "citym4", "citym5", "citym6"],
        "mixed": ["cityo1", "cityo2", "cityo3", "cityo4", "citym1", "citym2", "citym3"]}
STYLES = {"cottage": cottage, "modern": house_modern, "city1": lambda: building(), "city2": lambda: building(15, 8, 7, "#a65f4a", "#e9dcc6", "#5d86a6", 5), "city3": lambda: building(9, 6.5, 6, "#d8c48e", "#fbf6ea", "#5d86a6", 3),
          "city4": lambda: building(20, 7.5, 7, "#93a6b2", "#e2e9ec", "#4f7fa3", 7), "castle": castle, "dome": dome, "planet": planet, "ship": ship, "tent": tent, "pyramid": pyramid, "lamp": lamp, "chicken_hut": chicken_hut, "tower": lambda: R(tower()), "rocket": rocket}
STYLES.update({f"cityo{i}": (lambda i=i: facade(i)) for i in range(1, 7)})
STYLES.update({f"citym{i}": (lambda i=i: facade(i, True)) for i in range(1, 7)})


def find(ws: list[str], living: bool | None = None):
    """Рецепт за словами назви: (функція, істота?) або None. Коротке слово чи слово з «!» має збігтися повністю."""
    for keys, fn, alive in LIBRARY:
        if living is not None and alive != living:
            continue
        for w in ws:
            for k in keys:
                if w == k or w + "!" == k or (len(k) >= 4 and k[-1] != "!" and w.startswith(k)):
                    return fn, alive
    return None
