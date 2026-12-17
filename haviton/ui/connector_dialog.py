"""Вікно налаштування одного роз'єму."""

from __future__ import annotations

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from ..connectors.ai_model import PROVIDERS
from ..core.connector import Connector

NUMBER_KEYS = {"budget_usd", "price_in", "price_out"}
# Підказка, яку модель вписати, коли людина змінює постачальника
MODEL_HINTS = {
    "Anthropic (Claude)": ("claude-opus-5-5", "назва моделі з docs.claude.com, напр. claude-opus-5-5"),
    "Claude (моя підписка)": ("", "порожньо — модель вашої підписки; або напр. claude-sonnet-5-5"),
    "OpenAI (GPT)": ("", "назва моделі з platform.openai.com/docs/models"),
    "Ollama (локально)": ("", "модель береться з роз'єму «Ollama · локальні моделі»"),
    "Тест (без ШІ)": ("", "тестовий режим — модель не потрібна"),
}


class ConnectorDialog(QDialog):
    def __init__(self, connector: Connector, parent=None):
        super().__init__(parent)
        self.connector = connector
        self.setWindowTitle(f"Роз'єм: {connector.name}")
        self.setMinimumWidth(520)
        self.fields: dict[str, QWidget] = {}

        layout = QVBoxLayout(self)
        desc = QLabel(connector.description)
        desc.setWordWrap(True)
        layout.addWidget(desc)
        layout.addWidget(QLabel("Уміє: " + ", ".join(connector.capabilities)))

        form = QFormLayout()
        for s in connector.settings:
            if s.key == "provider":
                w = QComboBox()
                w.addItems(PROVIDERS)
                current = connector.value(s.key)
                if current in PROVIDERS:
                    w.setCurrentText(current)
                self.fields[s.key] = w
                form.addRow(s.label, w)
                continue
            edit = QLineEdit(connector.value(s.key))
            if s.secret:
                edit.setEchoMode(QLineEdit.Password)
            self.fields[s.key] = edit
            if s.is_path or s.is_folder:
                row = QHBoxLayout()
                row.addWidget(edit)
                btn = QPushButton("Вибрати…")
                btn.clicked.connect(lambda _=False, e=edit, folder=s.is_folder: self._browse(e, folder))
                row.addWidget(btn)
                holder = QWidget()
                holder.setLayout(row)
                row.setContentsMargins(0, 0, 0, 0)
                form.addRow(s.label, holder)
            else:
                form.addRow(s.label, edit)
        layout.addLayout(form)
        prov = self.fields.get("provider")
        if isinstance(prov, QComboBox) and isinstance(self.fields.get("model"), QLineEdit):
            prov.currentTextChanged.connect(self._provider_changed)
            self._provider_changed(prov.currentText(), initial=True)

        # «Перевірити наживо»: роз'єм робить маленьку справжню роботу — видно й чути, що він працює
        self._backup = dict(connector.values)
        live_row = QHBoxLayout()
        self.btn_live = QPushButton("▶ Перевірити наживо")
        self.btn_live.setToolTip("Роз'єм зробить справжню дрібницю: знайде модель чи звук, зніме кадр, відповість")
        self.btn_live.clicked.connect(self._live)
        live_row.addWidget(self.btn_live)
        self.btn_play = QPushButton("▶ Послухати")
        self.btn_play.hide()
        self.btn_play.clicked.connect(self._play)
        live_row.addWidget(self.btn_play)
        live_row.addStretch()
        layout.addLayout(live_row)
        self.live_box = QFrame()
        self.live_box.setObjectName("card")
        lb = QHBoxLayout(self.live_box)
        self.live_pic = QLabel()
        self.live_pic.setFixedSize(240, 150)
        self.live_pic.setAlignment(Qt.AlignCenter)
        self.live_pic.hide()
        self.live_text = QLabel("")
        self.live_text.setWordWrap(True)
        self.live_text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lb.addWidget(self.live_pic)
        lb.addWidget(self.live_text, 1)
        self.live_box.hide()
        layout.addWidget(self.live_box)
        self._audio = ""
        self._player = None
        self._jobs = []
        # покажчик роз'єму (текстова бібліотека записів для швидкого пошуку)
        from ..core.asset_index import LIB_KINDS, AssetIndex
        self._idx = AssetIndex(connector.id) if connector.id in LIB_KINDS else None
        if self._idx is not None:
            ib = QHBoxLayout()
            self.idx_label = QLabel(self._idx.describe())
            self.idx_label.setWordWrap(True)
            self.idx_label.setObjectName("muted")
            ib.addWidget(self.idx_label, 1)
            self.btn_idx = QPushButton("↻ Оновити покажчик")
            self.btn_idx.setToolTip("Poly Haven — увесь каталог; інші — пошук за словником Haviton (кілька хвилин)")
            self.btn_idx.clicked.connect(self._refresh_index)
            ib.addWidget(self.btn_idx)
            b_clear = QPushButton("Очистити")
            b_clear.clicked.connect(self._clear_index)
            ib.addWidget(b_clear)
            layout.addLayout(ib)
            self._idx_progress = ""
            self._idx_stop = False
            from PySide6.QtCore import QTimer
            self._idx_timer = QTimer(self)
            self._idx_timer.timeout.connect(lambda: self._idx_progress and self.idx_label.setText(self._idx_progress))

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Зберегти")
        buttons.button(QDialogButtonBox.Cancel).setText("Скасувати")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self._cancel)
        layout.addWidget(buttons)

    def _refresh_index(self) -> None:
        from ..core import asset_index
        from .library_dialog import _Job
        if self.btn_idx.text().startswith("■"):
            self._idx_stop = True
            return
        self._apply_fields()
        self._idx_stop = False
        self.btn_idx.setText("■ Зупинити")
        self._idx_timer.start(500)

        def progress(t):
            self._idx_progress = t

        job = _Job(asset_index.refresh, self.connector, None, progress, lambda: self._idx_stop)
        job.sig.done.connect(self._index_done)
        self._jobs.append(job)
        QThreadPool.globalInstance().start(job)

    def _index_done(self, res, err) -> None:
        try:
            self._idx_timer.stop()
            self._idx_progress = ""
            self.btn_idx.setText("↻ Оновити покажчик")
            self.idx_label.setText(str(res) if res else f"Не вдалося: {err}")
        except RuntimeError:
            pass

    def _clear_index(self) -> None:
        if QMessageBox.question(self, "Покажчик", "Очистити покажчик цього роз'єму? Він наповниться знову з "
                                "наступними пошуками.") == QMessageBox.Yes:
            self._idx.clear()
            self.idx_label.setText(self._idx.describe())

    def _apply_fields(self) -> None:
        for key, w in self.fields.items():
            self.connector.values[key] = w.currentText() if isinstance(w, QComboBox) else w.text().strip()

    def _cancel(self) -> None:
        self.connector.values.clear()
        self.connector.values.update(self._backup)     # перевірка наживо брала поля — повертаємо як було
        self._idx_stop = True
        if self._player:
            self._player.stop()
        self.reject()

    def _live(self) -> None:
        from ..core import live_check
        from .library_dialog import _Job
        self._apply_fields()
        cost = live_check.costs_credits(self.connector)
        if cost and QMessageBox.question(self, "Перевірити наживо", f"{self.connector.name} створить {cost} — це "
                                         "витратить трохи кредитів вашого сервісу. Перевірити?") != QMessageBox.Yes:
            return
        self.btn_live.setEnabled(False)
        self.btn_live.setText("⏳ Перевіряю…")
        self.live_box.show()
        self.live_text.setText("Роз'єм працює над перевіркою…")
        job = _Job(live_check.run, None, self.connector)
        job.sig.done.connect(self._live_done)
        self._jobs.append(job)
        QThreadPool.globalInstance().start(job)

    def _live_done(self, res, err) -> None:
        try:
            self.btn_live.setEnabled(True)
            self.btn_live.setText("▶ Перевірити ще раз")
        except RuntimeError:            # вікно вже закрили
            return
        if err or res is None:
            self.live_text.setText(f"✗ Перевірка не вдалася: {err}")
            return
        text = res.text + ("\n" + "\n".join(res.details) if res.details else "")
        self.live_text.setText(text)
        img = QImage.fromData(res.image) if res.image else QImage()
        if not img.isNull():
            self.live_pic.setPixmap(QPixmap.fromImage(img).scaled(240, 150, Qt.KeepAspectRatio,
                                                                  Qt.SmoothTransformation))
            self.live_pic.show()
        else:
            self.live_pic.hide()
        self._audio = res.audio
        self.btn_play.setVisible(bool(res.audio))

    def _play(self) -> None:
        from .audio import Player
        if self._player is None:
            self._player = Player(self)
        playing = self._player.toggle(self._audio)
        self.btn_play.setText("■ Стоп" if playing else "▶ Послухати")

    def _browse(self, edit: QLineEdit, folder: bool) -> None:
        if folder:
            path = QFileDialog.getExistingDirectory(self, "Виберіть папку", edit.text())
        else:
            path, _ = QFileDialog.getOpenFileName(self, "Виберіть файл", edit.text())
        if path:
            edit.setText(path)

    def _provider_changed(self, provider: str, initial: bool = False) -> None:
        model = self.fields["model"]
        default, hint = MODEL_HINTS.get(provider, ("", ""))
        model.setPlaceholderText(hint)
        if initial:
            return
        current = model.text().strip()
        claude_ok = provider in ("Anthropic (Claude)", "Claude (моя підписка)")
        is_other = current.startswith("claude") if not claude_ok else not current.startswith("claude")
        if not current or is_other:
            model.setText(default)

    def _save(self) -> None:
        for key in NUMBER_KEYS & set(self.fields):
            raw = self.fields[key].text().strip().replace(",", ".").replace("$", "").replace(" ", "")
            try:
                ok = float(raw) >= 0
            except ValueError:
                ok = False
            if not ok:
                label = next((s.label for s in self.connector.settings if s.key == key), key)
                QMessageBox.warning(self, "Haviton", f"«{label}»: потрібне число, наприклад 20 або 2,5.")
                self.fields[key].setFocus()
                return
        for key, w in self.fields.items():
            value = w.currentText() if isinstance(w, QComboBox) else w.text().strip()
            self.connector.values[key] = value
        if self._player:
            self._player.stop()
        self.accept()
