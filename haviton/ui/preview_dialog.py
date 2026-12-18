"""Вікно «Пробний кадр світу»: знімок із тих самих файлів, що підуть у гру, список фактичних ресурсів,
поле правок і «Підтвердити». Попередні кадри можна погортати."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout,
)

from ..core import world_preview as wp
from .audio import Player

KIND = {"texture": "🧱 текстура", "model": "🧊 модель", "music": "🎵 музика", "sound": "🔊 звук", "sky": "🌅 небо"}


class PreviewDialog(QDialog):
    """result: «approve» — підтверджено; «change» — правки (self.feedback); «choose» — відкрити ручний вибір."""

    def __init__(self, root: Path, parent=None):
        super().__init__(parent)
        self.root = Path(root)
        self.result_kind = ""
        self.feedback = ""
        self.player = Player(self)
        self.setWindowTitle("👁 Пробний кадр світу")
        self.resize(1100, 820)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        intro = QLabel("Так виглядатиме світ гри: Godot зняв сцену з <b>тих самих файлів</b>, що підуть у гру. "
                       "Червоні куби з написом «НЕ ЗАВАНТАЖЕНО» — того бракує. Напишіть, що змінити, або підтвердьте.")
        intro.setWordWrap(True)
        top.addWidget(intro, 1)
        self.rounds = QComboBox()
        self.rounds.setToolTip("Попередні кадри — до кожного можна повернутися поглядом")
        self.rounds.currentIndexChanged.connect(self._show_round)
        top.addWidget(self.rounds)
        lay.addLayout(top)
        pics = QHBoxLayout()
        self.pic_hero = QLabel("")
        self.pic_top = QLabel("")
        for p, tip in ((self.pic_hero, "Очима героя"), (self.pic_top, "Згори")):
            p.setAlignment(Qt.AlignCenter)
            p.setMinimumSize(420, 236)
            p.setToolTip(tip)
            p.setObjectName("card")
            pics.addWidget(p, 1)
        lay.addLayout(pics)
        self.note = QLabel("")
        self.note.setObjectName("muted")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["", "Що", "Для чого", "Назва · звідки", "На кадрі"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.cellDoubleClicked.connect(self._play_row)
        lay.addWidget(self.table, 1)
        self.listen = QPushButton("▶ Послухати вибраний звук")
        self.listen.clicked.connect(lambda: self._play_row(self.table.currentRow(), 0))
        lay.addWidget(self.listen)
        lay.addWidget(QLabel("<b>Що змінити?</b> Напишіть своїми словами — агент знайде справжні ресурси в роз'ємах "
                             "і зніме новий кадр:"))
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("Напр.: трава темніша, замість ялинок берези, небо вечірнє, музика спокійніша")
        self.edit.setFixedHeight(70)
        lay.addWidget(self.edit)
        bottom = QHBoxLayout()
        b_choose = QPushButton("🎨 Вибрати вручну…")
        b_choose.setToolTip("Відкрити вітрину варіантів для кожного ресурсу (свій файл, генерація)")
        b_choose.clicked.connect(lambda: self._finish("choose"))
        bottom.addWidget(b_choose)
        bottom.addStretch()
        b_later = QPushButton("Пізніше")
        b_later.clicked.connect(self.reject)
        self.b_change = QPushButton("↻ Змінити й показати новий кадр")
        self.b_change.clicked.connect(self._change)
        b_ok = QPushButton("✓ Підтвердити — будувати гру")
        b_ok.setObjectName("primary")
        b_ok.clicked.connect(lambda: self._finish("approve"))
        bottom.addWidget(b_later)
        bottom.addWidget(self.b_change)
        bottom.addWidget(b_ok)
        lay.addLayout(bottom)
        self._load()

    # ------------------------------------------------------------------
    def _load(self) -> None:
        rounds = wp.load_state(self.root).get("rounds") or []
        self.rounds.blockSignals(True)
        self.rounds.clear()
        for r in rounds:
            fb = f" · «{r['feedback'][:30]}…»" if r.get("feedback") else ""
            self.rounds.addItem(f"Кадр №{r.get('n')} · {r.get('time', '')}{fb}", r)
        self.rounds.blockSignals(False)
        if rounds:
            self.rounds.setCurrentIndex(len(rounds) - 1)
            self._show_round(len(rounds) - 1)
        else:
            self.note.setText("Кадру ще немає — агент зніме його перед будівництвом.")

    def _show_round(self, idx: int) -> None:
        r = self.rounds.itemData(idx)
        if not isinstance(r, dict):
            return
        imgs = [self.root / p for p in r.get("images") or []]
        for lab, path in zip((self.pic_hero, self.pic_top), imgs + [None, None], strict=False):
            if path and path.is_file():
                pm = QPixmap(str(path))
                lab.setPixmap(pm.scaled(520, 292, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                lab.setPixmap(QPixmap())
                lab.setText("знімка немає")
        items = r.get("items") or []
        miss = [i for i in items if not i.get("ok")]
        self.note.setText((f"Причина без знімка: {r['why']}. " if r.get("why") else "")
                          + f"Ресурсів: {len(items)}, є в грі: {len(items) - len(miss)}"
                          + (f", не завантажено: {len(miss)}" if miss else "")
                          + (f" · правки до цього кадру: «{r['feedback']}»" if r.get("feedback") else ""))
        self.table.setRowCount(len(items))
        for row, it in enumerate(items):
            cells = ["✓" if it.get("ok") else "✗", KIND.get(it.get("kind"), it.get("kind", "")), it.get("what", ""),
                     f"{it.get('name', '')}" + (f" · {it['source']}" if it.get("source") else ""),
                     it.get("on_frame", "")]
            for col, text in enumerate(cells):
                cell = QTableWidgetItem(str(text))
                if col == 0:
                    cell.setForeground(QColor("#2e9e5b") if it.get("ok") else QColor("#e5484d"))
                cell.setData(Qt.UserRole, it)
                cell.setToolTip(it.get("file") or "файлу немає")
                self.table.setItem(row, col, cell)
        self.table.resizeColumnsToContents()

    def _play_row(self, row: int, _col: int) -> None:
        cell = self.table.item(row, 0) if row >= 0 else None
        it = cell.data(Qt.UserRole) if cell else None
        if isinstance(it, dict) and it.get("kind") in ("music", "sound") and it.get("file"):
            self.player.toggle(str(self.root / it["file"]))

    def _change(self) -> None:
        text = self.edit.toPlainText().strip()
        if not text:
            self.edit.setFocus()
            self.edit.setPlaceholderText("Напишіть, що змінити, — і натисніть ще раз")
            return
        self.feedback = text
        self._finish("change")

    def _finish(self, kind: str) -> None:
        self.player.stop()
        self.result_kind = kind
        self.accept()
