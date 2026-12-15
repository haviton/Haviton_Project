"""Haviton — станція для створення 3D-ігор за допомогою ШІ."""

# Формат версії проєкту: номер версії + дата ДДММРРРР без роздільників.
VERSION_NUMBER = "44"
VERSION_DATE = "15122026"
VERSION = f"{VERSION_NUMBER}{VERSION_DATE}"

APP_NAME = "Haviton"

REPO = "haviton/Haviton_Project"     # звідки Haviton бере оновлення (GitHub Releases)
try:                                   # номер збірки записує GitHub Actions; з вихідного коду — 0 (без оновлень)
    from ._build import BUILD
except ImportError:
    BUILD = 0
