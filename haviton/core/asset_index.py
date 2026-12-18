"""Покажчик роз'єму: текстова база (SQLite) усіх ресурсів, які роз'єм колись показав, — без самих файлів.

Один файл на роз'єм: <налаштування>/index/<id роз'єму>.db. Кожен запис розкладено в теку схеми (taxonomy).
Пошук: спершу найвужча тека потреби, у ній — назви й теги; нічого — тека вище. Що вибирали для потреби —
запам'ятовується (picks) і наступного разу йде першим. Завантаження — вже через сам роз'єм, за номером.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from . import taxonomy

_LOCK = threading.Lock()

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS items (
    uid TEXT NOT NULL, kind TEXT NOT NULL, path TEXT NOT NULL, name TEXT NOT NULL, tags TEXT DEFAULT '',
    lib_cat TEXT DEFAULT '', author TEXT DEFAULT '', license TEXT DEFAULT '', thumb TEXT DEFAULT '',
    preview TEXT DEFAULT '', info TEXT DEFAULT '', faces INTEGER DEFAULT 0, seconds REAL DEFAULT 0,
    extra TEXT DEFAULT '', added REAL, seen REAL, PRIMARY KEY (uid, kind));
CREATE INDEX IF NOT EXISTS items_path ON items(kind, path);
CREATE TABLE IF NOT EXISTS picks (term TEXT NOT NULL, uid TEXT NOT NULL, kind TEXT NOT NULL, n INTEGER DEFAULT 0,
    bad INTEGER DEFAULT 0, PRIMARY KEY (term, uid, kind));
CREATE TABLE IF NOT EXISTS seeded (term TEXT NOT NULL, kind TEXT NOT NULL, at REAL, found INTEGER,
    PRIMARY KEY (term, kind));
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
"""
SEED_FRESH_DAYS = 14          # як довго живий пошук за словом вважається свіжим


def index_dir() -> Path:
    from .config import config_dir
    return config_dir() / "index"


@dataclass
class Hit:
    uid: str
    kind: str
    path: str
    name: str
    tags: str
    author: str
    license: str
    thumb: str
    preview: str
    info: str
    faces: int
    seconds: float
    extra: str
    score: float = 0.0
    why: str = ""

    def to_asset(self):
        from ..connectors.library import Asset
        a = Asset(self.uid, self.name, self.kind, self.author, self.license, self.thumb, preview_url=self.preview,
                  info=self.info, faces=self.faces, seconds=self.seconds)
        a.tags = self.tags
        for k, v in (json.loads(self.extra) if self.extra else {}).items():
            setattr(a, k, v)
        return a


class AssetIndex:
    def __init__(self, connector_id: str, folder: Path | None = None):
        self.cid = connector_id
        self.folder = Path(folder) if folder else index_dir()
        self.file = self.folder / f"{connector_id}.db"
        self.schema = taxonomy.schema(self.folder / "schema_user.json")

    @contextmanager
    def _db(self):
        """З'єднання на одну дію: відкрити → зробити → зберегти → закрити (на Windows файл не лишається зайнятим)."""
        self.folder.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.file, timeout=20)
        try:
            db.executescript(SCHEMA_SQL)
            yield db
            db.commit()
        finally:
            db.close()

    # ------------------------------------------------------------------ поповнення
    def add(self, assets: list, kind: str) -> int:
        """Дописати знайдене роз'ємом (живий пошук чи повне оновлення). Повертає скільки нових."""
        now = time.time()
        new = 0
        with _LOCK, self._db() as db:
            for a in assets:
                tags = str(getattr(a, "tags", "") or "")
                cat = str(getattr(a, "category", "") or "")
                path = self.schema.classify(kind, a.name, tags + " " + (a.info or ""), cat)
                extra = {k: getattr(a, k) for k in ("landing", "ftype") if getattr(a, k, None)}
                cur = db.execute("SELECT 1 FROM items WHERE uid=? AND kind=?", (a.id, kind)).fetchone()
                if cur:
                    db.execute("UPDATE items SET path=?, name=?, tags=?, lib_cat=?, author=?, license=?, thumb=?, "
                               "preview=?, info=?, faces=?, seconds=?, extra=?, seen=? WHERE uid=? AND kind=?",
                               (path, a.name, tags, cat, a.author, a.license, a.thumb_url, a.preview_url, a.info,
                                int(a.faces or 0), float(a.seconds or 0), json.dumps(extra), now, a.id, kind))
                else:
                    new += 1
                    db.execute("INSERT INTO items VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                               (a.id, kind, path, a.name, tags, cat, a.author, a.license, a.thumb_url, a.preview_url,
                                a.info, int(a.faces or 0), float(a.seconds or 0), json.dumps(extra), now, now))
        return new

    def mark_seeded(self, term: str, kind: str, found: int) -> None:
        with _LOCK, self._db() as db:
            db.execute("INSERT OR REPLACE INTO seeded VALUES (?,?,?,?)", (term.lower(), kind, time.time(), found))

    def seeded_fresh(self, term: str, kind: str, days: float | None = None) -> bool:
        with self._db() as db:
            row = db.execute("SELECT at, found FROM seeded WHERE term=? AND kind=?", (term.lower(), kind)).fetchone()
        if days is None:
            days = SEED_FRESH_DAYS if row and row[1] else 1   # нічого не знайшли — спробувати знову завтра
        return bool(row) and time.time() - row[0] < days * 86400

    def forget(self, uid: str, kind: str) -> None:
        """Ресурс зник із бібліотеки (404 під час завантаження) — прибрати з покажчика."""
        with _LOCK, self._db() as db:
            db.execute("DELETE FROM items WHERE uid=? AND kind=?", (uid, kind))

    def remember_pick(self, term: str, uid: str, kind: str, good: bool = True) -> None:
        with _LOCK, self._db() as db:
            db.execute("INSERT OR IGNORE INTO picks VALUES (?,?,?,0,0)", (term.lower(), uid, kind))
            db.execute(f"UPDATE picks SET {'n' if good else 'bad'} = {'n' if good else 'bad'} + 1 "
                       "WHERE term=? AND uid=? AND kind=?", (term.lower(), uid, kind))

    def clear(self) -> None:
        with _LOCK:
            self.file.unlink(missing_ok=True)

    # ------------------------------------------------------------------ пошук
    def search(self, kind: str, path: str, names: list[str], term: str = "", limit: int = 20,
               strict: bool = True, query: str = "") -> list[Hit]:
        """Тека → назви. strict: лише записи, де в назві чи тегах є хоч одна з назв потреби.
        Немає в теці — піднімається на рівень вище (але не вище за корінь виду)."""
        want = [taxonomy.words(n) for n in names if taxonomy.words(n)]
        qwords = taxonomy.words(query)              # «wooden chair»: «Wooden Chair 01» вище за «Arm Chair»
        mine = set().union(*want) if want else set()
        # слова ІНШИХ потреб цієї теки: «Desk Lamp» — це лампа, а не стіл, хоч «desk» і синонім стола
        others = set()
        for t in self.schema.terms:
            if path and (t.path == path or path.startswith(t.path + "/") or t.path.startswith(path + "/")):
                for n in t.names:
                    others |= taxonomy.words(n)
        others -= mine
        with self._db() as db:
            picks = {uid: (n, bad) for uid, n, bad in db.execute(
                "SELECT uid, n, bad FROM picks WHERE term=? AND kind=?", (term.lower(), kind))}
            root = taxonomy.KIND_ROOT.get(kind, "model")
            parts = path.split("/") if path else [root]
            levels = ["/".join(parts[:d]) for d in range(len(parts), 0, -1) if d >= min(2, len(parts))]
            levels.append(f"{root}/інше")                  # не розкладене — лише за точною назвою
            for depth, folder in zip(list(range(len(levels), 0, -1)), levels, strict=False):
                rows = db.execute("SELECT uid, kind, path, name, tags, author, license, thumb, preview, info, faces, "
                                  "seconds, extra FROM items WHERE kind=? AND (path=? OR path LIKE ?)",
                                  (kind, folder, folder + "/%")).fetchall()
                hits = []
                for r in rows:
                    h = Hit(*r)
                    nw, tw = taxonomy.words(h.name), taxonomy.words(h.tags)
                    in_name = [w for w in want if w <= nw]
                    in_tags = [w for w in want if w <= tw]
                    pk = picks.get(h.uid, (0, 0))
                    if strict and not (in_name or in_tags or pk[0]):
                        continue
                    if not in_name and not pk[0] and path and not (h.path == path or h.path.startswith(path + "/")):
                        continue                       # лише тег, ще й з іншої теки (булава з тегом knight) — ні
                    if pk[1] > pk[0]:
                        continue                       # людина відкидала цей варіант для цієї потреби
                    tw_all = tw | nw
                    style = 1.0 if tw_all & {"lowpoly", "low", "stylized", "cartoon", "cartoony", "toon"} else 0.0
                    light = 0.5 if 0 < (h.faces or 0) <= 20000 else 0.0     # легка модель — для планшета краще
                    h.score = (6 * bool(in_name) + 3 * bool(in_tags) + 8 * min(pk[0], 3)
                               + 2 * len(qwords & nw) - 4 * bool(nw & others)
                               + (2 if h.path == path else 0) + depth * 0.5 + style + light)
                    h.why = ("обирали раніше · " if pk[0] else "") + ("назва" if in_name else "теги" if in_tags else "тека")
                    hits.append(h)
                if hits:
                    hits.sort(key=lambda h: -h.score)
                    return hits[:limit]
        return []

    def stats(self) -> dict:
        if not self.file.exists():
            return {"items": 0, "folders": {}, "updated": 0.0}
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM items").fetchone()[0]
            top = db.execute("SELECT path, COUNT(*) FROM items GROUP BY path").fetchall()
            upd = db.execute("SELECT MAX(seen) FROM items").fetchone()[0] or 0.0
        folders: dict[str, int] = {}
        for p, c in top:
            key = "/".join(p.split("/")[:2])
            folders[key] = folders.get(key, 0) + c
        return {"items": n, "folders": folders, "updated": upd}

    def describe(self) -> str:
        st = self.stats()
        if not st["items"]:
            return "Покажчик порожній — наповниться з першими пошуками (або «↻ Оновити»)."
        tops = sorted(st["folders"].items(), key=lambda kv: -kv[1])[:5]
        when = time.strftime("%d.%m.%Y", time.localtime(st["updated"])) if st["updated"] else "—"
        return (f"Покажчик: {st['items']} записів · " + ", ".join(f"{self.schema.folder_title(k)} {v}" for k, v in tops)
                + f" · оновлено {when}")


# ------------------------------------------------------------------ повне оновлення покажчика
LIB_KINDS = {"polyhaven": ("models", "textures", "hdris"), "ambientcg": ("textures",), "polypizza": ("models",),
             "sketchfab": ("models",), "freesound": ("sounds",), "openverse": ("sounds", "textures")}
SEED_LIMIT = {"sketchfab": 80, "polypizza": 200}      # скільки слів словника питати за одне оновлення


def refresh(connector, folder: Path | None = None, progress=None, stop=None, max_age_days: float = 1) -> str:
    """«↻ Оновити»: Poly Haven — увесь каталог одним запитом на вид; решта — «посів» за словником схеми
    (кожне слово — пошук у роз'ємі, знайдене — у покажчик). progress(текст) — для вікна; stop() → True — зупинити."""
    import time as _t
    from .taxonomy_data import KIND_ROOT
    cid = getattr(connector, "id", "")
    idx = AssetIndex(cid, folder)
    kinds = LIB_KINDS.get(cid, ())
    added = 0
    if hasattr(connector, "list_all"):
        for kind in kinds:
            if progress:
                progress(f"{connector.name}: завантажую весь каталог ({kind})…")
            added += idx.add(connector.list_all(kind), kind)
        return f"Додано нових записів: {added}. " + idx.describe()
    asked = 0
    for kind in kinds:
        root = KIND_ROOT.get(kind, "model")
        terms = [t for t in idx.schema.terms if t.path.startswith(root + "/")]
        for t in terms[: SEED_LIMIT.get(cid, 120)]:
            if stop and stop():
                return f"Зупинено. Додано {added}. " + idx.describe()
            word = t.en[0] if t.en else t.uk
            if idx.seeded_fresh(t.uk, kind, max_age_days):
                continue                               # це слово щойно питали — не повторювати
            if progress:
                progress(f"{connector.name}: «{word}» ({asked + 1}) · додано {added}")
            try:
                found = connector.search(word, kind, 24)
            except Exception as exc:  # noqa: BLE001
                return f"Зупинилось на «{word}»: {exc}. Додано {added}. " + idx.describe()
            added += idx.add(found, kind)
            idx.mark_seeded(t.uk, kind, len(found))
            asked += 1
            _t.sleep(0.4)                              # не засипати сервіс запитами
    return f"Додано нових записів: {added}. " + idx.describe()


# ------------------------------------------------------------------ щотижневе тихе оновлення
WEEK = 7 * 86400


def _meta(idx: AssetIndex, key: str, value: str | None = None) -> str:
    with _LOCK, idx._db() as db:
        if value is not None:
            db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))
            return value
        row = db.execute("SELECT v FROM meta WHERE k=?", (key,)).fetchone()
    return row[0] if row else ""


def last_refresh(cid: str, folder: Path | None = None) -> float:
    try:
        return float(_meta(AssetIndex(cid, folder), "last_refresh") or 0)
    except ValueError:
        return 0.0


def weekly(connectors, folder: Path | None = None, stop=None, now: float | None = None) -> list[str]:
    """Фонове оновлення: кожен увімкнений і робочий роз'єм-бібліотека, чий покажчик не оновлювали 7 днів.
    Тихо: помилки не зупиняють решту, лише записуються в підсумок. Повертає короткі рядки для журналу."""
    now = now or time.time()
    out = []
    for c in connectors:
        cid = getattr(c, "id", "")
        if cid not in LIB_KINDS or not getattr(c, "enabled", False):
            continue
        if stop and stop():
            break
        if now - last_refresh(cid, folder) < WEEK:
            continue
        try:
            if c.check().status.name != "READY":
                continue                           # без ключа чи не працює — не чіпаємо
        except Exception:  # noqa: BLE001
            continue
        idx = AssetIndex(cid, folder)
        before = idx.stats()["items"]
        try:
            refresh(c, folder, stop=stop, max_age_days=6)
            status = "ok"
        except Exception as exc:  # noqa: BLE001
            status = f"не вдалося ({exc})"[:120]
        after = idx.stats()["items"]
        if not (stop and stop()):
            _meta(idx, "last_refresh", str(now))
        out.append(f"{c.name}: +{after - before} записів (усього {after})" if status == "ok"
                   else f"{c.name}: {status}")
    return out
