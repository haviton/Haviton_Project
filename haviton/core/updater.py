"""Автоматичне оновлення Haviton з GitHub Releases.

Кожна збірка на GitHub має номер (тег build-N) і інсталятор HavitonSetup.exe. Haviton знає свій номер (BUILD),
перевіряє, чи є новіший, завантажує інсталятор у фоні, звіряє контрольну суму (якщо GitHub її дає) і запускає
тихе встановлення — після нього Haviton відкривається знову сам.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .. import APP_NAME, BUILD, REPO, VERSION

ASSET = "Haviton.dmg" if sys.platform == "darwin" else "HavitonSetup.exe"     # на Mac — диск із Haviton.app


@dataclass
class Update:
    build: int
    tag: str
    title: str
    url: str
    size: int = 0
    sha256: str = ""
    notes: str = ""
    api_url: str = ""          # адреса файлу через API — для приватного сховища (з ключем)


TOKEN = ""                     # ключ GitHub лише для читання (потрібен, якщо сховище приватне)


def _auth() -> dict:
    return {"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}


def _get(url: str, timeout: int = 20, raw: bool = False):
    req = Request(url, headers={"User-Agent": f"{APP_NAME}/{VERSION}", "Accept": "application/vnd.github+json",
                                **_auth()})
    with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — фіксована адреса GitHub
        data = resp.read()
    return data if raw else json.loads(data.decode("utf-8"))


def build_of(tag: str) -> int:
    m = re.search(r"(\d+)$", tag or "")
    return int(m.group(1)) if m else 0


def latest(releases: list | None = None) -> Update | None:
    """Найновіша збірка з інсталятором (збірки позначені як попередні — беремо й їх)."""
    if releases is None:
        try:
            releases = _get(f"https://api.github.com/repos/{REPO}/releases?per_page=10")
        except HTTPError as exc:
            if exc.code in (401, 403, 404):
                raise RuntimeError("сховище оновлень приватне — додайте ключ доступу (Довідка → «Ключ доступу до "
                                   "оновлень…») або зробіть сховище публічним") from exc
            raise RuntimeError(f"GitHub відповів помилкою {exc.code}") from exc
        except URLError as exc:
            raise RuntimeError("немає зв'язку з GitHub") from exc
    best = None
    for r in releases or []:
        if not isinstance(r, dict) or r.get("draft"):
            continue
        asset = next((a for a in r.get("assets") or [] if a.get("name") == ASSET), None)
        n = build_of(str(r.get("tag_name", "")))
        if asset and n and (best is None or n > best.build):
            digest = str(asset.get("digest") or "")
            best = Update(n, str(r.get("tag_name")), str(r.get("name") or r.get("tag_name")),
                          str(asset.get("browser_download_url")), int(asset.get("size") or 0),
                          digest.split(":", 1)[1] if digest.startswith("sha256:") else "",
                          str(r.get("body") or "")[:600], str(asset.get("url") or ""))
    return best


def newer(update: Update | None, current: int = BUILD) -> bool:
    return bool(update and current and update.build > current)


def download(update: Update, progress=lambda done, total: None, folder: Path | None = None) -> Path:
    if not update.sha256:
        raise RuntimeError("сервер не дав контрольної суми інсталятора — завантажте оновлення вручну зі сторінки релізу")
    folder = Path(folder or tempfile.gettempdir()) / "HavitonUpdate"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (f"Haviton_{update.tag}.dmg" if sys.platform == "darwin" else f"HavitonSetup_{update.tag}.exe")
    if dest.exists() and update.size and dest.stat().st_size == update.size and _sha_ok(dest, update.sha256):
        return dest                       # уже завантажено раніше
    part = dest.with_suffix(".part")
    try:                                  # прибрати залишок попередньої спроби (Windows: буває зайнятий)
        part.unlink(missing_ok=True)
    except OSError:
        pass
    if part.exists():                     # не вдалося прибрати (файл зайнятий) — пишемо в унікальне ім'я
        part = folder / f"{dest.stem}.{os.getpid()}.part"
    if TOKEN and update.api_url:     # приватне сховище: файл — через API з ключем
        req = Request(update.api_url, headers={"User-Agent": f"{APP_NAME}/{VERSION}",
                                               "Accept": "application/octet-stream", **_auth()})
    else:
        req = Request(update.url, headers={"User-Agent": f"{APP_NAME}/{VERSION}"})
    try:
        out = open(part, "wb")  # noqa: SIM115
    except OSError:                        # заблоковано саме зараз — унікальне ім'я й ще раз
        part = folder / f"{dest.stem}.{os.getpid()}.part"
        out = open(part, "wb")  # noqa: SIM115
    with urlopen(req, timeout=60) as resp, out as f:  # noqa: S310
        total = int(resp.headers.get("Content-Length") or update.size or 0)
        done = 0
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            progress(done, total)
    if update.size and part.stat().st_size != update.size:
        part.unlink(missing_ok=True)
        raise RuntimeError("інсталятор завантажився не повністю — спробую пізніше")
    if not _sha_ok(part, update.sha256):
        part.unlink(missing_ok=True)
        raise RuntimeError("контрольна сума інсталятора не збіглася — файл відкинуто")
    part.replace(dest)
    return dest


def _sha_ok(path: Path, expected: str) -> bool:
    if not expected:
        return True
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().lower() == expected.lower()


def install(installer: Path) -> None:
    """Тихе встановлення поверх поточного; Haviton має закритися одразу після виклику."""
    if sys.platform == "darwin":            # Mac: відкриваємо диск — Haviton.app перетягується в «Програми»
        subprocess.Popen(["open", str(installer)])  # noqa: S603,S607
        return
    if not sys.platform.startswith("win"):
        raise RuntimeError("автоматичне встановлення працює лише на Windows і Mac")
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([str(installer), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],  # noqa: S603
                     creationflags=flags, close_fds=True, cwd=os.path.dirname(str(installer)))
