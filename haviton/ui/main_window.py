"""Головне вікно станції в стилі професійних редакторів (як Unity):
меню й панель інструментів зверху, проєкт ліворуч, інспектор праворуч,
консоль унизу, робоча зона з вкладками в центрі. Панелі можна перетягувати й ховати.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDockWidget, QFormLayout, QInputDialog, QLabel, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy, QTabWidget, QToolBar,
    QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .. import APP_NAME, version_label
from ..core.connector import Status
from ..core.issues import ERROR, WARNING
from ..core.corridor import DONE, PAUSED, RUNNING, STUCK, WAITING, StageState
from ..core.orchestrator import Orchestrator
from ..core.sources import KIND_LABEL
from ..core.workspace import GameProject
from . import theme
from ..bridge.link import GodotLink
from .agent_runner import AgentRunner
from .build_runner import BuildRunner
from .unity_runner import UnityRunner
from .catalog_dialog import CatalogDialog
from .chat_panel import ChatPanel
from .library_dialog import LibraryDialog
from .code_view import CodeView
from .connector_dialog import ConnectorDialog
from .elided_label import ElidedLabel
from .issues_view import IssuesView
from .passport_dialog import PassportDialog
from .game_tab import GameTab
from .scene_tab import SceneTab
from .sources_dialog import SourcesDialog
from .bg import run_bg
from .scroll_tabs import ScrollTabs
from .theme_switch import ThemeSwitch
from .versions_dialog import VersionsDialog
from .workspace_views import OverviewView

DOT = {Status.READY: theme.OK, Status.NOT_CONFIGURED: theme.MUTED, Status.ERROR: theme.ERR, Status.OFF: theme.MUTED}
STAGE_MARK = {StageState.WAITING: "○", StageState.ACTIVE: "▶", StageState.CHECKING: "…",
              StageState.DONE: "✓", StageState.FAILED: "×"}
SOURCE_ICON = {"file": "📄", "url": "🔗", "note": "📝"}


def _dot(color: str) -> str:
    return f"<span style='color:{color}'>●</span>"


class Inspector(QWidget):
    """Права панель: властивості вибраного елемента та дії з ним.

    Вміст будується заново при кожному виборі — так не лишається слідів попереднього елемента.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.body: QWidget | None = None
        self.show_empty()

    def show_item(self, title: str, subtitle: str, rows: list[tuple[str, str]],
                  actions: list[tuple[str, object, bool]] = ()):
        if self.body is not None:
            self.outer.removeWidget(self.body)
            self.body.hide()
            self.body.deleteLater()
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(14, 12, 14, 12)
        t = QLabel(title)
        t.setObjectName("h2")
        t.setWordWrap(True)
        sub = QLabel(subtitle)
        sub.setObjectName("muted")
        sub.setWordWrap(True)
        lay.addWidget(t)
        lay.addWidget(sub)
        lay.addSpacing(8)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)
        form.setVerticalSpacing(8)
        for k, v in rows:
            key = QLabel(k)
            key.setObjectName("muted")
            val = QLabel(v)
            val.setWordWrap(True)
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            form.addRow(key, val)
        lay.addLayout(form)
        lay.addSpacing(10)
        for text, slot, primary in actions:
            b = QPushButton(text)
            if primary:
                b.setObjectName("primary")
            b.clicked.connect(slot)
            lay.addWidget(b)
        lay.addStretch()
        self.outer.addWidget(body)
        self.body = body

    def show_empty(self):
        self.show_item("Інспектор", "Виберіть елемент у панелі «Проєкт», щоб побачити його властивості.", [])


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — станція для створення 3D-ігор · {version_label()}")
        self.resize(1440, 860)
        self.setDockOptions(QMainWindow.AnimatedDocks | QMainWindow.AllowTabbedDocks | QMainWindow.AllowNestedDocks)
        # як в Unity: бічні панелі на всю висоту, консоль лише під робочою зоною
        self.setCorner(Qt.BottomLeftCorner, Qt.LeftDockWidgetArea)
        self.setCorner(Qt.BottomRightCorner, Qt.RightDockWidgetArea)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.orc = Orchestrator(log=self._append_log)
        self.godot = GodotLink(self.orc, self)
        self.game_link = GodotLink(self.orc, self, mode="game")
        self.orc.godot_link = self.godot
        self.agent = AgentRunner(self.orc, self)
        self.builder = BuildRunner(self.orc, self)
        self.unity = UnityRunner(self.orc, self)

        self._build_toolbar()
        self._build_center()
        self._build_docks()
        self._build_statusbar()
        self._build_menu()
        self._restore_layout()
        QTimer.singleShot(300, self._first_run_terms)
        QTimer.singleShot(400, self._show_recovery_notes)
        self._readiness = None                   # останній звіт готовності (🟢/🟡/🔴)
        if not os.environ.get("HAVITON_NO_READINESS"):
            QTimer.singleShot(1200, self._startup_readiness)
        # автоматичні оновлення: Haviton (з GitHub) і джерела задуму — за 8 с після запуску, потім кожні 6 год
        self._update_ready = None
        self._update_busy = False     # щоб дві перевірки оновлення не качали в той самий файл
        self._auto_timer = QTimer(self)
        self._auto_timer.timeout.connect(self._auto_updates)
        self._auto_timer.start(6 * 3600 * 1000)
        QTimer.singleShot(8000, self._auto_updates)
        self._resume_dismissed = False
        self._live_timer = QTimer(self)          # живий рядок «Агент думає… 0:42 · що робить · токени»
        self._live_timer.timeout.connect(self._tick_live)
        self._live_timer.start(1000)

        self._append_log("Станцію запущено. Створіть гру кнопкою «＋ Нова гра» або виберіть наявну.")
        self.refresh_all()

    # ================================================================ побудова
    def _build_toolbar(self):
        tb = QToolBar("Панель інструментів")
        tb.setObjectName("toolbar")
        tb.setMovable(False)
        self.addToolBar(Qt.TopToolBarArea, tb)

        logo = QLabel("◆ HAVITON")
        logo.setObjectName("logo")
        tb.addWidget(logo)

        self.project_combo = QComboBox()
        self.project_combo.setMinimumWidth(140)
        self.project_combo.setPlaceholderText("Виберіть гру…")
        self.project_combo.activated.connect(self._project_chosen)
        tb.addWidget(self.project_combo)
        btn_new = QToolButton()
        btn_new.setText("＋ Нова гра")
        btn_new.clicked.connect(self._new_project)
        tb.addWidget(btn_new)
        btn_catalog = QToolButton()
        btn_catalog.setText("🧩 Роз'єми")
        btn_catalog.setToolTip("Каталог роз'ємів (Ctrl+K)")
        btn_catalog.clicked.connect(self.open_catalog)
        tb.addWidget(btn_catalog)
        self.btn_version = QToolButton()
        self.btn_version.setText("💾 Версія")
        self.btn_version.setToolTip("Зберегти версію гри (Git)")
        self.btn_version.clicked.connect(self.save_version)
        tb.addWidget(self.btn_version)
        self.btn_unity = QToolButton()
        self.btn_unity.setText("◧ Відкрити в Unity")
        self.btn_unity.setToolTip("Підготувати з цієї гри проєкт Unity й відкрити його")
        self.btn_unity.clicked.connect(self.open_unity)
        self.act_unity_tb = tb.addWidget(self.btn_unity)
        self.act_unity_tb.setVisible(False)

        tb.addWidget(self._spacer())
        self.btn_play = QToolButton()
        self.btn_play.setObjectName("play")
        self.btn_play.setText("▶  Старт")
        self.btn_play.setToolTip("Агент працює, доки не знадобиться ваше рішення (F5)")
        self.btn_play.clicked.connect(self._start)
        self.btn_pause = QToolButton()
        self.btn_pause.setText("❚❚")
        self.btn_pause.setToolTip("Пауза після поточного кроку")
        self.btn_pause.clicked.connect(self.agent.pause)
        self.btn_step = QToolButton()
        self.btn_step.setText("▸❚")
        self.btn_step.setToolTip("Виконати один етап (F6)")
        self.btn_step.clicked.connect(self.agent.step_once)
        for b in (self.btn_play, self.btn_pause, self.btn_step):
            tb.addWidget(b)
        tb.addWidget(self._spacer())

        self.theme_switch = ThemeSwitch()
        self.theme_switch.set_dark(theme.MODE == "dark")
        self.theme_switch.toggled.connect(lambda dark: self.set_theme("dark" if dark else "light"))
        tb.addWidget(self.theme_switch)

        self.chip_godot = QLabel()
        self.chip_godot.linkActivated.connect(lambda _h: self._revive_godot())
        self.chip_ai = QLabel()
        self.chip_budget = QLabel()
        for c in (self.chip_godot, self.chip_ai, self.chip_budget):
            c.setObjectName("chip")
            c.setTextFormat(Qt.RichText)
            tb.addWidget(c)

    @staticmethod
    def _spacer() -> QWidget:
        w = QWidget()
        w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        return w

    def _build_center(self):
        self.tabs = ScrollTabs()                # сторінки в прокрутці — вікно не ширше за екран
        self.tabs.setDocumentMode(True)
        self.overview = OverviewView()
        self.overview.card_passport.clicked.connect(self._open_passport)
        self.overview.card_sources.clicked.connect(self._open_sources)
        self.overview.card_connectors.clicked.connect(self.open_catalog)
        d = self.overview.decision
        d.open_passport.connect(self._open_passport)
        d.approve_passport.connect(self.approve_passport_and_continue)
        d.accept_version.connect(self.accept_version)
        d.send_back.connect(self.send_back)
        d.unstick.connect(self.unstick)
        d.open_resources.connect(self.open_resources)
        d.auto_resources.connect(self.auto_resources)
        d.open_preview.connect(self.open_preview)
        d.open_bible.connect(self.open_bible)
        d.play_game.connect(lambda: self.tabs.setCurrentWidget(self.game_tab))
        d.build_game.connect(self.build_game)
        d.approve_bible.connect(self.approve_bible)
        d.open_scenario.connect(self.open_scenario)
        d.approve_scenario.connect(self.approve_scenario)
        d.open_characters.connect(self.open_characters)
        d.approve_characters.connect(self.approve_characters)
        d.open_map.connect(self.open_map)
        d.approve_map.connect(self.approve_map)
        d.approve_preview.connect(self.approve_preview)
        d.raise_budget.connect(self.raise_budget)
        d.open_settings.connect(lambda: self._edit_connector_id("ai_model"))
        self.overview.card_connectors.button.setText("Каталог роз'ємів")
        self.overview.card_rules.clicked.connect(self._open_rules)
        self.overview.card_feedback.clicked.connect(self.open_feedback)
        self.overview.card_resources.clicked.connect(self.open_game_resources)
        d.take_feedback.connect(self._take_feedback)
        d.resume.connect(self._resume)
        d.keep_paused.connect(self._keep_paused)
        self._pending_feedback: list[dict] = []
        self.scene_tab = SceneTab(self.godot, self.orc)
        self.scene_view = self.scene_tab.view
        self.game_tab = GameTab(self.game_link, self.orc)
        self.game_view = self.game_tab.view
        self.tabs.addTab(self.overview, "◧  Огляд")
        self.tabs.addTab(self.scene_tab, "⬡  Сцена")
        self.game_tab.btn_build.clicked.connect(self.build_game)
        self.game_tab.btn_feedback.clicked.connect(self.open_feedback)
        self.game_link.message.connect(self._game_message)
        self.tabs.addTab(self.game_tab, "▶  Гра")
        self.code_view = CodeView()
        self.code_view.saved.connect(lambda path: self._append_log(f"Збережено файл: {path}"))
        self.tabs.addTab(self.code_view, "‹/›  Код")
        self.setCentralWidget(self.tabs)

    def _dock(self, title: str, name: str, widget: QWidget, area) -> QDockWidget:
        d = QDockWidget(title.upper(), self)
        d.setObjectName(name)
        d.setWidget(widget)
        d.setFeatures(QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetFloatable)
        self.addDockWidget(area, d)
        return d

    def _build_docks(self):
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.currentItemChanged.connect(self._tree_selected)
        self.tree.itemDoubleClicked.connect(self._tree_activated)
        self._collapsed: set = set()        # які вузли-папки користувач згорнув (зберігаємо між оновленнями)
        self.tree.itemClicked.connect(self._tree_clicked)
        self.tree.itemExpanded.connect(lambda it: self._collapsed.discard(self._node_key(it)))
        self.tree.itemCollapsed.connect(lambda it: self._collapsed.add(self._node_key(it)))
        self.dock_project = self._dock("Проєкт", "dock_project", self.tree, Qt.LeftDockWidgetArea)
        self.tree.setMinimumWidth(150)

        self.inspector = Inspector()
        self.dock_inspector = self._dock("Інспектор", "dock_inspector", self.inspector, Qt.RightDockWidgetArea)

        self.chat = ChatPanel(self.orc, current_file=self._current_file)
        self.chat.tokens_changed.connect(self.refresh_all)
        self.dock_chat = self._dock("ШІ-асистент", "dock_chat", self.chat, Qt.RightDockWidgetArea)
        self.tabifyDockWidget(self.dock_inspector, self.dock_chat)
        self.dock_chat.raise_()

        self.console = QTabWidget()
        self.console.setDocumentMode(True)
        self.godot_log = QPlainTextEdit()
        self.godot_log.setReadOnly(True)
        self.godot_log.setPlaceholderText("Godot ще не на зв'язку. Живий зв'язок Haviton ⇄ Godot — наступний крок розробки.")
        self.agent_log = QPlainTextEdit()
        self.agent_log.setReadOnly(True)
        self.agent_log.setPlaceholderText("Тут агент розповідатиме, що робить на кожному етапі й колі.")
        self.agent.event.connect(self.agent_log.appendPlainText)
        self.agent.changed.connect(self.refresh_all)
        self.console.addTab(self.log_view, "Журнал")
        self.issues_view = IssuesView()
        self.issues_view.open_location.connect(self.open_code_location)
        self.console.addTab(self.issues_view, "Помилки")
        self.console.addTab(self.godot_log, "Godot")
        self.console.addTab(self.agent_log, "Агент")
        self.dock_console = self._dock("Консоль", "dock_console", self.console, Qt.BottomDockWidgetArea)

        self.godot.log_line.connect(lambda text, err: self.godot_log.appendPlainText(("⛔ " if err else "") + text))
        self.game_link.log_line.connect(lambda text, err: self.godot_log.appendPlainText(("⛔ " if err else "🎮 ") + text))
        self.game_link.issues_changed.connect(self.refresh_all)
        self.game_link.state_changed.connect(self._game_state)
        self.builder.line.connect(self.godot_log.appendPlainText)
        self.builder.line.connect(self.agent_log.appendPlainText)
        self.builder.finished.connect(self._build_finished)
        self.unity.line.connect(self._append_log)
        self.unity.finished.connect(self._unity_done)
        from .build_dialog import BuildDialog
        self.build_dialog = BuildDialog(self)
        self.builder.line.connect(self.build_dialog.add_line)
        self.godot.state_changed.connect(lambda _s: self.refresh_all())
        self.godot.issues_changed.connect(self.refresh_all)
        self.godot.message.connect(lambda m: self.refresh_all() if m.get("type") in ("spawned", "cleared") else None)

        self.resizeDocks([self.dock_project, self.dock_inspector], [270, 400], Qt.Horizontal)
        self.resizeDocks([self.dock_console], [220], Qt.Vertical)

    def _build_statusbar(self):
        sb = self.statusBar()
        self.project_label = ElidedLabel("Гра не вибрана")
        self.passport_label = ElidedLabel()
        self.sources_label = ElidedLabel()
        self.stage_label = ElidedLabel()
        sb.addWidget(self.project_label, 1)
        self.issues_button = QPushButton()
        self.issues_button.setObjectName("flat")
        self.issues_button.setToolTip("Відкрити вкладку «Помилки»")
        self.issues_button.clicked.connect(self.show_issues)
        sb.addPermanentWidget(self.issues_button)
        self.ready_button = QPushButton("● Готовність…")
        self.ready_button.setObjectName("flat")
        self.ready_button.setToolTip("Чи вистачить роз'ємів для якісної гри — відкрити перевірку")
        self.ready_button.clicked.connect(self.open_readiness)
        sb.addPermanentWidget(self.ready_button)
        sb.addPermanentWidget(self.sources_label, 1)
        sb.addPermanentWidget(self.passport_label, 2)
        sb.addPermanentWidget(self.stage_label, 4)      # що робить агент — найважливіше
        sb.addPermanentWidget(QLabel(version_label()))
        # на вузькому екрані (планшет) написи рядка стану коротшають із «…», а не розпирають вікно за край;
        # повний текст — у підказці. Кнопки короткі й не стискаються — інакше їхній напис обривався з обох боків
        for w in (self.project_label, self.passport_label, self.sources_label, self.stage_label):
            w.setMinimumWidth(36)
            w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def _build_menu(self):
        bar = self.menuBar()

        def act(menu, text, slot, shortcut=None):
            a = QAction(text, self)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            a.triggered.connect(slot)
            menu.addAction(a)
            return a

        game = bar.addMenu("Гра")
        act(game, "Нова гра…", self._new_project, "Ctrl+N")
        act(game, "🗑 Видалити гру…", self.delete_games)
        act(game, "✨ Демо нових можливостей (без ШІ)", self.open_demo)
        from PySide6.QtGui import QActionGroup
        from ..core.workspace import ENGINES
        self.engine_menu = game.addMenu("Рушій гри")
        self._engine_actions = {}
        engines = QActionGroup(self)
        for key, title in ENGINES.items():
            a = QAction(title, self, checkable=True)
            a.triggered.connect(lambda _=False, k=key: self.set_engine(k))
            engines.addAction(a)
            self.engine_menu.addAction(a)
            self._engine_actions[key] = a
        self.engine_menu.addSeparator()
        act(self.engine_menu, "◧ Відкрити гру в Unity…", self.open_unity, "Ctrl+U")
        game.addSeparator()
        act(game, "Джерела задуму…", self._open_sources, "Ctrl+D")
        act(game, "Паспорт гри…", self._open_passport, "Ctrl+P")
        act(game, "📋 Характеристика гри…", self.open_bible, "Ctrl+Shift+P")
        act(game, "⚙ Налаштування агента…", self.open_agent_settings, "Ctrl+Shift+A")
        act(game, "🎨 Палітра світу… (світло, хвилі, серпанок)", self.open_palette, "Ctrl+Shift+L")
        act(game, "Бібліотека ресурсів…", lambda: self.open_library("polyhaven"), "Ctrl+L")
        res_menu = game.addMenu("🎨 Ресурси гри (текстури, моделі, музика)")
        self._res_mode_actions = {}
        group = QActionGroup(self)
        from ..core import resources as _res
        for key, title in _res.MODES.items():
            a = QAction(f"Ресурси: {title}", self, checkable=True)
            a.triggered.connect(lambda _=False, k=key: self._set_res_mode(k))
            group.addAction(a)
            res_menu.addAction(a)
            self._res_mode_actions[key] = a
        res_menu.addSeparator()
        act(res_menu, "Відкрити вибір ресурсів…", self.open_resources)
        act(res_menu, "👁 Пробний кадр світу…", self._open_preview_any)
        act(res_menu, "🛠 Майстерня моделей (Blender)…", self.open_workshop)
        act(res_menu, "Ресурси гри: що в грі й звідки…", self.open_game_resources)
        act(res_menu, "Вибрати ресурси заново (на наступному будівництві)", self._reset_resources)
        res_menu.aboutToShow.connect(self._sync_res_menu)
        game.addSeparator()
        act(game, "Зберегти версію гри", self.save_version, "Ctrl+Shift+S")
        act(game, "Історія версій… (повернутися до будь-якої)", self.open_versions, "Ctrl+H")
        act(game, "📦 Зібрати гру (.exe та інсталятор)", self.build_game, "Ctrl+B")
        act(game, "💬 Дати пограти й відгуки гравців…", self.open_feedback, "Ctrl+J")
        act(game, "🌐 Перекласти гру англійською", self.translate_game)
        act(game, "🎙 Озвучити репліки й сценки (ElevenLabs)…", self.voice_game)
        act(game, "🌍 Завантажити шаблони для веб-версії гри (~1,3 ГБ)…", self.download_web_templates)
        act(game, "🚀 Опублікувати гру на itch.io", self.publish_itch)
        act(game, "📏 Правила агента…", self._open_rules, "Ctrl+R")
        act(game, "Старт агента", self._start, "F5")
        act(game, "Один крок агента", self.agent.step_once, "F6")
        act(game, "Пауза агента", self.agent.pause)

        station = bar.addMenu("Станція")
        act(station, "Каталог роз'ємів…", self.open_catalog, "Ctrl+K")
        act(station, "Перевірити роз'єми", self._check_all)
        act(station, "🚦 Готовність до роботи…", self.open_readiness)
        self.act_stop_stages = act(station, "⏸ Зупинятись на етапах для перегляду",
                                   lambda on: self._set_auto("stop_at_stages", on))
        self.act_stop_stages.setCheckable(True)
        self.act_stop_stages.setChecked(self._auto_on("stop_at_stages"))
        self.act_model_libs = act(station, "🧊 Брати моделі з бібліотек (Poly Pizza, Sketchfab…)",
                                  lambda on: self._set_auto("use_model_libs", on))
        self.act_model_libs.setCheckable(True)
        self.act_model_libs.setChecked(self._auto_on("use_model_libs", False))
        self.act_model_libs.setToolTip("Вимкнено — агент ліпить фігури сам. Текстури, небо й звуки з бібліотек працюють завжди.")
        self.act_lookup = act(station, "🌐 Дізнаватися в інтернеті, який вигляд має річ чи місце",
                              lambda on: self._set_auto("web_lookup", on))
        self.act_lookup.setCheckable(True)
        self.act_lookup.setChecked(self._auto_on("web_lookup"))
        self.act_lookup.setToolTip("Вікіпедія, Вікісловник, Вікісховище; з підпискою Claude — ще й вебпошук. Світлини — лише зразок, у гру не йдуть.")
        act(station, "Відкрити папку сховища", self._open_storage_folder)
        station.addSeparator()
        act(station, "Вихід", self.close, "Ctrl+Q")

        view = bar.addMenu("Вигляд")
        for d in (self.dock_project, self.dock_inspector, self.dock_chat, self.dock_console):
            view.addAction(d.toggleViewAction())
        view.addSeparator()
        self.act_light = act(view, "Світла тема", lambda: self.set_theme("light"))
        self.act_dark = act(view, "Темна тема", lambda: self.set_theme("dark"))
        for a in (self.act_light, self.act_dark):
            a.setCheckable(True)
        view.addSeparator()
        act(view, "Скинути розкладку панелей", self._reset_layout)

        game.addSeparator()
        self.act_auto_sources = act(game, "Оновлювати джерела задуму автоматично",
                                    lambda on: self._set_auto("auto_sources", on))
        self.act_auto_sources.setCheckable(True)
        self.act_auto_sources.setChecked(self._auto_on("auto_sources"))
        self.act_auto_idx = act(game, "Оновлювати покажчики роз'ємів щотижня (тихо, у фоні)",
                                lambda on: self._set_auto("auto_indexes", on))
        self.act_auto_idx.setCheckable(True)
        self.act_auto_idx.setChecked(self._auto_on("auto_indexes"))
        act(game, "Оновити джерела зараз", lambda: self._refresh_sources(manual=True))

        help_menu = bar.addMenu("Довідка")
        act(help_menu, "Умови використання…", self._show_terms)
        act(help_menu, "Політика конфіденційності…", self._show_privacy)
        act(help_menu, "Системні вимоги…", self._show_requirements)
        help_menu.addSeparator()
        act(help_menu, "Перевірити оновлення Haviton…", lambda: self._check_update(manual=True))
        self.act_auto_update = act(help_menu, "Оновлювати Haviton автоматично",
                                   lambda on: self._set_auto("auto_update", on))
        self.act_auto_update.setCheckable(True)
        self.act_auto_update.setChecked(self._auto_on("auto_update"))
        from ..core import config as _cfg
        if _cfg.load().get("update_token"):       # сховище публічне — пункт лише щоб прибрати старий ключ
            act(help_menu, "Ключ доступу до оновлень (приватне сховище)…", self._set_update_token)
        help_menu.addSeparator()
        act(help_menu, "Папка налаштувань і журналу збоїв", self._open_crash_folder)
        act(help_menu, "Про Haviton", lambda: QMessageBox.about(
            self, APP_NAME,
            f"<b>Haviton · {version_label()}</b><br>Відкрита станція для створення 3D-ігор за допомогою ШІ.<br>Автор: haviton"))

    # ================================================================ розкладка панелей
    def _restore_layout(self):
        for d in (self.dock_project, self.dock_inspector, self.dock_chat, self.dock_console):
            d.visibilityChanged.connect(lambda *_: QTimer.singleShot(0, self._keep_on_screen))
        self._default_state = self.saveState()
        s = QSettings("haviton", "Haviton")
        if s.value("geometry"):
            self.restoreGeometry(s.value("geometry"))
        if s.value("state"):
            self.restoreState(s.value("state"))
        self.fit_to_screen()

    def fit_to_screen(self):
        """Вікно завжди всередині екрана: на малому екрані (планшет) — розгорнуте на весь екран,
        на великому — не більше за видиму площу й без виходу за краї."""
        scr = self.screen() or QApplication.primaryScreen()
        if scr is None:
            return
        av = scr.availableGeometry()
        if av.width() < 1600 or av.height() < 900:
            self.setWindowState(self.windowState() | Qt.WindowMaximized)
            side = max(160, int(av.width() * 0.17))
            self.resizeDocks([self.dock_project, self.dock_inspector], [side, int(side * 1.3)], Qt.Horizontal)
            return
        w = min(self.width(), av.width() - 20)
        h = min(self.height(), av.height() - 40)
        self.resize(w, h)
        g = self.frameGeometry()
        x = min(max(g.x(), av.x()), av.right() - g.width())
        y = min(max(g.y(), av.y()), av.bottom() - g.height())
        self.move(max(x, av.x()), max(y, av.y()))

    def _keep_on_screen(self, *_):
        """Панель відкрили чи закрили — якщо вікно вилізло за край екрана, повертаємо його."""
        scr = self.screen() or QApplication.primaryScreen()
        if scr is None or self.isMinimized():
            return
        av = scr.availableGeometry().adjusted(-10, -10, 10, 10)    # рамка розгорнутого вікна трохи за краєм
        if not av.contains(self.frameGeometry()):
            self.fit_to_screen()

    def _reset_layout(self):
        for d in (self.dock_project, self.dock_inspector, self.dock_chat, self.dock_console):
            d.setFloating(False)
            d.show()
        self.restoreState(self._default_state)

    def closeEvent(self, event):
        self._closing = True                       # фонове оновлення покажчиків зупиниться на наступному слові
        busy = []
        if self.agent.busy:
            busy.append("агент працює над кроком (запит до ШІ вже оплачується)")
        if self.builder.busy:
            busy.append("збирається гра")
        if self.unity.busy:
            busy.append("гра переноситься в Unity")
        if busy and not getattr(self, "_force_close", False):
            box = QMessageBox(QMessageBox.Warning, APP_NAME,
                              "Зараз " + " і ".join(busy) + ".\n\nЯкщо закрити, поточний крок буде перервано, "
                              "а агент стане на паузу — продовжити можна після запуску.", parent=self)
            stay = box.addButton("Не закривати", QMessageBox.RejectRole)
            box.addButton("Закрити", QMessageBox.AcceptRole)
            box.setDefaultButton(stay)
            box.exec()
            if box.clickedButton() is stay:
                event.ignore()
                return
        try:                      # зберігаємо стан проєкту: агент — на паузі, щоб після запуску продовжити
            run = self.orc.corridor
            if run is not None and self.agent.busy:
                run.log("info", "Haviton закрито посеред кроку — агент на паузі")
                run.set_status(PAUSED)
                run.save()
        except Exception:  # noqa: BLE001
            pass
        self.godot.stop()
        self.game_link.stop()
        s = QSettings("haviton", "Haviton")
        s.setValue("geometry", self.saveGeometry())
        s.setValue("state", self.saveState())
        super().closeEvent(event)
        if event.isAccepted():
            self._install_pending_update()     # завантажене оновлення ставиться тихо; Haviton відкриється знову

    # ================================================================ оновлення
    def refresh_all(self) -> None:
        orc = self.orc
        has_project = orc.project is not None

        # панель інструментів
        folder = orc.connector("storage").value("folder")
        self.project_combo.blockSignals(True)
        self.project_combo.clear()
        for folder_name in GameProject.list_projects(folder):
            self.project_combo.addItem(GameProject.display_name(folder, folder_name), folder_name)
        if has_project:
            self.project_combo.setCurrentIndex(self.project_combo.findData(orc.project.root.name))
        self.project_combo.blockSignals(False)

        engine = orc.project.engine if has_project else ""
        self.act_unity_tb.setVisible(engine == "unity")
        self.btn_unity.setEnabled(not self.unity.busy)
        self.engine_menu.setEnabled(has_project)
        for key, a in self._engine_actions.items():
            a.setChecked(key == (engine or "godot"))
        godot = orc.connector("godot").check()
        ai = orc.connector("ai_model")
        ai_check = ai.check()
        if engine == "unity":
            u = orc.connector("unity").check()
            self.chip_godot.setText(f"{_dot(DOT[u.status])} Unity")
            self.chip_godot.setToolTip(u.message)
        elif self.godot.connected:
            self.chip_godot.setText(f"{_dot(theme.OK)} Godot · на зв'язку")
            self.chip_godot.setToolTip(f"Godot {self.godot.godot_version}: живий зв'язок працює")
        elif self.godot.state.startswith("помилка"):
            self.chip_godot.setText(f"{_dot(theme.ERR)} <a href='godot' style='color:{theme.ERR}'>Godot · запустити</a>")
            self.chip_godot.setToolTip(self.godot.state + ". Натисніть, щоб запустити ще раз")
        else:
            self.chip_godot.setText(f"{_dot(DOT[godot.status])} Godot")
            self.chip_godot.setToolTip(godot.message)
        self.chip_ai.setText(f"{_dot(DOT[ai_check.status])} {ai.value('model')}")
        self.chip_ai.setToolTip(ai_check.message)
        spent, limit = orc.spent_usd(), ai.budget()
        share = spent / limit if limit else 0
        col = theme.ERR if share >= 1 else (theme.WARN if share >= 0.8 else theme.C["muted"])
        self.chip_budget.setText(f"<span style='color:{col}'>$ {spent:.2f}</span> / ${limit:g}")
        tokens = orc.corridor.tokens_in + orc.corridor.tokens_out + self.chat.history.tokens_in + self.chat.history.tokens_out
        self.chip_budget.setToolTip(f"Витрачено на цю гру (агент + чат), орієнтовно · {tokens:,} токенів · ліміт ${limit:g}"
                                    .replace(",", " "))
        run = orc.corridor
        busy = self.agent.busy or run.status == RUNNING
        self.btn_play.setEnabled(has_project and not busy and run.status not in (WAITING, DONE))
        self.btn_play.setText("▶  Продовжити" if run.status in ("пауза", STUCK) else
                              ("🏁  Гру завершено" if run.status == DONE else "▶  Старт"))
        self.btn_play.setToolTip(
            "Гру завершено. На «Огляді»: ▶ Пограти, 📦 Зібрати гру або напишіть побажання й «↺ Нове коло»"
            if run.status == DONE else
            ("Агент чекає вашого рішення — картка на «Огляді»" if run.status == WAITING else
             "Агент іде коридором-спіраллю: Задум → Дизайн → Будівництво → Перевірка → Оцінка"))
        self.btn_pause.setEnabled(busy)
        self.btn_step.setEnabled(has_project and not busy and run.status not in (WAITING, DONE))
        # Активність цих кнопок залежить лише від гри та Git — вмикаємо ТУТ, до рендеру карток огляду,
        # щоб жоден збій нижче (напр. перевірка роз'єму) не лишив «Версію» сірою.
        try:
            self.btn_version.setEnabled(has_project and orc.connector("git").enabled)
            self.overview.card_passport.button.setEnabled(has_project)
            self.overview.card_sources.button.setEnabled(has_project)
        except Exception:  # noqa: BLE001
            pass

        self._fill_tree()
        self.scene_tab.refresh_models()
        self.game_tab.refresh_levels()

        # код і помилки
        root = orc.project.root if has_project else None
        if root != self.code_view.root:
            self.code_view.set_root(root)
        if root != self.chat.history.root:
            self.chat.set_project(root)
        else:
            self.chat.refresh()
        issues = orc.collect_issues()
        self.issues_view.set_issues(issues)
        n_err = sum(1 for i in issues if i.level == ERROR)
        n_warn = sum(1 for i in issues if i.level == WARNING)
        self.console.setTabText(self.console.indexOf(self.issues_view), f"Помилки ({n_err + n_warn})")
        self.issues_button.setText(f"⛔ {n_err}   ⚠ {n_warn}")
        if self.theme_switch.isChecked() != (theme.MODE == "dark"):
            self.theme_switch.setChecked(theme.MODE == "dark")
        self.act_light.setChecked(theme.MODE == "light")
        self.act_dark.setChecked(theme.MODE == "dark")

        # огляд
        ov = self.overview
        if has_project:
            ov.title.setText(orc.project.name)
            ov.subtitle.setText(str(orc.project.root))
        else:
            ov.title.setText("Відкрийте або створіть гру")
            ov.subtitle.setText("Кнопка «＋ Нова гра» на панелі вгорі або вибір наявної гри зі списку")
        ov.stepper.set_run(orc.corridor if has_project else None)
        self._fill_agent_panel(has_project)
        p = orc.passport
        if p:
            q_done, q_total = p.quick_progress()
            a_done, a_total = p.filled_total()
            ov.card_passport.value.setText(f"{q_done}/{q_total}")
            ov.card_passport.detail.setText(
                f"обов'язкових полів · усього {a_done}/{a_total}\n" + ("✓ затверджено" if p.approved else "не затверджено"))
        else:
            ov.card_passport.value.setText("—")
            ov.card_passport.detail.setText("спершу виберіть гру")
        if orc.sources:
            ov.card_sources.value.setText(f"{len(orc.sources.ready())}/{len(orc.sources.sources)}")
            ov.card_sources.detail.setText("прочитано · файли, посилання, нотатки")
        else:
            ov.card_sources.value.setText("—")
            ov.card_sources.detail.setText("спершу виберіть гру")
        if orc.project:
            from ..core import rules as rules_mod
            own = rules_mod.own_rules(rules_mod.text(orc.project.root))
            ov.card_rules.value.setText(str(len(own)))
            ov.card_rules.detail.setText("ваших правил · стиль GDScript і рецепти — агент читає їх щоразу")
            fb_all, fb_new = orc.feedback.all(), orc.feedback.new()
            s = orc.feedback.summary(fb_all)
            ov.card_feedback.value.setText(f"{len(fb_all)}" + (f" · ★{s['avg']:g}" if s["avg"] else ""))
            ov.card_feedback.detail.setText(f"нових: {len(fb_new)} · підуть у побажання для нового кола")
            from ..core import resources as res_mod
            try:
                items = res_mod.game_items(orc.project.root)
            except Exception:  # noqa: BLE001
                items = []
            ov.card_resources.value.setText(str(len(items)))
            ov.card_resources.detail.setText(f"текстури, моделі, звуки, музика, небо · вибирає: "
                                             f"{res_mod.MODES[res_mod.mode(orc.project.root)]}")
        else:
            for card in (ov.card_rules, ov.card_feedback, ov.card_resources):
                card.value.setText("—")
                card.detail.setText("спершу виберіть гру")
        active = orc.active_connectors()
        ready = 0
        for c in active:                       # перевірка роз'єму не повинна зламати все оновлення
            try:
                if c.check().status == Status.READY:
                    ready += 1
            except Exception:  # noqa: BLE001
                pass
        ov.card_connectors.value.setText(f"{ready}/{len(active)}")
        ov.card_connectors.detail.setText(f"готові до роботи · у каталозі {len(orc.connectors)}")

        # рядок стану
        self.project_label.setText(f"Гра: {orc.project.name}" if has_project else "Гра не вибрана")
        self.passport_label.setText(orc.passport_summary())
        self.sources_label.setText(orc.sources_summary())
        stage = orc.corridor.current()
        self.stage_label.setText(f"{orc.corridor.label()} · {stage.title if stage else '—'} · агент: {orc.corridor.status}"
                                 if has_project else "Гра не вибрана")
        if has_project and self.agent.busy:
            self.stage_label.setText(self._live_text())

    def _node_key(self, it):
        return it.data(0, Qt.UserRole) if it is not None else None

    def _tree_clicked(self, it, _col=0):
        """Клік по вузлу-папці (з дочірніми) згортає/розгортає його — не лише трикутник."""
        if it is not None and it.childCount() > 0:
            it.setExpanded(not it.isExpanded())

    def _fill_tree(self):
        current = self.tree.currentItem().data(0, Qt.UserRole) if self.tree.currentItem() else None
        self.tree.blockSignals(True)
        self.tree.clear()
        orc = self.orc

        def node(parent, text, data, bold=False):
            it = QTreeWidgetItem([text])
            it.setData(0, Qt.UserRole, data)
            if bold:
                f = it.font(0)
                f.setBold(True)
                it.setFont(0, f)
            if parent:
                parent.addChild(it)
            else:
                self.tree.addTopLevelItem(it)
            return it

        if orc.project:
            p = orc.passport
            node(None, f"📋  Паспорт гри  {'✓' if p and p.approved else '…'}", ("passport",), True)
            src = node(None, f"📚  Джерела задуму  ({len(orc.sources.sources)})", ("sources",), True)
            for s in orc.sources.sources:
                node(src, f"{SOURCE_ICON[s.kind]}  {s.title}", ("source", s.id))
            if (orc.project.root / "design" / "story.md").exists():
                node(None, "📖  Сюжет з книги", ("story",), True)
            node(None, f"📏  Правила агента  ({self._rules_count()})", ("rules",), True)
            n_fb = len(orc.feedback.all())
            node(None, f"💬  Відгуки гравців  ({n_fb})", ("feedback",), True)
            sc = node(None, f"🎬  Сцена  ({len(self.godot.scene.items)})", ("scene",), True)
            for it in self.godot.scene.items:
                node(sc, f"🧊  {it['id']}", ("scene_item", it["id"]))
            cor = node(None, f"🔄  Коридор · {orc.corridor.label()}", ("corridor",), True)
            for i, st in enumerate(orc.corridor.stages):
                node(cor, f"{STAGE_MARK[st.state]}  {i + 1}. {st.title}", ("stage", i))
        con = node(None, f"🔌  Роз'єми  ({len(orc.active_connectors())})", ("connectors",), True)
        self._conn_items = {}                  # id → (пункт, назва, базовий кружечок) для живого 🔵
        busy = orc.busy_connectors()
        for c in orc.active_connectors():
            try:                               # перевірка роз'єму не повинна зламати все дерево/оновлення
                mark = {Status.READY: "🟢", Status.NOT_CONFIGURED: "⚪",
                        Status.ERROR: "🔴", Status.OFF: "⚫"}.get(c.check().status, "⚪")
            except Exception:  # noqa: BLE001
                mark = "⚪"
            it = node(con, f"{'🔵' if c.id in busy else mark}  {c.name}", ("connector", c.id))
            self._conn_items[c.id] = (it, c.name, mark)
        for it in self._iter_items():          # розгорнути все, крім згорнутого користувачем
            if it.childCount() > 0:
                it.setExpanded(self._node_key(it) not in self._collapsed)

        if current:
            for it in self._iter_items():
                if it.data(0, Qt.UserRole) == current:
                    self.tree.setCurrentItem(it)
                    break
        self.tree.blockSignals(False)
        self._tree_selected(self.tree.currentItem())

    def _game_state(self, state: str):
        """Поки грає гра — перегляд сцени спить; гра зупинилась — прокидається."""
        playing = state in ("запуск…", "на зв'язку")
        if self.godot.connected:
            self.godot.send({"cmd": "idle", "on": playing})

    def _redo_story(self):
        path = self.orc.project.root / "design" / "story.md"
        if QMessageBox.question(self, APP_NAME, "Скласти сюжет заново з усіх джерел?\n\nПоточний сюжет (разом із вашими "
                                               "правками) збережеться як story_old.md, а агент складе новий на "
                                               "наступному кроці «Задум» чи «Дизайн».") != QMessageBox.Yes:
            return
        path.replace(path.with_name("story_old.md"))
        self._append_log("📖 Сюжет буде складено заново на наступному кроці агента (старий — design/story_old.md)")
        self.refresh_all()

    def _open_story(self):
        self.tabs.setCurrentWidget(self.code_view)
        self.code_view.open_file(self.orc.project.root / "design" / "story.md")

    def _iter_items(self):
        stack = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while stack:
            it = stack.pop(0)
            yield it
            stack.extend(it.child(i) for i in range(it.childCount()))

    def select_in_tree(self, data) -> None:
        for it in self._iter_items():
            if it.data(0, Qt.UserRole) == data:
                self.tree.setCurrentItem(it)
                return

    # ================================================================ інспектор
    def _tree_selected(self, item, *_):
        orc = self.orc
        if item is None:
            self.inspector.show_empty()
            return
        data = item.data(0, Qt.UserRole)
        kind = data[0]
        if kind == "passport" and orc.passport:
            p = orc.passport
            q_done, q_total = p.quick_progress()
            a_done, a_total = p.filled_total()
            self.inspector.show_item(
                "📋 Паспорт гри", "Усе, що агент знатиме про гру.",
                [("Обов'язкові", f"{q_done} з {q_total}"), ("Усього полів", f"{a_done} з {a_total}"),
                 ("Режим", "швидкий" if p.mode == "quick" else "детальний"),
                 ("Стан", "затверджено" if p.approved else "не затверджено"),
                 ("Бракує", ", ".join(p.missing_quick()) or "—")],
                [("Відкрити паспорт", self._open_passport, True)])
        elif kind == "source" and orc.sources:
            s = orc.sources.get(data[1])
            rows = [("Тип", KIND_LABEL[s.kind]), ("Стан", s.describe())]
            if s.location:
                rows.append(("Адреса", s.location))
            self.inspector.show_item(f"{SOURCE_ICON[s.kind]} {s.title}", "Джерело задуму", rows,
                                     [("Відкрити джерела", self._open_sources, True)])
        elif kind == "story":
            text = (orc.project.root / "design" / "story.md").read_text(encoding="utf-8")
            heads = [ln[3:].strip() for ln in text.splitlines() if ln.startswith("## ")]
            levels = text.split("## Рівні гри", 1)[-1].split("\n## ", 1)[0]
            n_lv = sum(1 for ln in levels.splitlines() if ln.strip()[:2].rstrip(".").isdigit())
            self.inspector.show_item("📖 Сюжет з книги", "Агент прочитав джерела й склав сюжет гри. Його можна правити.",
                                     [("Файл", "design/story.md"), ("Розділи", ", ".join(heads)),
                                      ("Рівнів", str(n_lv)), ("Розмір", f"{len(text)} символів")],
                                     [("Відкрити й редагувати", self._open_story, True),
                                      ("Скласти заново з джерел", self._redo_story, False)])
        elif kind == "rules":
            from ..core import rules as rules_mod
            body = rules_mod.text(orc.project.root)
            own = rules_mod.own_rules(body)
            from ..core import agent_settings
            gfx, ways = agent_settings.graphics(orc.project.root), agent_settings.work()
            self.inspector.show_item("📏 Правила агента", "Що агентові дозволено й ваші правила словами. "
                                     "Агент читає їх перед кожним запитом.",
                                     [("Ваших правил", str(len(own))),
                                      ("Графіка", f"дозволено {sum(gfx.values())} з {len(gfx)} прийомів"),
                                      ("Робота агента", ", ".join(agent_settings.WORK[k][0] for k, on in ways.items() if on) or "—"),
                                      ("Файл", rules_mod.RULES_FILE)],
                                     [("Відкрити правила", self._open_rules, True),
                                      ("Графіка: що дозволено", lambda: self.open_agent_settings("graphics"), False)])
        elif kind == "feedback":
            fb_all, fb_new = orc.feedback.all(), orc.feedback.new()
            s = orc.feedback.summary(fb_all)
            self.inspector.show_item("💬 Відгуки гравців", "Відгуки з гри у вкладці «Гра» та з файлів від друзів.",
                                     [("Усього", str(len(fb_all))), ("Нових", str(len(fb_new))),
                                      ("Середня оцінка", f"{s['avg']:g} з 5" if s["avg"] else "—")],
                                     [("Відкрити відгуки", self.open_feedback, True)])
        elif kind == "sources" and orc.sources:
            self.inspector.show_item("📚 Джерела задуму", "Книги, документи, посилання й нотатки.",
                                     [("Усього", str(len(orc.sources.sources))),
                                      ("Прочитано", str(len(orc.sources.ready())))],
                                     [("Додати або переглянути", self._open_sources, True)])
        elif kind == "stage":
            st = orc.corridor.stages[data[1]]
            needs = ", ".join(orc.connector(c).name for c in orc.stage_needs(st))
            self.inspector.show_item(f"{data[1] + 1}. {st.title}", st.goal,
                                     [("Стан", st.state.value), ("Перевірка", st.check), ("Потрібні роз'єми", needs)])
        elif kind in ("scene", "scene_item"):
            link = self.godot
            rows = [("Godot", link.state + (f" · {link.godot_version}" if link.godot_version else "")),
                    ("Об'єктів", str(len(link.scene.items)))]
            if kind == "scene_item":
                it = next((i for i in link.scene.items if i["id"] == data[1]), None)
                if it:
                    # не кожен об'єкт сцени — модель з файлу: примітиви, світло, точки появи мають лише тип
                    path = it.get("path")
                    if path:
                        try:
                            shown = str(Path(path).relative_to(orc.project.root))
                        except ValueError:
                            shown = str(path)
                        rows.append(("Файл", shown))
                    else:
                        rows.append(("Тип", str(it.get("kind") or it.get("shape") or it.get("cmd") or "об'єкт")))
                    if it.get("position") is not None:
                        rows.append(("Позиція", ", ".join(str(v) for v in it["position"])))
            self.inspector.show_item("🎬 Сцена" if kind == "scene" else f"🧊 {data[1]}", "Живе вікно Godot у вкладці «Сцена».",
                                     rows, [("Відкрити вкладку «Сцена»", lambda: self.tabs.setCurrentWidget(self.scene_tab), True)])
        elif kind == "corridor":
            run = orc.corridor
            self.inspector.show_item("🔄 Коридор-спіраль", "Гра будується розділами, як книжка: кожен розділ проходить "
                                     "Задум → Дизайн → Будівництво → Перевірка → Оцінка, з поверненнями назад.",
                                     [("Розділ", f"{run.version + 1} з {run.chapter_count} «{run.version_title}»"),
                                      ("Коло", str(run.lap)),
                                      ("Усього кіл", str(run.laps_total)), ("Агент", run.status),
                                      ("Спроби в малому циклі", f"{run.attempts} з 3"),
                                      ("Токени", f"{run.tokens_in + run.tokens_out:,}".replace(",", " "))],
                                     [("▶  Старт агента", self._start, True)])
        elif kind == "connector":
            c = orc.connector(data[1])
            r = c.check()
            rows = [("Вид", c.kind.value), ("Стан", f"{r.status.value} — {r.message}"),
                    ("Уміє", ", ".join(c.capabilities))]
            for st in c.settings:
                v = c.value(st.key)
                rows.append((st.label, "••••••" if st.secret and v else (v or "—")))
            actions = [("Налаштувати", lambda: self._edit_connector_id(c.id), True)]
            if hasattr(c, "search"):
                actions.append(("Бібліотека…", lambda: self.open_library(c.id), False))
            self.inspector.show_item(f"{c.icon} {c.name}", c.description, rows, actions)
        elif kind == "connectors":
            self.inspector.show_item("🔌 Роз'єми", "Інструменти, підключені до станції.",
                                     [(c.name, c.check().status.value) for c in orc.active_connectors()],
                                     [("Каталог роз'ємів", self.open_catalog, True), ("Перевірити всі", self._check_all, False)])
        else:
            self.inspector.show_empty()

    def _tree_activated(self, item, _col):
        data = item.data(0, Qt.UserRole)
        if data[0] == "passport":
            self._open_passport()
        elif data[0] in ("sources", "source"):
            self._open_sources()
        elif data[0] == "connector":
            self._edit_connector_id(data[1])
        elif data[0] == "connectors":
            self.open_catalog()
        elif data[0] == "rules":
            self._open_rules()
        elif data[0] == "story":
            self._open_story()
        elif data[0] == "feedback":
            self.open_feedback()
        elif data[0] in ("scene", "scene_item"):
            self.tabs.setCurrentWidget(self.scene_tab)

    # ================================================================ тема, код, помилки
    def set_theme(self, mode: str) -> None:
        theme.apply(QApplication.instance(), mode)
        QSettings("haviton", "Haviton").setValue("theme", mode)
        self.code_view.retheme()
        self.chat.rebuild()
        for w in (self.scene_view, self.game_view, self.overview.stepper):
            w.update()
        self.refresh_all()

    def open_catalog(self):
        CatalogDialog(self.orc, self._edit_connector_id, self.open_library, self).exec()
        self.orc.save_settings()
        self.refresh_all()

    def open_library(self, cid: str = "polyhaven"):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        sources = ("polyhaven", "ambientcg", "openverse", "polypizza", "sketchfab", "freesound", "meshy", "tripo", "elevenlabs", "openai_images", "stability", "blender")
        if not any(self.orc.connector(c) and self.orc.connector(c).enabled for c in sources):
            QMessageBox.information(self, APP_NAME, "Підключіть у каталозі роз'ємів бібліотеку (Poly Haven, Freesound) "
                                                    "або генератор (Meshy, Tripo, ElevenLabs, OpenAI Images, Stability).")
            self.open_catalog()
            return
        LibraryDialog(self.orc, cid, log=self._append_log, parent=self).exec()
        self.refresh_all()

    def save_version(self):
        report = self.orc.save_version()
        self.statusBar().showMessage(report, 6000)
        self._push_in_background(report)
        self.refresh_all()

    def _push_in_background(self, report: str) -> None:
        """Надсилання на GitHub може тривати хвилини — робимо його у фоні, вікно не завмирає."""
        if not report.startswith("Версію збережено") or not self.orc.wants_push():
            return
        self._append_log("⇡ Надсилаю версію на GitHub…")

        def done(res, err):
            self._append_log("⇡ " + (f"GitHub: {err}" if err else res))
        run_bg(self.orc.push_version, done)

    def _busy_reason(self) -> str:
        if self.agent.busy:
            return "агент працює над кроком"
        if self.builder.busy:
            return "збирається гра"
        if self.unity.busy:
            return "гра переноситься в Unity"
        return ""

    def open_versions(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру.")
            return
        busy = self._busy_reason()
        if busy:
            QMessageBox.information(self, APP_NAME, f"Зараз {busy}. Дочекайтеся кінця кроку (або натисніть ❚❚).")
            return
        dlg = VersionsDialog(self.orc, self)
        dlg.exec()
        if dlg.restored.startswith("Гру повернуто"):
            self._append_log("↶ " + dlg.restored)
            self._open_project(self.orc.project.root.name)

    def _current_file(self):
        cv = self.code_view
        if not cv.path:
            return None
        name = cv.path.relative_to(cv.root) if cv.root and cv.root in cv.path.parents else cv.path.name
        return str(name), cv.editor.toPlainText()

    def show_issues(self) -> None:
        self.dock_console.show()
        self.console.setCurrentWidget(self.issues_view)

    def open_code_location(self, file: str, line: int) -> None:
        if not self.orc.project:
            return
        same = {i.line for i in self.orc.collect_issues() if i.file == file and i.line and i.level == ERROR}
        self.tabs.setCurrentWidget(self.code_view)
        self.code_view.open_file(self.orc.project.root / file, line, same)

    # ================================================================ живий стан агента
    def _live_text(self) -> str:
        import time as _time
        if not self.agent.busy:
            return ""
        live = getattr(self.agent.agent, "live", None) or {}
        sec = int(_time.monotonic() - float(live.get("started") or _time.monotonic()))
        tok = ""
        if live.get("tin") or live.get("tout"):
            tok = f" · ↑{live['tin']:,} ↓{live['tout']:,} токенів".replace(",", " ")
        what = live.get("what") or "працює"
        return f"◆ Агент думає… {sec // 60}:{sec % 60:02d} · {what}{tok}"

    def _live_html(self) -> str:
        t = self._live_text()
        return f"<br><span style='color:{theme.C['accent']}'><b>{t}</b></span>" if t else ""

    def _paint_conn_dots(self):
        """Живі сині кружечки: роз'єм, що працює просто зараз, світиться 🔵 (решта — свій статус)."""
        items = getattr(self, "_conn_items", None)
        if not items or not self.orc.project:
            return
        busy = self.orc.busy_connectors()
        for cid, (it, name, mark) in items.items():
            try:
                it.setText(0, f"{'🔵' if cid in busy else mark}  {name}")
            except RuntimeError:               # пункт перемальовано заново — оновиться наступного разу
                return

    def _tick_live(self):
        if not self.agent.busy:
            if getattr(self, "_live_was", False):
                self._live_was = False
                self.refresh_all()
            self._paint_conn_dots()            # фінальний «післясвіт» після завершення
            return
        self._live_was = True
        self._godot_for_stage()
        self._paint_conn_dots()                # поки агент працює — оновлюємо сині індикатори щосекунди
        t = self._live_text()
        self.stage_label.setText(t)
        run = self.orc.corridor
        stage = run.current()
        color = theme.C["accent"]
        self.overview.agent_status.setText(
            f"<span style='color:{color}'>●</span> Агент: <b>{run.status}</b>"
            + (f" · етап «{stage.title}»" if stage else "")
            + (f" · спроба {run.attempts + 1} з 3" if run.attempts else "") + self._live_html())
        if not run.events:
            self.overview.events.setText(self._no_events_html())

    def _resume(self):
        self._resume_dismissed = False
        self._start()

    def _keep_paused(self):
        self._resume_dismissed = True
        self.refresh_all()

    # ================================================================ автоматичні оновлення
    @staticmethod
    def _auto_on(key: str, default: bool = True) -> bool:
        from ..core import config
        return bool(config.load().get(key, default))

    @staticmethod
    def _set_auto(key: str, on: bool) -> None:
        from ..core import config
        data = config.load()
        data[key] = bool(on)
        config.save(data)

    def _auto_updates(self):
        if self._auto_on("auto_update"):
            self._check_update(manual=False)
        if self._auto_on("auto_sources"):
            self._refresh_sources(manual=False)
        if self._auto_on("auto_indexes"):
            self._weekly_indexes()

    def _weekly_indexes(self):
        """Покажчики роз'ємів — раз на тиждень, тихо у фоні (лише ті, що не оновлювались 7 днів)."""
        if getattr(self, "_idx_running", False):
            return
        from ..core import asset_index
        self._idx_running = True
        self._closing = False
        conns = [c for c in self.orc.connectors if c.id in asset_index.LIB_KINDS]

        def done(res, err):
            self._idx_running = False
            if res:
                self._append_log("🗂 Покажчики роз'ємів оновлено: " + "; ".join(res))
        run_bg(lambda: asset_index.weekly(conns, stop=lambda: getattr(self, "_closing", False)), done)

    def _refresh_sources(self, manual: bool = False):
        if not self.orc.project or not self.orc.sources:
            if manual:
                QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру — джерела в кожної гри свої.")
            return
        if self.agent.busy and not manual:
            return                     # агент саме читає джерела — оновимо наступного разу

        def done(res, err):
            if err:
                self._append_log(f"📚 Оновлення джерел: {err}")
            elif res:
                self._append_log("📚 Оновлено джерела: " + ", ".join(res))
            elif manual:
                self._append_log("📚 Джерела без змін")
            self.refresh_all()
        run_bg(self.orc.refresh_sources, done)

    def _set_update_token(self):
        from PySide6.QtWidgets import QInputDialog, QLineEdit
        from ..core import config
        data = config.load()
        text, ok = QInputDialog.getText(
            self, APP_NAME, "Ключ GitHub лише для читання (fine-grained token: доступ до сховища Haviton_Project, "
            "дозвіл Contents — Read-only).\nПотрібен, поки сховище приватне. Порожньо — прибрати ключ.",
            QLineEdit.Password, "")
        if not ok:
            return
        from ..core import secrets
        tok = text.strip()
        secrets.put("update_token", tok)
        data["update_token"] = secrets.MARK if tok and secrets.get("update_token") == tok else tok
        config.save(data)
        self._append_log("🔑 Ключ доступу до оновлень " + ("збережено" if text.strip() else "прибрано"))
        if text.strip():
            self._check_update(manual=True)

    def _check_update(self, manual: bool = False):
        from .. import BUILD
        from ..core import config, updater
        from ..core import secrets
        tok = str(config.load().get("update_token", "") or "")
        updater.TOKEN = secrets.get("update_token") if tok == secrets.MARK else tok
        if not BUILD:
            if manual:
                QMessageBox.information(self, APP_NAME, "Це запуск із вихідного коду — оновлення приходять лише "
                                                        "у встановлену програму (HavitonSetup.exe).")
            return
        if self._update_ready:
            self._offer_install()
            return
        if getattr(self, "_update_busy", False):   # уже перевіряю/качаю — не запускати другу перевірку
            if manual:
                QMessageBox.information(self, APP_NAME, "Перевірка оновлення вже триває…")
            return
        self._update_busy = True

        def found(upd, err):
            if err:
                self._update_busy = False
                if manual:
                    QMessageBox.information(self, APP_NAME, f"Не вдалося перевірити оновлення: {err}")
                return
            if not updater.newer(upd, BUILD):
                self._update_busy = False
                if manual:
                    QMessageBox.information(self, APP_NAME, f"У вас найновіша збірка ({BUILD}).")
                return
            self.statusBar().showMessage(f"⇣ Завантажую оновлення Haviton: збірка {upd.build}…")
            self._append_log(f"⇣ Знайдено нову збірку Haviton {upd.build} — завантажую у фоні")
            run_bg(lambda: updater.download(upd), lambda path, e: self._downloaded(upd, path, e, manual))
        run_bg(updater.latest, found)

    def _downloaded(self, upd, path, err, manual):
        self._update_busy = False
        if err:
            self._append_log(f"⇣ Оновлення не завантажилося: {err}")
            if manual:
                QMessageBox.information(self, APP_NAME, f"Оновлення не завантажилося: {err}")
            return
        self._update_ready = (upd, path)
        self.statusBar().showMessage(f"✓ Оновлення Haviton (збірка {upd.build}) готове — встановиться під час закриття",
                                     15000)
        self._append_log(f"✓ Оновлення до збірки {upd.build} завантажено")
        self._offer_install()

    def _offer_install(self):
        upd, path = self._update_ready
        box = QMessageBox(QMessageBox.Information, APP_NAME,
                          f"Готове оновлення Haviton: збірка {upd.build}.\n\nВстановити зараз? Haviton закриється, "
                          "оновиться й відкриється знову (стан гри збережено).\n"
                          "«Пізніше» — оновлення встановиться, коли ви закриєте програму.", parent=self)
        now = box.addButton("Встановити зараз", QMessageBox.AcceptRole)
        box.addButton("Пізніше", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is now:
            busy = self._busy_reason()
            if busy:
                QMessageBox.information(self, APP_NAME, f"Зараз {busy}. Оновлення встановиться, коли закриєте Haviton.")
                return
            self.close()

    def _install_pending_update(self):
        if not self._update_ready:
            return
        from ..core import updater
        try:
            updater.install(self._update_ready[1])
        except Exception as exc:  # noqa: BLE001
            self._append_log(f"Оновлення не запустилося: {exc}")

    def _show_recovery_notes(self):
        from ..core import config
        if not config.RECOVERY_NOTES:
            return
        for note in config.RECOVERY_NOTES:
            self._append_log("⚠ " + note)
        if not getattr(self, "_quiet", False):
            QMessageBox.warning(self, APP_NAME, "\n\n".join(config.RECOVERY_NOTES) +
                                "\n\nПеревірте ключі й налаштування в каталозі роз'ємів.")

    # ================================================================ дії
    def _append_log(self, text: str) -> None:
        self.log_view.appendPlainText(text)

    def _new_project(self):
        from .new_game_dialog import NewGameDialog
        busy = self._busy_reason()
        if busy:
            QMessageBox.information(self, APP_NAME, f"Зараз {busy} — нову гру можна створити після цього.")
            return
        dlg = NewGameDialog(self.orc, self, self._edit_connector_id)
        if not dlg.exec() or not dlg.name.text().strip():
            return
        self._new_engine = dlg.engine()
        try:
            self._open_project(dlg.name.text().strip())
        finally:
            self._new_engine = ""

    # ---------------------------------------------------------------- рушій гри: Godot або Unity
    def set_engine(self, engine: str) -> None:
        """Людина вибрала рушій у меню. Самі рівні не змінюються: вхідні дані в обох тунелів спільні."""
        p = self.orc.project
        if not p or p.engine == engine:
            self.refresh_all()
            return
        unity = self.orc.connector("unity")
        if engine == "unity" and unity.check().status != Status.READY:
            QMessageBox.information(self, APP_NAME, f"Спершу підключіть роз'єм «{unity.name}»: {unity.check().message}.")
            self._edit_connector_id("unity")
            if unity.check().status != Status.READY:
                self.refresh_all()
                return
        p.set_engine(engine)
        self._after_engine()
        self.refresh_all()

    def _after_engine(self) -> None:
        engine = self.orc.project.engine
        if engine == "unity" and not self.orc.connector("unity").enabled:
            self.orc.connector("unity").set_enabled(True)
            self.orc.save_settings()
        if self.orc.passport is not None and self.orc.passport.values.get("engine"):
            self.orc.save_passport(self.orc.passport)
        from ..core.workspace import ENGINES
        text = f"Рушій гри: {ENGINES[engine]}"
        self._append_log(("◧ " if engine == "unity" else "🎮 ") + text)
        self.statusBar().showMessage(text, 6000)

    def open_unity(self) -> None:
        """Готує проєкт Unity з гри й відкриває його. Наявні проєкти (з ручними правками) не чіпає."""
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        busy = self._busy_reason()
        if busy:
            QMessageBox.information(self, APP_NAME, f"Зараз {busy}. Відкрити в Unity можна після цього.")
            return
        unity = self.orc.connector("unity")
        r = unity.check()
        if r.status != Status.READY:
            QMessageBox.information(self, APP_NAME, f"Роз'єм «{unity.name}»: {r.message}.")
            self._edit_connector_id("unity")
            if unity.check().status != Status.READY:
                return
        from ..bridge import unity_project
        old = unity_project.projects(self.orc.project.root)
        if old:
            box = QMessageBox(QMessageBox.Question, APP_NAME, "Проєкт Unity цієї гри вже є:\n" + str(old[0])
                              + "\n\nВідкрити його чи зробити новий з теперішньої гри? Старий лишиться на місці.", parent=self)
            b_open = box.addButton("Відкрити цей", QMessageBox.AcceptRole)
            b_new = box.addButton("Зробити новий", QMessageBox.ActionRole)
            box.addButton("Скасувати", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is b_open:
                self._launch_unity(str(old[0]))
                return
            if box.clickedButton() is not b_new:
                return
        self._append_log("◧ Готую проєкт Unity: світ гри переноситься у форми, які читає Unity…")
        self.statusBar().showMessage("◧ Готую проєкт Unity…")
        if self.unity.start():
            self.refresh_all()

    def _unity_done(self, res: dict) -> None:
        self.orc.corridor.log("ok" if res.get("ok") else "fail", "◧ " + res.get("report", ""))
        self.statusBar().showMessage(res.get("report", ""), 12000)
        if res.get("ok"):
            self._launch_unity(res["folder"])
        else:
            QMessageBox.warning(self, APP_NAME, res.get("report", ""))
        self.refresh_all()

    def _launch_unity(self, folder: str) -> None:
        try:
            self.orc.connector("unity").launch(folder)
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, f"Не вдалося запустити Unity: {exc}\n\nПроєкт тут:\n{folder}")
            return
        self._append_log(f"◧ Відкриваю в Unity: {folder}")
        QMessageBox.information(self, APP_NAME, "Unity відкривається. Перше відкриття триває кілька хвилин, потрібен інтернет.\n\n"
                                "Рівні складуться самі. Тоді натисніть Play. Меню «Haviton» у Unity: скласти рівні наново, "
                                "зібрати гру (.exe).\n\nПапка проєкту:\n" + folder)

    def open_demo(self):
        """Готова маленька гра з усіма новинками — перевірити без генерації й витрат."""
        busy = self._busy_reason()
        if busy:
            self.statusBar().showMessage(busy, 6000)
            return
        from ..core import demo
        self.game_link.stop()
        self.orc.open_project(demo.NAME)
        demo.write(self.orc.project.root / "godot")
        self.refresh_all()
        self.tabs.setCurrentWidget(self.game_tab)
        self.game_link.start(hidden=False)

    def delete_games(self):
        from .delete_dialog import DeleteGameDialog
        current = self.orc.project.root.name if self.orc.project else ""
        dlg = DeleteGameDialog(self.orc.connector("storage").value("folder"), self, current,
                               self._release_game, self._append_log)
        dlg.exec()
        self.refresh_all()

    def _release_game(self, name: str) -> bool:
        """Перед видаленням відкритої гри: агент не зайнятий, Godot і гра зупинені, проєкт закрито."""
        if not self.orc.project or self.orc.project.root.name != name:
            return True
        busy = self._busy_reason()
        if busy:
            QMessageBox.information(self, APP_NAME, f"Зараз {busy} — відкриту гру видалити можна після цього.")
            return False
        self.godot.stop()
        self.game_link.stop()
        self.orc.close_project()
        self.refresh_all()
        return True

    def _revive_godot(self):
        self._append_log(f"Godot: {self.godot.state} — запускаю ще раз")
        self.dock_console.show()
        self.console.setCurrentWidget(self.godot_log)       # причина, якщо знову не піде, — тут
        self.godot.revive()

    def _godot_for_stage(self):
        """Агент дійшов до етапу, де потрібен Godot, а зв'язок обірвався, — піднімаємо раз на етап."""
        stage = self.orc.corridor.current()
        key = (self.orc.corridor.version, self.orc.corridor.lap, stage.id if stage else "")
        if not self.agent.busy or not stage or "godot" not in self.orc.stage_needs(stage) or getattr(self, "_godot_tried", None) == key:
            return
        self._godot_tried = key
        if self.godot.state.startswith("помилка"):
            self._append_log(f"Godot: {self.godot.state} — запускаю ще раз для етапу «{stage.title}»")
            self.godot.revive()

    def _project_chosen(self, index: int):
        if index >= 0:
            self._open_project(self.project_combo.itemData(index) or self.project_combo.itemText(index))

    def _open_project(self, name: str):
        busy = self._busy_reason()
        if busy:
            QMessageBox.information(self, APP_NAME, f"Зараз {busy} — перемкнути гру можна після цього. "
                                                    "Натисніть ❚❚, щоб агент зупинився після поточного кроку.")
            self.refresh_all()
            return
        try:
            self.orc.open_project(name)
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, f"Не вдалося створити папку гри:\n{exc}")
            return
        if getattr(self, "_new_engine", "") == "unity" and self.orc.project.engine != "unity":
            self.orc.project.set_engine("unity")
            self._after_engine()
        if self.godot.state != "зупинено":
            self.godot.stop()
        if self.game_link.state != "зупинено":
            self.game_link.stop()
        self.refresh_all()
        if self.orc.connector("godot").check().status == Status.READY:      # у грі на Unity це лише помічник: жива сцена
            self.godot.start()      # Godot стартує разом з грою — живий зв'язок одразу
        from ..core import idea_source
        if idea_source.needed(self.orc) or (not self.orc.passport.approved and not self.orc.passport.values.get("idea")):
            self._open_passport()                 # спершу джерело задуму, потім паспорт

    def _edit_connector_id(self, cid: str):
        connector = self.orc.connector(cid)
        if ConnectorDialog(connector, self).exec():
            self.orc.save_settings()
            self._append_log(f"Роз'єм «{connector.name}» збережено: {connector.check().message}")
            self.refresh_all()
            self.refresh_readiness()

    def _check_all(self):
        self.orc.check_all()
        self.console.setCurrentWidget(self.log_view)
        self.refresh_all()

    def _open_passport(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        from ..core import idea_source
        step = idea_source.needed(self.orc)
        if step and not self._source_gate():
            self._append_log("Паспорт відкриється після джерела задуму: додайте текст або напишіть його самі (Ctrl+D)")
            self.refresh_all()
            return
        st = idea_source.state(self.orc.project.root) if not self.orc.passport.approved else {}
        PassportDialog(self.orc.passport, self.orc.auto_values(), self.orc.save_passport, self,
                       source_titles=self.orc.sources.titles(), from_source=st.get("moved"), note=st.get("note", "") if step else "", step=step).exec()
        from ..core import agent_settings
        if self.orc.passport.approved and self.orc.corridor.status == WAITING:
            if self._settings_step():
                self._after_passport()
        elif agent_settings.needed(self.orc) and not os.environ.get("HAVITON_NO_GATES"):
            self._start()                             # нова гра: крок 3 «Налаштування агента», а за ним старт
        self.refresh_all()

    def open_agent_settings(self, tab="graphics", step: bool = False) -> bool:
        """⚙ Що агентові дозволено: графіка, спосіб роботи, ваші правила. step — крок 3 нової гри."""
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру — налаштування агента в кожної гри свої.")
            return False
        from .agent_settings_dialog import AgentSettingsDialog
        dlg = AgentSettingsDialog(self.orc, self, self._append_log, step, tab if isinstance(tab, str) else "graphics",
                                  self._show_level_again, self._open_rules_file)
        ok = bool(dlg.exec())
        for a, key, d in ((self.act_stop_stages, "stop_at_stages", True), (self.act_model_libs, "use_model_libs", False), (self.act_lookup, "web_lookup", True)):
            a.setChecked(self._auto_on(key, d))             # меню «Станція» показує те саме
        self.refresh_all()                                  # лічильник правил у дереві, картка й інспектор
        return ok

    def _rules_count(self) -> int:
        from ..core import rules as rules_mod
        return len(rules_mod.own_rules(rules_mod.text(self.orc.project.root)))

    def _open_rules_file(self):
        from ..core import rules as rules_mod
        self.tabs.setCurrentWidget(self.code_view)
        self.code_view.open_file(rules_mod.ensure(self.orc.project.root))

    def _settings_step(self) -> bool:
        """Крок 3 нової гри. True — можна стартувати."""
        from ..core import agent_settings
        if os.environ.get("HAVITON_NO_GATES") or not agent_settings.needed(self.orc):
            return True
        if self.open_agent_settings(step=True):
            return True
        self._append_log("Агент чекає: перегляньте «Налаштування агента» і натисніть «Зберегти й почати» (F5)")
        return False

    def open_palette(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        from .palette_dialog import PaletteDialog
        PaletteDialog(self.orc, self, self._append_log, self._show_level_again).exec()

    def _show_level_again(self):
        """Показати перший рівень у «Сцені» ще раз — після змін у файлі рівня."""
        from ..bridge.level_view import load_levels, view_commands
        gd = self.orc.project.root / "godot"
        levels = load_levels(gd)
        link = getattr(self.orc, "godot_link", None)
        if levels and link:
            link.apply_level(view_commands(levels[0], gd))

    def _source_gate(self) -> bool:
        """Крок 1: джерело задуму. True — тексту досить, відоме перенесено в паспорт, можна відкривати паспорт."""
        from ..core import idea_source
        from ..core.ai_client import ask
        from .bg import run_bg
        orc, root = self.orc, self.orc.project.root
        ai = orc.connector("ai_model")
        prov, model, key = ai.value("provider"), ai.value("model"), ai.value("api_key")
        ready = ai.check().status == Status.READY

        def send(text):
            r = ask(prov, model, key, "Ти — агент станції Haviton. Пиши українською. Відповідай лише JSON.",
                    [{"role": "user", "content": text}], max_tokens=6000, timeout=300)
            return r.ok, r.text

        def on_next(finish):
            values = dict(orc.passport.values)

            def done(res, err):
                if not dlg._alive or not orc.project or orc.project.root != root:
                    return                                   # людина закрила вікно — нічого не чіпаємо
                moved, note = res if res else (idea_source.basics(orc.sources, values), f"Не вдалося прочитати джерело: {err}")
                moved = {k: v for k, v in moved.items() if not orc.passport.values.get(k, "").strip()}
                orc.passport.values.update(moved)
                orc.save_passport(orc.passport)
                old = idea_source.state(root).get("moved") or {}
                idea_source.save_state(root, confirmed=not note or note.startswith("❓"), moved={**old, **moved}, note=note)
                self._append_log(f"📖 З джерела задуму в паспорт перенесено: {', '.join(idea_source.labels(moved)) or 'нічого'}" + (f". {note}" if note else ""))
                finish()

            run_bg(lambda: idea_source.fill(orc.project.name, values, orc.sources, send if ready else None), done)

        dlg = SourcesDialog(orc.sources, log=self._append_log, parent=self, gate=True, on_next=on_next)
        return bool(dlg.exec())

    def _open_sources(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        from ..core import idea_source
        if idea_source.needed(self.orc):              # нова гра: джерело, а за ним одразу паспорт
            self._open_passport()
            return
        SourcesDialog(self.orc.sources, log=self._append_log, parent=self).exec()
        self.refresh_all()

    # ================================================================ готовність до роботи (🟢/🟡/🔴)
    def _readiness_dialog(self, report=None, gate=False):
        from .readiness_dialog import ReadinessDialog
        return ReadinessDialog(self.orc, report, open_connector=self._edit_connector_id,
                               open_catalog=self.open_catalog, gate=gate, parent=self)

    def _show_ready_chip(self, rep):
        from ..core import readiness
        from .readiness_dialog import COLORS
        self._readiness = rep
        word = {readiness.GREEN: "Готово", readiness.YELLOW: "Можна покращити",
                readiness.RED: "Не готово"}[rep.level]
        self.ready_button.setText(f"● {word}")
        self.ready_button.setStyleSheet(f"color: {COLORS[rep.level]}; font-weight: 600;")

    def refresh_readiness(self, then=None):
        from ..core import readiness

        def done(rep, err):
            if rep is not None:
                self._show_ready_chip(rep)
                self._append_log(rep.text())
            if then:
                then(rep)
        run_bg(lambda: readiness.assess(self.orc), done)

    def _startup_readiness(self):
        from .readiness_dialog import startup_wanted

        def show(rep):
            if rep is not None and startup_wanted(rep.level):
                d = self._readiness_dialog(rep)
                d.setModal(False)
                d.finished.connect(lambda *_: d.report and self._show_ready_chip(d.report))
                d.show()                 # не блокує станцію
                self._ready_dialog = d
        self.refresh_readiness(show)

    def open_readiness(self):
        d = self._readiness_dialog(self._readiness)
        d.exec()
        if d.report:
            self._show_ready_chip(d.report)

    def _start(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        from ..core import idea_source, readiness
        if idea_source.needed(self.orc) and not getattr(self, "_quiet", False):
            self._open_passport()                     # без джерела задуму агентові нема з чого починати
            return
        if not getattr(self, "_quiet", False) and not self._settings_step():
            return
        rep = readiness.assess(self.orc)
        self._show_ready_chip(rep)
        if rep.level == readiness.RED and not getattr(self, "_quiet", False):
            d = self._readiness_dialog(rep, gate=True)
            if not d.exec():
                self._append_log("Старт скасовано: роз'єми не відповідають вимогам (див. «Готовність до роботи»)")
                return
            self._append_log("⚠ Агента запущено попри червоні вимоги — гра може не вдатися")
        if not getattr(self, "_quiet", False) and not self._confirm_paid_cost():
            self._append_log("Старт скасовано.")
            return
        self.console.setCurrentWidget(self.agent_log)
        self.agent.start()

    def _confirm_paid_cost(self) -> bool:
        """Перед дорогою дією з платним ключем API — попередження про орієнтовну вартість і підтвердження.
        Підписка Claude й безкоштовні джерела попередження не потребують."""
        try:
            ai = self.orc.connector("ai_model")
            prov = str(ai.value("provider") or "")
        except Exception:  # noqa: BLE001
            return True
        if not ai.value("api_key") or prov.startswith(("Claude (моя", "Тест")):
            return True                        # підписка чи тест — ліміт, не прямі гроші
        ans = QMessageBox.question(
            self, "Платний ключ API",
            f"Побудова гри піде через платний ключ «{prov}». Кожен розділ — це багато запитів до ШІ, "
            "тож з ключа спишуться реальні кошти (орієнтовно від кількох до десятків доларів за гру, "
            "залежно від розміру).\n\nПорада: поставте межу бюджету в роз'ємі «ШІ-модель», а для проби — "
            "«Масштаб: 1 рівень» у паспорті.\n\nПродовжити побудову?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return ans == QMessageBox.Yes

    # ================================================================ агент: панель і рішення людини
    def _fill_agent_panel(self, has_project: bool):
        ov = self.overview
        run = self.orc.corridor
        if not has_project:
            ov.agent_status.setText("Відкрийте гру, щоб запустити агента.")
            ov.events.setText("")
            ov.decision.hide()
            return
        color = {RUNNING: theme.C["accent"], WAITING: theme.WARN, STUCK: theme.ERR, DONE: theme.OK}.get(run.status, theme.C["muted"])
        stage = run.current()
        ov.agent_status.setText(f"<span style='color:{color}'>●</span> Агент: <b>{run.status}</b>"
                                + (f" · етап «{stage.title}»" if stage else "")
                                + (f" · спроба {run.attempts + 1} з 3" if run.attempts else "")
                                + self._live_html())
        icons = {"ok": "✓", "fail": "×", "back": "↺", "human": "👤", "ai": "◆", "info": "·", "scope": "⚠", "warn": "⚠"}
        cols = {"ok": theme.OK, "fail": theme.ERR, "back": theme.WARN, "human": theme.BLUE, "scope": theme.WARN, "warn": theme.WARN}
        lines = []
        for e in run.events[-7:]:
            col = cols.get(e.kind, theme.C["muted"])
            text = e.text.replace("<", "&lt;").split("\n")[0]
            lines.append(f"<span style='color:{col}'>{icons.get(e.kind, '·')}</span> "
                         f"<span style='color:{theme.C['muted']}'>р{e.version + 1}·к{e.lap}·{e.stage}</span> {text}")
        ov.events.setText("<br>".join(lines) or self._no_events_html())
        ov.decision.show_for(run, len(self.orc.feedback.new()) if self.orc.project else 0,
                             resume=not self.agent.busy and not self._resume_dismissed)
        self._maybe_design_gate(run)

    def _no_events_html(self) -> str:
        """Подій ще нема: або агент саме робить перший крок, або на нього ще не натискали «Старт»."""
        stage = self.orc.corridor.current()
        text = (f"Агент почав етап «{stage.title}». Перший результат з'явиться тут, щойно крок завершиться." if self.agent.busy and stage
                else "Натисніть «▶ Старт» — агент почне з «Задуму».")
        return f"<span style='color:gray'>{text}</span>"

    def _maybe_design_gate(self, run):
        """Чотири зупинки спливають самі (якщо увімкнено): Характеристика → Сценарій → Персонажі → Карта."""
        if os.environ.get("HAVITON_NO_GATES"):      # перевірка вікон без людини: спливаюче вікно ніхто не закриє
            return
        from ..core import bible, stage_gate
        root = getattr(run, "root", None)
        kind = ""
        if root and not self.agent.busy and self._auto_on("stop_at_stages"):
            if bible.is_pending(root):
                kind = "bible"
            elif bible.scenario_pending(root):
                kind = "scenario"
            else:
                kind = stage_gate.pending_kind(root)      # "characters" | "map" | ""
        if not kind:
            self._stage_gate_shown = ""                   # зупинок нема — дозволити наступне авто-відкриття
            return
        if getattr(self, "_stage_gate_shown", "") == kind:
            return
        self._stage_gate_shown = kind                     # спливаємо лише раз на цю зупинку
        opener = {"bible": self.open_bible, "scenario": self.open_scenario,
                  "characters": self.open_characters, "map": self.open_map}[kind]
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, opener)

    def approve_passport_and_continue(self):
        p = self.orc.passport
        from ..core import idea_source
        if not p.quick_complete() or idea_source.needed(self.orc):
            self._open_passport()
            return
        p.approve()
        self.orc.save_passport(p)
        if self._settings_step():
            self._after_passport()
        self.refresh_all()

    def _after_passport(self):
        if self.orc.on_passport_approved():
            self.agent_log.appendPlainText("👤 Паспорт затверджено — агент продовжує")
            self.agent.start()
        self.refresh_all()

    def accept_version(self):
        run = self.orc.corridor
        if self.orc.connector("git").enabled:
            try:
                report = self.orc.save_version(f"Прийнято розділ {run.version + 1} «{run.version_title}» · коло {run.lap}")
            except Exception as exc:  # noqa: BLE001 — збереження в Git не повинно зупиняти роботу
                report = f"Не вдалося зберегти версію в Git: {exc}"
            self.agent_log.appendPlainText(f"💾 {report}")
        if self.orc.connector("git").enabled:
            self._push_in_background(report)
        has_next = run.accept_version()
        self.agent_log.appendPlainText(f"👤 Розділ прийнято{f' — починаємо розділ {run.version + 1} «{run.version_title}»' if has_next else ' — гру завершено!'}")
        if has_next:
            self.agent.start()
        self.refresh_all()

    def send_back(self, feedback: str, from_idea: bool):
        run = self.orc.corridor
        if from_idea and self.orc.passport:
            self.orc.passport.unapprove()
            self.orc.save_passport(self.orc.passport)
        run.new_lap(feedback, "idea" if from_idea else "design")
        if self._pending_feedback:                 # ці відгуки вже враховано в побажаннях
            self.orc.feedback.mark_used(self._pending_feedback)
            self._pending_feedback = []
        self.agent_log.appendPlainText(f"👤 Повернуто на доопрацювання: {feedback}")
        self.agent.start()
        self.refresh_all()

    def _open_rules(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру — правила агента в кожної гри свої.")
            return
        self.open_agent_settings("rules")

    def translate_game(self):
        """Тексти рівнів → англійська (поля *_en); мову гравець вибирає в налаштуваннях гри."""
        from ..core import ai_client, localize
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        ai = self.orc.connector("ai_model")
        if ai.check().status != Status.READY:
            QMessageBox.information(self, APP_NAME, "Підключіть ШІ-модель (мозок) — вона й перекладатиме.")
            return
        root = self.orc.project.root
        n = localize.pending(root)
        if n == 0:
            QMessageBox.information(self, APP_NAME, "Перекладати нічого: тексти гри вже англійською або рівнів ще немає.")
            return
        values = (ai.value("provider"), ai.value("model"), ai.value("api_key"))

        def ask_fn(system, prompt):
            r = ai_client.ask(*values, system, [{"role": "user", "content": prompt}], max_tokens=8000, timeout=600)
            return r.ok, r.text

        self._append_log(f"🌐 Перекладаю гру англійською: {n} текстів…")
        self.statusBar().showMessage("🌐 Перекладаю гру англійською…")

        def done(res, err):
            report = f"Переклад не вдався: {err}" if err else res[1]
            self._append_log("🌐 " + report)
            self.orc.corridor.log("ok" if not err and res[0] else "info", "🌐 " + report)
            self.statusBar().showMessage(report, 10000)
            QMessageBox.information(self, APP_NAME, report + "\n\nУ грі: Налаштування → «Мова: English». "
                                    "Після нового кола агента запустіть переклад ще раз — він доперекладе нове.")
            self.refresh_all()

        run_bg(lambda: localize.translate(root, ask_fn), done)

    def voice_game(self):
        """Репліки персонажів і сценки → голоси ElevenLabs (mp3 у грі)."""
        from ..core import voice
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        el = self.orc.connector("elevenlabs")
        key = el.value("api_key")
        if not key:
            QMessageBox.information(self, APP_NAME, "Підключіть ElevenLabs: «Роз'єми» → ElevenLabs → вставте ключ API "
                                    "(elevenlabs.io → профіль → API keys). Є безкоштовний план із невеликим лімітом.")
            return
        lang_label, ok = QInputDialog.getItem(self, APP_NAME, "Якою мовою озвучити?", ["Українська", "English"], 0, False)
        if not ok:
            return
        lang = "en" if lang_label == "English" else "uk"
        root = self.orc.project.root
        n = voice.count_lines(root, lang)
        if n == 0:
            QMessageBox.information(self, APP_NAME, "Немає реплік чи сценок для озвучення"
                                    + (" англійською — спершу «Перекласти гру англійською»." if lang == "en" else "."))
            return
        if QMessageBox.question(self, APP_NAME, f"Озвучити {n} рядків? Це витрачає кредити ElevenLabs "
                                "(вже озвучені рядки повторно не генеруються).") != QMessageBox.Yes:
            return
        self._append_log(f"🎙 Озвучую {n} рядків через ElevenLabs…")
        self.statusBar().showMessage("🎙 Озвучую репліки…")

        def done(res, err):
            report = f"Озвучення не вдалося: {err}" if err else res[1]
            self._append_log("🎙 " + report)
            self.orc.corridor.log("ok" if not err else "info", "🎙 " + report)
            self.statusBar().showMessage(report, 10000)
            QMessageBox.information(self, APP_NAME, report)
            self.refresh_all()

        run_bg(lambda: voice.voice_game(root, key, lang), done)

    def publish_itch(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        itch = self.orc.connector("itch")
        if itch.check().status != Status.READY:
            QMessageBox.information(self, APP_NAME, "Підключіть itch.io: «Роз'єми» → itch.io → ключ API (itch.io → "
                                    "Settings → API keys) і сторінка гри «користувач/гра». Сторінку спершу створіть на "
                                    "itch.io (Upload new project); для гри в браузері виберіть Kind of project: HTML.")
            return
        last = getattr(self.builder, "last", {}) or {}
        if not last.get("ok"):
            QMessageBox.information(self, APP_NAME, "Спершу натисніть «Зібрати гру» — опублікую останню збірку.")
            return
        exe_dir = str(Path(last["exe"]).parent)
        web_dir = str(Path(last["web"]).parent) if last.get("web") else ""
        what = "Windows-версію" + (" і веб-версію" if web_dir else "")
        if QMessageBox.question(self, APP_NAME, f"Опублікувати {what} версії {last.get('version', '')} на "
                                f"{itch.value('target')}?") != QMessageBox.Yes:
            return
        self._append_log(f"🚀 Публікую {what} на itch.io…")
        self.statusBar().showMessage("🚀 Публікую на itch.io…")

        def done(res, err):
            msg = f"Публікація не вдалася: {err}" if err else res
            self._append_log("🚀 " + msg)
            self.orc.corridor.log("ok" if not err and msg.startswith("Опубліковано") else "info", "🚀 " + msg)
            self.statusBar().showMessage(msg, 12000)
            QMessageBox.information(self, APP_NAME, msg)

        run_bg(lambda: itch.publish(exe_dir, web_dir, str(last.get("version", ""))), done)

    def download_web_templates(self):
        from ..connectors import compiler as comp
        from ..core import proc
        exe = self.orc.connector("godot").value("godot_path")
        if not exe or not Path(exe).is_file():
            QMessageBox.information(self, APP_NAME, "Спершу підключіть рушій Godot.")
            return
        _c, out = proc.run([exe, "--version"], timeout=30)
        ver = out.strip().splitlines()[0] if out.strip() else ""
        if comp.find_web_template(ver):
            QMessageBox.information(self, APP_NAME, f"Шаблони для веб-версії вже є (Godot {ver}). Увімкніть у "
                                    "«Компілятор гри» → «Також веб-версія» → так.")
            return
        if QMessageBox.question(self, APP_NAME, f"Завантажити офіційні шаблони експорту Godot {ver} (~1,3 ГБ) з GitHub? "
                                "Потрібні лише для веб-версії гри; Windows-версія збирається й без них.") != QMessageBox.Yes:
            return
        self._append_log("🌍 Завантажую шаблони Godot для веб-версії (~1,3 ГБ)…")

        def done(res, err):
            msg = f"Шаблони не завантажено: {err}" if err else f"Шаблони для веб-версії встановлено: {res}"
            self._append_log("🌍 " + msg)
            if not err:
                self.orc.connector("compiler").values["web"] = "так"
                self.orc.save_settings()
            QMessageBox.information(self, APP_NAME, msg + ("" if err else "\n\nВеб-версію увімкнено: наступне «Зібрати гру» "
                                                       "зробить і теку web з архівом для itch.io."))

        run_bg(lambda: comp.download_web_templates(ver, lambda t: None), done)

    def open_feedback(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        from .feedback_dialog import FeedbackDialog
        dlg = FeedbackDialog(self.orc, self)
        dlg.build_requested.connect(self.build_game)
        dlg.to_wishes.connect(self._take_feedback)
        self._feedback_dialog = dlg
        dlg.exec()
        self._feedback_dialog = None
        self.refresh_all()

    def _take_feedback(self):
        """Нові відгуки → текст побажань на картці «Оцінка»."""
        entries = self.orc.feedback.new()
        if not entries:
            return
        text = self.orc.feedback.wishes(entries)
        box = self.overview.decision.feedback
        old = box.toPlainText().strip()
        box.setPlainText((old + "\n\n" if old else "") + text)
        self._pending_feedback = entries
        self.tabs.setCurrentWidget(self.overview)
        if self.overview.decision.mode not in ("review", "done"):
            self._append_log("💬 Побажання з відгуків готові — вони підуть агенту, коли розділ чекатиме оцінки")

    def _game_message(self, m: dict):
        if m.get("type") == "game" and m.get("event") == "feedback" and self.orc.project:
            if self.orc.add_feedback(m.get("entry") or {}):
                self.refresh_all()
                if getattr(self, "_feedback_dialog", None):
                    self._feedback_dialog.refresh()

    def raise_budget(self):
        new = self.orc.raise_budget(10)
        self.orc.corridor.set_status("пауза")
        self.agent_log.appendPlainText(f"👤 Ліміт збільшено до ${new:g}")
        self.agent.start()
        self.refresh_all()

    def build_game(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу створіть або відкрийте гру.")
            return
        if self.unity.busy:
            self.statusBar().showMessage("◧ Гра саме переноситься в Unity — зберіть її за хвилину", 6000)
            return
        if self.orc.project.engine == "unity" and not getattr(self, "_quiet_build", False) and QMessageBox.question(
                self, APP_NAME, "Рушій цієї гри — Unity. Її .exe збирає сама Unity: «◧ Відкрити в Unity», тоді в Unity меню "
                "«Haviton → Зібрати гру (.exe)».\n\nЗібрати зараз версію на Godot?") != QMessageBox.Yes:
            return
        stage = self.agent.run.current() if self.agent.busy else None
        if stage is not None and stage.id == "build":
            # агент саме записує рівні — пакувати зараз означало б узяти недописаний файл
            if not getattr(self, "_build_pending", False):
                self._build_pending = True
                self.agent.changed.connect(self._build_when_free)
            self.game_tab.btn_build.setEnabled(False)
            self.statusBar().showMessage("📦 Агент саме будує рівень — збирання почнеться, щойно він закінчить крок")
            self.build_dialog.begin()
            self.build_dialog.add_line("⏳ Агент саме записує рівень — збирання почнеться, щойно він закінчить крок…")
            self.orc.corridor.log("info", "📦 Збирання гри почнеться після кроку «Будівництво»")
            return
        if self.builder.busy:
            self.build_dialog.reveal()      # уже збирається — просто показати вікно
            return
        if not getattr(self, "_quiet_build", False):
            self.build_dialog.begin()
        if self.builder.start():
            self.console.setCurrentWidget(self.godot_log)
            self.dock_console.show()
            self.game_tab.btn_build.setEnabled(False)
            self.statusBar().showMessage("📦 Збираю гру…")

    def _build_when_free(self):
        if getattr(self, "_build_pending", False) and not self.agent.busy:
            self._build_pending = False
            try:
                self.agent.changed.disconnect(self._build_when_free)
            except (RuntimeError, TypeError):
                pass
            self.build_game()

    def _build_finished(self, res: dict):
        self.game_tab.btn_build.setEnabled(True)
        self.build_dialog.finish(bool(res.get("ok")))
        self.statusBar().showMessage(res.get("report", ""), 10000)
        if res.get("ok"):
            self.orc.corridor.log("ok", f"📦 {res.get('report')}: {res.get('installer') or res.get('exe')}")
        self.refresh_all()
        if getattr(self, "_quiet_build", False):
            return
        target = res.get("installer") or res.get("exe") or ""
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        if res.get("ok") and target:
            box.setIcon(QMessageBox.Information)
            box.setText("Гру зібрано!")
            box.setInformativeText(f"{res.get('report', '')}\n\nФайл: {target}")
            open_btn = box.addButton("Відкрити теку з грою", QMessageBox.AcceptRole)
            box.addButton("Закрити", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is open_btn:
                self._open_folder(str(Path(target).parent))
        else:
            box.setIcon(QMessageBox.Warning)
            box.setText("Гру не зібрано")
            box.setInformativeText(res.get("report", "") + "\n\nПодробиці — у консолі, вкладка «Godot».")
            box.exec()

    # ---------------------------------------------------------------- ресурси гри
    def _sync_res_menu(self):
        from ..core import resources
        cur = resources.mode(self.orc.project.root) if self.orc.project else "agent"
        for k, a in self._res_mode_actions.items():
            a.setChecked(k == cur)
            a.setEnabled(bool(self.orc.project))

    def _set_res_mode(self, key: str):
        if not self.orc.project:
            return
        from ..core import resources
        resources.set_mode(self.orc.project.root, key)
        self._append_log(f"🎨 Ресурси гри: {resources.MODES[key]}")

    def _reset_resources(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру.")
            return
        from ..core import resources
        resources.reset_choices(self.orc.project.root)
        if resources.mode(self.orc.project.root) == "agent":
            resources.set_mode(self.orc.project.root, "me")
        self._append_log("🎨 Вибір ресурсів скинуто — на наступному будівництві агент покаже варіанти знову")

    def open_resources(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру.")
            return
        from ..core import resources
        if not resources.load_candidates(self.orc.project.root):
            QMessageBox.information(self, APP_NAME, "Варіантів ресурсів поки немає. Увімкніть «Гра → Ресурси гри → "
                                                    "вибираю я», і перед будівництвом агент покаже варіанти.")
            return
        from .resource_dialog import ResourceDialog
        dlg = ResourceDialog(self.orc, parent=self)
        if dlg.exec():
            self._resume_after_resources("👤 Ресурси вибрано — агент будує")

    def open_game_resources(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру.")
            return
        from .resource_dialog import GameResourcesDialog
        GameResourcesDialog(self.orc, log=self._append_log, parent=self).exec()
        self.refresh_all()

    def open_preview(self):
        if not self.orc.project:
            return
        from ..core import world_preview as wp
        from .preview_dialog import PreviewDialog
        dlg = PreviewDialog(self.orc.project.root, parent=self)
        if not dlg.exec():
            return
        if dlg.result_kind == "approve":
            self.approve_preview()
        elif dlg.result_kind == "change":
            wp.ask_changes(self.orc.project.root, dlg.feedback)
            self._resume_after_resources(f"👤 Правки до кадру: «{dlg.feedback[:80]}» — агент шукає й знімає новий кадр")
        elif dlg.result_kind == "choose":
            from ..core import resources
            from .resource_dialog import ResourceDialog
            if not resources.load_candidates(self.orc.project.root):
                QMessageBox.information(self, APP_NAME, "Варіантів ще немає — напишіть правки під кадром.")
                return
            if ResourceDialog(self.orc, parent=self).exec():
                st = wp.load_state(self.orc.project.root)
                st["status"] = "new_pick"       # вибір змінено — агент зніме новий кадр
                wp.save_state(self.orc.project.root, st)
                self._resume_after_resources("👤 Ресурси вибрано вручну — агент знімає новий кадр")

    # ================================================================ «Характеристика гри»
    def open_bible(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру.")
            return
        from ..core import bible
        if bible.status(self.orc.project.root) in ("", bible.SKIPPED):
            QMessageBox.information(self, APP_NAME, "Характеристики ще немає: агент складе її після затвердження "
                                                    "паспорта — з книги або за паспортом.")
            return
        from .bible_dialog import BibleDialog
        dlg = BibleDialog(self.orc, self, log=self._append_log)
        if dlg.exec() and not dlg.was_approved:
            self.approve_bible()
        self.refresh_all()

    def approve_bible(self):
        from ..core import bible
        from ..core.corridor import PAUSED, WAITING
        if not self.orc.project:
            return
        b = bible.approve(self.orc.project.root)
        if not b:
            return
        self.orc.refresh_chapters()
        run = self.orc.corridor
        text = f"👤 Характеристику гри затверджено ({bible.summary(b)}) — агент будує розділ 1"
        self.agent_log.appendPlainText(text)
        if run.status == WAITING and run.current() and run.current().id == "idea":
            run.log("human", text.lstrip("👤 "))
            run.set_status(PAUSED)
            self.agent.start()
        self.refresh_all()

    # ------------------------------------------------- зупинка: Сценарій (кольоровий)
    def open_scenario(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру.")
            return
        from .scenario_dialog import ScenarioDialog
        dlg = ScenarioDialog(self.orc, self, log=self._append_log)
        done = dlg.exec()
        if done and getattr(dlg, "confirmed", False):
            self.approve_scenario()
        else:
            self.refresh_all()

    def approve_scenario(self):
        if not self.orc.project:
            return
        from ..core import bible
        from ..core.corridor import PAUSED, WAITING
        bible.confirm_scenario(self.orc.project.root)
        run = self.orc.corridor
        self.agent_log.appendPlainText("👤 Сценарій підтверджено — агент продовжує")
        if run.status == WAITING and run.current() and run.current().id == "idea":
            run.set_status(PAUSED)
            self.agent.start()
        self.refresh_all()

    # ------------------------------------------------- зупинки: Персонажі та Карта
    def open_characters(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру.")
            return
        from .characters_dialog import CharactersDialog
        dlg = CharactersDialog(self.orc, self.agent, self, log=self._append_log)
        done = dlg.exec()
        if done and getattr(dlg, "confirmed", False):
            self.approve_characters()
        else:
            self.refresh_all()

    def approve_characters(self):
        if not self.orc.project:
            return
        from ..core import stage_gate
        stage_gate.approve(self.orc.project.root, "characters")
        self._resume_after_resources("👤 Персонажів переглянуто — агент переходить до карти")

    def open_map(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру.")
            return
        from .map_dialog import MapDialog
        dlg = MapDialog(self.orc, self, log=self._append_log)
        done = dlg.exec()
        if done and getattr(dlg, "confirmed", False):
            self.approve_map()
        else:
            self.refresh_all()

    def approve_map(self):
        if not self.orc.project:
            return
        from ..core import stage_gate
        stage_gate.approve(self.orc.project.root, "map")
        self._resume_after_resources("👤 Карту переглянуто — агент переходить до «Перевірки»")

    def _show_terms(self):
        from .terms_dialog import TermsDialog
        from ..core import terms
        dlg = TermsDialog(self, gate=not terms.accepted())
        dlg.exec()

    def _show_privacy(self):
        from .terms_dialog import TextDialog
        from ..core import terms
        TextDialog("Політика конфіденційності", terms.PRIVACY_EN, terms.PRIVACY_UK, self).exec()

    def _show_requirements(self):
        from .terms_dialog import TextDialog
        from ..core import terms
        TextDialog("Системні вимоги", terms.REQUIREMENTS_UK, parent=self).exec()

    def _first_run_terms(self):
        from ..core import terms
        if os.environ.get("HAVITON_NO_READINESS"):     # у тестах вікон діалоги не відкриваємо
            return
        if not terms.accepted():
            from .terms_dialog import TermsDialog
            TermsDialog(self, gate=False).exec()

    def open_workshop(self):
        from .workshop_dialog import WorkshopDialog
        WorkshopDialog(self.orc, parent=self).exec()

    def _open_preview_any(self):
        if not self.orc.project:
            QMessageBox.information(self, APP_NAME, "Спершу відкрийте гру.")
            return
        from ..core import world_preview as wp
        if not wp.load_state(self.orc.project.root).get("rounds"):
            QMessageBox.information(self, APP_NAME, "Кадру ще немає. Увімкніть «Ресурси: вибираю я» чи «лише головне» — "
                                                    "перед будівництвом агент зніме світ на затвердження.")
            return
        self.open_preview()

    def approve_preview(self):
        if not self.orc.project:
            return
        from ..core import world_preview as wp
        wp.approve(self.orc.project.root)
        self._resume_after_resources("👤 Пробний кадр світу підтверджено — агент будує гру")

    def auto_resources(self):
        if not self.orc.project:
            return
        from ..core import resources
        n = resources.accept_suggestions(self.orc.project.root)
        self._resume_after_resources(f"👤 Ресурси доручено агенту ({n} потреб, з ★) — агент будує")

    def _resume_after_resources(self, text: str):
        from ..core.corridor import PAUSED, WAITING
        run = self.orc.corridor
        self.agent_log.appendPlainText(text)
        if run.status == WAITING and run.current() and run.current().id == "build":
            run.log("human", text.lstrip("👤 "))
            run.set_status(PAUSED)
            self.agent.start()
        self.refresh_all()

    def unstick(self, hint: str):
        self.orc.corridor.unstick(hint)
        self.agent.start()
        self.refresh_all()

    def _open_storage_folder(self):
        self._open_folder(self.orc.connector("storage").value("folder"))

    def _open_crash_folder(self):
        from ..core import config
        self._open_folder(str(config.config_dir()))

    def _open_folder(self, folder: str):
        os.makedirs(folder, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(folder)  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])
