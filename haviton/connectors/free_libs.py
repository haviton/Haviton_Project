"""Ще безкоштовні бібліотеки ресурсів:

- ambientCG — понад 2 000 матеріалів (текстур), небо HDRI і моделі; CC0, без ключа.
- Openverse — зображення й звуки під вільними ліцензіями (Flickr, Wikimedia, Freesound, Jamendo…); без ключа.
- Sketchfab — тисячі моделей під Creative Commons; потрібен безкоштовний токен акаунта.
- Poly Pizza — низькополігональні моделі (зокрема набори Kenney і Quaternius, є анімовані персонажі);
  потрібен безкоштовний ключ.

Усі вміють search(query, kind) і download(asset, project_root) і записують автора й ліцензію в титри.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from ..core.connector import FREE, CheckResult, Connector, Kind, Setting, Status
from .library import USER_AGENT, Asset, _safe, add_credit

MODEL_EXT = (".glb", ".gltf", ".bin", ".fbx", ".obj", ".mtl")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")
SOUND_EXT = (".mp3", ".ogg", ".wav")


_COOL: dict[str, float] = {}      # сервіс сказав «забагато запитів» — до цього часу його не смикаємо
COOL_SECONDS = 180
RATE_MSG = "забагато запитів — сервіс попросив паузу, поки беру з інших бібліотек"


def _get(url: str, timeout: int = 40, raw: bool = False, headers: dict | None = None):
    import time
    from urllib.parse import urlsplit
    host = urlsplit(url).netloc
    if _COOL.get(host, 0) > time.time():
        raise RuntimeError(RATE_MSG)
    req = Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    try:
        try:
            with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — адреси сервісів фіксовані
                data = resp.read()
        except HTTPError:
            raise
        except (URLError, TimeoutError, OSError):
            time.sleep(2)                             # мережа «моргнула» — ще одна спроба, перш ніж здатися
            with urlopen(req, timeout=timeout) as resp:  # noqa: S310
                data = resp.read()
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise RuntimeError("доступ не дозволено — перевірте ключ (токен) у налаштуваннях роз'єму") from exc
        if exc.code == 429:
            _COOL[host] = time.time() + COOL_SECONDS
            raise RuntimeError(RATE_MSG) from exc
        raise RuntimeError(f"сервіс відповів помилкою {exc.code}") from exc
    return data if raw else json.loads(data.decode("utf-8"))


# ------------------------------------------------------------------ чесна зелена крапка
# Ключ уписано — ще не означає, що роз'єм працює. Роз'єм із ключем робить пробний пошук (у фоні, раз на 30 хв),
# і крапка показує результат: зелена — сервіс справді віддав ресурси, червона — чому ні.
_LIVE: dict[tuple, tuple[bool, str, float]] = {}
_LIVE_TTL = 30 * 60


def _live_check(conn: Connector, need_key: str, probe) -> CheckResult:
    import hashlib
    import threading
    import time as _t
    base = _ready(conn, need_key)
    if base.status != Status.READY:
        return base
    key = (conn.id, hashlib.sha1((conn.value("api_key") or "").encode()).hexdigest())
    got = _LIVE.get(key)
    if got and _t.time() - got[2] < _LIVE_TTL:
        ok, msg, at = got
        return CheckResult(Status.READY if ok else Status.ERROR, msg)
    if not got or got[1] != "…":
        _LIVE[key] = (True, "…", _t.time() - _LIVE_TTL + 60)   # поки перевіряє — не запускати вдруге

        def run():
            try:
                n = len(probe())
                res = (n > 0, f"Працює: пробний пошук знайшов {n} ресурсів ({_t.strftime('%H:%M')})" if n
                       else "Ключ прийнято, але пробний пошук нічого не повернув — сервіс може бути недоступний")
            except Exception as exc:  # noqa: BLE001
                res = (False, f"Не працює: {exc}")
            _LIVE[key] = (res[0], res[1], _t.time())

        threading.Thread(target=run, daemon=True).start()
    return CheckResult(Status.READY, "Ключ є — перевіряю зв'язок із сервісом…")


def live_status(conn: Connector) -> str:
    """Останній результат пробного пошуку (для журналу агента), або порожньо."""
    import hashlib
    got = _LIVE.get((conn.id, hashlib.sha1((conn.value("api_key") or "").encode()).hexdigest()))
    return got[1] if got and got[1] != "…" else ""


def _unzip(data: bytes, dest: Path, keep: tuple[str, ...]) -> list[Path]:
    """Розпаковує лише потрібні файли й лише всередину dest (без «../»)."""
    out = []
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            if info.is_dir() or not info.filename.lower().endswith(keep):
                continue
            target = (dest / info.filename).resolve()
            if dest.resolve() not in target.parents:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(info))
            out.append(target)
    return out


def _urls(obj) -> list[str]:
    """Усі адреси http(s) у відповіді (структура JSON у сервісів буває різна — шукаємо скрізь)."""
    found = []
    if isinstance(obj, str):
        if obj.startswith("http"):
            found.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            found += _urls(v)
    elif isinstance(obj, list):
        for v in obj:
            found += _urls(v)
    return found


def _ready(conn: Connector, need_key: str = "") -> CheckResult:
    if not conn.enabled:
        return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
    if need_key and not conn.value("api_key"):
        return CheckResult(Status.NOT_CONFIGURED, need_key)
    return CheckResult(Status.READY, "Готовий" + ("" if need_key else " (працює без ключа)"))


# ------------------------------------------------------------------ ambientCG
@dataclass
class AmbientCGConnector(Connector):
    id: str = "ambientcg"
    name: str = "ambientCG"
    kind: Kind = Kind.GRAPHICS
    description: str = ("Понад 2 000 безкоштовних матеріалів (дерево, камінь, земля, метал), небо HDRI й моделі. "
                        "Ліцензія CC0 — можна будь-де, без реєстрації й ключа.")
    capabilities: list[str] = field(default_factory=lambda: ["текстури", "небо HDRI", "3D-моделі"])
    icon: str = "🪵"
    pricing: str = FREE
    website: str = "https://ambientcg.com"
    default_on: bool = True
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("resolution", "Роздільність текстур", default="1K"),
    ])
    TYPES = {"textures": "material", "hdris": "hdri", "models": "3d-model"}
    API = "https://ambientcg.com/api/v3/assets"

    def check(self) -> CheckResult:
        return _ready(self)

    def search(self, query: str, kind: str = "textures", limit: int = 40) -> list[Asset]:
        params = {"type": self.TYPES.get(kind, "material"), "limit": limit,
                  "include": "title,downloads,thumbnails,tags"}
        if query.strip():
            params["q"] = query.strip()
        data = _get(f"{self.API}?{urlencode(params)}")
        items = data if isinstance(data, list) else next(
            (data[k] for k in ("assets", "foundAssets", "results", "data") if isinstance(data.get(k), list)), [])
        out = []
        for a in items[:limit]:
            if not isinstance(a, dict):
                continue
            aid = str(a.get("id") or a.get("assetId") or "")
            if not aid:
                continue
            thumbs = [u for u in _urls(a.get("thumbnails") or a.get("previewImage") or {}) if
                      re.search(r"\.(png|jpe?g)", u, re.I)]
            thumb = next((u for u in thumbs if "256" in u), thumbs[0] if thumbs else "")
            tags = a.get("tags") or []
            out.append(Asset(aid, str(a.get("title") or a.get("displayName") or aid), kind, "ambientCG", "CC0",
                             thumb, info=", ".join(str(t) for t in tags[:6]) if isinstance(tags, list) else "",
                             tags=", ".join(str(t) for t in tags) if isinstance(tags, list) else ""))
        return out

    def _download_url(self, aid: str, kind: str) -> str:
        data = _get(f"{self.API}?{urlencode({'id': aid, 'include': 'downloads'})}")
        items = data.get("assets") if isinstance(data, dict) else data
        asset = next((a for a in items or [] if isinstance(a, dict) and str(a.get("id", "")).lower() == aid.lower()),
                     (items or [{}])[0])
        downloads = [d for d in asset.get("downloads") or [] if isinstance(d, dict) and d.get("url")]
        res = (self.value("resolution") or "1K").upper()
        prefs = {"textures": [f"{res}-JPG", "1K-JPG", "2K-JPG", f"{res}-PNG", "1K-PNG"],
                 "hdris": ["1K", "2K", "1K-HDR", "2K-HDR", "1K-EXR"],
                 "models": ["LQ", "SQ", "1K-JPG", "HQ"]}.get(kind, ["1K-JPG"])
        for p in prefs:
            hit = next((d["url"] for d in downloads if str(d.get("attributes", d.get("attribute", ""))).upper() == p), None)
            if hit:
                return hit
        if downloads:      # найменший файл — щоб не тягнути гігабайти
            return min(downloads, key=lambda d: int(d.get("size") or 1 << 40))["url"]
        raise RuntimeError("ambientCG не дав посилання на завантаження")

    def download(self, asset: Asset, project_root: Path) -> list[Path]:
        url = self._download_url(asset.id, asset.kind)
        data = _get(url, timeout=180, raw=True)
        sub = {"models": "models", "textures": "textures", "hdris": "textures/sky"}[asset.kind]
        dest = Path(project_root) / "assets" / sub / _safe(asset.id)
        if data[:2] == b"PK":
            keep = MODEL_EXT + IMAGE_EXT if asset.kind == "models" else (
                (".hdr", ".exr") if asset.kind == "hdris" else IMAGE_EXT)
            files = _unzip(data, dest, keep)
            if asset.kind == "textures":      # лишаємо колір, нормалі й шорсткість
                files = [f for f in files if re.search(r"color|normalgl|roughness", f.name, re.I)] or files
        else:
            dest.mkdir(parents=True, exist_ok=True)
            f = dest / Path(url.split("?")[0]).name
            f.write_bytes(data)
            files = [f]
        if not files:
            raise RuntimeError("в архіві ambientCG немає потрібних файлів")
        main = next((f for f in files if re.search(r"color|\.glb$|\.gltf$|\.hdr$", f.name, re.I)), files[0])
        add_credit(project_root, {"file": str(Path(main).resolve().relative_to(Path(project_root).resolve()))
                                  .replace("\\", "/"),
                                  "name": asset.name, "source": "ambientCG",
                                  "url": f"https://ambientcg.com/view?id={quote(asset.id)}",
                                  "author": "ambientCG", "license": "CC0"})
        return files


# ------------------------------------------------------------------ Openverse
@dataclass
class OpenverseConnector(Connector):
    id: str = "openverse"
    name: str = "Openverse"
    kind: Kind = Kind.GRAPHICS
    description: str = ("Пошуковик вільних зображень і звуків (Flickr, Wikimedia, Freesound, Jamendo…): лише ті, що "
                        "дозволено використовувати в іграх. Без ключа; автори автоматично йдуть у титри гри.")
    capabilities: list[str] = field(default_factory=lambda: ["зображення", "звуки", "музика"])
    icon: str = "🌐"
    pricing: str = FREE
    website: str = "https://openverse.org"
    default_on: bool = True
    API = "https://api.openverse.org/v1"

    def check(self) -> CheckResult:
        return _ready(self)

    def search(self, query: str, kind: str = "textures", limit: int = 20) -> list[Asset]:
        audio = kind == "sounds"
        params = {"q": query.strip() or ("footsteps" if audio else "texture"), "page_size": min(limit, 20),
                  "license_type": "commercial,modification"}
        data = _get(f"{self.API}/{'audio' if audio else 'images'}/?{urlencode(params)}")
        out = []
        for r in data.get("results", []):
            url = str(r.get("url", ""))
            ftype = str(r.get("filetype") or Path(url.split("?")[0]).suffix.lstrip(".")).lower()
            ok_types = ("mp3", "ogg", "wav") if audio else ("jpg", "jpeg", "png", "webp")
            if ftype not in ok_types:
                continue                       # гра читає лише ці формати
            lic = f"CC {str(r.get('license', '')).upper()} {r.get('license_version', '')}".strip()
            if str(r.get("license", "")).lower() in ("cc0", "pdm"):
                lic = "CC0" if r.get("license") == "cc0" else "суспільне надбання"
            a = Asset(str(r.get("id")), str(r.get("title") or "без назви")[:80], kind, str(r.get("creator") or ""),
                      lic, str(r.get("thumbnail") or ""), preview_url=url,
                      info=f"{r.get('source') or r.get('provider') or ''} · {ftype}")
            a.tags = ", ".join(str(t.get("name", "")) for t in r.get("tags") or [] if isinstance(t, dict))
            a.landing = str(r.get("foreign_landing_url") or "")
            a.ftype = ftype
            try:
                a.seconds = float(r.get("duration") or 0) / 1000.0     # Openverse дає мілісекунди
            except (TypeError, ValueError):
                a.seconds = 0.0
            out.append(a)
        return out

    def download(self, asset: Asset, project_root: Path) -> list[Path]:
        url = asset.preview_url
        if not url:
            raise RuntimeError("немає посилання на файл")
        ftype = getattr(asset, "ftype", "") or Path(url.split("?")[0]).suffix.lstrip(".") or "bin"
        name = _safe(asset.name)[:40] + "_" + asset.id[:8]
        if asset.kind == "sounds":
            dest = Path(project_root) / "assets" / "sounds" / f"{name}.{ftype}"
        else:
            dest = Path(project_root) / "assets" / "textures" / name / f"{name}.{ftype}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(_get(url, timeout=120, raw=True))
        add_credit(project_root, {"file": str(dest.relative_to(project_root)).replace("\\", "/"), "name": asset.name,
                                  "source": "Openverse", "url": getattr(asset, "landing", "") or self.website,
                                  "author": asset.author or "—", "license": asset.license})
        return [dest]


# ------------------------------------------------------------------ Sketchfab
@dataclass
class SketchfabConnector(Connector):
    id: str = "sketchfab"
    name: str = "Sketchfab"
    kind: Kind = Kind.MODELS_3D
    description: str = ("Тисячі безкоштовних 3D-моделей під Creative Commons (лише ті, що дозволено завантажувати). "
                        "Потрібен безкоштовний акаунт: токен у sketchfab.com → Settings → Password & API.")
    capabilities: list[str] = field(default_factory=lambda: ["3D-моделі", "персонажі", "будівлі"])
    icon: str = "🗿"
    pricing: str = FREE
    website: str = "https://sketchfab.com"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("api_key", "Токен API Sketchfab", secret=True),
    ])
    API = "https://api.sketchfab.com/v3"

    def check(self) -> CheckResult:
        return _live_check(self, "Вставте безкоштовний токен (sketchfab.com → Settings → Password & API)",
                           self._probe)

    def _probe(self) -> list:
        """Пробний запит з токеном: пошук + чи приймає Sketchfab токен (сторінка «мене»)."""
        found = self.search("tree", limit=3)
        _get(f"{self.API}/me", timeout=20, headers={"Authorization": f"Token {self.value('api_key')}"})
        return found

    def search(self, query: str, kind: str = "models", limit: int = 24) -> list[Asset]:
        params = {"type": "models", "q": query.strip() or "low poly", "downloadable": "true", "count": min(limit, 24),
                  "max_face_count": 150000}       # без моделей на мільйони граней: гра має йти й на планшеті
        data = _get(f"{self.API}/search?{urlencode(params)}")
        out = []
        for r in data.get("results", []):
            if r.get("isDownloadable") is False:
                continue
            imgs = ((r.get("thumbnails") or {}).get("images") or [])
            imgs = sorted((i for i in imgs if isinstance(i, dict) and i.get("url")), key=lambda i: abs(int(i.get("width") or 0) - 256))
            lic = r.get("license") or {}
            lic = lic.get("label") or lic.get("slug") if isinstance(lic, dict) else str(lic)
            user = r.get("user") or {}
            out.append(Asset(str(r.get("uid")), str(r.get("name") or "модель")[:80], "models",
                             str(user.get("displayName") or user.get("username") or ""), str(lic or "CC"),
                             imgs[0]["url"] if imgs else "",
                             info=f"{r.get('faceCount', '')} граней".strip() if r.get("faceCount") else "",
                             faces=int(r.get("faceCount") or 0),
                             tags=", ".join(str(t.get("name", "")) for t in r.get("tags") or [] if isinstance(t, dict)),
                             category=", ".join(str(c.get("slug") or c.get("name") or "") for c in r.get("categories") or []
                                                if isinstance(c, dict))))
        return out

    def download(self, asset: Asset, project_root: Path) -> list[Path]:
        key = self.value("api_key")
        if not key:
            raise RuntimeError("вставте токен Sketchfab у налаштуваннях роз'єму — без нього сервіс не дає завантажувати")
        links = _get(f"{self.API}/models/{quote(asset.id)}/download", headers={"Authorization": f"Token {key}"})
        name = _safe(asset.name)[:40] or asset.id
        dest = Path(project_root) / "assets" / "models" / name
        if (links.get("glb") or {}).get("url"):
            dest.mkdir(parents=True, exist_ok=True)
            f = dest / f"{name}.glb"
            f.write_bytes(_get(links["glb"]["url"], timeout=300, raw=True))
            files = [f]
        elif (links.get("gltf") or {}).get("url"):
            files = _unzip(_get(links["gltf"]["url"], timeout=300, raw=True), dest, MODEL_EXT + IMAGE_EXT)
        else:
            raise RuntimeError("для цієї моделі Sketchfab не дає файлу glTF")
        main = next((f for f in files if f.suffix.lower() in (".glb", ".gltf")), files[0])
        add_credit(project_root, {"file": str(Path(main).resolve().relative_to(Path(project_root).resolve())).replace("\\", "/"),
                                  "name": asset.name, "source": "Sketchfab",
                                  "url": f"https://sketchfab.com/3d-models/{asset.id}", "author": asset.author,
                                  "license": asset.license})
        return files


# ------------------------------------------------------------------ Poly Pizza
@dataclass
class PolyPizzaConnector(Connector):
    id: str = "polypizza"
    name: str = "Poly Pizza"
    kind: Kind = Kind.MODELS_3D
    description: str = ("Тисячі безкоштовних низькополігональних моделей, зокрема набори Kenney і Quaternius: "
                        "персонажі з анімаціями ходьби й стрибка, дерева, будинки, зброя. Потрібен безкоштовний ключ "
                        "(poly.pizza → Settings → API).")
    capabilities: list[str] = field(default_factory=lambda: ["3D-моделі", "анімовані персонажі", "Kenney, Quaternius"])
    icon: str = "🍕"
    pricing: str = FREE
    website: str = "https://poly.pizza"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("api_key", "Ключ API Poly Pizza", secret=True),
        Setting("animated_only", "Лише анімовані (так/ні)", default="ні"),
    ])
    API = "https://api.poly.pizza/v1.1"
    APIS = ("https://api.poly.pizza/v1.1", "https://api.poly.pizza/v1")   # якщо нова адреса не відповідає — стара

    def check(self) -> CheckResult:
        return _live_check(self, "Вставте безкоштовний ключ (poly.pizza → Settings → API)",
                           lambda: self.search("tree", limit=3))

    def _api_get(self, tail: str, key: str):
        """Запит до API Poly Pizza; адреса, що спрацювала, запам'ятовується."""
        last = None
        for base in [self.API] + [b for b in self.APIS if b != self.API]:
            try:
                data = _get(f"{base}{tail}", headers={"X-Auth-Token": key})
                type(self).API = base
                return data
            except RuntimeError as exc:
                last = exc
                if "доступ не дозволено" in str(exc) or "забагато" in str(exc):
                    raise
        raise last or RuntimeError("Poly Pizza не відповідає")

    def search(self, query: str, kind: str = "models", limit: int = 30) -> list[Asset]:
        key = self.value("api_key")
        if not key:
            raise RuntimeError("вставте безкоштовний ключ Poly Pizza у налаштуваннях роз'єму")
        params = {"limit": min(limit, 32)}
        if self.value("animated_only").strip().lower() in ("так", "yes", "1"):
            params["animated"] = "true"
        data = self._api_get(f"/search/{quote(query.strip() or 'character')}?{urlencode(params)}", key)
        out = []
        for r in data.get("results", []):
            if not r.get("Download"):
                continue
            creator = r.get("Creator") or {}
            out.append(Asset(str(r.get("ID")), str(r.get("Title") or "модель")[:80], "models",
                             str(creator.get("Username") or ""), str(r.get("Licence") or "CC0"),
                             str(r.get("Thumbnail") or ""), preview_url=str(r.get("Download")),
                             info=("🎬 з анімацією · " if r.get("Animated") else "") +
                             f"{r.get('TriangleCount', '?')} трикутників",
                             faces=int(r.get("TriangleCount") or r.get("Tri Count") or 0),
                             tags=", ".join(str(t) for t in r.get("Tags") or [] if t),
                             category=str((r.get("Category") or {}).get("Name", "") if isinstance(r.get("Category"), dict)
                                          else r.get("Category") or "")))
        return out

    def download(self, asset: Asset, project_root: Path) -> list[Path]:
        name = _safe(asset.name)[:40] or asset.id
        dest = Path(project_root) / "assets" / "models" / name / f"{name}.glb"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(_get(asset.preview_url, timeout=180, raw=True))
        add_credit(project_root, {"file": str(dest.relative_to(project_root)).replace("\\", "/"), "name": asset.name,
                                  "source": "Poly Pizza", "url": f"https://poly.pizza/m/{asset.id}",
                                  "author": asset.author, "license": asset.license})
        return [dest]


def free_library_connectors() -> list[Connector]:
    return [AmbientCGConnector(), OpenverseConnector(), SketchfabConnector(), PolyPizzaConnector()]
