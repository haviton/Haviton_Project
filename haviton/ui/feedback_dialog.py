"""«Дати пограти» і відгуки гравців: як передати гру, імпорт файлу відгуків, підсумок і перехід у побажання."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout)

from ..core.feedback import GAME_FILE, Feedback

HOW_TO = (
    "<b>Як дати пограти друзям</b><ol style='margin-left:-20px'>"
    "<li>«📦 Зібрати гру» — Haviton зробить інсталятор у папці <i>builds</i>.</li>"
    "<li>Передайте інсталятор другу (флешка, месенджер, хмара).</li>"
    "<li>Друг грає й у паузі чи після рівня обирає «Залишити відгук» — оцінка, позначки, коментар.</li>"
    f"<li>Гра зберігає відгуки у файл <i>{GAME_FILE}</i> і показує, де він; друг надсилає файл вам.</li>"
    "<li>«📂 Імпортувати відгуки…» — і агент врахує їх у наступному колі.</li></ol>"
    "Відгуки з гри у вкладці «Гра» потрапляють сюди одразу."
)


class FeedbackDialog(QDialog):
    build_requested = Signal()
    to_wishes = Signal()

    def __init__(self, orc, parent=None):
        super().__init__(parent)
        self.orc = orc
        self.setWindowTitle("💬 Дати пограти й відгуки гравців")
        self.resize(760, 620)
        lay = QVBoxLayout(self)
        how = QLabel(HOW_TO)
        how.setWordWrap(True)
        how.setTextFormat(Qt.RichText)
        lay.addWidget(how)
        row = QHBoxLayout()
        self.btn_build = QPushButton("📦  Зібрати гру")
        self.btn_build.setObjectName("primary")
        self.btn_build.clicked.connect(self.build_requested)
        self.btn_import = QPushButton("📂  Імпортувати відгуки…")
        self.btn_import.clicked.connect(self._import)
        row.addWidget(self.btn_build)
        row.addWidget(self.btn_import)
        row.addStretch()
        lay.addLayout(row)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.RichText)
        lay.addWidget(self.summary)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        lay.addWidget(self.list, 1)
        bottom = QHBoxLayout()
        self.btn_wishes = QPushButton("➜  Нові відгуки — в побажання для нового кола")
        self.btn_wishes.clicked.connect(self._wishes)
        close = QPushButton("Закрити")
        close.clicked.connect(self.accept)
        bottom.addWidget(self.btn_wishes)
        bottom.addStretch()
        bottom.addWidget(close)
        lay.addLayout(bottom)
        self.refresh()

    @property
    def fb(self) -> Feedback:
        return self.orc.feedback

    def refresh(self) -> None:
        entries = self.fb.all()
        new_ids = {e.get("id") for e in self.fb.new()}
        s = Feedback.summary(entries)
        if not entries:
            self.summary.setText("<b>Відгуків ще немає.</b> Пограйте у вкладці «Гра» й оберіть у паузі «Залишити відгук» "
                                 "або імпортуйте файл від друга.")
        else:
            tags = ", ".join(f"{t} ×{n}" for t, n in s["tags"]) or "—"
            self.summary.setText(f"<b>Відгуків: {s['count']}</b> (нових: {len(new_ids)}) · середня оцінка "
                                 f"<b>{s['avg']:g} з 5</b> · позначки: {tags}")
        self.list.clear()
        for e in reversed(entries):
            head = (f"{'🆕 ' if e.get('id') in new_ids else ''}{'★' * int(e.get('rating') or 0)}"
                    f"{'☆' * (5 - int(e.get('rating') or 0))}  ·  рівень {e.get('level') or '—'}"
                    + (f" «{e['level_title']}»" if e.get("level_title") else "")
                    + (f"  ·  {', '.join(e['tags'])}" if e.get("tags") else "")
                    + (f"  ·  поразок: {e['deaths']}" if e.get("deaths") else ""))
            body = f"«{e['text']}»" if e.get("text") else ""
            meta = f"{e.get('player') or 'гравець'} · {e.get('source', '')} · {str(e.get('time', ''))[:16].replace('T', ' ')}"
            it = QListWidgetItem("\n".join(x for x in (head, body, meta) if x))
            self.list.addItem(it)
        self.btn_wishes.setEnabled(bool(new_ids))

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, "Файл відгуків від гравця", str(Path.home()),
                                              f"Відгуки ({GAME_FILE} *.json)")
        if not path:
            return
        player, _ok = QInputDialog.getText(self, "Хто грав?", "Ім'я гравця (необов'язково):")
        try:
            n = self.fb.import_file(Path(path), player.strip())
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Відгуки", f"Не вдалося прочитати файл: {exc}")
            return
        self.orc.corridor.log("human", f"💬 Імпортовано відгуків: {n} ({Path(path).name})")
        QMessageBox.information(self, "Відгуки", f"Додано нових відгуків: {n}" if n else
                                "Нових відгуків у файлі немає (усі вже імпортовано).")
        self.refresh()

    def _wishes(self):
        self.to_wishes.emit()
        self.accept()
