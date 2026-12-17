"""Бібліотеки готових ресурсів: Poly Haven (3D-моделі, текстури, небо) і Freesound (звуки).

Обидва роз'єми вміють шукати (search) і завантажувати (download) ресурс у папку гри,
записуючи автора й ліцензію в assets/credits.json.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from .. import APP_NAME, VERSION
from ..core.connector import FREE, FREEMIUM, CheckResult, Connector, Kind, Setting, Status
from ..core import safe_io

USER_AGENT = f"{APP_NAME}-Station/{VERSION} (+https://github.com/haviton)"


def _get(url: str, timeout: int = 30, raw: bool = False):
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — адреси сервісів фіксовані
        data = resp.read()
    return data if raw else json.loads(data.decode("utf-8"))


@dataclass
class Asset:
    """Один знайдений ресурс."""

    id: str
    name: str
    kind: str                 # models | textures | hdris | sounds
    author: str = ""
    license: str = ""
    thumb_url: str = ""
    preview_url: str = ""
    info: str = ""
    faces: int = 0            # граней/трикутників, якщо бібліотека їх повідомляє (0 — невідомо)
    seconds: float = 0.0      # тривалість звуку, якщо бібліотека її повідомляє (0 — невідомо)
    tags: str = ""            # теги бібліотеки через кому — для покажчика й пошуку за синонімами
    category: str = ""        # категорія самої бібліотеки (Animals, furniture…) — для розкладання по теках


# Ліцензії, з якими модель не можна брати автоматично: лише некомерційне чи без змін
_RESTRICTED = ("noncommercial", "non-commercial", "nc", "noderiv", "no-deriv", "nd", "editorial")


def license_ok(lic: str) -> bool:
    """Чи можна взяти ресурс у гру, яку, можливо, продаватимуть і в якій модель підганяють під розмір."""
    low = (lic or "").lower().replace("_", "-")
    words = set(re.split(r"[\s\-/()]+", low))
    return not any(r in low for r in _RESTRICTED if len(r) > 3) and not ({"nc", "nd"} & words)


def add_credit(project_root: Path, entry: dict) -> None:
    path = Path(project_root) / "assets" / "credits.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = []
    data = [d for d in data if d.get("file") != entry.get("file")] + [entry]
    safe_io.write_json(path, data)


def _safe(name: str) -> str:
    return re.sub(r"[^\w\-.]+", "_", name, flags=re.UNICODE).strip("_")[:80] or "asset"


# ------------------------------------------------------------------ Poly Haven
@dataclass
class PolyHavenConnector(Connector):
    id: str = "polyhaven"
    name: str = "Poly Haven"
    kind: Kind = Kind.MODELS_3D
    description: str = ("Безкоштовні 3D-моделі, текстури й небо (HDRI) з ліцензією CC0 — можна навіть у платних іграх. "
                        "Без реєстрації й ключа.")
    capabilities: list[str] = field(default_factory=lambda: ["3D-моделі", "текстури", "небо HDRI"])
    icon: str = "🧊"
    pricing: str = FREE
    website: str = "https://polyhaven.com"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("resolution", "Роздільність текстур", default="1k"),
    ])
    credit: str = "Powered by Poly Haven"
    TYPES = {"models": "3D-моделі", "textures": "Текстури", "hdris": "Небо (HDRI)"}
    _cache: dict = field(default_factory=dict, repr=False)

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        return CheckResult(Status.READY, "Готовий (працює без ключа)")

    def ping(self) -> CheckResult:
        try:
            types = _get("https://api.polyhaven.com/types", timeout=15)
            return CheckResult(Status.READY, f"Сервіс доступний: {', '.join(types)}")
        except Exception as exc:  # noqa: BLE001
            return CheckResult(Status.ERROR, f"Немає зв'язку з Poly Haven: {exc}")

    def search(self, query: str, kind: str = "models", limit: int = 40) -> list[Asset]:
        if kind not in self._cache:
            self._cache[kind] = _get(f"https://api.polyhaven.com/assets?type={kind}", timeout=40)
        words = [w for w in query.lower().split() if w]
        found = []
        for slug, a in self._cache[kind].items():
            hay = " ".join([slug, a.get("name", ""), " ".join(a.get("tags", [])), " ".join(a.get("categories", []))]).lower()
            if all(w in hay for w in words):
                found.append((a.get("download_count", 0), slug, a))
        found.sort(reverse=True)
        def thumb(slug, a):
            url = a.get("thumbnail_url") or f"https://cdn.polyhaven.com/asset_img/thumbs/{slug}.png?width=256&height=256"
            return url.replace("format=webp", "format=png")

        return [Asset(slug, a.get("name", slug), kind, ", ".join(a.get("authors", {}).keys()), "CC0", thumb(slug, a),
                      info=", ".join(a.get("tags", [])[:6]), tags=", ".join(a.get("tags", [])),
                      category=", ".join(a.get("categories", [])))
                for _, slug, a in found[:limit]]

    def list_all(self, kind: str) -> list[Asset]:
        """Увесь каталог виду (для повного покажчика): у Poly Haven кілька тисяч ресурсів, один запит."""
        self._cache.pop(kind, None)
        return self.search("", kind, limit=100000)

    def download(self, asset: Asset, project_root: Path) -> list[Path]:
        files = _get(f"https://api.polyhaven.com/files/{quote(asset.id)}", timeout=40)
        res = self.value("resolution") or "1k"
        sub = {"models": "models", "textures": "textures", "hdris": "textures/sky"}[asset.kind]
        dest = Path(project_root) / "assets" / sub / asset.id
        dest.mkdir(parents=True, exist_ok=True)
        saved: list[Path] = []

        def pick(by_res: dict) -> dict:
            if res in by_res:
                return by_res[res]
            return by_res[sorted(by_res, key=lambda r: int(re.sub(r"\D", "", r) or 0))[0]]

        def fetch(url: str, path: Path):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(_get(url, timeout=120, raw=True))
            saved.append(path)

        if asset.kind in ("models", "textures") and "gltf" in files:
            entry = pick(files["gltf"])["gltf"]
            main = dest / Path(entry["url"]).name
            fetch(entry["url"], main)
            for rel, inc in entry.get("include", {}).items():
                target = (dest / rel).resolve()
                if dest.resolve() in target.parents:     # лише всередині папки моделі
                    fetch(inc["url"], target)
        elif asset.kind == "hdris":
            fmt = pick(files["hdri"])
            f = fmt.get("hdr") or next(iter(fmt.values()))
            fetch(f["url"], dest / Path(f["url"]).name)
        else:   # текстура без gltf — беремо карти кольору й нормалей
            for m in ("Diffuse", "diffuse", "nor_gl", "Rough", "rough"):
                if m in files:
                    f = pick(files[m])
                    f = f.get("jpg") or f.get("png") or next(iter(f.values()))
                    fetch(f["url"], dest / Path(f["url"]).name)
        for path in saved[:1]:
            add_credit(project_root, {"file": str(path.relative_to(project_root)).replace("\\", "/"),
                                      "name": asset.name, "source": "Poly Haven",
                                      "url": f"https://polyhaven.com/a/{asset.id}", "author": asset.author,
                                      "license": "CC0"})
        return saved


# ------------------------------------------------------------------ Freesound
@dataclass
class FreesoundConnector(Connector):
    id: str = "freesound"
    name: str = "Freesound"
    kind: Kind = Kind.AUDIO
    description: str = ("Велика бібліотека звуків (кроки, двері, вибухи, природа) під ліцензіями Creative Commons. "
                        "Потрібен безкоштовний ключ: freesound.org/apiv2/apply")
    capabilities: list[str] = field(default_factory=lambda: ["звукові ефекти", "атмосфера"])
    icon: str = "🔊"
    pricing: str = FREEMIUM
    website: str = "https://freesound.org"
    settings: list[Setting] = field(default_factory=lambda: [
        Setting("api_key", "Ключ API Freesound", secret=True),
        Setting("only_cc0", "Лише CC0 (без вимоги вказувати автора): так/ні", default="так"),
    ])

    def check(self) -> CheckResult:
        if not self.enabled:
            return CheckResult(Status.OFF, "Вимкнено в каталозі роз'ємів")
        if not self.value("api_key"):
            return CheckResult(Status.NOT_CONFIGURED, "Вставте безкоштовний ключ Freesound")
        return CheckResult(Status.READY, "Ключ є")

    def _search_url(self, path: str, query: str, limit: int, duration=None) -> str:
        params = {"query": query, "token": self.value("api_key"), "page_size": limit,
                  "fields": "id,name,username,license,duration,previews,tags"}
        flt = []
        if self.value("only_cc0").strip().lower().startswith("т"):
            flt.append('license:"Creative Commons 0"')
        if duration:                          # (від, до) секунд — коротке для звуків, довге для музики
            flt.append(f"duration:[{float(duration[0]):g} TO {float(duration[1]):g}]")
        if flt:
            params["filter"] = " ".join(flt)
        return f"https://freesound.org/apiv2/{path}?{urlencode(params)}"

    def search(self, query: str, kind: str = "sounds", limit: int = 30, duration=None) -> list[Asset]:
        if not self.value("api_key"):
            raise RuntimeError("Вставте ключ Freesound у налаштуваннях роз'єму")
        try:
            data = _get(self._search_url("search/", query, limit, duration))
        except HTTPError as exc:
            if exc.code != 404:
                raise
            data = _get(self._search_url("search/text/", query, limit, duration))   # старіша адреса
        out = []
        for r in data.get("results", []):
            lic = r.get("license", "")
            lic_short = "CC0" if "zero" in lic or "publicdomain" in lic else ("CC-BY" if "/by/" in lic else lic)
            out.append(Asset(str(r["id"]), r.get("name", ""), "sounds", r.get("username", ""), lic_short,
                             preview_url=r.get("previews", {}).get("preview-hq-mp3", ""),
                             info=f"{r.get('duration', 0):.1f} с · " + ", ".join(r.get("tags", [])[:5]),
                             tags=", ".join(r.get("tags", [])),
                             seconds=float(r.get("duration") or 0)))
        return out

    def download(self, asset: Asset, project_root: Path) -> list[Path]:
        if not asset.preview_url:
            raise RuntimeError("У звуку немає файлу для завантаження")
        dest = Path(project_root) / "assets" / "sounds" / f"{_safe(asset.name)}_{asset.id}.mp3"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(_get(asset.preview_url, timeout=120, raw=True))
        add_credit(project_root, {"file": str(dest.relative_to(project_root)).replace("\\", "/"),
                                  "name": asset.name, "source": "Freesound",
                                  "url": f"https://freesound.org/s/{asset.id}/", "author": asset.author,
                                  "license": asset.license})
        return [dest]
