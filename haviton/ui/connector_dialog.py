"""Вікно налаштування одного роз'єму."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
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

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Зберегти")
        buttons.button(QDialogButtonBox.Cancel).setText("Скасувати")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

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
        self.accept()
