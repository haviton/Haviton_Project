"""Оформлення станції Haviton: світла й темна теми в дусі сучасних професійних редакторів."""

from __future__ import annotations

from pathlib import Path

PALETTES = {
    "light": {
        "bg": "#eceef2", "panel": "#f7f8fa", "panel_2": "#ffffff", "border": "#d8dce3",
        "hover": "#eef0f4", "text": "#1c1f25", "muted": "#6b7280", "disabled": "#a7acb6",
        "accent": "#e8791c", "accent_hover": "#f58a2e", "accent_text": "#ffffff",
        "accent_soft": "rgba(232, 121, 28, 0.13)", "scroll": "#c4c9d2", "placeholder": "#9aa0aa",
        "code_bg": "#ffffff", "code_gutter": "#f2f3f6", "code_line": "#fff6ec",
        "scene_top": "#dfe4ec", "scene_mid": "#cfd6e1", "scene_bottom": "#bfc7d4", "scene_grid": (70, 80, 100),
        "game_bg": "#20232a",
    },
    "dark": {
        "bg": "#141519", "panel": "#1b1d22", "panel_2": "#22252c", "border": "#2c2f37",
        "hover": "#2a2d35", "text": "#e7e8eb", "muted": "#8c909b", "disabled": "#565a64",
        "accent": "#f08a2c", "accent_hover": "#ff9a3d", "accent_text": "#1a1205",
        "accent_soft": "rgba(240, 138, 44, 0.16)", "scroll": "#3a3d46", "placeholder": "#6b6f7a",
        "code_bg": "#1a1c21", "code_gutter": "#16181c", "code_line": "#23262d",
        "scene_top": "#2a2e38", "scene_mid": "#1c1f26", "scene_bottom": "#121317", "scene_grid": (120, 128, 145),
        "game_bg": "#0d0e11",
    },
}

# Кольори станів однакові в обох темах
OK = "#2fb879"
WARN = "#e0a526"
ERR = "#e5484d"
BLUE = "#3b82f6"

MODE = "light"
C = dict(PALETTES[MODE])

# Сумісність зі старими назвами
ACCENT = C["accent"]
TEXT = C["text"]
MUTED = C["muted"]
BORDER = C["border"]
PANEL_2 = C["panel_2"]


TICK = (Path(__file__).resolve().parent / "check.png").as_posix()      # галочка в прапорцях


def build_style(c: dict) -> str:
    return f"""
* {{ font-family: "Segoe UI", "Inter", sans-serif; font-size: 9.5pt; color: {c['text']}; }}
QMainWindow, QDialog {{ background: {c['bg']}; }}
QMainWindow::separator {{ background: {c['bg']}; width: 4px; height: 4px; }}
QMainWindow::separator:hover {{ background: {c['accent']}; }}

QMenuBar {{ background: {c['bg']}; border-bottom: 1px solid {c['border']}; padding: 2px 6px; }}
QMenuBar::item {{ padding: 4px 10px; border-radius: 4px; background: transparent; }}
QMenuBar::item:selected {{ background: {c['hover']}; }}
QMenu {{ background: {c['panel_2']}; border: 1px solid {c['border']}; padding: 4px; border-radius: 6px; }}
QMenu::item {{ padding: 6px 24px 6px 14px; border-radius: 4px; }}
QMenu::item:selected {{ background: {c['accent_soft']}; }}
QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 6px; }}

QToolBar {{ background: {c['panel']}; border: none; border-bottom: 1px solid {c['border']}; padding: 5px 8px; spacing: 6px; }}
QToolBar QLabel#logo {{ font-size: 11pt; font-weight: 700; letter-spacing: 2px; padding: 0 10px 0 2px; }}
QToolButton {{ background: {c['panel_2']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 5px 10px; }}
QToolButton:hover {{ background: {c['hover']}; }}
QToolButton:disabled {{ color: {c['disabled']}; }}
QToolButton#play {{ background: {c['accent']}; color: {c['accent_text']}; border: none; font-weight: 700; padding: 5px 16px; }}
QToolButton#play:hover {{ background: {c['accent_hover']}; }}
QLabel#chip {{ background: {c['panel_2']}; border: 1px solid {c['border']}; border-radius: 11px; padding: 3px 10px; color: {c['muted']}; }}

QDockWidget::title {{ background: {c['panel']}; padding: 7px 10px; border-bottom: 1px solid {c['border']};
    color: {c['muted']}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }}
QDockWidget > QWidget {{ background: {c['panel']}; }}

QTabWidget::pane {{ border: none; background: {c['panel']}; top: -1px; }}
QTabBar {{ background: {c['panel']}; }}
QTabBar::tab {{ background: transparent; color: {c['muted']}; padding: 7px 14px; border: none; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {c['text']}; border-bottom: 2px solid {c['accent']}; }}
QTabBar::tab:hover {{ color: {c['text']}; }}

QTreeWidget, QTreeView, QListWidget {{ background: {c['panel']}; border: none; outline: 0; }}
QTreeWidget::item, QTreeView::item, QListWidget::item {{ padding: 4px 2px; border-radius: 4px; }}
QTreeWidget::item:selected, QTreeView::item:selected, QListWidget::item:selected {{ background: {c['accent_soft']}; color: {c['text']}; }}
QTreeWidget::item:hover, QTreeView::item:hover, QListWidget::item:hover {{ background: {c['hover']}; }}
QTreeView::branch {{ background: {c['panel']}; }}
QHeaderView::section {{ background: {c['panel']}; border: none; border-bottom: 1px solid {c['border']};
    color: {c['muted']}; padding: 5px 6px; font-weight: 600; }}

QLineEdit, QPlainTextEdit, QComboBox {{ background: {c['panel_2']}; border: 1px solid {c['border']}; border-radius: 6px;
    padding: 5px 8px; selection-background-color: {c['accent']}; selection-color: {c['accent_text']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {c['accent']}; }}
QPlainTextEdit#code {{ background: {c['code_bg']}; border: none; border-radius: 0; padding: 0;
    font-family: "Cascadia Mono", "Consolas", monospace; font-size: 10pt; }}
/* QComboBox::drop-down НЕ стилізуємо — інакше зникає рідна стрілка ▼ списку (Qt).
   Залишаємо рідну стрілку, щоб поле було видно як випадаючий список. */
QComboBox QAbstractItemView {{ background: {c['panel_2']}; border: 1px solid {c['border']}; selection-background-color: {c['accent_soft']}; }}

QPushButton {{ background: {c['panel_2']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 6px 12px; }}
QPushButton:hover {{ background: {c['hover']}; }}
QPushButton:disabled {{ color: {c['disabled']}; }}
QPushButton#primary {{ background: {c['accent']}; color: {c['accent_text']}; border: none; font-weight: 700; padding: 7px 14px; }}
QPushButton#primary:hover {{ background: {c['accent_hover']}; }}
QPushButton#primary:disabled {{ background: {c['border']}; color: {c['muted']}; }}
QPushButton#flat {{ background: transparent; border: none; color: {c['muted']}; padding: 3px 8px; }}
QPushButton#flat:hover {{ color: {c['text']}; background: {c['hover']}; }}

QRadioButton, QCheckBox {{ spacing: 8px; background: transparent; }}
QRadioButton::indicator, QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {c['scroll']}; background: {c['panel_2']}; }}
QRadioButton::indicator {{ border-radius: 7px; }}
QCheckBox::indicator {{ border-radius: 3px; }}
QRadioButton::indicator:checked, QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
QCheckBox::indicator:checked {{ image: url("{TICK}"); }}

QFrame#card {{ background: {c['panel_2']}; border: 1px solid {c['border']}; border-radius: 10px; }}
QFrame#card QLabel {{ background: transparent; }}
QLabel {{ background: transparent; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#h1 {{ font-size: 16pt; font-weight: 600; }}
QLabel#h2 {{ font-size: 11pt; font-weight: 600; }}
QLabel#big {{ font-size: 20pt; font-weight: 600; }}
QWidget#codebar {{ background: {c['panel']}; border-bottom: 1px solid {c['border']}; }}

QStatusBar {{ background: {c['panel']}; border-top: 1px solid {c['border']}; color: {c['muted']}; }}
QStatusBar QLabel {{ color: {c['muted']}; padding: 0 8px; }}
QStatusBar QPushButton#flat {{ padding: 1px 8px; }}

QSplitter::handle {{ background: {c['border']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['scroll']}; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['scroll']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QToolTip {{ background: {c['panel_2']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 6px; }}
"""


STYLE = build_style(C)


def apply(app, mode: str | None = None) -> None:
    """Вмикає тему для всієї програми: палітра Qt + таблиця стилів."""
    global MODE, C, STYLE, ACCENT, TEXT, MUTED, BORDER, PANEL_2
    from PySide6.QtGui import QColor, QPalette

    MODE = mode if mode in PALETTES else MODE
    C = dict(PALETTES[MODE])
    ACCENT, TEXT, MUTED, BORDER, PANEL_2 = C["accent"], C["text"], C["muted"], C["border"], C["panel_2"]
    STYLE = build_style(C)

    app.setStyle("Fusion")
    pal = QPalette()
    for role, key in (
        (QPalette.Window, "panel"), (QPalette.WindowText, "text"), (QPalette.Base, "panel_2"),
        (QPalette.AlternateBase, "panel"), (QPalette.Text, "text"), (QPalette.Button, "panel_2"),
        (QPalette.ButtonText, "text"), (QPalette.ToolTipBase, "panel_2"), (QPalette.ToolTipText, "text"),
        (QPalette.PlaceholderText, "placeholder"), (QPalette.Highlight, "accent"),
        (QPalette.HighlightedText, "accent_text"), (QPalette.Link, "accent"),
    ):
        pal.setColor(role, QColor(C[key]))
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        pal.setColor(QPalette.Disabled, role, QColor(C["disabled"]))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)
