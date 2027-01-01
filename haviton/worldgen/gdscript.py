"""Перекладач GDScript → Python: той самий генератор світу (world.gd, props.gd, game.gd…) працює без Godot.

Світ Haviton описано один раз — у файлах bridge/*.gd. Тунель Godot виконує їх у рушії, тунель Unity — тут:
файл розбирається, перетворюється на клас Python і спирається на engine.py (вектори, форми, матеріали).
Підтримано рівно ту частину мови, якою написано генератор; невідоме — зрозуміла помилка з номером рядка.
"""

from __future__ import annotations

import keyword
import re

TOKEN = re.compile(r'''
    (?P<str>(?:[&^]|r)?(?:"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'))
  | (?P<num>0x[0-9a-fA-F_]+|\d[\d_]*\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)
  | (?P<name>[A-Za-z_]\w*)
  | (?P<op>\*\*=|<<=|>>=|:=|->|\.\.|==|!=|<=|>=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=|\*\*|<<|>>|[-+*/%=<>!&|^~()\[\]{},.:;@$?])
''', re.X)
KEYWORDS = {"and", "or", "not", "in", "is", "as", "if", "elif", "else", "for", "while", "match", "when", "return", "break",
            "continue", "pass", "var", "const", "func", "static", "class", "extends", "class_name", "await", "enum", "signal",
            "true", "false", "null", "self", "super"}
# ці методи бувають і в рядків, масивів чи словників Python — їх виконує engine.m
SOFT = {"to_lower", "to_upper", "begins_with", "ends_with", "split", "substr", "replace", "strip_edges", "hash", "is_empty", "length",
        "find", "contains", "capitalize", "get_slice", "repeat", "join", "get_extension", "get_basename", "get_file", "get_base_dir",
        "trim_prefix", "trim_suffix", "size", "call", "bind", "call_deferred", "count", "format", "is_valid_int", "is_valid_float", "to_int",
        "to_float", "left", "right", "pad_zeros", "erase", "insert", "index", "lstrip", "rstrip", "to_utf8_buffer", "unicode_at", "reverse"}
VALUE = {"x", "y", "z", "w", "r", "g", "b", "a", "h", "s", "v", "position", "size", "end", "origin", "basis", "rotation", "scale",
         "rotation_degrees", "transform", "global_position", "global_rotation", "global_transform"}


# функції мови, які виконує engine.py під назвою gd_<функція>
GLOBALS = {"str", "float", "int", "bool", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sqrt", "pow", "exp", "log", "abs", "absf",
           "absi", "sign", "signf", "signi", "min", "max", "minf", "maxf", "mini", "maxi", "clamp", "clampf", "clampi", "lerp", "lerpf",
           "lerp_angle", "smoothstep", "floor", "ceil", "round", "floorf", "ceilf", "roundf", "floori", "ceili", "roundi", "fmod", "fposmod",
           "posmod", "wrapi", "wrapf", "snappedf", "snapped", "deg_to_rad", "rad_to_deg", "linear_to_db", "db_to_linear", "typeof",
           "is_instance_valid", "is_same", "range", "randf", "randi", "randf_range", "randi_range", "print", "push_warning", "push_error",
           "hash", "len", "remap", "move_toward", "is_zero_approx", "is_equal_approx", "inverse_lerp", "is_nan", "is_inf", "ease"}


class GDError(Exception):
    pass


class Tok:
    __slots__ = ("kind", "val", "line", "first", "col")

    def __init__(self, kind, val, line, first, col):
        self.kind, self.val, self.line, self.first, self.col = kind, val, line, first, col


def lex(src: str) -> list[Tok]:
    out, i, n, line = [], 0, len(src), 1
    first, col = True, 0
    while i < n:
        c = src[i]
        if c == "\n":
            i, line, first, col = i + 1, line + 1, True, 0
        elif c == "\\" and src[i + 1:i + 2] == "\n":
            i, line = i + 2, line + 1
            while i < n and src[i] in " \t":
                i += 1
            first = False
        elif c in " \t\r":
            if first:
                col += 4 if c == "\t" else 1
            i += 1
        elif c == "#":
            while i < n and src[i] != "\n":
                i += 1
        else:
            m = TOKEN.match(src, i)
            if not m:
                raise GDError(f"рядок {line}: незрозумілий символ {c!r}")
            kind, val = m.lastgroup, m.group()
            if kind == "name" and val in KEYWORDS:
                kind = "kw"
            out.append(Tok(kind, val, line, first, col))
            line += val.count("\n")
            i, first = m.end(), False
    out.append(Tok("eof", "", line, True, -1))
    return out


class Class:
    def __init__(self, name, outer=None):
        self.name, self.outer = name, outer
        self.fields, self.statics, self.funcs, self.sfuncs, self.inner = set(), set(), set(), set(), set()

    def find(self, name):
        c = self
        while c:
            for kind in ("fields", "statics", "funcs", "sfuncs", "inner"):
                if name in getattr(c, kind):
                    return kind, c
            c = c.outer
        return None, None


class Scope:
    def __init__(self, parent=None):
        self.names, self.parent = set(), parent

    def has(self, n):
        return n in self.names or (self.parent is not None and self.parent.has(n))


BINARY = [({"or", "||"},), ({"and", "&&"},), ({"in", "not in"},), ({"==", "!=", "<", ">", "<=", ">="},), ({"|"},), ({"^"},), ({"&"},),
          ({"<<", ">>"},), ({"+", "-"},), ({"*", "/", "%"},)]


class Compiler:
    def __init__(self, src: str, name: str):
        self.t, self.i, self.name = lex(src), 0, name
        self.depth = 0
        self.out: list[str] = []
        self.ind = 0
        self.n = 0
        self.scope: Scope | None = None
        self.cls = Class("K")
        self.static = False
        self.ret = ""
        self._scan(self.cls, 0, len(self.t))

    # ------------------------------------------------ перелік полів і функцій (щоб знати, що означає назва)
    def _scan(self, cls, a, b):
        i, base = a, None
        while i < b:
            t = self.t[i]
            if t.first and t.kind != "eof":
                if base is None:
                    base = t.col
                if t.col == base:
                    j = i
                    while self.t[j].val == "@":
                        j += 2
                        if self.t[j].val == "(":
                            while self.t[j].val != ")":
                                j += 1
                            j += 1
                    st = self.t[j].val == "static"
                    j += st
                    kw, name = self.t[j].val, self.t[j + 1].val
                    if kw == "var":
                        (cls.statics if st else cls.fields).add(name)
                    elif kw == "signal":
                        cls.fields.add(name)
                    elif kw == "const":
                        cls.statics.add(name)
                    elif kw == "enum":
                        k = j + 1
                        while self.t[k].val != "{":
                            k += 1
                        while self.t[k].val != "}":
                            if self.t[k].kind == "name" and self.t[k - 1].val in "{,":
                                cls.statics.add(self.t[k].val)
                            k += 1
                    elif kw == "func":
                        (cls.sfuncs if st else cls.funcs).add(name)
                    elif kw == "class":
                        inner = Class(name, cls)
                        cls.inner.add(name)
                        k = j + 1
                        while not (self.t[k].first and self.t[k].col <= base):
                            k += 1
                        s = j + 1
                        while not self.t[s].first:
                            s += 1
                        self._scan(inner, s, k)
                        setattr(cls, "class_" + name, inner)
                        i = k
                        continue
            i += 1

    # ------------------------------------------------ допоміжне
    @property
    def cur(self):
        return self.t[self.i]

    def fail(self, why):
        raise GDError(f"{self.name}.gd, рядок {self.cur.line}: {why} (біля {self.cur.val!r})")

    def at(self, *vals):
        return self.cur.val in vals and self.cur.kind in ("op", "kw") and not (self.depth == 0 and self.cur.first)

    def eat(self, val):
        if self.cur.val != val or self.cur.kind == "str":
            self.fail(f"очікую {val!r}")
        self.i += 1

    def take(self, *vals):
        if self.at(*vals):
            self.i += 1
            return True
        return False

    def ident(self):
        if self.cur.kind not in ("name", "kw"):
            self.fail("очікую назву")
        self.i += 1
        return self.t[self.i - 1].val

    def emit(self, s):
        self.out.append("    " * self.ind + s)

    def tmp(self):
        self.n += 1
        return f"_t{self.n}"

    @staticmethod
    def local(n):
        return "v_" + n

    def type(self):
        t = self.ident()
        while self.take("."):
            t += "." + self.ident()
        if self.at("["):
            self.depth += 1
            self.eat("[")
            self.type()
            while self.take(","):
                self.type()
            self.depth -= 1
            self.eat("]")
        return t

    @staticmethod
    def cast(t, e):
        return f"G.to_float({e})" if t == "float" else f"G.to_int({e})" if t == "int" else e

    @staticmethod
    def default(t):
        return {"int": "0", "float": "0.0", "bool": "False", "String": "''", "Array": "G.Array()", "Dictionary": "G.Dictionary()"}.get(
            t, f"G.{t}()" if t in ("Vector2", "Vector3", "Vector4", "Vector2i", "Color", "Rect2", "Transform3D", "Basis", "AABB")
            or t.startswith("Packed") else "None")

    # ------------------------------------------------ вирази
    def expr(self):
        e = self.binary(0)
        if self.at("if"):
            self.eat("if")
            c = self.binary(0)
            self.eat("else")
            e = f"({e} if {c} else {self.expr()})"
        while self.at("as"):
            self.eat("as")
            self.type()
        return e

    def binary(self, lv):
        if lv == 2 and self.at("not") and self.t[self.i + 1].val != "in":
            self.eat("not")
            return f"(not {self.binary(2)})"
        if lv == len(BINARY):
            return self.unary()
        a = self.binary(lv + 1)
        ops = BINARY[lv][0]
        while True:
            op = self.cur.val
            if self.at("not") and self.t[self.i + 1].val == "in" and "in" in ops:
                self.i += 2
                a = f"(not G.has({self.binary(lv + 1)}, {a}))"
                continue
            if not (self.at(op) and op in ops):
                if lv == 3 and self.at("is"):
                    self.eat("is")
                    neg = self.take("not")
                    a = f"({'not ' if neg else ''}G.isa({a}, {self.type()!r}))"
                    continue
                return a
            self.i += 1
            b = self.binary(lv + 1)
            if op in ("or", "||"):
                a = f"(bool({a}) or bool({b}))"
            elif op in ("and", "&&"):
                a = f"(bool({a}) and bool({b}))"
            elif op == "in":
                a = f"G.has({b}, {a})"
            elif op == "/":
                a = f"G.div({a}, {b})"
            elif op == "%":
                a = f"G.mod({a}, {b})"
            elif op in ("==", "!="):
                a = f"({a} {op} {b})"
            else:
                a = f"({a} {op} {b})"

    def unary(self):
        if self.at("-", "+", "~"):
            op = self.cur.val
            self.i += 1
            return f"({op}{self.unary()})"
        if self.at("!", "not"):
            self.i += 1
            return f"(not {self.unary()})"
        if self.at("await"):
            self.eat("await")
            return self.unary()
        a = self.postfix(self.atom())
        while self.at("**"):
            self.eat("**")
            a = f"({a} ** {self.unary()})"
        while self.at("as"):
            self.eat("as")
            self.type()
        if self.at("is"):
            self.eat("is")
            neg = self.take("not")
            a = f"({'not ' if neg else ''}G.isa({a}, {self.type()!r}))"
        return a

    def args(self, close=")"):
        self.depth += 1
        out = []
        while self.cur.val != close or self.cur.kind == "str":
            out.append(self.expr())
            if not (self.cur.val == "," and self.cur.kind == "op"):
                break
            self.i += 1
        self.depth -= 1
        self.eat(close)
        return out

    def atom(self):
        t = self.cur
        if t.kind == "str":
            self.i += 1
            s = t.val.lstrip("&^")
            raw = s.startswith("r")
            s = s[1:] if raw else s
            return ("r" if raw else "") + (s if s.startswith('"""') or "\n" not in s else repr(s[1:-1]))
        if t.kind == "num":
            self.i += 1
            v = t.val.replace("_", "")
            return v + "0" if v.endswith(".") else v
        if self.at("("):
            self.depth += 1
            self.eat("(")
            e = self.expr()
            self.depth -= 1
            self.eat(")")
            return f"({e})"
        if self.at("["):
            self.eat("[")
            return f"G.Array([{', '.join(self.args(']'))}])"
        if self.at("{"):
            self.depth += 1
            self.eat("{")
            items = []
            while self.cur.val != "}" or self.cur.kind == "str":
                k = self.expr()
                self.eat(":")
                items.append(f"{k}: {self.expr()}")
                if not (self.cur.val == "," and self.cur.kind == "op"):
                    break
                self.i += 1
            self.depth -= 1
            self.eat("}")
            return f"G.Dictionary({{{', '.join(items)}}})"
        if self.at("func"):
            return self.func_lambda()
        if self.at("$"):
            self.eat("$")
            s = self.atom()
            return f"self.get_node({s})"
        if t.kind in ("name", "kw"):
            self.i += 1
            return self.name_ref(t.val)
        self.fail("незрозумілий вираз")

    def name_ref(self, n):
        if n in ("true", "false", "null"):
            return {"true": "True", "false": "False", "null": "None"}[n]
        if n == "self":
            return "self"
        if n == "preload" or n == "load":
            self.eat("(")
            a = self.args()
            return f"G.load_script({a[0]})"
        if self.scope and self.scope.has(n):
            return self.local(n)
        kind, c = self.cls.find(n)
        if kind == "fields" or kind == "funcs":
            return f"self.{self.safe(n)}"
        if kind:
            return f"{self.path(c)}.{self.safe(n)}"
        if n in GLOBALS:
            return f"G.gd_{n}"
        if n[0].isupper():
            return f"G.{n}" if n.isidentifier() and not keyword.iskeyword(n) else f"G.glob('{n}')"
        return f"self.{self.safe(n)}"

    @staticmethod
    def safe(n):
        return n + "_" if keyword.iskeyword(n) else n

    @staticmethod
    def path(c):
        names = []
        while c:
            names.append(c.name)
            c = c.outer
        return ".".join(reversed(names))

    def postfix(self, e):
        while True:
            if self.at("."):
                self.eat(".")
                n = self.ident()
                if self.at("("):
                    self.eat("(")
                    a = self.args()
                    if e == "super":
                        e = f"super().{n}({', '.join(a)})"
                    elif n == "new":
                        e = f"{e}({', '.join(a)})"
                    elif n in SOFT:
                        e = f"G.m({', '.join([e, repr(n), *a])})"
                    else:
                        e = f"{e}.{self.safe(n)}({', '.join(a)})"
                else:
                    e = f"{e}.{self.safe(n)}"
            elif self.at("("):
                self.eat("(")
                e = f"{e}({', '.join(self.args())})"
            elif self.at("["):
                self.eat("[")
                e = f"{e}[{self.args(']')[0]}]"
            else:
                return e

    def params(self):
        self.eat("(")
        self.depth += 1
        sig, pre = [], []
        while not self.at(")"):
            n = self.ident()
            self.scope.names.add(n)
            t, d = "", None
            if self.take(":"):
                t = self.type()
            if self.take("=", ":="):
                d = self.expr()
            v = self.local(n)
            sig.append(v + ("=G.D" if d is not None else ""))
            if d is not None:
                pre.append(f"if {v} is G.D: {v} = {d}")
            if t in ("int", "float"):
                pre.append(f"{v} = {self.cast(t, v)}")
            if not self.take(","):
                break
        self.depth -= 1
        self.eat(")")
        r = ""
        if self.take("->"):
            r = self.type()
        return sig, pre, r

    def func_lambda(self):
        self.eat("func")
        if self.cur.kind == "name":
            self.i += 1
        name = self.tmp()
        old, oldret, olddepth = self.scope, self.ret, self.depth
        self.scope = Scope(old)
        self.depth = 0
        sig, pre, self.ret = self.params()
        self.depth = 0
        self.eat(":")
        self.emit(f"def {name}({', '.join(sig)}):")
        self.ind += 1
        for p in pre:
            self.emit(p)
        if self.cur.first:
            self.block(self.cur.col)
        else:
            self.depth = 0
            self.statement()
        self.ind -= 1
        self.scope, self.ret, self.depth = old, oldret, olddepth
        return name

    # ------------------------------------------------ оператори
    def block(self, col):
        start = len(self.out)
        while self.cur.first and self.cur.col == col and self.cur.kind != "eof":
            self.statement()
            while self.cur.val == ";" and self.cur.kind == "op":
                self.i += 1
                if not self.cur.first:
                    self.statement()
        if self.cur.first and self.cur.col > col:
            self.fail("зайвий відступ")
        if not any(x.strip() for x in self.out[start:]):
            self.emit("pass")

    def body(self, col):
        """Після двокрапки: блок з більшим відступом або оператор у тому ж рядку."""
        self.ind += 1
        if self.cur.first:
            if self.cur.col <= col:
                self.fail("порожній блок")
            self.block(self.cur.col)
        else:
            self.t[self.i].first = False
            self.statement()
            while self.at(";"):
                self.eat(";")
                self.statement()
        self.ind -= 1

    def line_col(self):
        j = self.i
        while not self.t[j].first:
            j -= 1
        return self.t[j].col

    def statement(self):
        t, col = self.cur, self.line_col()
        t.first = False                  # початок рядка вже враховано
        v = t.val if t.kind in ("kw", "op") else None
        if v == "pass":
            self.i += 1
            self.emit("pass")
        elif v in ("break", "continue"):
            self.i += 1
            self.emit(v)
        elif v == "return":
            self.i += 1
            if self.cur.first or self.cur.kind == "eof" or self.at(")", ",", ";"):
                self.emit("return")
            else:
                self.emit("return " + self.cast(self.ret, self.expr()))
        elif v in ("var", "const"):
            self.i += 1
            n = self.ident()
            ty, e = "", None
            if self.take(":"):
                ty = self.type()
            if self.take(":=", "="):
                e = self.expr()
            self.scope.names.add(n)
            self.emit(f"{self.local(n)} = {self.cast(ty, e) if e is not None else self.default(ty)}")
        elif v == "if":
            self.i += 1
            c = self.expr()
            self.eat(":")
            self.emit(f"if {c}:")
            self.body(col)
            closes = 0
            while self.cur.first and self.cur.col == col and self.cur.val in ("elif", "else") and self.cur.kind == "kw":
                k = self.cur.val
                self.cur.first = False
                self.i += 1
                if k == "elif":                    # умова може потребувати своїх рядків — тому вкладене if
                    self.emit("else:")
                    self.ind += 1
                    closes += 1
                    c = self.expr()
                    self.eat(":")
                    self.emit(f"if {c}:")
                    self.body(col)
                else:
                    self.eat(":")
                    self.emit("else:")
                    self.body(col)
            self.ind -= closes
        elif v == "while":
            self.i += 1
            c = self.expr()
            self.eat(":")
            self.emit(f"while {c}:")
            self.body(col)
        elif v == "for":
            self.i += 1
            n = self.ident()
            if self.take(":"):
                self.type()
            self.eat("in")
            e = self.expr()
            self.eat(":")
            self.scope.names.add(n)
            self.emit(f"for {self.local(n)} in G.it({e}):")
            self.body(col)
        elif v == "match":
            self.match(col)
        else:
            e = self.expr()
            for op in ("=", "+=", "-=", "*=", "/=", "%=", "|=", "&=", "**=", "<<=", ">>=", "^="):
                if self.at(op):
                    self.i += 1
                    r = self.expr()
                    if op != "=":
                        o = op[:-1]
                        r = f"G.div({e}, {r})" if o == "/" else f"G.mod({e}, {r})" if o == "%" else f"({e} {o} ({r}))"
                    self.assign(e, r)
                    return
            self.emit(e)

    def assign(self, target, value):
        m = re.fullmatch(r"(.*)\.(\w+)", target, re.S)
        if m and self.balanced(m.group(1)) and m.group(2) in VALUE and m.group(1) != "self":
            base, attr = m.groups()
            if base.endswith(")") or re.fullmatch(r"G\.\w+", base):
                self.emit(f"G.seta({base}, '{attr}', {value})")
            else:
                self.assign(base, f"G.seta({base}, '{attr}', {value})")
        else:
            self.emit(f"{target} = {value}")

    @staticmethod
    def balanced(s):
        return all(s.count(a) == s.count(b) for a, b in ("()", "[]", "{}"))

    def match(self, col):
        self.i += 1
        v = self.tmp()
        self.emit(f"{v} = {self.expr()}")
        self.eat(":")
        inner, n, closes = self.cur.col, 0, 0
        while self.cur.first and self.cur.col == inner and self.cur.kind != "eof" and inner > col:
            self.cur.first = False
            conds = []
            while True:
                if self.cur.val == "_" and self.cur.kind == "name":
                    self.i += 1
                    conds.append("True")
                else:
                    conds.append(f"{v} == {self.binary(3)}")
                if not self.take(","):
                    break
            c = " or ".join(conds)
            if self.take("when"):
                c = f"({c}) and {self.expr()}"
            self.eat(":")
            if n:
                self.emit("else:")
                self.ind += 1
                closes += 1
            self.emit(f"if {c}:")
            self.body(inner)
            n += 1
        self.ind -= closes

    # ------------------------------------------------ клас
    def klass(self, cls, col, base):
        fields, statics = [], []
        start = len(self.out)
        while self.cur.first and self.cur.col == col and self.cur.kind != "eof":
            self.cur.first = False
            while self.at("@"):
                self.i += 2
                if self.at("("):
                    self.eat("(")
                    self.args()
            st = self.take("static")
            v = self.cur.val
            if v in ("extends", "class_name"):
                self.i += 1
                b = self.type()
                base = b if v == "extends" else base
            elif v in ("var", "const"):
                self.i += 1
                n = self.ident()
                ty, mark = "", self.i
                if self.take(":"):
                    ty = self.type()
                has = self.take(":=", "=")
                static = st or v == "const"
                (statics if static else fields).append((n, ty, self.i if has else None))
                if has:                                   # значення перекладемо пізніше, коли відомо всі назви
                    self.scope, self.static = Scope(), static
                    keep, self.out = self.out, []
                    self.expr()
                    self.out = keep
                del mark
            elif v == "signal":
                self.i += 1
                fields.append((self.ident(), "signal", None))
                if self.take("("):
                    self.args()
            elif v == "enum":
                self.i += 1
                if self.cur.kind == "name":
                    self.i += 1
                self.eat("{")
                k = 0
                while not self.take("}"):
                    n = self.ident()
                    if self.take("="):
                        k = int(self.atom())
                    statics.append((n, str(k), "raw"))
                    k += 1
                    self.take(",")
                    self.cur.first = False
            elif v == "class":
                self.i += 1
                n = self.ident()
                b = "RefCounted"
                if self.take("extends"):
                    b = self.type()
                self.eat(":")
                inner = getattr(cls, "class_" + n)
                mark = len(self.out)
                self.emit(f"class {n}(G.base('{b}')):")
                old = self.cls
                self.cls = inner
                self.ind += 1
                self.klass(inner, self.cur.col, b)
                self.ind -= 1
                self.cls = old
                del mark
            elif v == "func":
                self.function(st)
            else:
                self.fail("незрозуміле оголошення")
        self.emit("def _fields(self):")
        self.ind += 1
        self.emit("super()._fields()")
        for n, ty, pos in fields:
            self.value(n, ty, pos, "self.", False)
        self.ind -= 1
        del start
        return base, statics

    def value(self, n, ty, pos, prefix, static):
        if pos is None:
            self.emit(f"{prefix}{self.safe(n)} = {'G.Stub()' if ty == 'signal' else self.default(ty)}")
            return
        if pos == "raw":
            self.emit(f"{prefix}{self.safe(n)} = {ty}")
            return
        keep = self.i
        self.i, self.scope, self.static, self.depth = pos, Scope(), static, 0
        self.emit(f"{prefix}{self.safe(n)} = {self.cast(ty, self.expr())}")
        self.i = keep

    def function(self, static):
        self.i += 1
        n = self.ident()
        self.scope, self.static, self.depth = Scope(), static, 0
        col = self.line_col_of_func()
        sig, pre, self.ret = self.params()
        self.eat(":")
        if static:
            self.emit("@staticmethod")
        self.emit(f"def {self.safe(n)}({', '.join(([] if static else ['self']) + sig)}):")
        self.ind += 1
        for p in pre:
            self.emit(p)
        self.ind -= 1
        self.body(col)
        self.emit("")

    def line_col_of_func(self):
        j = self.i - 1
        while j > 0 and self.t[j].line == self.t[self.i - 1].line:
            j -= 1
        k = j + 1
        return self.t[k].col

    def run(self) -> str:
        self.emit("")
        col = self.cur.col
        base, statics = self.klass(self.cls, col, "RefCounted")
        if self.cur.kind != "eof":
            self.fail("зайве в кінці файла")
        body = self.out
        self.out = []
        self.ind = 0
        self.emit(f"class K(G.base('{base}')):")
        self.out += ["    " + x for x in body]
        self._statics(self.cls, statics)
        return "\n".join(self.out) + "\n"

    def _statics(self, cls, statics):
        for n, ty, pos in statics:
            self.cls = cls
            self.value(n, ty, pos, self.path(cls) + ".", True)


def translate(src: str, name: str) -> str:
    return Compiler(src, name).run()
