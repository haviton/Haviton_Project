"""Haviton — станція для створення 3D-ігор за допомогою ШІ."""

# Формат версії проєкту: номер версії + дата ДДММРРРР без роздільників.
VERSION_NUMBER = "108"
VERSION_DATE = "29122026"
VERSION = f"{VERSION_NUMBER}{VERSION_DATE}"

APP_NAME = "Haviton"

REPO = "haviton/Haviton_Project"     # звідки Haviton бере оновлення (GitHub Releases)
try:                                   # номер збірки записує GitHub Actions; з вихідного коду — 0 (без оновлень)
    from ._build import BUILD
except ImportError:
    BUILD = 0


def version_date() -> str:
    """Дата версії у читабельному вигляді ДД.ММ.РРРР."""
    d = VERSION_DATE
    return f"{d[0:2]}.{d[2:4]}.{d[4:8]}" if len(d) == 8 and d.isdigit() else d


def version_label() -> str:
    """Читабельний рядок версії за стандартом: номер версії · збірка · дата.
    «Збірка N» збігається з номером релізу на GitHub (build-N), який користувач завантажує.
    З вихідного коду (BUILD = 0) — «розробка»."""
    build = f"збірка {BUILD}" if BUILD else "розробка"
    return f"v. {VERSION_NUMBER} · {build} · {version_date()}"
