"""Точка входу: python run_haviton.py (і для PyInstaller)."""

import sys

from haviton.app import main

if __name__ == "__main__":
    sys.exit(main())
