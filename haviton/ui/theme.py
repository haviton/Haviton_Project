"""Оформлення станції Haviton: сучасна темна тема в дусі професійних редакторів."""

BG = "#141519"         # тло вікна
PANEL = "#1b1d22"      # панелі
PANEL_2 = "#22252c"    # поля, картки
BORDER = "#2c2f37"
TEXT = "#e7e8eb"
MUTED = "#8c909b"
ACCENT = "#f08a2c"     # фірмовий помаранчевий Haviton
ACCENT_SOFT = "rgba(240, 138, 44, 0.16)"
OK = "#3ecf8e"
WARN = "#f2c14e"
ERR = "#f0616d"

STYLE = f"""
* {{ font-family: "Segoe UI", "Inter", sans-serif; font-size: 9.5pt; color: {TEXT}; }}
QMainWindow, QDialog {{ background: {BG}; }}
QMainWindow::separator {{ background: {BG}; width: 4px; height: 4px; }}
QMainWindow::separator:hover {{ background: {ACCENT}; }}

QMenuBar {{ background: {BG}; border-bottom: 1px solid {BORDER}; padding: 2px 6px; }}
QMenuBar::item {{ padding: 4px 10px; border-radius: 4px; }}
QMenuBar::item:selected {{ background: {PANEL_2}; }}
QMenu {{ background: {PANEL}; border: 1px solid {BORDER}; padding: 4px; border-radius: 6px; }}
QMenu::item {{ padding: 6px 24px 6px 14px; border-radius: 4px; }}
QMenu::item:selected {{ background: {ACCENT_SOFT}; color: {TEXT}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 6px; }}

QToolBar {{ background: {PANEL}; border: none; border-bottom: 1px solid {BORDER}; padding: 5px 8px; spacing: 6px; }}
QToolBar QLabel#logo {{ font-size: 11pt; font-weight: 700; letter-spacing: 2px; color: {TEXT}; padding: 0 10px 0 2px; }}
QToolButton {{ background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 6px; padding: 5px 10px; }}
QToolButton:hover {{ border-color: #3a3e48; background: #2a2d35; }}
QToolButton:disabled {{ color: #565a64; }}
QToolButton#play {{ background: {ACCENT}; color: #1a1205; border: none; font-weight: 700; padding: 5px 16px; }}
QToolButton#play:hover {{ background: #ff9a3d; }}
QLabel#chip {{ background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 11px; padding: 3px 10px; color: {MUTED}; }}

QDockWidget {{ titlebar-close-icon: none; }}
QDockWidget::title {{ background: {PANEL}; padding: 7px 10px; border-bottom: 1px solid {BORDER};
    color: {MUTED}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }}
QDockWidget > QWidget {{ background: {PANEL}; }}

QTabWidget::pane {{ border: none; background: {PANEL}; top: -1px; }}
QTabBar {{ background: {PANEL}; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 7px 14px; border: none;
    border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}

QTreeWidget, QListWidget {{ background: {PANEL}; border: none; outline: 0; }}
QTreeWidget::item, QListWidget::item {{ padding: 4px 2px; border-radius: 4px; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: {ACCENT_SOFT}; color: {TEXT}; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: #24272e; }}
QTreeView::branch {{ background: {PANEL}; }}
QTreeView::branch:selected {{ background: {PANEL}; }}
QHeaderView::section {{ background: {PANEL}; border: none; color: {MUTED}; }}

QLineEdit, QPlainTextEdit, QComboBox {{ background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 6px;
    padding: 5px 8px; selection-background-color: {ACCENT}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 18px; }}
QComboBox QAbstractItemView {{ background: {PANEL}; border: 1px solid {BORDER}; selection-background-color: {ACCENT_SOFT}; }}

QPushButton {{ background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 6px; padding: 6px 12px; }}
QPushButton:hover {{ background: #2a2d35; border-color: #3a3e48; }}
QPushButton:disabled {{ color: #565a64; }}
QPushButton#primary {{ background: {ACCENT}; color: #1a1205; border: none; font-weight: 700; padding: 7px 14px; }}
QPushButton#primary:hover {{ background: #ff9a3d; }}

QGroupBox {{ border: 1px solid {BORDER}; border-radius: 8px; margin-top: 14px; padding: 10px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {MUTED}; }}
QRadioButton, QCheckBox {{ spacing: 8px; }}
QRadioButton::indicator, QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid #4a4e59;
    background: {PANEL_2}; }}
QRadioButton::indicator {{ border-radius: 7px; }}
QCheckBox::indicator {{ border-radius: 3px; }}
QRadioButton::indicator:checked, QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}

QFrame#card {{ background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#h1 {{ font-size: 16pt; font-weight: 600; }}
QLabel#h2 {{ font-size: 11pt; font-weight: 600; }}
QLabel#big {{ font-size: 20pt; font-weight: 600; }}

QStatusBar {{ background: {PANEL}; border-top: 1px solid {BORDER}; color: {MUTED}; }}
QStatusBar QLabel {{ color: {MUTED}; padding: 0 8px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #3a3d46; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #3a3d46; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px; border-radius: 6px; }}
"""


def apply(app) -> None:
    """Темна палітра для всіх вікон + таблиця стилів."""
    from PySide6.QtGui import QColor, QPalette

    app.setStyle("Fusion")
    pal = QPalette()
    for role, color in (
        (QPalette.Window, PANEL), (QPalette.WindowText, TEXT), (QPalette.Base, PANEL_2),
        (QPalette.AlternateBase, PANEL), (QPalette.Text, TEXT), (QPalette.Button, PANEL_2),
        (QPalette.ButtonText, TEXT), (QPalette.ToolTipBase, PANEL), (QPalette.ToolTipText, TEXT),
        (QPalette.PlaceholderText, "#6b6f7a"), (QPalette.Highlight, ACCENT), (QPalette.HighlightedText, "#1a1205"),
        (QPalette.Link, ACCENT),
    ):
        pal.setColor(role, QColor(color))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor("#5b5f69"))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#5b5f69"))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor("#5b5f69"))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)
