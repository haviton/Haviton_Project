"""Малює текстури набору Haviton: безшовний шум землі, листя, хвоя, хмари → haviton/bridge/kit/*.bin (усередині PNG)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).parents[1] / "haviton/bridge/kit"
rng = np.random.default_rng(12)


def fbm(n, lo, hi, power=1.0, shape=None):
    """Безшовний шум: випадкові фази у смузі частот lo…hi."""
    h, w = shape or (n, n)
    fy, fx = np.fft.fftfreq(h) * h, np.fft.rfftfreq(w) * w
    f = np.sqrt(fy[:, None] ** 2 + fx[None] ** 2)
    a = np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1) ** power, 0)
    s = np.fft.irfft2(a * np.exp(2j * np.pi * rng.random(f.shape)), s=(h, w))
    s = (s - s.mean()) / s.std()
    return np.clip(.5 + s * .2, 0, 1)


def save(name, arr, mode):
    im = arr if isinstance(arr, Image.Image) else Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), mode)
    im.save(OUT / f"{name}.bin", "PNG", optimize=True)
    print(name, im.size, (OUT / f"{name}.bin").stat().st_size // 1024, "КБ")


def noise():
    n = 512
    pts = rng.random((260, 2)) * n                      # камінці/клаптики — клітинковий шум
    g = np.stack(np.meshgrid(np.arange(n), np.arange(n), indexing="ij"), -1).reshape(-1, 2).astype(float)
    d1 = np.full(len(g), 1e9)
    for p in pts:
        q = np.abs(g - p)
        q = np.minimum(q, n - q)
        d1 = np.minimum(d1, (q * q).sum(1))
    cell = np.clip(1 - np.sqrt(d1.reshape(n, n)) / 26, 0, 1)
    save("noise", np.stack([fbm(n, 1, 24, 1.3), fbm(n, 12, 200, .8), cell], -1), "RGB")


def spray(size, draw_leaf, count, spread, scale=4):
    im = Image.new("RGBA", (size * scale,) * 2, (0, 0, 0, 0))
    lay = sorted((rng.random(), i) for i in range(count))
    for t, _ in lay:
        a = rng.random() * 2 * np.pi
        r = np.sqrt(rng.random()) * spread
        draw_leaf(im, size * scale * (.5 + np.cos(a) * r), size * scale * (.5 + np.sin(a) * r), a, size * scale, .55 + .45 * t)
    im = im.resize((size, size), Image.LANCZOS)
    a = np.asarray(im).astype(float) / 255              # колір під прозорими пікселями — щоб не було темних країв
    rgb, al = a[..., :3], a[..., 3:]
    blur = np.asarray(Image.fromarray((np.concatenate([rgb * al, al], -1) * 255).astype(np.uint8), "RGBA")
                      .filter(ImageFilter.GaussianBlur(10))).astype(float) / 255
    fill = blur[..., :3] / np.maximum(blur[..., 3:], .02)
    fill = np.where(blur[..., 3:] > .02, np.clip(fill, 0, 1), .72)
    return np.concatenate([rgb * al + fill * (1 - al), al], -1)


def leaf(im, x, y, ang, s, lum):
    ang = ang + rng.normal() * .7
    L, W = s * rng.uniform(.105, .15), s * rng.uniform(.042, .06)
    pts, mid = [], []
    for i in range(15):
        t = i / 14
        w = np.sin(np.pi * t ** .8) * W
        pts.append((t * L, w))
        mid.append((t * L, 0))
    pts += [(px, -py) for px, py in reversed(pts)]
    c, si = np.cos(ang), np.sin(ang)

    def tr(q):
        return [(x + px * c - py * si, y + px * si + py * c) for px, py in q]
    d = ImageDraw.Draw(im)
    v = int(255 * lum)
    d.polygon(tr(pts), fill=(v, v, int(v * .93), 255))
    half = tr(pts[:15] + [(0, 0)])
    d.polygon(half, fill=(int(v * .88), int(v * .88), int(v * .82), 255))
    d.line(tr(mid), fill=(min(255, int(v * 1.1)),) * 3 + (255,), width=max(1, int(s * .004)))


def needles():
    s, k = 256, 4
    im = Image.new("RGBA", (s * k, s * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for twig in np.linspace(-1, 1, 9):                  # гілочка: стебло вниз по центру, бічні — ялинкою
        for j in range(16):
            t = j / 15
            x0, y0 = .5 + twig * .40 * t, .04 + t * (.86 - abs(twig) * .3)
            for side in (-1, 1):
                a = np.arctan2(.9, twig * .5) + side * .8 + rng.normal() * .12
                ln = .105 * (1.1 - .5 * t)
                v = int(255 * rng.uniform(.55, 1.0) * (.72 + .28 * t))
                d.line([(x0 * s * k, y0 * s * k), ((x0 + np.cos(a) * ln) * s * k, (y0 + np.sin(a) * ln) * s * k)],
                       fill=(v, v, v, 255), width=int(4.6 * k))
    im = im.resize((s, s), Image.LANCZOS)
    a = np.asarray(im).astype(float) / 255
    a[..., :3] = np.where(a[..., 3:] > .05, a[..., :3] / np.maximum(a[..., 3:], .05), .75)
    return a


def clouds():
    h, w = 512, 1024
    lat = (.5 - (np.arange(h) + .5) / h) * np.pi
    lon = (np.arange(w) + .5) / w * 2 * np.pi
    n = 1024
    a, b = fbm(n, 2, 90, 1.45), fbm(n, 2, 14, 1.2)
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    el = np.maximum(np.sin(LA), .035)
    u, v = np.cos(LA) * np.cos(LO) / (el + .12), np.cos(LA) * np.sin(LO) / (el + .12)

    def samp(t, k, o=0):
        return t[((v * k + o) % n).astype(int), ((u * k + o) % n).astype(int)]
    d = samp(a, 78)
    cov = np.clip((d - .62 + (samp(b, 40, 300) - .5) * .7) * 3.6, 0, 1)
    lit = np.clip(.82 + (d - samp(a, 78, 9)) * 2.6, .55, 1)
    fade = np.clip((LA - .05) / .22, 0, 1)
    al = cov * fade
    c = np.stack([lit * al * .98, lit * al * .97, (lit * .5 + .5) * al * .95], -1)
    im = Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(1.1))
    save("clouds", im, "RGB")


def stars():
    h, w = 1024, 2048
    im = np.zeros((h, w, 3))
    for _ in range(2600):
        v = rng.random() * 2 - 1
        y, x = int((np.arccos(v) / np.pi) * h) % h, rng.integers(w)
        b = rng.random() ** 4 * .9 + .12
        c = np.array([1, .95, .9]) if rng.random() < .5 else np.array([.8, .88, 1])
        im[y, x] += c * b
        if b > .55:
            for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                im[(y + dy) % h, (x + dx) % w] += c * b * .45
    band = np.exp(-((np.arange(h)[:, None] - h * (.32 + .10 * np.sin(np.arange(w)[None] / w * 2 * np.pi))) / 90) ** 2)
    n = fbm(2048, 3, 60, 1.3)[:h, :w]
    im += (band * np.clip(n - .42, 0, 1) * 1.1)[..., None] * np.array([.42, .36, .62])
    save("stars", im, "RGB")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    noise()
    save("leaf", spray(256, leaf, 74, .40), "RGBA")
    save("needle", needles(), "RGBA")
    clouds()
    stars()
