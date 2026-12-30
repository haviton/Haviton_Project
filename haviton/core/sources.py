"""Джерела задуму гри: книги, документи, посилання й нотатки.

Станція витягує з кожного джерела текст і кладе його в папку гри sources/,
щоб агент міг читати його на етапі «Задум».
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import threading
import uuid
import zipfile
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlparse, urlunparse
from urllib.request import Request, urlopen
from . import safe_io

FILE = "file"
URL = "url"
NOTE = "note"

KIND_LABEL = {FILE: "Файл", URL: "Посилання", NOTE: "Нотатка"}

FILE_TYPES = "Книги й документи (*.pdf *.epub *.docx *.txt *.md *.html *.htm);;Усі файли (*)"

PENDING = "очікує"
READING = "читаю…"
OK = "прочитано"
ERROR = "помилка"


# ---------------------------------------------------------------- витяг тексту
class _TextFromHtml(HTMLParser):
    SKIP = {"script", "style", "noscript", "head", "nav", "footer", "svg"}
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article"}
    # головний текст сторінки — ці теги; усе поза ними (бічні панелі, списки інших казок) відкидаємо
    MAIN = {"article", "main"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []          # увесь видимий текст (запасний варіант)
        self.main: list[str] = []           # лише головна стаття
        self.skip = 0
        self.in_main = 0
        self.in_li = 0
        self.li_text = 0                     # довжина звичайного тексту в поточному <li>
        self.li_link = 0                     # довжина тексту-посилання в поточному <li>
        self.in_a = 0
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        role = (d.get("role") or "").lower()
        if tag in self.SKIP or role in ("navigation", "banner", "complementary", "search"):
            self.skip += 1
            return
        if tag in self.MAIN or role == "main":
            self.in_main += 1
        if tag == "a":
            self.in_a += 1
        if tag == "li":
            self.in_li += 1
            self.li_text = self.li_link = 0
        if tag == "title":
            self._in_title = True
        if tag in self.BLOCK:
            self.parts.append("\n")
            self.main.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            if self.skip:
                self.skip -= 1
            return
        if tag in self.MAIN and self.in_main:
            self.in_main -= 1
        if tag == "a" and self.in_a:
            self.in_a -= 1
        if tag == "li" and self.in_li:
            self.in_li -= 1
        if tag == "title":
            self._in_title = False
        if tag in self.BLOCK:
            self.parts.append("\n")
            self.main.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self.skip:
            return
        if self.in_li:                       # рахуємо, чи цей <li> — суцільне посилання (список інших казок)
            if self.in_a:
                self.li_link += len(data.strip())
            else:
                self.li_text += len(data.strip())
            # пункт-посилання без свого тексту — це навігація, не викидаємо тільки якщо є живий текст
            if self.li_link and not self.li_text:
                return
        self.parts.append(data)
        if self.in_main:
            self.main.append(data)

    @staticmethod
    def _clean(parts: list[str]) -> str:
        raw = "".join(parts)
        raw = re.sub(r"[ \t\r\f\v]+", " ", raw)
        raw = re.sub(r"\n\s*\n+", "\n\n", raw)
        return raw.strip()

    def text(self) -> str:
        # головна стаття, якщо вона є й змістовна; інакше — весь текст
        main = self._clean(self.main)
        return main if len(main) >= 200 else self._clean(self.parts)


def html_to_text(markup: str) -> tuple[str, str]:
    p = _TextFromHtml()
    p.feed(markup)
    return p.text(), p.title.strip()


def _read_txt(path: Path) -> str:
    data = path.read_bytes()
    for enc in ("utf-8-sig", "cp1251", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    return html.unescape(text).strip()


def _read_epub(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        order: list[str] = []
        try:
            container = z.read("META-INF/container.xml").decode("utf-8")
            opf_path = re.search(r'full-path="([^"]+)"', container).group(1)
            opf = z.read(opf_path).decode("utf-8")
            base = opf_path.rsplit("/", 1)[0] + "/" if "/" in opf_path else ""
            items = dict(re.findall(r'<item\b[^>]*?id="([^"]+)"[^>]*?href="([^"]+)"', opf))
            items.update({i: h for h, i in re.findall(r'<item\b[^>]*?href="([^"]+)"[^>]*?id="([^"]+)"', opf)})
            for idref in re.findall(r'<itemref\b[^>]*?idref="([^"]+)"', opf):
                if idref in items:
                    order.append(base + items[idref])
        except Exception:  # noqa: BLE001 — нестандартна книга: читаємо всі сторінки підряд
            order = []
        if not order:
            order = sorted(n for n in names if n.lower().endswith((".xhtml", ".html", ".htm")))
        chapters = []
        for name in order:
            if name in names:
                chapters.append(html_to_text(z.read(name).decode("utf-8", "replace"))[0])
    return "\n\n".join(c for c in chapters if c)


def _read_pdf(path: Path) -> tuple[str, int]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = [p.extract_text() or "" for p in reader.pages]
    return "\n\n".join(pages).strip(), len(pages)


def read_file(path: Path) -> tuple[str, int]:
    """Повертає (текст, кількість сторінок або 0)."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        return _read_pdf(path)
    if ext == ".epub":
        return _read_epub(path), 0
    if ext == ".docx":
        return _read_docx(path), 0
    if ext in (".html", ".htm"):
        return html_to_text(_read_txt(path))[0], 0
    return _read_txt(path), 0


def normalize_url(url: str) -> str:
    """Адреса з українськими літерами (як у Вікіпедії) → безпечна для запиту."""
    u = urlparse(url.strip())
    host = u.hostname.encode("idna").decode("ascii") if u.hostname else ""
    netloc = host + (f":{u.port}" if u.port else "")
    return urlunparse((
        u.scheme, netloc,
        quote(u.path, safe="/%:@!$&'()*+,;=-._~"),
        quote(u.params, safe="%=;"),
        quote(u.query, safe="%=&+/?:@"),
        quote(u.fragment, safe="%"),
    ))


def read_url(url: str, timeout: int = 30) -> tuple[str, str]:
    req = Request(normalize_url(url), headers={"User-Agent": "Mozilla/5.0 (Haviton station)"})
    with urlopen(req, timeout=timeout) as resp:  # noqa: S310 — посилання дає сам користувач
        raw = resp.read(20_000_000)
        charset = resp.headers.get_content_charset() or "utf-8"
        ctype = resp.headers.get_content_type()
    if ctype == "application/pdf":
        import io

        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw))
        return "\n\n".join(p.extract_text() or "" for p in reader.pages), ""
    page = raw.decode(charset, "replace")
    if ctype == "text/plain":
        return page, ""
    return html_to_text(page)


# ---------------------------------------------------------------- модель
@dataclass
class Source:
    id: str
    kind: str
    title: str
    location: str = ""      # шлях до файлу або посилання
    note: str = ""          # текст нотатки
    status: str = PENDING
    message: str = ""
    chars: int = 0
    pages: int = 0
    added: str = field(default_factory=lambda: dt.datetime.now().isoformat(timespec="seconds"))
    checked: str = ""        # коли джерело востаннє перечитано (для автоматичного оновлення)

    def describe(self) -> str:
        if self.status == OK:
            size = f"{self.pages} стор., " if self.pages else ""
            return f"{OK}: {size}{self.chars:,} символів".replace(",", " ")
        if self.status == ERROR:
            return f"{ERROR}: {self.message}"
        return self.status


class SourceLibrary:
    FILE_NAME = "sources.json"

    def __init__(self, project_root: Path):
        self.root = Path(project_root)
        self.text_dir = self.root / "sources"
        self.text_dir.mkdir(parents=True, exist_ok=True)
        self.sources: list[Source] = []
        self._lock = threading.Lock()
        self.load()

    # --- збереження ---
    def load(self) -> None:
        try:
            data = json.loads((self.root / self.FILE_NAME).read_text(encoding="utf-8"))
            self.sources = [Source(**s) for s in data.get("sources", [])]
        except (OSError, ValueError, TypeError):
            self.sources = []

    def save(self) -> None:
        with self._lock:
            data = {"sources": [asdict(s) for s in self.sources]}
            safe_io.write_json(self.root / self.FILE_NAME, data, backup=True)

    # --- додавання ---
    def _new_id(self) -> str:
        return uuid.uuid4().hex[:8]

    def add_file(self, path: str) -> Source:
        s = Source(self._new_id(), FILE, Path(path).stem, location=path)
        self.sources.append(s)
        self.save()
        return s

    def add_url(self, url: str) -> Source:
        url = url.strip()
        if not urlparse(url).scheme:
            url = "https://" + url
        s = Source(self._new_id(), URL, urlparse(url).netloc or url, location=url)
        self.sources.append(s)
        self.save()
        return s

    def add_note(self, title: str, text: str) -> Source:
        s = Source(self._new_id(), NOTE, title or "Нотатка", note=text)
        self.sources.append(s)
        self.save()
        self.extract(s)
        return s

    def update_note(self, sid: str, title: str, text: str) -> Source | None:
        """Доповнити власний текст (нотатку)."""
        s = self.get(sid)
        if s is None or s.kind != NOTE:
            return None
        s.title, s.note = title or s.title, text
        self.save()
        return self.extract(s)

    def remove(self, sid: str) -> None:
        self.sources = [s for s in self.sources if s.id != sid]
        txt = self.text_path(sid)
        if txt.exists():
            txt.unlink()
        self.save()

    def get(self, sid: str) -> Source | None:
        return next((s for s in self.sources if s.id == sid), None)

    def text_path(self, sid: str) -> Path:
        return self.text_dir / f"{sid}.txt"

    def text(self, sid: str) -> str:
        try:
            return self.text_path(sid).read_text(encoding="utf-8")
        except OSError:
            return ""

    # --- читання (може йти у фоновому потоці) ---
    def extract(self, s: Source) -> Source:
        try:
            pages = 0
            if s.kind == FILE:
                path = Path(s.location)
                if not path.is_file():
                    raise FileNotFoundError("файл не знайдено")
                text, pages = read_file(path)
            elif s.kind == URL:
                text, title = read_url(s.location)
                if title and s.title == (urlparse(s.location).netloc or s.location):
                    s.title = title[:120]
            else:
                text = s.note
            if not text.strip():
                raise ValueError("текст не знайдено (можливо, це скан без тексту)")
            header = f"Джерело: {s.title}\n{s.location}\n\n" if s.location else f"Джерело: {s.title}\n\n"
            self.text_path(s.id).write_text(header + text, encoding="utf-8")
            s.status, s.message, s.chars, s.pages = OK, "", len(text), pages
            s.checked = dt.datetime.now().isoformat()
        except Exception as exc:  # noqa: BLE001
            s.status, s.message = ERROR, str(exc)[:200] or exc.__class__.__name__
        self.save()
        return s

    # --- автоматичне оновлення ---
    def due(self, max_age_hours: float = 24.0, now: dt.datetime | None = None) -> list[Source]:
        """Посилання, які давно не перечитували, і файли, змінені на диску після останнього читання."""
        now = now or dt.datetime.now()
        out = []
        for s in self.sources:
            try:
                checked = dt.datetime.fromisoformat(s.checked or s.added)
            except ValueError:
                checked = dt.datetime.min
            if s.kind == URL and s.status == OK and (now - checked).total_seconds() > max_age_hours * 3600:
                out.append(s)
            elif s.kind == FILE and s.status == OK and Path(s.location).is_file() and \
                    dt.datetime.fromtimestamp(Path(s.location).stat().st_mtime) > checked + dt.timedelta(seconds=1):
                out.append(s)
        return out

    def refresh(self, max_age_hours: float = 24.0) -> list[str]:
        """Перечитує застарілі джерела. Повертає назви тих, чий текст змінився. Якщо сайт недоступний —
        лишаємо старий текст (джерело не «ламається» через тимчасову відсутність інтернету)."""
        changed = []
        for s in self.due(max_age_hours):
            old_text, old_title = self.text(s.id), s.title
            self.extract(s)
            if s.status != OK and old_text:
                s.status, s.message = OK, f"не вдалося оновити ({s.message}) — лишився попередній текст"
                s.checked = dt.datetime.now().isoformat(timespec="seconds")
                self.save()
                continue
            if self.text(s.id).split("\n\n", 1)[-1] != old_text.split("\n\n", 1)[-1]:
                changed.append(old_title)
        return changed

    # --- для паспорта й агента ---
    def ready(self) -> list[Source]:
        return [s for s in self.sources if s.status == OK]

    def titles(self) -> list[str]:
        return [s.title for s in self.sources]

    def summary(self) -> str:
        if not self.sources:
            return "Джерела: немає"
        return f"Джерела: {len(self.ready())} з {len(self.sources)} прочитано"

    def to_markdown(self) -> str:
        if not self.sources:
            return ""
        lines = ["## Джерела задуму", ""]
        for s in self.sources:
            where = f" — {s.location}" if s.location else ""
            text = f" → текст: sources/{s.id}.txt" if s.status == OK else f" ({s.describe()})"
            lines.append(f"- **{KIND_LABEL[s.kind]}: {s.title}**{where}{text}")
        return "\n".join(lines) + "\n"
