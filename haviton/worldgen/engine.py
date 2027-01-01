"""Мінімум рушія для генератора світу: вектори, кольори, вузли, сітки, матеріали, шум і випадкові числа.

Відтворює ту поведінку Godot, на яку спирається генератор (bridge/*.gd): ті самі випадкові числа з того самого
зерна, той самий шум, той самий поворот і порядок вершин. Нічого не малює — лише рахує форми.
"""

from __future__ import annotations

import json
import math
import random
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

D = object()                       # «аргумент не передали»
PI, TAU, INF, NAN = math.pi, math.tau, math.inf, math.nan
OK, ERR_FILE_UNRECOGNIZED, FAILED = 0, 15, 1
ROOT: dict = {"game": None, "kit": None, "args": []}      # тека гри, тека kit, аргументи запуску
LOG: list[str] = []
_scripts: dict = {}


def path(p: str) -> Path:
    p = str(p)
    if p.startswith("res://haviton/kit/"):
        return ROOT["kit"] / p[len("res://haviton/kit/"):]
    if p.startswith("res://"):
        q = ROOT["game"] / p[6:]
        return ROOT["game"] / "_" if ".." in Path(p[6:]).parts else q      # рівень не читає файлів поза грою
    if p.startswith("user://"):
        return ROOT["game"] / ".haviton_user" / p[7:]        # збережень гри тут нема й не буде
    return Path(p)


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


# ------------------------------------------------------------------ невідоме: мовчазна заглушка (меню, звук, мережа)
class _Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return 0 if n.isupper() or n[:1].isupper() and "_" in n else (lambda *a, **k: Stub())


class Stub(metaclass=_Meta):
    def __init__(self, *a):
        pass

    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Stub()

    def __call__(self, *a, **k):
        return Stub()

    def __bool__(self):
        return False

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0

    def __getitem__(self, k):
        return Stub()

    def __setitem__(self, k, v):
        pass

    def __int__(self):
        return 0

    def __float__(self):
        return 0.0

    def __str__(self):
        return ""

    def __add__(self, o):
        return o
    __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __add__

    def __lt__(self, o):
        return False
    __gt__ = __le__ = __ge__ = __lt__


def __getattr__(name):            # G.Незнайомий → заглушка; константи клавіш тощо → 0
    if name.startswith("__"):
        raise AttributeError(name)
    if name.isupper() or "_" in name:
        return 0
    return type(name, (Stub,), {})


# ------------------------------------------------------------------ вектори
class Vector2:
    __slots__ = ("x", "y")

    def __init__(self, x=0.0, y=0.0):
        if isinstance(x, Vector2):
            x, y = x.x, x.y
        self.x, self.y = x + 0.0, y + 0.0

    def __add__(a, b): return Vector2(a.x + b.x, a.y + b.y)
    def __sub__(a, b): return Vector2(a.x - b.x, a.y - b.y)
    def __mul__(a, b): return Vector2(a.x * b.x, a.y * b.y) if isinstance(b, Vector2) else Vector2(a.x * b, a.y * b)
    __rmul__ = __mul__
    def __truediv__(a, b): return Vector2(a.x / b.x, a.y / b.y) if isinstance(b, Vector2) else Vector2(a.x / b, a.y / b)
    def __neg__(a): return Vector2(-a.x, -a.y)
    def __eq__(a, b): return isinstance(b, Vector2) and a.x == b.x and a.y == b.y
    def __hash__(a): return hash((a.x, a.y))
    def __bool__(a): return bool(a.x or a.y)
    def __getitem__(a, i): return (a.x, a.y)[i]
    def __str__(a): return f"({a.x}, {a.y})"
    def length(a): return math.hypot(a.x, a.y)
    def length_squared(a): return a.x * a.x + a.y * a.y
    def distance_to(a, b): return math.hypot(a.x - b.x, a.y - b.y)
    def distance_squared_to(a, b): return (a.x - b.x) ** 2 + (a.y - b.y) ** 2
    def dot(a, b): return a.x * b.x + a.y * b.y
    def cross(a, b): return a.x * b.y - a.y * b.x
    def angle(a): return math.atan2(a.y, a.x)
    def abs(a): return Vector2(abs(a.x), abs(a.y))
    def orthogonal(a): return Vector2(a.y, -a.x)
    def floor(a): return Vector2(math.floor(a.x), math.floor(a.y))
    def ceil(a): return Vector2(math.ceil(a.x), math.ceil(a.y))
    def round(a): return Vector2(gd_roundf(a.x), gd_roundf(a.y))
    def lerp(a, b, t): return Vector2(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t)
    def clamp(a, lo, hi): return Vector2(min(max(a.x, lo.x), hi.x), min(max(a.y, lo.y), hi.y))

    def normalized(a):
        n = math.hypot(a.x, a.y)
        return Vector2(a.x / n, a.y / n) if n else Vector2()

    def rotated(a, t):
        c, s = math.cos(t), math.sin(t)
        return Vector2(a.x * c - a.y * s, a.x * s + a.y * c)

    def limit_length(a, m=1.0):
        n = a.length()
        return a * (m / n) if n > m and n > 0 else a

    def move_toward(a, b, d):
        v = b - a
        n = v.length()
        return b if n <= d or n < 1e-5 else a + v / n * d


Vector2.ZERO, Vector2.ONE = Vector2(), Vector2(1, 1)
Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT = Vector2(0, -1), Vector2(0, 1), Vector2(-1, 0), Vector2(1, 0)


class Vector2i(Vector2):
    __slots__ = ()

    def __init__(self, x=0, y=0):
        if isinstance(x, Vector2):
            x, y = x.x, x.y
        self.x, self.y = int(x), int(y)


Vector2i.ZERO, Vector2i.ONE = Vector2i(), Vector2i(1, 1)


class Vector3:
    __slots__ = ("x", "y", "z")

    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = x + 0.0, y + 0.0, z + 0.0

    def __add__(a, b): return Vector3(a.x + b.x, a.y + b.y, a.z + b.z)
    def __sub__(a, b): return Vector3(a.x - b.x, a.y - b.y, a.z - b.z)

    def __mul__(a, b):
        if isinstance(b, Vector3):
            return Vector3(a.x * b.x, a.y * b.y, a.z * b.z)
        if isinstance(b, (int, float)):
            return Vector3(a.x * b, a.y * b, a.z * b)
        return NotImplemented

    def __rmul__(a, b): return Vector3(a.x * b, a.y * b, a.z * b)
    def __truediv__(a, b): return Vector3(a.x / b.x, a.y / b.y, a.z / b.z) if isinstance(b, Vector3) else Vector3(a.x / b, a.y / b, a.z / b)
    def __neg__(a): return Vector3(-a.x, -a.y, -a.z)
    def __eq__(a, b): return isinstance(b, Vector3) and a.x == b.x and a.y == b.y and a.z == b.z
    def __hash__(a): return hash((a.x, a.y, a.z))
    def __bool__(a): return bool(a.x or a.y or a.z)
    def __getitem__(a, i): return (a.x, a.y, a.z)[i]
    def __str__(a): return f"({a.x}, {a.y}, {a.z})"
    def length(a): return math.sqrt(a.x * a.x + a.y * a.y + a.z * a.z)
    def length_squared(a): return a.x * a.x + a.y * a.y + a.z * a.z
    def distance_to(a, b): return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2)
    def distance_squared_to(a, b): return (a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2
    def dot(a, b): return a.x * b.x + a.y * b.y + a.z * b.z
    def cross(a, b): return Vector3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x)
    def abs(a): return Vector3(abs(a.x), abs(a.y), abs(a.z))
    def lerp(a, b, t): return Vector3(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t)
    def direction_to(a, b): return (b - a).normalized()
    def rotated(a, ax, t): return Basis(ax, t) * a

    def normalized(a):
        n = math.sqrt(a.x * a.x + a.y * a.y + a.z * a.z)
        return Vector3(a.x / n, a.y / n, a.z / n) if n else Vector3()

    def limit_length(a, m=1.0):
        n = a.length()
        return a * (m / n) if n > m and n > 0 else a

    def move_toward(a, b, d):
        v = b - a
        n = v.length()
        return b if n <= d or n < 1e-5 else a + v / n * d


Vector3.ZERO, Vector3.ONE = Vector3(), Vector3(1, 1, 1)
Vector3.UP, Vector3.DOWN, Vector3.LEFT, Vector3.RIGHT = Vector3(0, 1, 0), Vector3(0, -1, 0), Vector3(-1, 0, 0), Vector3(1, 0, 0)
Vector3.FORWARD, Vector3.BACK = Vector3(0, 0, -1), Vector3(0, 0, 1)


class Vector4:
    __slots__ = ("x", "y", "z", "w")

    def __init__(self, x=0.0, y=0.0, z=0.0, w=0.0):
        self.x, self.y, self.z, self.w = x + 0.0, y + 0.0, z + 0.0, w + 0.0

    def __eq__(a, b): return isinstance(b, Vector4) and (a.x, a.y, a.z, a.w) == (b.x, b.y, b.z, b.w)
    def __hash__(a): return hash((a.x, a.y, a.z, a.w))


Vector4.ZERO = Vector4()


class Basis:
    """Стовпці x, y, z — куди переходять осі."""
    __slots__ = ("x", "y", "z")

    def __init__(self, x=None, y=None, z=None):
        if x is None:
            x, y, z = Vector3(1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, 1)
        elif z is None:                        # вісь і кут
            a, c, s = x, math.cos(y), math.sin(y)
            t = 1 - c
            x, y, z = (Vector3(a.x * a.x * t + c, a.x * a.y * t + a.z * s, a.x * a.z * t - a.y * s),
                       Vector3(a.x * a.y * t - a.z * s, a.y * a.y * t + c, a.y * a.z * t + a.x * s),
                       Vector3(a.x * a.z * t + a.y * s, a.y * a.z * t - a.x * s, a.z * a.z * t + c))
        self.x, self.y, self.z = x, y, z

    def __mul__(a, b):
        if isinstance(b, Vector3):
            x, y, z = a.x, a.y, a.z
            return Vector3(x.x * b.x + y.x * b.y + z.x * b.z, x.y * b.x + y.y * b.y + z.y * b.z, x.z * b.x + y.z * b.y + z.z * b.z)
        if isinstance(b, Basis):
            return Basis(a * b.x, a * b.y, a * b.z)
        return Basis(a.x * b, a.y * b, a.z * b)

    def __eq__(a, b): return isinstance(b, Basis) and a.x == b.x and a.y == b.y and a.z == b.z
    def __hash__(a): return hash((a.x, a.y, a.z))
    def scaled(a, s): return Basis(a.x * s, a.y * s, a.z * s)
    def determinant(a): return a.x.dot(a.y.cross(a.z))
    def transposed(a): return Basis(Vector3(a.x.x, a.y.x, a.z.x), Vector3(a.x.y, a.y.y, a.z.y), Vector3(a.x.z, a.y.z, a.z.z))
    def rotated(a, ax, t): return Basis(ax, t) * a

    def inverse(a):
        d = a.determinant() or 1e-30
        return Basis(a.y.cross(a.z) / d, a.z.cross(a.x) / d, a.x.cross(a.y) / d).transposed()

    def orthonormalized(a):
        x = a.x.normalized()
        y = (a.y - x * x.dot(a.y)).normalized()
        return Basis(x, y, (a.z - x * x.dot(a.z) - y * y.dot(a.z)).normalized())

    def get_scale(a):
        s = -1.0 if a.determinant() < 0 else 1.0
        return Vector3(a.x.length() * s, a.y.length() * s, a.z.length() * s)

    def get_euler(a):                           # порядок YXZ, як у Godot
        x, y, z = a.x, a.y, a.z
        m = -z.y
        if m < 0.9999999:
            if m > -0.9999999:
                return Vector3(math.asin(m), math.atan2(z.x, z.z), math.atan2(x.y, y.y))
            return Vector3(-math.pi / 2, -math.atan2(y.x, x.x), 0)
        return Vector3(math.pi / 2, math.atan2(y.x, x.x), 0)

    @staticmethod
    def from_euler(e):
        return Basis(Vector3.UP, e.y) * Basis(Vector3.RIGHT, e.x) * Basis(Vector3.BACK, e.z)

    @staticmethod
    def from_scale(s): return Basis(Vector3(s.x, 0, 0), Vector3(0, s.y, 0), Vector3(0, 0, s.z))

    @staticmethod
    def looking_at(t, up=Vector3.UP, model_front=False):
        z = t.normalized() if model_front else -t.normalized()
        x = up.cross(z).normalized()
        return Basis(x, z.cross(x), z)


Basis.IDENTITY = Basis()


class Transform3D:
    __slots__ = ("basis", "origin")

    def __init__(self, basis=None, origin=None):
        self.basis, self.origin = basis or Basis.IDENTITY, origin or Vector3.ZERO

    def __mul__(a, b):
        if isinstance(b, Transform3D):
            return Transform3D(a.basis * b.basis, a.basis * b.origin + a.origin)
        if isinstance(b, Vector3):
            return a.basis * b + a.origin
        if isinstance(b, AABB):
            pts = [a * Vector3(b.position.x + b.size.x * i, b.position.y + b.size.y * j, b.position.z + b.size.z * k)
                   for i in (0, 1) for j in (0, 1) for k in (0, 1)]
            return AABB.around(pts)
        return NotImplemented

    def __eq__(a, b): return isinstance(b, Transform3D) and a.basis == b.basis and a.origin == b.origin
    def __hash__(a): return hash((a.basis, a.origin))

    def affine_inverse(a):
        i = a.basis.inverse()
        return Transform3D(i, i * -a.origin)

    inverse = affine_inverse
    def translated(a, v): return Transform3D(a.basis, a.origin + v)
    def translated_local(a, v): return Transform3D(a.basis, a.origin + a.basis * v)
    def scaled(a, s): return Transform3D(a.basis.scaled(s), a.origin * s)
    def scaled_local(a, s): return Transform3D(Basis(a.basis.x * s.x, a.basis.y * s.y, a.basis.z * s.z), a.origin)
    def rotated(a, ax, t): return Transform3D(Basis(ax, t) * a.basis, Basis(ax, t) * a.origin)
    def rotated_local(a, ax, t): return Transform3D(a.basis * Basis(ax, t), a.origin)
    def looking_at(a, t, up=Vector3.UP): return Transform3D(Basis.looking_at(t - a.origin, up), a.origin)


Transform3D.IDENTITY = Transform3D()


class Rect2:
    __slots__ = ("position", "size")

    def __init__(self, a=None, b=None, c=None, d=None):
        if c is not None:
            a, b = Vector2(a, b), Vector2(c, d)
        self.position, self.size = a or Vector2(), b or Vector2()

    def __eq__(a, b): return isinstance(b, Rect2) and a.position == b.position and a.size == b.size
    def __hash__(a): return hash((a.position, a.size))
    def __bool__(a): return bool(a.position or a.size)
    @property
    def end(a): return a.position + a.size
    def get_center(a): return a.position + a.size * 0.5
    def get_area(a): return a.size.x * a.size.y
    def has_area(a): return a.size.x > 0 and a.size.y > 0
    def has_point(a, p): return a.position.x <= p.x < a.position.x + a.size.x and a.position.y <= p.y < a.position.y + a.size.y
    def grow(a, g): return Rect2(a.position - Vector2(g, g), a.size + Vector2(g, g) * 2)
    def abs(a): return Rect2(Vector2(min(a.position.x, a.end.x), min(a.position.y, a.end.y)), a.size.abs())

    def grow_individual(a, left, top, r, b):
        return Rect2(a.position - Vector2(left, top), a.size + Vector2(left + r, top + b))

    def intersects(a, b, borders=False):
        ae, be = a.end, b.end
        return a.position.x < be.x and ae.x > b.position.x and a.position.y < be.y and ae.y > b.position.y

    def intersection(a, b):
        p = Vector2(max(a.position.x, b.position.x), max(a.position.y, b.position.y))
        e = Vector2(min(a.end.x, b.end.x), min(a.end.y, b.end.y))
        return Rect2(p, e - p) if a.intersects(b) else Rect2()

    def encloses(a, b): return b.position.x >= a.position.x and b.position.y >= a.position.y and b.end.x <= a.end.x and b.end.y <= a.end.y

    def merge(a, b):
        p = Vector2(min(a.position.x, b.position.x), min(a.position.y, b.position.y))
        return Rect2(p, Vector2(max(a.end.x, b.end.x), max(a.end.y, b.end.y)) - p)

    def expand(a, v):
        p = Vector2(min(a.position.x, v.x), min(a.position.y, v.y))
        return Rect2(p, Vector2(max(a.end.x, v.x), max(a.end.y, v.y)) - p)


class AABB:
    __slots__ = ("position", "size")

    def __init__(self, p=None, s=None):
        self.position, self.size = p or Vector3(), s or Vector3()

    @staticmethod
    def around(pts):
        lo = Vector3(min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))
        return AABB(lo, Vector3(max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)) - lo)

    @property
    def end(a): return a.position + a.size
    def get_center(a): return a.position + a.size * 0.5
    def merge(a, b): return AABB.around([a.position, a.end, b.position, b.end])
    def expand(a, p): return AABB.around([a.position, a.end, p])
    def grow(a, g): return AABB(a.position - Vector3(g, g, g), a.size + Vector3(g, g, g) * 2)
    def get_longest_axis_size(a): return max(a.size.x, a.size.y, a.size.z)
    def has_point(a, p): return all(a.position[i] <= p[i] <= a.end[i] for i in range(3))


NAMED = {"white": (1, 1, 1), "black": (0, 0, 0), "red": (1, 0, 0), "green": (0, 0.5019608, 0), "blue": (0, 0, 1), "yellow": (1, 1, 0),
         "gray": (0.745098, 0.745098, 0.745098), "grey": (0.745098, 0.745098, 0.745098), "orange": (1, 0.647059, 0), "brown": (0.647059, 0.164706, 0.164706),
         "purple": (0.627451, 0.12549, 0.941176), "pink": (1, 0.752941, 0.796078), "gold": (1, 0.843137, 0), "silver": (0.752941, 0.752941, 0.752941),
         "cyan": (0, 1, 1), "beige": (0.960784, 0.960784, 0.862745), "navy": (0, 0, 0.501961)}


class Color:
    __slots__ = ("r", "g", "b", "a")

    def __init__(self, r=0.0, g=None, b=0.0, a=1.0):
        if isinstance(r, str):
            c = Color.from_string(r, Color())
            r, g, b, a = c.r, c.g, c.b, c.a
        elif isinstance(r, Color):
            r, g, b, a = r.r, r.g, r.b, r.a if g is None else g
        self.r, self.g, self.b, self.a = r + 0.0, (g or 0) + 0.0, b + 0.0, a + 0.0

    def __mul__(x, y):
        return Color(x.r * y.r, x.g * y.g, x.b * y.b, x.a * y.a) if isinstance(y, Color) else Color(x.r * y, x.g * y, x.b * y, x.a * y)
    __rmul__ = __mul__
    def __add__(x, y): return Color(x.r + y.r, x.g + y.g, x.b + y.b, x.a + y.a)
    def __sub__(x, y): return Color(x.r - y.r, x.g - y.g, x.b - y.b, x.a - y.a)
    def __truediv__(x, y): return Color(x.r / y, x.g / y, x.b / y, x.a / y)
    def __eq__(x, y): return isinstance(y, Color) and (x.r, x.g, x.b, x.a) == (y.r, y.g, y.b, y.a)
    def __hash__(x): return hash((x.r, x.g, x.b, x.a))
    def __str__(x): return f"({x.r:.4f}, {x.g:.4f}, {x.b:.4f}, {x.a:.4f})"
    def lerp(x, y, t): return Color(x.r + (y.r - x.r) * t, x.g + (y.g - x.g) * t, x.b + (y.b - x.b) * t, x.a + (y.a - x.a) * t)
    def darkened(x, k): return Color(x.r * (1 - k), x.g * (1 - k), x.b * (1 - k), x.a)
    def lightened(x, k): return Color(x.r + (1 - x.r) * k, x.g + (1 - x.g) * k, x.b + (1 - x.b) * k, x.a)
    def clamp(x, *_a): return Color(*(min(max(c, 0.0), 1.0) for c in (x.r, x.g, x.b, x.a)))
    def get_luminance(x): return 0.2126 * x.r + 0.7152 * x.g + 0.0722 * x.b
    def to_html(x, alpha=True): return "".join(f"{round(min(max(c, 0), 1) * 255):02x}" for c in ((x.r, x.g, x.b, x.a) if alpha else (x.r, x.g, x.b)))

    @property
    def v(x): return max(x.r, x.g, x.b)

    @property
    def s(x):
        m = max(x.r, x.g, x.b)
        return (m - min(x.r, x.g, x.b)) / m if m else 0.0

    @property
    def h(x):
        hi, lo = max(x.r, x.g, x.b), min(x.r, x.g, x.b)
        d = hi - lo
        if d == 0:
            return 0.0
        h = (x.g - x.b) / d if x.r == hi else 2 + (x.b - x.r) / d if x.g == hi else 4 + (x.r - x.g) / d
        h /= 6.0
        return h + 1.0 if h < 0 else h

    @staticmethod
    def from_hsv(h, s, v, a=1.0):
        i = math.floor(h * 6.0)
        f = h * 6.0 - i
        p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
        return Color(*((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q))[int(i) % 6], a)

    def srgb_to_linear(x):
        return Color(*(c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (x.r, x.g, x.b)), x.a)

    def linear_to_srgb(x):
        return Color(*(12.92 * c if c < 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in (x.r, x.g, x.b)), x.a)

    @staticmethod
    def from_string(t, default):
        t = str(t)
        hx = t.lstrip("#") if t.startswith("#") or len(t) in (3, 4, 6, 8) else ""
        try:
            if hx and len(hx) in (3, 4):
                hx = "".join(c * 2 for c in hx)
            if hx and len(hx) in (6, 8):
                v = [int(hx[i:i + 2], 16) / 255 for i in range(0, len(hx), 2)]
                return Color(*v)
        except ValueError:
            pass
        n = t.lower().replace(" ", "").replace("_", "").replace("-", "")
        return Color(*NAMED[n]) if n in NAMED else default


Color.WHITE, Color.BLACK, Color.GRAY, Color.RED = Color(1, 1, 1), Color(), Color(*NAMED["gray"]), Color(1, 0, 0)
Color.TRANSPARENT = Color(1, 1, 1, 0)


# ------------------------------------------------------------------ масиви, словники, рядки
def _gdlist(x):
    return x if isinstance(x, (Array, NpArray)) else Array(x)


class Array(list):
    FILL = None

    def size(self): return len(self)
    def is_empty(self): return not self
    def has(self, x): return x in self
    def front(self): return self[0] if self else None
    def back(self): return self[-1] if self else None
    def append_array(self, o): self.extend(o)
    def push_back(self, x): self.append(x)
    def push_front(self, x): list.insert(self, 0, x)
    def pop_front(self): return list.pop(self, 0) if self else None
    def pop_back(self): return list.pop(self) if self else None
    def remove_at(self, i): del self[i]
    def erase(self, x):
        if x in self:
            list.remove(self, x)
    def find(self, x, start=0):
        try:
            return list.index(self, x, start)
        except ValueError:
            return -1
    def fill(self, v): self[:] = [v] * len(self)
    def slice(self, a, b=None, step=1): return type(self)(self[a:b:step])
    def duplicate(self, deep=False): return type(self)(_dup(x) for x in self) if deep else type(self)(self)
    def filter(self, f): return Array(x for x in self if f(x))
    def map(self, f): return Array(f(x) for x in self)
    def any(self, f): return any(f(x) for x in self)
    def all(self, f): return all(f(x) for x in self)
    def reduce(self, f, acc=None):
        for x in self:
            acc = x if acc is None else f(acc, x)
        return acc
    def max(self): return max(self) if self else None
    def min(self): return min(self) if self else None
    def pick_random(self): return random.choice(self) if self else None
    def shuffle(self): random.shuffle(self)
    def __add__(self, o): return type(self)(list(self) + list(o))
    __hash__ = None

    def sort_custom(self, f):
        from functools import cmp_to_key
        list.sort(self, key=cmp_to_key(lambda a, b: -1 if f(a, b) else (1 if f(b, a) else 0)))

    def resize(self, n):
        if n < len(self):
            del self[n:]
        else:
            self.extend([self._zero()] * (n - len(self)))

    def _zero(self): return None


def _packed(name, zero, pack):
    def to_bytes(self):
        return pack(self)
    return type(name, (Array,), {"_zero": lambda self: zero, "to_byte_array": to_bytes, "duplicate": lambda self, *_a: type(self)(self)})


def _pk(fmt, get):
    return lambda s: PackedByteArray(np.array([get(v) for v in s] if get else list(s), dtype=fmt).tobytes())


PackedVector2Array = _packed("PackedVector2Array", Vector2.ZERO, _pk("<f4", lambda v: (v.x, v.y)))
PackedVector3Array = _packed("PackedVector3Array", Vector3.ZERO, _pk("<f4", lambda v: (v.x, v.y, v.z)))
PackedColorArray = _packed("PackedColorArray", Color(), lambda s: PackedByteArray(np.clip(np.array([(v.r, v.g, v.b, v.a) for v in s], "<f4"), 0, 1).tobytes()))
PackedFloat32Array = _packed("PackedFloat32Array", 0.0, _pk("<f4", None))
PackedFloat64Array = _packed("PackedFloat64Array", 0.0, _pk("<f8", None))
PackedInt32Array = _packed("PackedInt32Array", 0, _pk("<i4", None))
PackedStringArray = _packed("PackedStringArray", "", lambda s: PackedByteArray())


class NpArray:
    """Великий масив чисел із файла форм: читається, як масив Godot, але лежить одним шматком."""

    def __init__(self, a, wrap):
        self.a, self.wrap = a, wrap

    def __len__(self): return len(self.a)
    def size(self): return len(self.a)
    def is_empty(self): return len(self.a) == 0
    def __bool__(self): return len(self.a) > 0
    def __getitem__(self, i): return self.wrap(self.a[i])
    def __iter__(self): return (self.wrap(x) for x in self.a)
    def to_byte_array(self): return PackedByteArray(self.a.tobytes())


class PackedByteArray(bytearray):
    def size(self): return len(self)
    def is_empty(self): return not self
    def slice(self, a, b=None): return PackedByteArray(self[a:b])
    def decompress(self, _size, _mode=0): return PackedByteArray(zlib.decompress(bytes(self)))
    def get_string_from_utf8(self): return bytes(self).decode("utf-8", "replace")
    def to_vector3_array(self): return NpArray(np.frombuffer(bytes(self), "<f4").reshape(-1, 3), lambda v: Vector3(float(v[0]), float(v[1]), float(v[2])))
    def to_vector2_array(self): return NpArray(np.frombuffer(bytes(self), "<f4").reshape(-1, 2), lambda v: Vector2(float(v[0]), float(v[1])))
    def to_int32_array(self): return NpArray(np.frombuffer(bytes(self), "<i4"), int)
    def to_float32_array(self): return NpArray(np.frombuffer(bytes(self), "<f4"), float)


def _dup(x): return x.duplicate(True) if isinstance(x, (Array, Dictionary)) else x


class Dictionary(dict):
    def has(self, k): return k in self
    def has_all(self, ks): return all(k in self for k in ks)
    def size(self): return len(self)
    def is_empty(self): return not self
    def erase(self, k): return dict.pop(self, k, D) is not D
    def keys(self): return Array(dict.keys(self))
    def values(self): return Array(dict.values(self))
    def duplicate(self, deep=False): return Dictionary({k: _dup(v) for k, v in self.items()} if deep else self)
    def merged(self, o, over=False): return Dictionary({**self, **o} if over else {**o, **self})
    def __hash__(self): return id(self)

    def merge(self, o, over=False):
        for k, v in o.items():
            if over or k not in self:
                self[k] = v

    def get(self, k, d=None): return dict.get(self, k, d)

    def get_or_add(self, k, d=None): return self.setdefault(k, d)


def wrap(x):
    """Звичайні дані Python (JSON) → масиви й словники генератора; усі числа, як у Godot, дробові."""
    if isinstance(x, dict):
        return Dictionary({k: wrap(v) for k, v in x.items()})
    if isinstance(x, (list, tuple)):
        return Array(wrap(v) for v in x)
    return float(x) if isinstance(x, int) and not isinstance(x, bool) else x


def _shash(s: str) -> int:
    h = 5381
    for c in s:
        h = (h * 33 + ord(c)) & 0xFFFFFFFF
    return h


def _split(s, sep="", empty=True, _n=0):
    parts = s.split(sep) if sep else list(s)
    return PackedStringArray(p for p in parts if p or empty)


STR = {
    "to_lower": lambda s: s.lower(), "to_upper": lambda s: s.upper(), "begins_with": lambda s, p: s.startswith(p), "ends_with": lambda s, p: s.endswith(p),
    "split": _split, "substr": lambda s, a, n=-1: s[a:] if n < 0 else s[a:a + n], "replace": lambda s, a, b: s.replace(a, b),
    "strip_edges": lambda s, left=True, right=True: s.strip() if left and right else s.lstrip() if left else s.rstrip(), "hash": _shash,
    "is_empty": lambda s: not s, "length": len, "find": lambda s, x, a=0: s.find(x, a), "contains": lambda s, x: x in s,
    "capitalize": lambda s: " ".join(w[:1].upper() + w[1:].lower() for w in s.replace("_", " ").split()),
    "get_slice": lambda s, d, i: (s.split(d) + [""] * (i + 1))[i], "repeat": lambda s, n: s * n, "join": lambda s, a: s.join(map(str, a)),
    "get_extension": lambda s: s.rsplit(".", 1)[1] if "." in s.rsplit("/", 1)[-1] else "", "get_basename": lambda s: s.rsplit(".", 1)[0] if "." in s.rsplit("/", 1)[-1] else s,
    "get_file": lambda s: s.rsplit("/", 1)[-1], "get_base_dir": lambda s: s.rsplit("/", 1)[0] if "/" in s else "", "trim_prefix": lambda s, p: s.removeprefix(p),
    "trim_suffix": lambda s, p: s.removesuffix(p), "count": lambda s, x: s.count(x), "to_int": lambda s: gd_int(s), "to_float": lambda s: gd_float(s),
    "left": lambda s, n: s[:n], "right": lambda s, n: s[-n:] if n else "", "is_valid_int": lambda s: s.lstrip("+-").isdigit(), "unicode_at": lambda s, i: ord(s[i]),
    "pad_zeros": lambda s, n: s.zfill(n), "lstrip": lambda s, c: s.lstrip(c), "rstrip": lambda s, c: s.rstrip(c), "insert": lambda s, i, t: s[:i] + t + s[i:],
    "erase": lambda s, a, n=1: s[:a] + s[a + n:], "reverse": lambda s: s[::-1], "to_utf8_buffer": lambda s: PackedByteArray(s.encode()),
}


def m(o, name, *a):
    """Виклик методу, який буває і в рядка, і в масиву, і в об'єкта."""
    if isinstance(o, str):
        return STR[name](o, *a)
    if name == "call":
        return o(*a)
    if name == "bind" and callable(o):
        return lambda *x: o(*x, *a)
    if name == "call_deferred":
        return None
    if name == "hash":
        return hash(o) & 0xFFFFFFFF
    return getattr(o, name)(*a)


def seta(o, name, v):
    """Зміна частини значення (pos.y = 1): вектор — новий, об'єкт — той самий."""
    if isinstance(o, Vector3):
        return Vector3(**{"x": o.x, "y": o.y, "z": o.z, name: v})
    if isinstance(o, Vector2):
        return type(o)(**{"x": o.x, "y": o.y, name: v})
    if isinstance(o, Vector4):
        return Vector4(**{"x": o.x, "y": o.y, "z": o.z, "w": o.w, name: v})
    if isinstance(o, Color):
        if name in "rgba":
            return Color(**{"r": o.r, "g": o.g, "b": o.b, "a": o.a, name: v})
        h = {"h": o.h, "s": o.s, "v": o.v, name: v}
        return Color.from_hsv(h["h"], h["s"], h["v"], o.a)
    if isinstance(o, (Rect2, AABB)):
        if name == "end":
            return type(o)(o.position, v - o.position)
        return type(o)(v if name == "position" else o.position, v if name == "size" else o.size)
    if isinstance(o, Transform3D):
        return Transform3D(v if name == "basis" else o.basis, v if name == "origin" else o.origin)
    if isinstance(o, Basis):
        return Basis(*(v if n == name else getattr(o, n) for n in "xyz"))
    setattr(o, name, v)
    return o


def has(box, x):
    if isinstance(box, Rect2):
        return box.has_point(x)
    return x in box


def it(x):
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return range(int(x))
    return x


def div(a, b):
    if type(a) is float or type(b) is float:
        return a / b if b else (math.inf if a > 0 else -math.inf if a < 0 else math.nan)
    if isinstance(a, int) and isinstance(b, int):
        q = abs(a) // abs(b)
        return q if (a < 0) == (b < 0) else -q
    return a / b


def mod(a, b):
    if isinstance(a, str):
        args = list(b) if isinstance(b, list) else [b]
        import re
        kinds = re.findall(r"%[-+0 ]*(?:\d+|\*)?(?:\.\d+)?([a-zA-Z%])", a)
        i = 0
        for k in kinds:
            if k == "%":
                continue
            args[i] = gd_str(args[i]) if k == "s" else int(args[i]) if k in "dxXoc" else float(args[i])
            i += 1
        return a % tuple(args)
    if isinstance(a, int) and isinstance(b, int):
        return int(math.fmod(a, b))
    return math.fmod(a, b)


TYPES = {"String": str, "int": int, "float": float, "bool": bool, "Dictionary": dict, "Array": (list,), "Vector3": Vector3, "Vector2": Vector2, "Color": Color}


def isa(o, t):
    if t == "int":
        return isinstance(o, int) and not isinstance(o, bool)
    k = TYPES.get(t) or globals().get(t)
    if t == "Array":
        return type(o) is Array
    return isinstance(o, k) if k else False


# ------------------------------------------------------------------ функції мови
def _num(x):
    return float(x) if isinstance(x, (int, float)) else gd_float(x)


def to_float(x): return x + 0.0 if isinstance(x, (int, float)) else gd_float(x)
def to_int(x): return x if type(x) is int else gd_int(x)


def gd_str(*a):
    out = ""
    for x in a:
        out += {True: "true", False: "false", None: "<null>"}[x] if x is None or isinstance(x, bool) else str(x)
    return out


def gd_float(x):
    if isinstance(x, str):
        import re
        k = re.match(r"\s*[-+]?\d*\.?\d*(?:[eE][-+]?\d+)?", x)
        try:
            return float(k.group())
        except ValueError:
            return 0.0
    return float(x) if x is not None else 0.0


def gd_int(x):
    if isinstance(x, str):
        return int(gd_float(x))
    return int(x) if x is not None and x == x and abs(float(x)) != math.inf else 0


def gd_bool(x): return bool(x)
gd_sin, gd_cos, gd_tan, gd_atan, gd_atan2, gd_exp = math.sin, math.cos, math.tan, math.atan, math.atan2, math.exp
def gd_asin(x): return math.asin(min(max(x, -1), 1))
def gd_acos(x): return math.acos(min(max(x, -1), 1))
def gd_sqrt(x): return math.sqrt(x) if x >= 0 else math.nan
def gd_log(x): return math.log(x) if x > 0 else -math.inf
def gd_pow(a, b): return math.pow(a, b) if not (a < 0 and b != int(b)) else math.nan
def gd_abs(x): return x.abs() if hasattr(x, "abs") else abs(x)
def gd_absf(x): return abs(x + 0.0)
def gd_absi(x): return abs(int(x))
def gd_sign(x): return (x > 0) - (x < 0)
def gd_signf(x): return float((x > 0) - (x < 0))
def gd_signi(x): return int((x > 0) - (x < 0))
gd_min, gd_max = min, max
def gd_minf(a, b): return (a if a < b else b) + 0.0
def gd_maxf(a, b): return (a if a > b else b) + 0.0
def gd_mini(a, b): return int(min(a, b))
def gd_maxi(a, b): return int(max(a, b))
def gd_clamp(x, a, b): return x.clamp(a, b) if hasattr(x, "clamp") else a if x < a else b if x > b else x
def gd_clampf(x, a, b): return (a if x < a else b if x > b else x) + 0.0
def gd_clampi(x, a, b): return int(a if x < a else b if x > b else x)
def gd_lerp(a, b, t): return a.lerp(b, t) if hasattr(a, "lerp") else a + (b - a) * t
def gd_lerpf(a, b, t): return a + (b - a) * t + 0.0
def gd_floor(x): return float(math.floor(x)) if isinstance(x, float) else x
def gd_ceil(x): return float(math.ceil(x)) if isinstance(x, float) else x
def gd_floorf(x): return float(math.floor(x))
def gd_ceilf(x): return float(math.ceil(x))
def gd_floori(x): return math.floor(x)
def gd_ceili(x): return math.ceil(x)
def gd_roundf(x): return math.copysign(math.floor(abs(x) + 0.5), x)
def gd_round(x): return gd_roundf(x) if isinstance(x, float) else x
def gd_roundi(x): return int(gd_roundf(x))
def gd_fmod(a, b): return math.fmod(a, b)
def gd_fposmod(a, b): return a % b
def gd_posmod(a, b): return a % b
def gd_wrapi(x, a, b): return a if a == b else a + (int(x) - a) % (b - a)
def gd_wrapf(x, a, b): return a if a == b else a + (x - a) % (b - a)
def gd_snappedf(x, s): return math.floor(x / s + 0.5) * s if s else x
gd_snapped = gd_snappedf
gd_deg_to_rad, gd_rad_to_deg = math.radians, math.degrees
def gd_linear_to_db(x): return 20 * math.log10(x) if x > 0 else -math.inf
def gd_db_to_linear(x): return 10 ** (x / 20)
def gd_is_same(a, b): return a is b
def gd_is_zero_approx(x): return abs(x) < 1e-5
def gd_is_equal_approx(a, b): return abs(a - b) < 1e-5 * max(abs(a), 1)
def gd_inverse_lerp(a, b, x): return (x - a) / (b - a)
def gd_is_nan(x): return x != x
def gd_is_inf(x): return abs(x) == math.inf
def gd_remap(x, a, b, c, d): return c + (d - c) * (x - a) / (b - a)
def gd_move_toward(a, b, d): return b if abs(b - a) <= d else a + math.copysign(d, b - a)
def gd_ease(x, _c): return x
def gd_range(*a): return range(*(int(x) for x in a))
def gd_len(x): return len(x)
def gd_randf(): return random.random()
def gd_randi(): return random.getrandbits(32)
def gd_randf_range(a, b): return random.uniform(a, b)
def gd_randi_range(a, b): return random.randint(int(a), int(b))
def gd_print(*a): LOG.append(gd_str(*a))
def gd_push_warning(*a): LOG.append("! " + gd_str(*a))
def gd_push_error(*a): LOG.append("!! " + gd_str(*a))
def gd_hash(x): return _shash(x) if isinstance(x, str) else hash(tuple(x) if isinstance(x, list) else x) & 0xFFFFFFFF
def gd_is_instance_valid(x): return x is not None and not isinstance(x, Stub) and not getattr(x, "_freed", False)


def gd_lerp_angle(a, b, t):
    d = math.fmod(b - a, TAU)
    return a + (math.fmod(2 * d, TAU) - d) * t


def gd_smoothstep(a, b, x):
    if a == b:
        return a
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


TYPE_NIL, TYPE_BOOL, TYPE_INT, TYPE_FLOAT, TYPE_STRING, TYPE_VECTOR2, TYPE_VECTOR3, TYPE_COLOR = 0, 1, 2, 3, 4, 5, 9, 20
TYPE_OBJECT, TYPE_DICTIONARY, TYPE_ARRAY = 24, 27, 28


def gd_typeof(x):
    for t, k in ((bool, 1), (int, 2), (float, 3), (str, 4), (dict, 27), (Vector2, 5), (Vector3, 9), (Color, 20)):
        if isinstance(x, t):
            return k
    return 0 if x is None else 28 if type(x) is Array else 29 if isinstance(x, Array) else 24


# ------------------------------------------------------------------ випадкові числа й шум — точно, як у Godot
M64 = (1 << 64) - 1


class RandomNumberGenerator:
    INC = 1442695040888963407

    def __init__(self):
        self._state = random.getrandbits(64)
        self.seed = random.getrandbits(63)

    @property
    def seed(self): return self._seed

    @seed.setter
    def seed(self, s):
        self._seed = int(s) & M64
        self._state = 0
        self._inc = ((self.INC << 1) | 1) & M64
        self._next()
        self._state = (self._state + self._seed) & M64
        self._next()

    def _next(self):
        o = self._state
        self._state = (o * 6364136223846793005 + self._inc) & M64
        x = (((o >> 18) ^ o) >> 27) & 0xFFFFFFFF
        r = o >> 59
        return ((x >> r) | (x << ((-r) & 31))) & 0xFFFFFFFF

    def randi(self): return self._next()

    def randf(self):
        e = self._next()
        if e == 0:
            return 0.0
        return math.ldexp(f32(self._next() | 0x80000001), -32 - (32 - e.bit_length()))

    def randf_range(self, a, b): return f32(self.randf() * (f32(b) - f32(a)) + f32(a))

    def randi_range(self, a, b):
        a, b = int(a), int(b)
        if a == b:
            return a
        n = (abs(b - a) + 1) & 0xFFFFFFFF
        lim = ((-n) & 0xFFFFFFFF) % n
        while True:
            r = self._next()
            if r >= lim:
                return r % n + min(a, b)

    def randomize(self): self.seed = random.getrandbits(63)


_G24 = [(math.cos(t), math.sin(t)) for t in ()]
_BASE = [0.130526192220052, 0.99144486137381, 0.38268343236509, 0.923879532511287, 0.608761429008721, 0.793353340291235, 0.793353340291235, 0.608761429008721,
         0.923879532511287, 0.38268343236509, 0.99144486137381, 0.130526192220051, 0.99144486137381, -0.130526192220051, 0.923879532511287, -0.38268343236509,
         0.793353340291235, -0.60876142900872, 0.608761429008721, -0.793353340291235, 0.38268343236509, -0.923879532511287, 0.130526192220052, -0.99144486137381,
         -0.130526192220052, -0.99144486137381, -0.38268343236509, -0.923879532511287, -0.608761429008721, -0.793353340291235, -0.793353340291235, -0.608761429008721,
         -0.923879532511287, -0.38268343236509, -0.99144486137381, -0.130526192220052, -0.99144486137381, 0.130526192220051, -0.923879532511287, 0.38268343236509,
         -0.793353340291235, 0.608761429008721, -0.608761429008721, 0.793353340291235, -0.38268343236509, 0.923879532511287, -0.130526192220052, 0.99144486137381]
_GRAD = _BASE * 5 + [0.38268343236509, 0.923879532511287, 0.923879532511287, 0.38268343236509, 0.923879532511287, -0.38268343236509, 0.38268343236509, -0.923879532511287,
                     -0.38268343236509, -0.923879532511287, -0.923879532511287, -0.38268343236509, -0.923879532511287, 0.38268343236509, -0.38268343236509, 0.923879532511287]
PX, PY, MASK = 501125321, 1136930381, 0xFFFFFFFF


class FastNoiseLite:
    """Шум OpenSimplex2S із фракталом FBM — типовий для Godot."""
    TYPE_SIMPLEX_SMOOTH = 1

    def __init__(self):
        self.seed, self.frequency, self.noise_type = 0, 0.01, 1
        self.fractal_octaves, self.fractal_lacunarity, self.fractal_gain = 5, 2.0, 0.5

    @staticmethod
    def _g(seed, xp, yp, x, y):
        h = (seed ^ xp ^ yp) & MASK
        h = (h * 0x27d4eb2d) & MASK
        h ^= (h - (1 << 32) if h & 0x80000000 else h) >> 15 & MASK
        h &= 254
        return x * _GRAD[h] + y * _GRAD[h | 1]

    def _one(self, seed, x, y):
        i, j = math.floor(x), math.floor(y)
        xi, yi = x - i, y - j
        i, j = (i * PX) & MASK, (j * PY) & MASK
        g, i1, j1 = self._g, (i + PX) & MASK, (j + PY) & MASK
        g2 = 0.21132486540518713                       # (3 - √3) / 6
        t = (xi + yi) * g2
        x0, y0 = xi - t, yi - t
        a0 = 2 / 3 - x0 * x0 - y0 * y0
        v = (a0 * a0) * (a0 * a0) * g(seed, i, j, x0, y0)
        a1 = 2 * (1 - 2 * g2) * (1 / g2 - 2) * t + (-2 * (1 - 2 * g2) * (1 - 2 * g2) + a0)
        x1, y1 = x0 - (1 - 2 * g2), y0 - (1 - 2 * g2)
        v += (a1 * a1) * (a1 * a1) * g(seed, i1, j1, x1, y1)
        d = xi - yi
        i2, j2 = (i + PX * 2) & MASK, (j + PY * 2) & MASK
        im, jm = (i - PX) & MASK, (j - PY) & MASK

        def add(ii, jj, dx, dy):
            xx, yy = x0 + dx, y0 + dy
            a = 2 / 3 - xx * xx - yy * yy
            return (a * a) * (a * a) * g(seed, ii, jj, xx, yy) if a > 0 else 0.0
        if t > g2:
            if xi + d > 1:
                v += add(i2, j1, 3 * g2 - 2, 3 * g2 - 1)
            else:
                v += add(i, j1, g2, g2 - 1)
            if yi - d > 1:
                v += add(i1, j2, 3 * g2 - 1, 3 * g2 - 2)
            else:
                v += add(i1, j, g2 - 1, g2)
        else:
            if xi + d < 0:
                v += add(im, j, 1 - g2, -g2)
            else:
                v += add(i1, j, g2 - 1, g2)
            if yi < d:
                v += add(i, jm, -g2, 1 - g2)
            else:
                v += add(i, j1, g2, g2 - 1)
        return v * 18.24196194486065

    def get_noise_2d(self, x, y):
        x, y = x * self.frequency, y * self.frequency
        s = (x + y) * 0.3660254037844386                 # (√3 - 1) / 2
        x, y = x + s, y + s
        amp, bound = abs(self.fractal_gain), 1.0
        for _ in range(1, self.fractal_octaves):
            bound += amp
            amp *= abs(self.fractal_gain)
        amp, total, seed = 1 / bound, 0.0, int(self.seed)
        for _ in range(self.fractal_octaves):
            total += self._one(seed & MASK, x, y) * amp
            seed += 1
            x, y, amp = x * self.fractal_lacunarity, y * self.fractal_lacunarity, amp * self.fractal_gain
        return total


# ------------------------------------------------------------------ сітки
class _MeshConst(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return 0


class Resource:
    def _fields(self):
        pass

    def set_meta(self, k, v): self.__dict__.setdefault("_m", {})[k] = v
    def get_meta(self, k, d=None): return self.__dict__.get("_m", {}).get(k, d)
    def has_meta(self, k): return k in self.__dict__.get("_m", {})
    def get_instance_id(self): return id(self)
    def has_method(self, n): return hasattr(type(self), n)
    def duplicate(self, *_a):
        import copy
        return copy.copy(self)


RefCounted = Resource


class Mesh(Resource):
    PRIMITIVE_TRIANGLES = 3
    (ARRAY_VERTEX, ARRAY_NORMAL, ARRAY_TANGENT, ARRAY_COLOR, ARRAY_TEX_UV, ARRAY_TEX_UV2, ARRAY_CUSTOM0, ARRAY_CUSTOM1, ARRAY_CUSTOM2, ARRAY_CUSTOM3,
     ARRAY_BONES, ARRAY_WEIGHTS, ARRAY_INDEX, ARRAY_MAX) = range(14)

    def _build(self): raise NotImplementedError
    def get_surface_count(self): return 1
    def surface_get_arrays(self, _i): return self._build()
    def surface_get_array_len(self, i): return len(self.surface_get_arrays(i)[0])
    def surface_get_primitive_type(self, _i): return 3
    def surface_get_material(self, _i): return self.__dict__.get("material")
    def surface_set_material(self, _i, m): self.material = m

    def get_aabb(self):
        pts = [_np3(self.surface_get_arrays(i)[0]) for i in range(self.get_surface_count())]
        pts = [p for p in pts if len(p)]
        if not pts:
            return AABB()
        lo, hi = np.min([p.min(0) for p in pts], 0), np.max([p.max(0) for p in pts], 0)
        return AABB(Vector3(*map(float, lo)), Vector3(*map(float, hi - lo)))

    def get_faces(self):
        out = PackedVector3Array()
        for i in range(self.get_surface_count()):
            a = self.surface_get_arrays(i)
            v = a[0]
            ix = a[Mesh.ARRAY_INDEX]
            out.extend([v[int(k)] for k in ix] if ix is not None and len(ix) else list(v))
        return out


def _np3(v): return v.a if isinstance(v, NpArray) else np.array([(p.x, p.y, p.z) for p in v], dtype="f4").reshape(-1, 3)


class ArrayMesh(Mesh):
    def __init__(self):
        self.surf, self.mats = [], []

    def add_surface_from_arrays(self, _p, arr, *_a):
        self.surf.append(arr)
        self.mats.append(None)

    def get_surface_count(self): return len(self.surf)
    def surface_get_arrays(self, i): return self.surf[i]
    def surface_get_material(self, i): return self.mats[i]
    def surface_set_material(self, i, m): self.mats[i] = m
    def clear_surfaces(self): self.surf, self.mats = [], []


def _arrays(v, n, uv, ix):
    a = Array([None] * Mesh.ARRAY_MAX)
    a[0] = NpArray(np.array(v, "<f4").reshape(-1, 3), lambda p: Vector3(float(p[0]), float(p[1]), float(p[2])))
    a[1] = NpArray(np.array(n, "<f4").reshape(-1, 3), a[0].wrap)
    a[4] = NpArray(np.array(uv, "<f4").reshape(-1, 2), lambda p: Vector2(float(p[0]), float(p[1])))
    a[12] = NpArray(np.array(ix, "<i4").reshape(-1), int)
    return a


def _grid(nx, nz, pts):
    """Індекси сітки (nx+1)×(nz+1) вершин — трикутники за годинниковою стрілкою, як у Godot."""
    del pts
    out = []
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            b = a + nx + 1
            out += [a, a + 1, b, a + 1, b + 1, b]
    return out


class BoxMesh(Mesh):
    def __init__(self):
        self.size = Vector3(1, 1, 1)

    def _build(self):
        h = self.size * 0.5
        v, n, uv, ix = [], [], [], []
        for nn, u, w in (((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (-1, 0, 0), (0, 1, 0)), ((1, 0, 0), (0, 0, -1), (0, 1, 0)),
                         ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), ((0, 1, 0), (1, 0, 0), (0, 0, -1)), ((0, -1, 0), (1, 0, 0), (0, 0, 1))):
            b = len(v)
            for s, t in ((-1, 1), (1, 1), (-1, -1), (1, -1)):
                v.append([(nn[k] + u[k] * s + w[k] * t) * (h.x, h.y, h.z)[k] for k in range(3)])
                n.append(nn)
                uv.append(((s + 1) / 2, (1 - t) / 2))
            ix += [b, b + 1, b + 2, b + 1, b + 3, b + 2]
        return _arrays(v, n, uv, ix)


class PlaneMesh(Mesh):
    def __init__(self):
        self.size, self.subdivide_width, self.subdivide_depth, self.center_offset = Vector2(2, 2), 0, 0, Vector3()

    def _build(self):
        nx, nz = int(self.subdivide_width) + 1, int(self.subdivide_depth) + 1
        v, uv = [], []
        for j in range(nz + 1):
            for i in range(nx + 1):
                v.append((self.size.x * (i / nx - 0.5) + self.center_offset.x, self.center_offset.y, self.size.y * (j / nz - 0.5) + self.center_offset.z))
                uv.append((i / nx, j / nz))
        return _arrays(v, [(0, 1, 0)] * len(v), uv, _grid(nx, nz, v))


class QuadMesh(Mesh):
    def __init__(self):
        self.size, self.center_offset = Vector2(1, 1), Vector3()

    def _build(self):
        x, y, c = self.size.x / 2, self.size.y / 2, self.center_offset
        return _arrays([(-x + c.x, y + c.y, c.z), (x + c.x, y + c.y, c.z), (-x + c.x, -y + c.y, c.z), (x + c.x, -y + c.y, c.z)], [(0, 0, 1)] * 4,
                       [(0, 0), (1, 0), (0, 1), (1, 1)], [0, 1, 2, 1, 3, 2])


def _lathe(rows, seg):
    """Тіло обертання: rows — [(радіус, y, нахил нормалі (r, y), v)]; шов по −Z, як у Godot."""
    v, n, uv = [], [], []
    for r, y, (nr, ny), t in rows:
        for i in range(seg + 1):
            a = TAU * i / seg
            s, c = math.sin(a), math.cos(a)
            v.append((s * r, y, c * r))
            n.append((s * nr, ny, c * nr))
            uv.append((i / seg, t))
    return v, n, uv, _grid(seg, len(rows) - 1, v)


class SphereMesh(Mesh):
    def __init__(self):
        self.radius, self.height, self.radial_segments, self.rings, self.is_hemisphere = 0.5, 1.0, 64, 32, False

    def _build(self):
        rows, k = [], int(self.rings) + 1
        for j in range(k + 1):
            a = PI * j / k
            r, y = math.sin(a), math.cos(a)
            nn = math.hypot(r * self.height / 2, y * self.radius) or 1
            rows.append((r * self.radius, y * self.height / 2, (r * self.height / 2 / nn, y * self.radius / nn), j / k))
        return _arrays(*_lathe(rows, int(self.radial_segments)))


class CylinderMesh(Mesh):
    def __init__(self):
        self.top_radius, self.bottom_radius, self.height, self.radial_segments, self.rings, self.cap_top, self.cap_bottom = 0.5, 0.5, 2.0, 64, 4, True, True

    def _build(self):
        seg, h, rt, rb = int(self.radial_segments), self.height / 2, self.top_radius, self.bottom_radius
        nn = math.hypot(self.height, rb - rt) or 1
        nr, ny = self.height / nn, (rb - rt) / nn
        k = int(self.rings) + 1
        v, n, uv, ix = _lathe([(rt + (rb - rt) * j / k, h - 2 * h * j / k, (nr, ny), j / k * 0.5) for j in range(k + 1)], seg)
        for on, r, y, up in ((self.cap_top, rt, h, 1), (self.cap_bottom, rb, -h, -1)):
            if not on or r <= 0:
                continue
            b = len(v)
            v.append((0, y, 0))
            n.append((0, up, 0))
            uv.append((0.25 if up > 0 else 0.75, 0.75))
            for i in range(seg + 1):
                a = TAU * i / seg
                v.append((math.sin(a) * r, y, math.cos(a) * r))
                n.append((0, up, 0))
                uv.append(((0.25 if up > 0 else 0.75) + math.sin(a) * 0.25, 0.75 - math.cos(a) * 0.25 * up))
                if i:
                    ix += [b, b + i + 1, b + i] if up > 0 else [b, b + i, b + i + 1]
        return _arrays(v, n, uv, ix)


class CapsuleMesh(Mesh):
    def __init__(self):
        self.radius, self.height, self.radial_segments, self.rings = 0.5, 2.0, 64, 8

    def _build(self):
        r, h, k = self.radius, max(self.height / 2 - self.radius, 0), int(self.rings) + 1
        rows = [(r * math.sin(PI / 2 * j / k), h + r * math.cos(PI / 2 * j / k), (math.sin(PI / 2 * j / k), math.cos(PI / 2 * j / k)), j / k / 3) for j in range(k + 1)]
        rows += [(r * math.cos(PI / 2 * j / k), -h - r * math.sin(PI / 2 * j / k), (math.cos(PI / 2 * j / k), -math.sin(PI / 2 * j / k)), 2 / 3 + j / k / 3) for j in range(k + 1)]
        return _arrays(*_lathe(rows, int(self.radial_segments)))


class PrismMesh(Mesh):
    def __init__(self):
        self.left_to_right, self.size = 0.5, Vector3(1, 1, 1)

    def _build(self):
        x, y, z = self.size.x / 2, self.size.y / 2, self.size.z / 2
        t = -x + 2 * x * self.left_to_right
        v, n, uv, ix = [], [], [], []

        def face(pts, want):
            a, b, c = (np.array(p) for p in pts[:3])
            nn = np.cross(c - a, b - a)
            nn = nn / (np.linalg.norm(nn) or 1)
            if np.dot(nn, want) < 0:
                pts, nn = pts[::-1], -nn
            s = len(v)
            for p in pts:
                v.append(p)
                n.append(tuple(nn))
                uv.append((p[0] / (2 * x) + 0.5, 0.5 - p[1] / (2 * y)))
            for i in range(1, len(pts) - 1):
                ix.extend([s, s + i, s + i + 1])
        face([(-x, -y, z), (t, y, z), (x, -y, z)], (0, 0, 1))
        face([(-x, -y, -z), (t, y, -z), (x, -y, -z)], (0, 0, -1))
        face([(-x, -y, z), (t, y, z), (t, y, -z), (-x, -y, -z)], (-1, 0.5, 0))
        face([(x, -y, z), (t, y, z), (t, y, -z), (x, -y, -z)], (1, 0.5, 0))
        face([(-x, -y, z), (x, -y, z), (x, -y, -z), (-x, -y, -z)], (0, -1, 0))
        return _arrays(v, n, uv, ix)


class SurfaceTool:
    def __init__(self):
        self.begin()

    def begin(self, _p=3):
        self.v, self.n, self.u, self.u2, self.c, self.i = (PackedVector3Array(), PackedVector3Array(), PackedVector2Array(), PackedVector2Array(), PackedColorArray(), PackedInt32Array())
        self._n = self._u = self._u2 = self._c = self._mat = None

    def set_normal(self, n): self._n = n
    def set_uv(self, u): self._u = u
    def set_uv2(self, u): self._u2 = u
    def set_color(self, c): self._c = c
    def set_material(self, m): self._mat = m
    def set_smooth_group(self, g): self._g = g

    def add_vertex(self, v):
        self.v.append(v)
        if self._n is not None:
            self.n.append(self._n)
        if self._u is not None:
            self.u.append(self._u)
        if self._u2 is not None:
            self.u2.append(self._u2)
        if self._c is not None:
            self.c.append(self._c)

    def add_index(self, i): self.i.append(int(i))

    def index(self):
        pass

    def generate_normals(self, flip=False):
        ix = np.array(self.i or range(len(self.v)), dtype=int).reshape(-1, 3)
        p = _np3(self.v).astype(float)
        fn = np.cross(p[ix[:, 2]] - p[ix[:, 0]], p[ix[:, 1]] - p[ix[:, 0]])
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        if flip:
            fn = -fn
        if getattr(self, "_g", 0) == -1:                     # плоскі грані
            acc = np.zeros_like(p)
            acc[ix.ravel()] = np.repeat(fn, 3, axis=0)
        else:
            key = {}
            idx = np.array([key.setdefault(tuple(np.round(q, 5)), len(key)) for q in p])
            s = np.zeros((len(key), 3))
            np.add.at(s, idx[ix.ravel()], np.repeat(fn, 3, axis=0))
            acc = s[idx]
            acc /= np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)
        self.n = PackedVector3Array(Vector3(*map(float, q)) for q in acc)

    def commit(self, mesh=None, *_a):
        mesh = mesh or ArrayMesh()
        a = Array([None] * Mesh.ARRAY_MAX)
        count = len(self.v)
        a[0] = self.v
        for k, d in ((1, self.n), (3, self.c), (4, self.u), (5, self.u2)):
            a[k] = d if len(d) == count and count else None
        a[12] = self.i if self.i else None
        mesh.add_surface_from_arrays(3, a)
        mesh.surface_set_material(mesh.get_surface_count() - 1, self._mat)
        return mesh


class MultiMesh(Resource):
    TRANSFORM_3D = 1

    def __init__(self):
        self.mesh, self.use_colors, self.use_custom_data, self.transform_format, self._n = None, False, False, 1, 0
        self.t, self.c, self.d = [], [], []

    @property
    def instance_count(self): return self._n

    @instance_count.setter
    def instance_count(self, n):
        self._n = int(n)
        self.t, self.c, self.d = [Transform3D.IDENTITY] * self._n, [Color.WHITE] * self._n, [Color(0, 0, 0, 0)] * self._n

    def set_instance_transform(self, i, t): self.t[i] = t
    def set_instance_color(self, i, c): self.c[i] = c
    def set_instance_custom_data(self, i, c): self.d[i] = c
    def get_instance_transform(self, i): return self.t[i]
    def get_instance_color(self, i): return self.c[i]
    def get_instance_custom_data(self, i): return self.d[i]


# ------------------------------------------------------------------ матеріали, світло, небо
class Material(Resource):
    pass


class Shader(Resource):
    code = ""


class ShaderMaterial(Material):
    def __init__(self):
        self.shader, self._p = None, {}

    def set_shader_parameter(self, k, v): self._p[k] = v
    def get_shader_parameter(self, k): return self._p.get(k)


class BaseMaterial3D(Material, metaclass=_MeshConst):
    CULL_BACK, CULL_FRONT, CULL_DISABLED = 0, 1, 2
    SHADING_MODE_UNSHADED, SHADING_MODE_PER_PIXEL = 0, 1
    TRANSPARENCY_DISABLED, TRANSPARENCY_ALPHA, TRANSPARENCY_ALPHA_SCISSOR = 0, 1, 2
    BILLBOARD_ENABLED, BILLBOARD_FIXED_Y, BILLBOARD_PARTICLES = 1, 2, 3
    TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC = 5

    def __init__(self):
        self.albedo_color, self.albedo_texture, self.roughness, self.metallic, self.metallic_specular = Color.WHITE, None, 1.0, 0.0, 0.5
        self.emission_enabled, self.emission, self.emission_energy_multiplier = False, Color.BLACK, 1.0
        self.vertex_color_use_as_albedo = self.vertex_color_is_srgb = self.uv1_triplanar = self.uv1_world_triplanar = False
        self.uv1_scale, self.transparency, self.cull_mode, self.shading_mode, self.billboard_mode = Vector3.ONE, 0, 0, 1, 0


class StandardMaterial3D(BaseMaterial3D):
    pass


ORMMaterial3D = StandardMaterial3D


class Environment(Resource, metaclass=_MeshConst):
    AMBIENT_SOURCE_BG, AMBIENT_SOURCE_DISABLED, AMBIENT_SOURCE_COLOR, AMBIENT_SOURCE_SKY = 0, 1, 2, 3

    def __init__(self):
        self.sky, self.ambient_light_color, self.ambient_light_energy, self.ambient_light_source = None, Color(), 1.0, 0
        self.fog_enabled, self.fog_density, self.fog_light_color, self.fog_sky_affect = False, 0.01, Color(0.518, 0.553, 0.608), 1.0
        self.adjustment_saturation = self.adjustment_contrast = self.adjustment_brightness = 1.0
        self.glow_intensity, self.glow_bloom, self.ssao_enabled = 0.8, 0.0, False
        self.fog_aerial_perspective = self.fog_sun_scatter = self.volumetric_fog_density = 0.0


class Sky(Resource):
    sky_material = None


class ProceduralSkyMaterial(Material):
    def __init__(self):
        self.sky_top_color, self.sky_horizon_color = Color(0.385, 0.454, 0.55), Color(0.6463, 0.6558, 0.6708)
        self.ground_bottom_color, self.ground_horizon_color = Color(0.2, 0.169, 0.133), Color(0.6463, 0.6558, 0.6708)
        self.sky_curve, self.sky_cover, self.sky_cover_modulate = 0.15, None, Color.WHITE


class PanoramaSkyMaterial(Material):
    panorama = None


# ------------------------------------------------------------------ зображення
class Image(Resource):
    FORMAT_RGBA8, FORMAT_RGB8 = 5, 4

    def __init__(self):
        self.data, self.kind, self.src, self._wh = b"", "", None, None

    @staticmethod
    def create(w, h, _m, _f):
        im = Image()
        im._wh = (w, h)
        return im

    @staticmethod
    def load_from_file(p):
        q = path(p)
        if not q.is_file():
            return None
        im = Image()
        return im if im._load(q.read_bytes(), q.suffix.lower().strip(".")) == OK else None

    def _load(self, b, kind):
        if not b:
            return ERR_FILE_UNRECOGNIZED
        self.data, self.kind = bytes(b), kind
        if kind == "png" and not self.data.startswith(b"\x89PNG") or kind in ("jpg", "jpeg") and not self.data.startswith(b"\xff\xd8"):
            return ERR_FILE_UNRECOGNIZED
        return OK

    def load_png_from_buffer(self, b): return self._load(b, "png")
    def load_jpg_from_buffer(self, b): return self._load(b, "jpg")
    def load_webp_from_buffer(self, b): return self._load(b, "webp")
    def fill(self, _c): pass
    def generate_mipmaps(self, *_a): return OK
    def is_compressed(self): return False
    def decompress(self): return OK
    def convert(self, _f): pass
    def is_empty(self): return not self.data

    def _q(self):
        from PySide6.QtGui import QImage
        return QImage.fromData(self.data)

    def get_width(self):
        if not self._wh:
            if self.kind == "png" and len(self.data) > 24:
                self._wh = struct.unpack(">II", self.data[16:24])
            elif self.kind == "hdr":
                self._wh = (1, 1)
            else:
                q = self._q()
                self._wh = (q.width(), q.height())
        return self._wh[0]

    def get_height(self):
        self.get_width()
        return self._wh[1]

    def resize(self, w, h, *_a): self._wh, self.small = (int(w), int(h)), True

    def save_png(self, p):
        """PNG — як є; інше перекодовує Qt (він уже є в Haviton)."""
        p = path(p)
        if self.kind == "png" and not getattr(self, "small", False):
            p.write_bytes(self.data)
            return OK
        from PySide6.QtCore import Qt
        q = self._q()
        if q.isNull():
            return FAILED
        if getattr(self, "small", False):
            q = q.scaled(self._wh[0], self._wh[1], Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        return OK if q.save(str(p), "PNG") else FAILED

    def save_panorama(self, p):
        """Небо .hdr (світло без меж) → звичайний PNG."""
        a = read_hdr(self.data) if self.kind == "hdr" else None
        if a is None:
            return self.save_png(p)
        step = max(1, a.shape[1] // 2048)
        a = np.clip(a[::step, ::step], 0, None)
        a = np.clip(np.where(a < 0.0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 1e-9), 1 / 2.4) - 0.055), 0, 1)
        b = (a * 255 + 0.5).astype("u1")
        from PySide6.QtGui import QImage
        b = np.ascontiguousarray(b)
        return OK if QImage(b.tobytes(), b.shape[1], b.shape[0], b.shape[1] * 3, QImage.Format_RGB888).save(str(path(p)), "PNG") else FAILED


def read_hdr(b: bytes):
    """Radiance .hdr (RGBE, зі стисненням рядків) → масив висота×ширина×3."""
    try:
        head, rest = b.split(b"\n\n", 1)
        size, rest = rest.split(b"\n", 1)
        t = size.split()
        h, w = int(t[1]), int(t[3])
        if not head.startswith(b"#?") or t[0] != b"-Y":
            return None
        out, i = np.zeros((h, w, 4), "u1"), 0
        buf = np.frombuffer(rest, "u1")
        for y in range(h):
            if not (buf[i] == 2 and buf[i + 1] == 2 and (int(buf[i + 2]) << 8 | int(buf[i + 3])) == w):
                out[y:] = buf[i:i + (h - y) * w * 4].reshape(h - y, w, 4)
                break
            i += 4
            for c in range(4):
                x = 0
                while x < w:
                    n = int(buf[i])
                    if n > 128:
                        out[y, x:x + n - 128, c] = buf[i + 1]
                        x, i = x + n - 128, i + 2
                    else:
                        out[y, x:x + n, c] = buf[i + 1:i + 1 + n]
                        x, i = x + n, i + 1 + n
        return out[..., :3] * np.ldexp(1.0, out[..., 3].astype(int) - 136)[..., None]
    except (ValueError, IndexError):
        return None


class Texture2D(Resource):
    image = None

    def get_image(self): return self.image
    def get_width(self): return self.image.get_width()
    def get_height(self): return self.image.get_height()


class ImageTexture(Texture2D):
    @staticmethod
    def create_from_image(im):
        t = ImageTexture()
        t.image = im
        return t


# ------------------------------------------------------------------ вузли
class Node(Resource):
    _n = 0

    def __init__(self, *_a):
        Node._n += 1
        k = next(c for c in type(self).__mro__ if c.__module__ == __name__)
        self._kids, self._dad, self.name, self._freed = [], None, f"@{k.__name__}@{Node._n}", False
        self._fields()

    def __getattr__(self, n):                # властивість, яка на форму світу не впливає
        if n.startswith("__") or n == "_fields":
            raise AttributeError(n)
        return Stub()

    def add_child(self, c, *_a):
        if isinstance(c, Node) and c is not self:
            if c._dad:
                c._dad._kids.remove(c)
            c._dad = self
            self._kids.append(c)

    def remove_child(self, c):
        if c in self._kids:
            self._kids.remove(c)
            c._dad = None

    def get_children(self, *_a): return Array(self._kids)
    def get_child_count(self, *_a): return len(self._kids)
    def get_child(self, i): return self._kids[i]
    def get_parent(self): return self._dad
    def get_node_or_null(self, p):
        o = self
        for part in str(p).split("/"):
            o = o._dad if part == ".." else next((c for c in o._kids if c.name == part), None) if part not in ("", ".") else o
            if o is None:
                return None
        return o
    get_node = get_node_or_null

    def find_children(self, pat, kind="", _rec=True, _own=True):
        out = Array()
        for c in self._kids:
            if (pat == "*" or c.name == pat) and (not kind or isa(c, kind)):
                out.append(c)
            out.extend(c.find_children(pat, kind))
        return out

    def queue_free(self):
        self._freed = True
        if self._dad:
            self._dad.remove_child(self)
    free = queue_free

    def is_inside_tree(self): return True
    def get_tree(self): return Stub()
    def get_rid(self): return self
    def is_in_group(self, _g): return False


class Node3D(Node):
    def __init__(self, *a):
        self._p, self._e, self._s, self._b, self.visible = Vector3.ZERO, Vector3.ZERO, Vector3.ONE, None, True
        super().__init__(*a)

    position = property(lambda s: s._p, lambda s, v: setattr(s, "_p", v))

    def _split(self):
        if self._b is not None:
            s = self._b.get_scale()
            o = self._b.orthonormalized()
            self._e, self._s, self._b = (o * -1.0 if s.x < 0 else o).get_euler(), s, None

    @property
    def rotation(self):
        self._split()
        return self._e

    @rotation.setter
    def rotation(self, v):
        self._split()
        self._e = v

    @property
    def rotation_degrees(self): return self.rotation * (180 / PI)

    @rotation_degrees.setter
    def rotation_degrees(self, v): self.rotation = v * (PI / 180)

    @property
    def scale(self):
        self._split()
        return self._s

    @scale.setter
    def scale(self, v):
        self._split()
        self._s = v

    @property
    def basis(self):
        if self._b is not None:
            return self._b
        b, s = Basis.from_euler(self._e), self._s
        return Basis(b.x * s.x, b.y * s.y, b.z * s.z)

    @basis.setter
    def basis(self, v): self._b = v

    @property
    def transform(self): return Transform3D(self.basis, self._p)

    @transform.setter
    def transform(self, t): self._b, self._p = t.basis, t.origin

    @property
    def global_transform(self):
        t, d = self.transform, self._dad
        while d is not None:
            if isinstance(d, Node3D):
                t = d.transform * t
            d = d._dad
        return t

    @global_transform.setter
    def global_transform(self, t): self.transform = self._above().affine_inverse() * t

    def _above(self): return self._dad.global_transform if isinstance(self._dad, Node3D) else Transform3D.IDENTITY

    @property
    def global_position(self): return self.global_transform.origin

    @global_position.setter
    def global_position(self, v): self._p = self._above().affine_inverse() * v

    @property
    def global_rotation(self): return self.global_transform.basis.get_euler()

    @global_rotation.setter
    def global_rotation(self, e):
        s = self.scale
        b = self._above().basis.orthonormalized().inverse() * Basis.from_euler(e)
        self._b = Basis(b.x * s.x, b.y * s.y, b.z * s.z)

    def look_at(self, t, up=Vector3.UP, front=False):
        s, p = self.scale, self.global_position
        if (t - p).length() > 1e-6:
            b = self._above().basis.orthonormalized().inverse() * Basis.looking_at(t - p, up, front)
            self._b = Basis(b.x * s.x, b.y * s.y, b.z * s.z)

    def rotate_y(self, a): self.transform = Transform3D(Basis(Vector3.UP, a) * self.basis, self._p)
    def rotate_x(self, a): self.transform = Transform3D(Basis(Vector3.RIGHT, a) * self.basis, self._p)
    def translate(self, v): self._p = self._p + self.basis * v
    def to_global(self, v): return self.global_transform * v
    def to_local(self, v): return self.global_transform.affine_inverse() * v
    def hide(self): self.visible = False
    def show(self): self.visible = True
    def get_world_3d(self): return World3D(self)


class GeometryInstance3D(Node3D, metaclass=_MeshConst):
    SHADOW_CASTING_SETTING_OFF, SHADOW_CASTING_SETTING_ON, SHADOW_CASTING_SETTING_DOUBLE_SIDED = 0, 1, 2

    def _fields(self):
        super()._fields()
        self.cast_shadow, self.material_override, self.visibility_range_end = 1, None, 0.0


class MeshInstance3D(GeometryInstance3D):
    def _fields(self):
        super()._fields()
        self.mesh, self.skin, self.skeleton, self._over = None, None, "", {}

    def get_surface_override_material(self, i): return self._over.get(i)
    def set_surface_override_material(self, i, m): self._over[i] = m
    def get_active_material(self, i): return self.material_override or self._over.get(i) or (self.mesh.surface_get_material(i) if self.mesh else None)


class MultiMeshInstance3D(GeometryInstance3D):
    multimesh = None


class Label3D(GeometryInstance3D):
    pass


class CPUParticles3D(GeometryInstance3D):
    EMISSION_SHAPE_POINT, EMISSION_SHAPE_SPHERE, EMISSION_SHAPE_BOX = 0, 1, 3

    def _fields(self):
        super()._fields()
        self.emitting, self.amount, self.lifetime, self.emission_shape, self.emission_sphere_radius = True, 8, 1.0, 0, 1.0
        self.emission_box_extents, self.gravity, self.direction = Vector3.ONE, Vector3(0, -9.8, 0), Vector3(1, 0, 0)
        self.initial_velocity_min = self.initial_velocity_max = 0.0
        self.scale_amount_min, self.scale_amount_max, self.color, self.mesh = 1.0, 1.0, Color.WHITE, None


class Light3D(Node3D):
    def _fields(self):
        super()._fields()
        self.light_color, self.light_energy, self.omni_range = Color.WHITE, 1.0, 5.0


class OmniLight3D(Light3D):
    pass


class SpotLight3D(Light3D):
    pass


class DirectionalLight3D(Light3D, metaclass=_MeshConst):
    pass


class WorldEnvironment(Node):
    environment = None


class Camera3D(Node3D, metaclass=_MeshConst):
    fov = 75.0


class Skeleton3D(Node3D):
    def get_bone_count(self): return 0


class CollisionObject3D(Node3D):
    def _fields(self):
        super()._fields()
        self.collision_layer = self.collision_mask = 1


class PhysicsBody3D(CollisionObject3D):
    pass


class StaticBody3D(PhysicsBody3D):
    pass


class RigidBody3D(PhysicsBody3D):
    pass


class CharacterBody3D(PhysicsBody3D):
    def is_on_floor(self): return True
    velocity = Vector3.ZERO


class Area3D(CollisionObject3D):
    pass


class CollisionShape3D(Node3D):
    shape, disabled = None, False


class Shape3D(Resource):
    def box(self): return None


class BoxShape3D(Shape3D):
    size = Vector3.ONE
    def box(self): return self.size * 0.5


class SphereShape3D(Shape3D):
    radius = 0.5
    def box(self): return Vector3(1, 1, 1) * self.radius


class CapsuleShape3D(Shape3D):
    radius, height = 0.5, 2.0
    def box(self): return Vector3(self.radius * 0.9, self.height / 2, self.radius * 0.9)


class CylinderShape3D(CapsuleShape3D):
    pass


class HeightMapShape3D(Shape3D):
    map_width = map_depth = 2
    map_data = ()


class ConcavePolygonShape3D(Shape3D):
    faces = ()
    def set_faces(self, f): self.faces = f
    def get_faces(self): return self.faces if isinstance(self.faces, PackedVector3Array) else PackedVector3Array(self.faces)

    def box(self):
        return None


class ConvexPolygonShape3D(Shape3D):
    points = ()


class CanvasItem(Node):
    visible = True


class CanvasLayer(Node):
    visible = True


class Control(CanvasItem, metaclass=_MeshConst):
    pass


class AudioStreamPlayer3D(Node3D):
    pass


class AudioStreamPlayer(Node):
    pass


class Timer(Node):
    pass


class AnimationPlayer(Node):
    pass


class PhysicsRayQueryParameters3D(Resource):
    @staticmethod
    def create(a, b, mask=0xFFFFFFFF, exclude=()):
        q = PhysicsRayQueryParameters3D()
        q.a, q.b, q.collision_mask, q.exclude = a, b, mask, exclude
        return q


def _ray_tris(a, b, tri):
    """Найближчий перетин відрізка з трикутниками (частка 0…1) або None."""
    o, d = np.array([a.x, a.y, a.z]), np.array([b.x - a.x, b.y - a.y, b.z - a.z])
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    p = np.cross(d, e2)
    det = (e1 * p).sum(1)
    ok = np.abs(det) > 1e-12
    inv = 1 / np.where(ok, det, 1)
    s = o - tri[:, 0]
    u = (s * p).sum(1) * inv
    q = np.cross(s, e1)
    v, t = (q * d).sum(1) * inv, (e2 * q).sum(1) * inv
    hit = t[ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)]
    return float(hit.min()) if len(hit) else None


class World3D:
    """Промінь по перешкодах рівня: камера на старті шукає, звідки героя видно."""

    def __init__(self, node):
        while node._dad:
            node = node._dad
        self.root = node

    @property
    def direct_space_state(self): return self

    def _shapes(self):
        if "_ray" not in self.root.__dict__:
            out = []

            def walk(n):
                for c in n._kids:
                    if isinstance(c, CollisionShape3D) and isinstance(n, PhysicsBody3D) and c.shape is not None and not c.disabled:
                        h = c.shape.box()
                        if h:
                            out.append((n, c.global_transform.affine_inverse(), h))
                        elif isinstance(c.shape, ConcavePolygonShape3D) and len(c.shape.faces):
                            out.append((n, c.global_transform.affine_inverse(), _np3(c.shape.faces).astype(float).reshape(-1, 3, 3)))
                    walk(c)
            walk(self.root)
            self.root._ray = out
        return self.root._ray

    def intersect_ray(self, q):
        best = None
        for body, inv, h in self._shapes():
            if body in q.exclude or not (int(body.collision_layer) & int(q.collision_mask)):
                continue
            a, b = inv * q.a, inv * q.b
            if isinstance(h, np.ndarray):
                t = _ray_tris(a, b, h)
                if t is not None and (best is None or t < best[0]):
                    best = (t, body)
                continue
            t0, t1 = 0.0, 1.0
            inside = all(abs(a[i]) < h[i] for i in range(3))
            for i in range(3):
                d = b[i] - a[i]
                if abs(d) < 1e-9:
                    if abs(a[i]) > h[i]:
                        t0 = 2.0
                    continue
                u, v = sorted(((-h[i] - a[i]) / d, (h[i] - a[i]) / d))
                t0, t1 = max(t0, u), min(t1, v)
            if t0 <= t1 and not inside and (best is None or t0 < best[0]):
                best = (t0, body)
        if not best:
            return Dictionary()
        return Dictionary({"position": q.a + (q.b - q.a) * best[0], "collider": best[1], "normal": Vector3.UP})


# ------------------------------------------------------------------ моделі .glb / .gltf з бібліотек
class GLTFState(Resource):
    pass


class GLTFDocument(Resource):
    def append_from_file(self, p, st):
        from . import gltf
        st.scene = gltf.load(path(p), sys.modules[__name__])
        return OK if st.scene is not None else FAILED

    def generate_scene(self, st): return st.scene


# ------------------------------------------------------------------ файли, система
class FileAccess(Resource):
    READ, WRITE, COMPRESSION_DEFLATE = 1, 2, 1

    @staticmethod
    def file_exists(p): return path(p).is_file()

    @staticmethod
    def get_file_as_bytes(p):
        try:
            return PackedByteArray(path(p).read_bytes())
        except OSError:
            return PackedByteArray()

    @staticmethod
    def get_file_as_string(p): return FileAccess.get_file_as_bytes(p).get_string_from_utf8()

    @staticmethod
    def open(p, mode=1):
        f = FileAccess()
        f.p, f.mode, f.i, f.b = path(p), mode, 0, b""
        if mode == 1:
            if not f.p.is_file():
                return None
            f.b = f.p.read_bytes()
        return f

    def get_32(self): return struct.unpack("<I", self.get_buffer(4))[0]
    def get_length(self): return len(self.b)
    def get_position(self): return self.i

    def get_buffer(self, n):
        self.i += n
        return PackedByteArray(self.b[self.i - n:self.i])

    def store_string(self, s): self.b += s.encode()
    def store_buffer(self, b): self.b += bytes(b)

    def close(self):
        if self.mode == 2:
            self.p.write_bytes(self.b)


class DirAccess(Stub):
    @staticmethod
    def make_dir_recursive_absolute(p): path(p).mkdir(parents=True, exist_ok=True)


class JSON(Resource):
    @staticmethod
    def parse_string(s):
        try:
            return wrap(json.loads(s))
        except ValueError:
            return None

    @staticmethod
    def stringify(x, *_a): return json.dumps(x, ensure_ascii=False, separators=(",", ":"), default=str)


class StreamPeerBuffer(Resource):
    def __init__(self): self.parts, self.n = [], 0
    def get_position(self): return self.n

    def put_data(self, b):
        self.parts.append(bytes(b))
        self.n += len(b)

    @property
    def data_array(self): return b"".join(self.parts)


class _Engine:
    physics_ticks_per_second, max_fps = 60, 0

    def __init__(self): self.meta = {}
    def has_meta(self, k): return k in self.meta
    def get_meta(self, k, d=None): return self.meta.get(k, d)
    def set_meta(self, k, v): self.meta[k] = v
    def remove_meta(self, k): self.meta.pop(k, None)
    def get_process_frames(self): return 0
    def get_physics_frames(self): return 0
    def get_version_info(self): return Dictionary()


Engine = _Engine()


class OS(Stub):
    @staticmethod
    def get_cmdline_user_args(): return PackedStringArray(ROOT["args"])

    @staticmethod
    def get_environment(_n): return ""

    @staticmethod
    def get_locale_language(): return "uk"


class ProjectSettings(Stub):
    @staticmethod
    def get_setting(_n, d=None): return 9.8 if "gravity" in _n else d

    @staticmethod
    def globalize_path(p): return str(path(p))


class RenderingServer(Stub):
    @staticmethod
    def get_video_adapter_name(): return "Haviton"

    @staticmethod
    def get_video_adapter_type(): return 2


class Geometry2D(Resource):
    @staticmethod
    def get_closest_point_to_segment(p, a, b):
        d = b - a
        n = d.length_squared()
        if n < 1e-20:
            return a
        t = min(max((p - a).dot(d) / n, 0.0), 1.0)
        return a + d * t

    @staticmethod
    def triangulate_polygon(pts):
        """Відрізання вух; порядок вершин — як у вхідного контуру."""
        n = len(pts)
        idx = list(range(n))
        area = sum(pts[i].cross(pts[(i + 1) % n]) for i in range(n))
        sg = 1 if area > 0 else -1
        out = PackedInt32Array()
        guard = 0
        while len(idx) > 2 and guard < n * n:
            guard += 1
            for k in range(len(idx)):
                a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
                if (pts[b] - pts[a]).cross(pts[c] - pts[b]) * sg <= 1e-12:
                    continue
                if any(all((pts[v] - pts[u]).cross(pts[q] - pts[u]) * sg >= 0 for u, v in ((a, b), (b, c), (c, a))) for q in idx if q not in (a, b, c)):
                    continue
                out.extend([a, b, c])
                idx.pop(k)
                break
            else:
                break
        return out


class Curve(Resource):
    """Крива масштабу частинок — на форму світу не впливає."""
    def add_point(self, *_a): return 0


def load_script(p):
    """preload("res://haviton/world.gd") → клас, перекладений на Python (один раз)."""
    name = Path(str(p)).stem
    if not str(p).endswith(".gd") or not str(p).startswith("res://haviton/"):
        if str(p).startswith("res://scripts/"):
            LOG.append(f"· скрипт {p} написано для Godot — у Unity не діє")
        return Stub()                           # код гри тут не виконується — лише генератор Haviton
    if name not in _scripts:
        from . import compile_script
        _scripts[name] = compile_script(name)
    return _scripts[name]


def base(name):
    """Батьківський клас скрипта."""
    k = globals().get(name)
    if k is Resource or k is None:
        class Ref(Resource):
            def __init__(self, *_a):
                self._fields()
        return Ref
    return k


String = StringName = NodePath = gd_str


def glob(name): return globals().get(name) or __getattr__(name)
