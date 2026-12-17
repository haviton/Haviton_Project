"""Схема пошуку: дерево тек + словник. Відповідає на два питання:

1. куди покласти знайдений ресурс (classify) — за назвою, тегами й категорією бібліотеки, у найглибшу теку;
2. де шукати потребу (resolve) — «заєць» / «hare» → тека model/тварини/дикі/лісові + слова hare, rabbit, bunny.

Доповнення словника (від ШІ чи з вибору людини) лежать у налаштуваннях користувача: index/schema_user.json.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .taxonomy_data import KIND_ROOT, LIB_CATEGORIES, TREE

# загальні слова: «oak tree» — це дуб, а не просто «дерево»
_GENERIC = {"tree", "bird", "fish", "flower", "house", "character", "person", "human", "building", "plant", "animal"}
_WORD = re.compile(r"[a-zа-яіїєґ']{3,}", re.I)


def words(text: str) -> set[str]:
    """Слова тексту в простій формі (без закінчень множини), для порівняння назв."""
    out = set()
    for w in _WORD.findall((text or "").lower().replace("_", " ").replace("-", " ")):
        out.add(w)
        for end in ("ies", "es", "s"):
            if len(w) > 4 and w.endswith(end) and not w.endswith("ss"):
                out.add(w[: -len(end)] + ("y" if end == "ies" else ""))
                break
    return out


@dataclass
class Term:
    uk: str
    path: str
    en: list[str] = field(default_factory=list)

    @property
    def names(self) -> list[str]:
        return [self.uk] + self.en


class Schema:
    def __init__(self, user_file: Path | None = None):
        self.user_file = user_file
        self.terms: list[Term] = []
        self.folders: set[str] = set()
        for path, rows in TREE.items():
            self._add_folder(path)
            for row in rows:
                uk, _, en = row.partition(":")
                self.terms.append(Term(uk.strip(), path, [e.strip().lower() for e in en.split(",") if e.strip()]))
        self.user: dict = {}
        if user_file and user_file.is_file():
            try:
                self.user = json.loads(user_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.user = {}
        for uk, t in (self.user.get("terms") or {}).items():
            if isinstance(t, dict) and t.get("path"):
                self._add_folder(t["path"])
                self.terms.insert(0, Term(uk, t["path"], [str(e).lower() for e in t.get("en") or []]))
        self._index()

    def _add_folder(self, path: str) -> None:
        parts = path.split("/")
        for i in range(1, len(parts) + 1):
            self.folders.add("/".join(parts[:i]))

    def _index(self) -> None:
        self.by_word: dict[str, list[Term]] = {}
        for t in self.terms:
            for name in t.names:
                self.by_word.setdefault(name.lower().strip(), []).append(t)

    # ------------------------------------------------------------------ потреба → тека
    def resolve(self, query: str, why: str = "", kind: str = "models") -> Term | None:
        """Знайти потребу в словнику: точна назва, потім окремі слова запиту, потім українські слова з «для чого»."""
        root = KIND_ROOT.get(kind, "model")
        q = (query or "").strip().lower()
        cands = [t for t in self.by_word.get(q, []) if t.path.startswith(root)]
        if cands:
            return cands[0]
        best, score = None, 0
        qw, ww = words(query), words(why)
        for t in self.terms:
            if not t.path.startswith(root):
                continue
            s = 0
            allw = set().union(*(words(n) for n in t.names))
            cover = len(qw & allw) * 3                 # скільки слів запиту покриває ця потреба
            for name in t.names:
                nw = words(name)
                if nw and nw <= qw:
                    s = max(s, 10 + len(nw))           # усі слова назви є в запиті
                elif nw and nw <= ww:
                    s = max(s, 5 + len(nw))            # українська назва в «для чого»
            if s:
                s += cover - (2 if set(t.en[:1]) & _GENERIC else 0)
            if s > score or (s == score and s and best and t.path.count("/") > best.path.count("/")):
                best, score = t, s
        return best

    def learn(self, uk: str, path: str, en: list[str]) -> Term | None:
        """Запам'ятати нову потребу (напр. від ШІ) у словнику користувача."""
        if path not in self.folders or not uk.strip():
            return None
        t = Term(uk.strip().lower(), path, [e.strip().lower() for e in en if e.strip()][:8])
        self.terms.insert(0, t)
        self._index()
        if self.user_file:
            self.user.setdefault("terms", {})[t.uk] = {"path": t.path, "en": t.en}
            try:
                self.user_file.parent.mkdir(parents=True, exist_ok=True)
                self.user_file.write_text(json.dumps(self.user, ensure_ascii=False, indent=1), encoding="utf-8")
            except OSError:
                pass
        return t

    # ------------------------------------------------------------------ ресурс → тека
    def classify(self, kind: str, name: str, tags: str = "", lib_category: str = "") -> str:
        """Найглибша тека для ресурсу. Назва важить більше за теги; не впізнано — категорія бібліотеки чи корінь."""
        root = KIND_ROOT.get(kind, "model")
        nw, tw = words(name), words(tags) | words(lib_category)
        best, best_score = "", 0
        for t in self.terms:
            if not t.path.startswith(root):
                continue
            for nm in t.names:
                w = words(nm)
                if not w:
                    continue
                s = 0
                if w <= nw:
                    s = 20 + len(w) * 2
                elif w <= tw:
                    s = 10 + len(w)
                if s:
                    s += t.path.count("/")                 # глибша тека — точніше
                    if s > best_score:
                        best, best_score = t.path, s
        if best:
            return best
        for c in re.split(r"[,;/|]", (lib_category or "").lower()):
            c = c.strip().replace(" ", "-")
            if c in LIB_CATEGORIES and LIB_CATEGORIES[c].startswith(root):
                return LIB_CATEGORIES[c]
        return f"{root}/інше"

    def folder_title(self, path: str) -> str:
        return " / ".join(path.split("/")[1:]) or path


_schemas: dict[str, Schema] = {}


def schema(user_file: Path | None = None) -> Schema:
    key = str(user_file or "")
    if key not in _schemas:
        _schemas[key] = Schema(user_file)
    return _schemas[key]
