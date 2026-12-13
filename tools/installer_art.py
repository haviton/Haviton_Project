"""Картинки інсталятора Haviton: велика панель «з кодом» і логотипом, малий логотип і значок програми.

Запуск: python tools/installer_art.py [тека]  (типово installer/art). Потрібен Pillow.
Збірка на GitHub запускає це перед Inno Setup, тож картинки не лежать у сховищі.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ORANGE = (232, 120, 43)
ORANGE_LIGHT = (255, 170, 92)
BG_TOP = (18, 20, 25)
BG_BOTTOM = (30, 33, 41)
CODE = [
    ("# Haviton · агент будує розділ гри", "c"),
    ("extends CharacterBody3D", "k"),
    ("", ""),
    ("func _physics_process(delta):", "k"),
    ("    var dir := Input.get_vector(", "i"),
    ("        \"hv_left\", \"hv_right\",", "s"),
    ("        \"hv_forward\", \"hv_back\")", "s"),
    ("    velocity.x = dir.x * speed", "i"),
    ("    if is_on_floor() and jump:", "k"),
    ("        velocity.y = 6.5", "n"),
    ("    move_and_slide()", "i"),
    ("", ""),
    ("level = agent.build(chapter)", "i"),
    ("for obj in level[\"objects\"]:", "k"),
    ("    if obj.role == \"boss\":", "k"),
    ("        obj.hp = 6", "n"),
    ("godot.autotest(level)  # ✓", "c"),
    ("", ""),
    ("{\"role\": \"player\",", "s"),
    (" \"shape\": \"animal\",", "s"),
    (" \"kind\": \"rabbit\"}", "s"),
    ("", ""),
    ("class Corridor:", "k"),
    ("    stages = [\"Задум\", \"Дизайн\",", "s"),
    ("      \"Будівництво\", \"Перевірка\",", "s"),
    ("      \"Оцінка\"]", "s"),
    ("    def next_lap(self):", "k"),
    ("        self.lap += 1", "n"),
    ("", ""),
    ("compiler.build(game) -> .exe", "i"),
    ("itch.publish(web, \"html5\")", "i"),
]
COLORS = {"c": (98, 106, 120), "k": ORANGE_LIGHT, "s": (152, 205, 120), "n": (120, 180, 235), "i": (205, 212, 222),
          "": (0, 0, 0)}


def _font(names: list[str], size: int) -> ImageFont.FreeTypeFont:
    dirs = [Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts"),
            Path("/System/Library/Fonts/Supplemental")]
    for n in names:
        for d in dirs:
            if (d / n).is_file():
                return ImageFont.truetype(str(d / n), size)
    return ImageFont.load_default(size)


def mono(size):
    return _font(["consola.ttf", "CascadiaMono.ttf", "DejaVuSansMono.ttf", "Menlo.ttc"], size)


def bold(size):
    return _font(["seguisb.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"], size)


def regular(size):
    return _font(["segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf"], size)


def _gradient(w: int, h: int) -> Image.Image:
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(h - 1, 1)
        c = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3))
        for x in range(w):
            px[x, y] = c
    return img


def diamond(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, glow: bool = True):
    """Логотип Haviton — ромб: помаранчевий, з гранню світлішою зверху."""
    pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    draw.polygon(pts, fill=ORANGE)
    draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy)], fill=ORANGE_LIGHT)
    draw.polygon([(cx - r * 0.42, cy), (cx, cy - r * 0.42), (cx + r * 0.42, cy), (cx, cy + r * 0.42)], fill=BG_TOP)


def version_line() -> str:
    """«Версія 36 · 13.12.2026 · збірка 107» — номер збірки дає GitHub (BUILD у haviton/_build.py)."""
    import importlib
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    hv = importlib.import_module("haviton")
    d = hv.VERSION_DATE
    date = f"{d[:2]}.{d[2:4]}.{d[4:]}" if len(d) == 8 else d
    build = getattr(hv, "BUILD", 0)
    return f"Версія {hv.VERSION_NUMBER} · {date}" + (f" · збірка {build}" if build else "")


def wizard_image(w: int, h: int) -> Image.Image:
    """Велика панель зліва: «живий код» Haviton, поверх — логотип і назва."""
    k = w / 240
    img = _gradient(w, h).convert("RGBA")
    code = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(code)
    f = mono(max(8, int(9.5 * k)))
    line_h = int(13.5 * k)
    rnd = random.Random(7)
    y = int(6 * k)
    i = 0
    while y < h:
        text, kind = CODE[i % len(CODE)]
        if text:
            fade = 0.35 + 0.65 * abs(math.sin(i * 0.37))       # рядки різної яскравості, як у редакторі
            col = COLORS[kind] + (int(120 * fade),)
            d.text((int(10 * k) + rnd.randint(0, int(4 * k)), y), text, font=f, fill=col)
        y += line_h
        i += 1
    img = Image.alpha_composite(img, code)
    # затемнення в центрі під логотип
    shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    cy = int(h * 0.36)
    sd.ellipse((-w * 0.35, cy - h * 0.24, w * 1.35, cy + h * 0.30), fill=(14, 15, 19, 228))
    shade = shade.filter(ImageFilter.GaussianBlur(int(18 * k)))
    img = Image.alpha_composite(img, shade)
    # світіння за ромбом
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    r = 34 * k
    gd.ellipse((w / 2 - r * 1.9, cy - r * 1.9 - 30 * k, w / 2 + r * 1.9, cy + r * 1.9 - 30 * k), fill=ORANGE + (90,))
    glow = glow.filter(ImageFilter.GaussianBlur(int(22 * k)))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    diamond(d, w / 2, cy - 30 * k, r)
    title_f = bold(int(30 * k))
    title = "HAVITON"
    spacing = int(3 * k)
    widths = [d.textlength(ch, font=title_f) for ch in title]
    tw = sum(widths) + spacing * (len(title) - 1)
    x = (w - tw) / 2
    ty = cy + 22 * k
    for ch, cw in zip(title, widths, strict=True):
        d.text((x, ty), ch, font=title_f, fill=(245, 246, 248))
        x += cw + spacing
    sub_f = regular(int(11.5 * k))
    for j, line in enumerate(["станція для створення", "3D-ігор зі штучним інтелектом"]):
        lw = d.textlength(line, font=sub_f)
        d.text(((w - lw) / 2, ty + 44 * k + j * 16 * k), line, font=sub_f, fill=(170, 176, 188))
    # версія й номер збірки — над помаранчевою смужкою внизу
    vf = regular(int(10.5 * k))
    vl = version_line()
    vw = d.textlength(vl, font=vf)
    d.rectangle((0, h - int(30 * k), w, h - int(5 * k)), fill=(14, 15, 19))
    d.text(((w - vw) / 2, h - int(25 * k)), vl, font=vf, fill=(214, 218, 226))
    d.rectangle((0, h - int(5 * k), w, h), fill=ORANGE)
    return img.convert("RGB")


def small_image(s: int) -> Image.Image:
    img = Image.new("RGBA", (s, s), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    pad = s * 0.06
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=s * 0.18, fill=BG_TOP)
    diamond(d, s / 2, s / 2, s * 0.3)
    bg = Image.new("RGB", (s, s), (255, 255, 255))
    bg.paste(img, mask=img.split()[3])
    return bg


def icon_image(s: int) -> Image.Image:
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=s * 0.22, fill=BG_TOP)
    diamond(d, s / 2, s / 2, s * 0.34)
    return img


def whatsnew(dest: Path) -> None:
    """Сторінка «Що нового» в інсталяторі: верхній розділ CHANGELOG.md простим текстом."""
    import re
    changelog = Path(__file__).resolve().parents[1] / "CHANGELOG.md"
    text = changelog.read_text(encoding="utf-8") if changelog.exists() else ""
    parts = re.split(r"^## ", text, flags=re.M)
    top = parts[1] if len(parts) > 1 else ""
    lines = top.strip().splitlines()
    head = lines[0].split("—", 1)[-1].strip() if lines else ""
    body = []
    for ln in lines[1:]:
        ln = re.sub(r"\*\*(.+?)\*\*", r"\1", ln).replace("`", "")
        body.append("• " + ln[2:] if ln.startswith("- ") else ln)
    out = "Що нового в цій версії Haviton" + (f": {head}" if head else "") + "\n\n" + "\n".join(body).strip() + "\n"
    dest.write_text(out, encoding="utf-8-sig")         # з BOM — Inno Setup правильно покаже українські літери


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    # розміри для масштабу Windows 100/125/150/175/200 %
    for pct, (w, h) in zip((100, 125, 150, 175, 200), ((240, 459), (300, 574), (360, 688), (420, 803), (480, 918)),
                           strict=True):
        wizard_image(w, h).save(out / f"wizard_{pct}.bmp")
    for pct, s in zip((100, 125, 150, 175, 200), (58, 71, 85, 103, 116), strict=True):
        small_image(s).save(out / f"small_{pct}.bmp")
    icon_image(256).save(out / "haviton.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128),
                                                      (256, 256)])
    icon_image(512).save(out / "haviton.png")
    whatsnew(out / "whatsnew.txt")
    print("Картинки інсталятора:", ", ".join(sorted(p.name for p in out.iterdir())))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "installer" / "art")
