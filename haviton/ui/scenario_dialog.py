"""Зупинка «Сценарій»: спливаюче вікно з кольоровим сценарієм по розділах —
🔵 опис сцени, 🟢 подія, 🔴 діалог. Внести зміни → Перевірити (агент) → Підтвердити.
Підтвердження ставить bible.scenario_confirmed і агент іде далі (до Будівництва)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton,
    QStackedWidget, QTextBrowser, QVBoxLayout,
)

from ..core import bible
from .bg import run_bg


class ScenarioDialog(QDialog):
    def __init__(self, orc, parent=None, log=None):
        super().__init__(parent)
        self.orc = orc
        self.root = orc.project.root
        self.b = bible.load(self.root)
        self.confirmed = False
        self._alive = True
        self._log = log or (lambda _t: None)
        self.setWindowTitle("Сценарій · Haviton")
        self.setModal(True)
        self.resize(820, 760)

        v = QVBoxLayout(self)
        info = QLabel("Сценарій гри по розділах.  🔵 синій — опис сцени,  🟢 зелений — подія,  🔴 червоний — діалог.\n"
                      "«Внести зміни» → редагуєш → «Перевірити» (агент виправить) → «Підтвердити».")
        info.setWordWrap(True)
        info.setObjectName("muted")
        v.addWidget(info)

        self.stack = QStackedWidget()
        self.view = QTextBrowser()
        self.view.setHtml(bible.scenario_html(self.b))
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("## Розділ 1\n[опис] …\n[подія] …\n[діалог] Імʼя: …")
        self.stack.addWidget(self.view)
        self.stack.addWidget(self.editor)
        v.addWidget(self.stack, 1)
        self.st = QLabel("")
        self.st.setObjectName("muted")
        v.addWidget(self.st)

        self.b_edit = QPushButton("✏ Внести зміни")
        self.b_check = QPushButton("🔍 Перевірити")
        self.b_save = QPushButton("💾 Зберегти")
        self.b_confirm = QPushButton("✓ Сценарій готовий")
        self.b_confirm.setObjectName("primary")
        self.b_close = QPushButton("Закрити")
        for b in (self.b_check, self.b_save):
            b.setVisible(False)
        row = QHBoxLayout()
        row.addWidget(self.b_edit)
        row.addWidget(self.b_check)
        row.addWidget(self.b_save)
        row.addStretch()
        row.addWidget(self.b_confirm)
        row.addWidget(self.b_close)
        v.addLayout(row)

        self.b_edit.clicked.connect(self._to_edit)
        self.b_save.clicked.connect(self._on_save)
        self.b_check.clicked.connect(self._on_check)
        self.b_confirm.clicked.connect(self._on_confirm)
        self.b_close.clicked.connect(self.reject)
        if not (self.b.get("scenes") or []):
            self.st.setText("Сценарію ще нема — підтвердіть, і агент піде далі.")

    def _set_scenes(self, scenes):
        self.b["scenes"] = list(scenes)

    def _to_edit(self):
        self.editor.setPlainText(bible.scenario_text(self.b))
        self.stack.setCurrentIndex(1)
        self.b_edit.setVisible(False)
        self.b_check.setVisible(True)
        self.b_save.setVisible(True)
        self.st.setText("Редагування: міняй текст, додавай рядки [опис]/[подія]/[діалог]. Тоді «Перевірити» або «Зберегти».")

    def _to_view(self, msg=""):
        self.view.setHtml(bible.scenario_html(self.b))
        self.stack.setCurrentIndex(0)
        self.b_edit.setVisible(True)
        self.b_check.setVisible(False)
        self.b_save.setVisible(False)
        self.st.setText(msg)

    def _apply_text(self):
        self._set_scenes(bible.parse_scenario_text(self.editor.toPlainText()))

    def _on_save(self):
        self._apply_text()
        bible.save(self.root, self.b)
        self._to_view("Збережено.")

    def _on_confirm(self):
        if self.stack.currentIndex() == 1:
            self._apply_text()
        self.b["scenario_confirmed"] = True
        bible.save(self.root, self.b)
        self.confirmed = True
        self.accept()

    def _ai(self):
        ai = self.orc.connector("ai_model")
        return ai.value("provider"), ai.value("model"), ai.value("api_key")

    def _on_check(self):
        prov, model, key = self._ai()
        if str(prov or "").startswith("Тест"):
            QMessageBox.information(self, "Сценарій", "Вибрано «Тест (без ШІ)» — виберіть Claude у роз'ємі «ШІ-модель».")
            return
        self._apply_text()
        from ..core.ai_client import ask
        edited = self.editor.toPlainText()
        tale = self.orc.sources.to_markdown()[:6000] if getattr(self.orc, "sources", None) else ""
        pas = self.orc.passport.to_markdown()[:2000] if self.orc.passport else ""
        prompt = bible.scenario_review_prompt(edited, pas, tale)
        self.b_check.setEnabled(False)
        self.b_check.setText("⏳ перевіряю…")

        def job():
            return ask(prov, model, key, "Ти режисер гри за літературним твором. Пиши українською. Суворо тримай формат JSON.",
                       [{"role": "user", "content": prompt}], max_tokens=8000, timeout=400)

        def done(reply, err):
            if not self._alive:
                return
            self.b_check.setEnabled(True)
            self.b_check.setText("🔍 Перевірити")
            scenes = bible.parse_scenes(reply.text) if reply is not None and reply.ok else []
            if not scenes:
                self.st.setText("⚠ Агент не зміг перевірити" + (f": {err}" if err else "") + " — правки збережено, спробуйте ще.")
                return
            self._set_scenes(scenes)
            self.editor.setPlainText(bible.scenario_text(self.b))
            self.view.setHtml(bible.scenario_html(self.b))
            self.st.setText(f"✓ Агент перевірив і виправив — {len(scenes)} сцен. Можна ще змінити або «Підтвердити».")

        run_bg(job, done)

    def closeEvent(self, e):
        self._alive = False
        super().closeEvent(e)
