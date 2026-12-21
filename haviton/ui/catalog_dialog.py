"""Каталог роз'ємів: усі інструменти, які можна підключити до станції, як магазин розширень."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ..core.connector import FREE, FREEMIUM, Kind, Status
from . import theme

ORDER = [None, Kind.AI_MODEL, Kind.ENGINE, Kind.MODELS_3D, Kind.GRAPHICS, Kind.AUDIO, Kind.VERSIONS,
         Kind.STORAGE, Kind.COMPILER]
STATUS_COLOR = {Status.READY: theme.OK, Status.NOT_CONFIGURED: theme.WARN, Status.ERROR: theme.ERR, Status.OFF: None}


class ConnectorCard(QFrame):
    changed = Signal()

    def __init__(self, connector, on_configure, on_library, parent=None):
        super().__init__(parent)
        self.c = connector
        self.setObjectName("card")
        self.setMinimumHeight(170)
        c = theme.C
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)

        head = QHBoxLayout()
        icon = QLabel(connector.icon)
        icon.setStyleSheet("font-size: 20pt;")
        title = QLabel(connector.name)
        title.setObjectName("h2")
        head.addWidget(icon)
        head.addWidget(title, 1)
        lay.addLayout(head)

        badges = QHBoxLayout()
        badges.setSpacing(6)
        price_color = theme.OK if connector.pricing == FREE else (theme.WARN if connector.pricing == FREEMIUM else c["muted"])
        badges.addWidget(self._badge(connector.pricing, price_color))
        badges.addWidget(self._badge(connector.kind.value, c["muted"]))
        if not connector.ready_in_station:
            badges.addWidget(self._badge("Незабаром", theme.BLUE))
        badges.addStretch()
        lay.addLayout(badges)

        desc = QLabel(connector.description)
        desc.setWordWrap(True)
        desc.setObjectName("muted")
        lay.addWidget(desc, 1)
        from ..core.resources import CONNECTOR_USE
        if CONNECTOR_USE.get(connector.id):
            use = QLabel(CONNECTOR_USE[connector.id])
            use.setWordWrap(True)
            use.setToolTip("Як Haviton використовує цей роз'єм, коли він підключений")
            lay.addWidget(use)

        status = connector.check()
        color = STATUS_COLOR.get(status.status)
        if connector.ready_in_station and connector.enabled and color:
            st = QLabel(f"<span style='color:{color}'>●</span> {status.message}")
            lay.addWidget(st)

        row = QHBoxLayout()
        if connector.ready_in_station:
            if connector.core:
                lbl = QLabel("Базовий роз'єм")
                lbl.setObjectName("muted")
                row.addWidget(lbl)
            else:
                toggle = QPushButton("Вимкнути" if connector.enabled else "Підключити")
                if not connector.enabled:
                    toggle.setObjectName("primary")
                toggle.clicked.connect(self._toggle)
                row.addWidget(toggle)
            if connector.enabled and connector.settings:
                b = QPushButton("Налаштувати")
                b.clicked.connect(lambda: on_configure(connector.id))
                row.addWidget(b)
            if connector.enabled and hasattr(connector, "search"):
                b = QPushButton("Бібліотека…")
                b.clicked.connect(lambda: on_library(connector.id))
                row.addWidget(b)
        else:
            lbl = QLabel("У розробці — з'явиться в наступних версіях")
            lbl.setObjectName("muted")
            row.addWidget(lbl)
        row.addStretch()
        if connector.website:
            site = QLabel(f"<a href='{connector.website}' style='color:{c['accent']}'>сайт ↗</a>")
            site.setOpenExternalLinks(True)
            row.addWidget(site)
        lay.addLayout(row)

    @staticmethod
    def _badge(text: str, color: str) -> QLabel:
        b = QLabel(text)
        b.setStyleSheet(f"color: {color}; border: 1px solid {color}; border-radius: 9px; padding: 1px 8px; font-size: 8pt;")
        return b

    def _toggle(self):
        from ..core import terms
        if not self.c.enabled and terms.gated(self.c) and not terms.accepted():
            from .terms_dialog import TermsDialog
            if not TermsDialog(self, gate=True).exec():
                return                         # умови не прийнято — платний роз'єм не вмикаємо
        self.c.set_enabled(not self.c.enabled)
        self.changed.emit()


class CatalogDialog(QDialog):
    def __init__(self, orchestrator, on_configure, on_library, parent=None):
        super().__init__(parent)
        self.orc = orchestrator
        self.on_configure = on_configure
        self.on_library = on_library
        self.setWindowTitle("Каталог роз'ємів")
        self.resize(1080, 700)
        root = QVBoxLayout(self)
        head = QLabel("Каталог роз'ємів")
        head.setObjectName("h1")
        sub = QLabel("Підключайте інструменти, які потрібні саме вам. Безкоштовні позначені зеленим, "
                     "з безкоштовним лімітом — жовтим. Платні сервіси працюють через ваш власний ключ.")
        sub.setObjectName("muted")
        sub.setWordWrap(True)
        root.addWidget(head)
        root.addWidget(sub)

        body = QHBoxLayout()
        self.cats = QListWidget()
        self.cats.setFixedWidth(210)
        for k in ORDER:
            self.cats.addItem("Усі роз'єми" if k is None else k.value)
        self.cats.currentRowChanged.connect(lambda _i: self.refresh())
        body.addWidget(self.cats)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        body.addWidget(self.scroll, 1)
        root.addLayout(body, 1)

        bottom = QHBoxLayout()
        self.summary = QLabel()
        self.summary.setObjectName("muted")
        close = QPushButton("Готово")
        close.setObjectName("primary")
        close.clicked.connect(self.accept)
        bottom.addWidget(self.summary, 1)
        bottom.addWidget(close)
        root.addLayout(bottom)
        self.cats.setCurrentRow(0)

    def refresh(self):
        kind = ORDER[max(self.cats.currentRow(), 0)]
        items = [c for c in self.orc.connectors if kind is None or c.kind == kind]
        items.sort(key=lambda c: (not c.ready_in_station, not c.enabled, c.name))
        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.setSpacing(12)
        grid.setContentsMargins(4, 4, 4, 4)
        for i, c in enumerate(items):
            card = ConnectorCard(c, self._configure, self._library)
            card.changed.connect(self._changed)
            grid.addWidget(card, i // 2, i % 2)
        grid.setRowStretch(len(items) // 2 + 1, 1)
        old = self.scroll.takeWidget()
        if old:
            old.deleteLater()
        self.scroll.setWidget(grid_w)
        active = self.orc.active_connectors()
        ready = sum(1 for c in active if c.check().status == Status.READY)
        self.summary.setText(f"Підключено: {len(active)} · готові до роботи: {ready} · "
                             f"у каталозі: {len(self.orc.connectors)}")

    def _changed(self):
        self.orc.save_settings()
        self.refresh()

    def _configure(self, cid):
        self.on_configure(cid)
        self.refresh()

    def _library(self, cid):
        self.on_library(cid)
