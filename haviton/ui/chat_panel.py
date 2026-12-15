"""Панель «ШІ-асистент»: розмова з моделлю користувача прямо в станції."""

from __future__ import annotations

from PySide6.QtCore import QObject, QPoint, QRect, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLayout, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
    QWidget,
)

from ..core.ai_client import AIReply, ask
from ..core.chat import ASSISTANT, SYSTEM, USER, ChatHistory, ChatMessage
from . import theme

QUICK_PROMPTS = [
    ("📋 Доповни паспорт", "Подивись на паспорт гри й запропонуй, як заповнити порожні поля. Коротко, списком."),
    ("💡 Ідеї для рівнів", "Подивись на вже збудовані рівні й сюжет і запропонуй 3 ідеї: як покращити наявні рівні або "
                          "який новий рівень додати — назва, що робить гравець, головна перешкода."),
    ("⛔ Поясни помилку", "Поясни простими словами поточні помилки й що з ними зробити."),
]


class _Signals(QObject):
    done = Signal(object)


class _AskJob(QRunnable):
    def __init__(self, kwargs: dict):
        super().__init__()
        self.kwargs = kwargs
        self.signals = _Signals()

    def run(self):
        self.signals.done.emit(ask(**self.kwargs))


class _Input(QPlainTextEdit):
    send = Signal()

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not (e.modifiers() & Qt.ShiftModifier):
            self.send.emit()
            return
        super().keyPressEvent(e)


class Bubble(QFrame):
    def __init__(self, msg: ChatMessage, model: str, parent=None):
        super().__init__(parent)
        c = theme.C
        mine = msg.role == USER
        system = msg.role == SYSTEM
        if mine:
            bg, border = c["accent_soft"], "transparent"
        elif system:
            bg, border = "transparent", c["border"]
        else:
            bg, border = c["panel_2"], c["border"]
        self.setObjectName("bubble")
        self.setStyleSheet(f"QFrame#bubble {{ background: {bg}; border: 1px solid {border}; border-radius: 12px; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 10)
        lay.setSpacing(4)
        who = "Ви" if mine else ("Станція" if system else f"◆ Haviton · {model}")
        head = QLabel(f"<span style='color:{c['muted']}; font-size:8pt'>{who} · {msg.time}</span>")
        body = QLabel()
        body.setTextFormat(Qt.MarkdownText if not mine else Qt.PlainText)
        body.setText(msg.text)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        body.setOpenExternalLinks(True)
        if system:
            body.setStyleSheet(f"color: {c['muted']};")
        lay.addWidget(head)
        lay.addWidget(body)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        body.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)


class Toggle(QPushButton):
    """Кнопка-«чіп», яка вмикає контекст для ШІ."""

    def __init__(self, text: str, on: bool = True):
        super().__init__(text)
        self.setCheckable(True)
        self.setChecked(on)
        self.setCursor(Qt.PointingHandCursor)
        self.toggled.connect(self._restyle)
        self._restyle()

    def _restyle(self, *_):
        c = theme.C
        if self.isChecked():
            self.setStyleSheet(f"QPushButton {{ background: {c['accent_soft']}; border: 1px solid {c['accent']}; "
                               f"border-radius: 11px; padding: 2px 9px; font-size: 8.5pt; }}")
        else:
            self.setStyleSheet(f"QPushButton {{ background: transparent; border: 1px solid {c['border']}; "
                               f"border-radius: 11px; padding: 2px 9px; font-size: 8.5pt; color: {c['muted']}; }}")


class FlowRow(QLayout):
    """Кнопки в рядок, що переноситься на новий рядок, коли панель вузька
    (інакше ряд кнопок робив панель ширшою за екран планшета)."""

    def __init__(self, parent=None, spacing: int = 6):
        super().__init__(parent)
        self._items = []
        self._space = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _place(self, rect, test: bool) -> int:
        x, y, line = rect.x(), rect.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            nx = x + hint.width() + self._space
            if nx - self._space > rect.right() + 1 and line > 0:
                x, y = rect.x(), y + line + self._space
                nx, line = x + hint.width() + self._space, 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x, line = nx, max(line, hint.height())
        return y + line - rect.y()


class ChatPanel(QWidget):
    """Розмова з ШІ. Потребує orchestrator (для ключа й контексту) та функцію, що дає відкритий файл."""

    tokens_changed = Signal()

    def __init__(self, orchestrator, current_file=lambda: None, parent=None):
        super().__init__(parent)
        self.orc = orchestrator
        self.current_file = current_file
        self.history = ChatHistory(None)
        self.pool = QThreadPool.globalInstance()
        self._jobs: list[_AskJob] = []
        self._busy = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # верхня смужка: модель, токени, очистити
        top = QWidget()
        top.setObjectName("codebar")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(12, 6, 6, 6)
        self.model_label = QLabel()
        self.model_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # довга назва не розпирає панель
        self.tokens_label = QLabel()
        self.tokens_label.setObjectName("muted")
        btn_clear = QPushButton("Очистити")
        btn_clear.setObjectName("flat")
        btn_clear.clicked.connect(self.clear)
        tl.addWidget(self.model_label)
        tl.addStretch()
        tl.addWidget(self.tokens_label)
        tl.addWidget(btn_clear)
        lay.addWidget(top)

        # стрічка повідомлень
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.feed = QWidget()
        self.feed_lay = QVBoxLayout(self.feed)
        self.feed_lay.setContentsMargins(12, 12, 12, 12)
        self.feed_lay.setSpacing(10)
        self.feed_lay.addStretch()
        self.scroll.setWidget(self.feed)
        lay.addWidget(self.scroll, 1)

        self.typing = QLabel("")
        self.typing.setObjectName("muted")
        self.typing.setContentsMargins(14, 0, 0, 4)
        lay.addWidget(self.typing)
        self._dots = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        # нижня частина: підказки, контекст, поле
        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(10, 6, 10, 10)
        bl.setSpacing(6)
        quick = FlowRow()
        for label, prompt in QUICK_PROMPTS:
            b = QPushButton(label)
            b.setObjectName("flat")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, t=prompt: self._quick(t))
            quick.addWidget(b)
        bl.addLayout(quick)

        ctx = FlowRow()
        hint = QLabel("ШІ бачить:")
        hint.setObjectName("muted")
        self.ctx_passport = Toggle("📋 Паспорт", True)
        self.ctx_file = Toggle("‹/› Файл", False)
        self.ctx_issues = Toggle("⛔ Помилки", False)
        self.ctx_game = Toggle("🎮 Гра", True)
        self.ctx_game.setToolTip("Рівні, сюжет, правила, відгуки й стан агента")
        for w in (hint, self.ctx_passport, self.ctx_game, self.ctx_file, self.ctx_issues):
            ctx.addWidget(w)
        bl.addLayout(ctx)

        row = QHBoxLayout()
        self.input = _Input()
        self.input.setPlaceholderText("Напишіть ШІ… (Enter — надіслати, Shift+Enter — новий рядок)")
        self.input.setFixedHeight(64)
        self.input.send.connect(self.send)
        self.btn_send = QPushButton("➤")
        self.btn_send.setObjectName("primary")
        self.btn_send.setFixedSize(44, 64)
        self.btn_send.setToolTip("Надіслати")
        self.btn_send.clicked.connect(self.send)
        row.addWidget(self.input, 1)
        row.addWidget(self.btn_send)
        bl.addLayout(row)
        lay.addWidget(bottom)

        self.refresh()

    # ---------------------------------------------------------------- дані
    def set_project(self, root) -> None:
        self.history = ChatHistory(root)
        self.rebuild()

    def refresh(self) -> None:
        ai = self.orc.connector("ai_model")
        res = ai.check()
        status = res.message or res.status.value
        color = theme.OK if res.status.name == "READY" else theme.C["muted"]
        self.model_label.setText(f"<span style='color:{color}'>●</span> {ai.value('model')}"
                                 f"<span style='color:{theme.C['muted']}'> · {ai.value('provider')}</span>")
        self.model_label.setToolTip(status)
        total = self.history.tokens_in + self.history.tokens_out
        self.tokens_label.setText(f"{total:,} токенів".replace(",", " "))
        for t in (self.ctx_passport, self.ctx_game, self.ctx_file, self.ctx_issues):
            t._restyle()

    def rebuild(self) -> None:
        while self.feed_lay.count() > 1:
            item = self.feed_lay.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        if not self.history.messages:
            self._add_bubble(ChatMessage(SYSTEM, "Привіт! Я ШІ-асистент Haviton. Питайте про гру, паспорт, рівні чи код — "
                                                 "я бачу те, що увімкнено в рядку «ШІ бачить»."), save=False)
        for m in self.history.messages:
            self._add_bubble(m, save=False)
        self.refresh()

    def _add_bubble(self, msg: ChatMessage, save: bool = True):
        if save:
            self.history.messages.append(msg)
            self.history.save()
        model = self.orc.connector("ai_model").value("model")
        bubble = Bubble(msg, model)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        holder = QWidget()
        holder.setLayout(row)
        if msg.role == USER:
            row.addStretch(1)
            row.addWidget(bubble, 6)
        else:
            row.addWidget(bubble, 6)
            row.addStretch(1)
        self.feed_lay.insertWidget(self.feed_lay.count() - 1, holder)
        QTimer.singleShot(30, lambda: self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum()))

    # ---------------------------------------------------------------- дії
    def _quick(self, text: str):
        if text.startswith("Поясни") and not self.ctx_issues.isChecked():
            self.ctx_issues.setChecked(True)
        if "рівн" in text and not self.ctx_game.isChecked():
            self.ctx_game.setChecked(True)
        self.input.setPlainText(text)
        self.input.setFocus()

    def clear(self):
        self.history.clear()
        self.history.tokens_in = self.history.tokens_out = 0
        self.history.save()
        self.rebuild()
        self.tokens_changed.emit()

    def send(self):
        text = self.input.toPlainText().strip()
        if not text or self._busy:
            return
        ai_conn = self.orc.connector("ai_model")
        if self.orc.project and not ai_conn.is_free() and self.orc.budget_left() <= 0:
            self._add_bubble(ChatMessage(SYSTEM, f"Бюджет гри вичерпано: витрачено ${self.orc.spent_usd():.2f} з "
                                                 f"${ai_conn.budget():g}. Підніміть ліміт у роз'ємі «ШІ-модель» "
                                                 "або на картці «Огляд» — і повторіть запитання (текст лишився в полі)."))
            return
        self.input.clear()
        self._add_bubble(ChatMessage(USER, text))
        ai = self.orc.connector("ai_model")
        file = self.current_file() if self.ctx_file.isChecked() else None
        kwargs = dict(
            provider=ai.value("provider"), model=ai.value("model"), api_key=ai.value("api_key"),
            system=self.orc.assistant_system(self.ctx_passport.isChecked(), file, self.ctx_issues.isChecked(),
                                             self.ctx_game.isChecked()),
            messages=self.history.for_model(),
        )
        self._busy = True
        self.btn_send.setEnabled(False)
        self._timer.start(350)
        self._tick()
        job = _AskJob(kwargs)
        job.signals.done.connect(self._on_reply)
        self._jobs.append(job)
        self.pool.start(job)

    def _tick(self):
        self._dots = (self._dots + 1) % 4
        self.typing.setText("◆ ШІ думає" + "." * self._dots)

    def _on_reply(self, reply: AIReply):
        self._jobs = self._jobs[1:]
        self._busy = False
        self._timer.stop()
        self.typing.setText("")
        self.btn_send.setEnabled(True)
        if reply.ok:
            self.history.tokens_in += reply.input_tokens
            self.history.tokens_out += reply.output_tokens
            self._add_bubble(ChatMessage(ASSISTANT, reply.text, tokens=reply.output_tokens))
        else:
            self._add_bubble(ChatMessage(SYSTEM, f"⚠️ {reply.text}"))
        self.history.save()
        self.refresh()
        self.tokens_changed.emit()

    def wait(self, msecs: int = 30000) -> bool:
        return self.pool.waitForDone(msecs)
