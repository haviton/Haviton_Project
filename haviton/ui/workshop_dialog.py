"""Вікно «Майстерня моделей»: розробник описує річ словами, агент будує її в Blender, показує з трьох боків;
«що змінити» → нова версія; «Затвердити» → у бібліотеку Haviton і в теку відкритої гри."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QSplitter,
    QVBoxLayout, QWidget,
)

from ..core import workshop
from .bg import run_bg


class WorkshopDialog(QDialog):
    def __init__(self, orc, parent=None):
        super().__init__(parent)
        self.orc = orc
        self.result = None            # workshop.Result останньої спроби
        self.query = ""
        self.why = ""
        self._busy = False
        self._status = ""
        self.setWindowTitle("🛠 Майстерня моделей (Blender)")
        self.resize(1150, 760)
        lay = QVBoxLayout(self)
        intro = QLabel("Опишіть річ для світу гри — агент збудує її в Blender у стилі гри й покаже з трьох боків. "
                       "Напишіть, що змінити, або затвердьте: модель ляже в бібліотеку Haviton і в теку гри. "
                       "<i>Персонажів і тварин краще брати з бібліотек.</i>")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(QLabel("Бібліотека Майстерні"))
        self.lib = QListWidget()
        self.lib.itemClicked.connect(self._show_lib_item)
        ll.addWidget(self.lib, 1)
        self.to_game_btn = QPushButton("➕ Додати вибрану в гру")
        self.to_game_btn.clicked.connect(self._lib_to_game)
        ll.addWidget(self.to_game_btn)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.what = QLineEdit()
        self.what.setPlaceholderText("Що зробити: напр. «хата-мазанка з синіми віконницями», «стіл з лавами»…")
        row.addWidget(self.what, 3)
        self.for_what = QLineEdit()
        self.for_what.setPlaceholderText("Для чого (необов'язково)")
        row.addWidget(self.for_what, 2)
        self.alive = QComboBox()
        self.alive.addItems(["Річ (без руху)", "🧍 Живий: людина", "🐺 Живий: чотирилапе", "🐦 Живий: птах",
                             "⚪ Живий: котиться", "🦘 Живий: стрибає (без рук і ніг)"])
        self.alive.setToolTip("Живий об'єкт: Blender додасть скелет і рухи — стоїть, іде, біжить, стрибає, замах. "
                              "Для персонажів і тварин вмикається сам.")
        row.addWidget(self.alive)
        self.make_btn = QPushButton("🛠 Зробити")
        self.make_btn.setObjectName("primary")
        self.make_btn.clicked.connect(self._make)
        row.addWidget(self.make_btn)
        rl.addLayout(row)
        pics = QHBoxLayout()
        self.pics = []
        for tip in ("Спереду-збоку", "Збоку", "Згори", "У русі (крок)"):
            p = QLabel(tip)
            p.setAlignment(Qt.AlignCenter)
            p.setMinimumSize(220, 165)
            p.setObjectName("card")
            pics.addWidget(p, 1)
            self.pics.append(p)
        rl.addLayout(pics)
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        rl.addWidget(self.status)
        self.feedback = QPlainTextEdit()
        self.feedback.setPlaceholderText("Що змінити? Напр.: «дах вищий і темніший», «вікон три», «додай лаву біля дверей»")
        self.feedback.setMaximumHeight(80)
        rl.addWidget(self.feedback)
        btns = QHBoxLayout()
        self.redo_btn = QPushButton("↺ Переробити за побажанням")
        self.redo_btn.clicked.connect(self._redo)
        self.ok_btn = QPushButton("✓ Затвердити")
        self.ok_btn.setObjectName("primary")
        self.ok_btn.clicked.connect(self._approve)
        close = QPushButton("Закрити")
        close.clicked.connect(self.reject)
        btns.addWidget(self.redo_btn)
        btns.addStretch()
        btns.addWidget(self.ok_btn)
        btns.addWidget(close)
        rl.addLayout(btns)
        split.addWidget(right)
        split.setSizes([260, 890])
        lay.addWidget(split, 1)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(400)
        self._fill_lib()
        self._sync()

    # ------------------------------------------------------------------ допоміжне
    def _blender(self) -> str:
        try:
            b = self.orc.connector("blender")
            return b.find() if b and b.enabled else ""
        except Exception:  # noqa: BLE001
            return ""

    def _sync(self):
        has = self.result is not None and self.result.ok
        self.make_btn.setEnabled(not self._busy)
        self.redo_btn.setEnabled(not self._busy and has)
        self.ok_btn.setEnabled(not self._busy and has)
        self.to_game_btn.setEnabled(self.orc.project is not None and self.lib.currentItem() is not None)
        if not self._blender():
            self.status.setText("Blender не знайдено — увімкніть роз'єм «Blender» і вкажіть шлях до blender.exe.")
            self.make_btn.setEnabled(False)

    def _tick(self):
        if self._busy and self._status:
            self.status.setText("⏳ " + self._status)

    def _fill_lib(self):
        self.lib.clear()
        for m in workshop.library_items():
            it = QListWidgetItem(f"{m.get('query', Path(m['dir']).name)}")
            it.setData(Qt.UserRole, m)
            it.setToolTip(f"{m.get('made', '')} · {m.get('triangles', 0)} трикутників")
            self.lib.addItem(it)

    def _show_shots(self, paths):
        for lbl, p in zip(self.pics, list(paths) + [None, None, None, None], strict=False):
            pm = QPixmap(str(p)) if p and Path(p).is_file() else QPixmap()
            if pm.isNull():
                lbl.setText("—")
                lbl.setPixmap(QPixmap())
            else:
                lbl.setPixmap(pm.scaled(lbl.width(), lbl.height(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _show_lib_item(self, item):
        m = item.data(Qt.UserRole) or {}
        self._show_shots([str(Path(m["dir"]) / s) for s in m.get("shots", [])])
        self.status.setText(f"З бібліотеки: «{m.get('query', '')}» · {m.get('made', '')}")
        self._sync()

    def _lib_to_game(self):
        it = self.lib.currentItem()
        if not it or not self.orc.project:
            return
        rel = workshop.to_game(it.data(Qt.UserRole), self.orc.project.root)
        self.status.setText(f"✓ Додано в гру: {rel}")

    # ------------------------------------------------------------------ робота
    def _start(self, feedback: str = "", prev: str = ""):
        exe = self._blender()
        if not exe or self._busy:
            return
        ai = self.orc.connector("ai_model")
        prov, model, key = ai.value("provider"), ai.value("model"), ai.value("api_key")
        from ..core.ai_client import ask, ask_images, sees_images

        def ask_fn(system, messages):
            r = ask(prov, model, key, system, messages, max_tokens=4000, timeout=300)
            if not r.ok:
                raise RuntimeError(r.text)
            return r.text

        see_fn = None
        if sees_images(str(prov)):
            def see_fn(prompt, images):
                r = ask_images(prov, model, key, "Ти художник ігор.", prompt, images, max_tokens=300)
                return r.text if r.ok else ""
        style = ""
        if self.orc.passport:
            style = str(self.orc.passport.values.get("visual_style") or "")
        out = (Path(self.orc.project.root) / "agent" / "workshop") if self.orc.project else \
            workshop.library_dir().parent / "workshop_tmp"
        self._busy = True
        self._status = "агент починає"
        self._sync()

        def say(t):
            self._status = t

        alive = {i + 1: k for i, k in enumerate(workshop.MOTION)}.get(self.alive.currentIndex(), "")

        def job():
            return workshop.build(ask_fn, exe, self.query, self.why, out, style, feedback=feedback, prev_script=prev,
                                  see=see_fn, say=say, alive=alive)

        def done(res, err):
            self._busy = False
            if err or res is None or not res.ok:
                why = str(err) if err else "; ".join(getattr(res, "notes", []) or [])
                self.status.setText(f"⚠ Не вийшло: {why[:300]}")
            else:
                self.result = res
                self._show_shots(res.shots)
                extra = f" · око агента: {res.notes[-1]}" if res.notes else ""
                self.status.setText(f"✓ Готово за {res.seconds:.0f} с · {res.triangles} трикутників · розмір "
                                    f"{' × '.join(str(v) for v in res.size_m)} м{extra}. Затвердьте або напишіть, "
                                    "що змінити.")
            self._sync()

        run_bg(job, done)

    def _make(self):
        self.query = self.what.text().strip()
        self.why = self.for_what.text().strip()
        if self.query and self.alive.currentIndex() == 0:
            kind = workshop.living_kind(self.query)       # персонаж чи тварина — живий сам
            if kind in workshop.MOTION:
                self.alive.setCurrentIndex(workshop.MOTION.index(kind) + 1)
        if self.query:
            self.result = None
            self._start()

    def _redo(self):
        fb = self.feedback.toPlainText().strip()
        if self.result and fb:
            self._start(fb, self.result.script)

    def _approve(self):
        if not (self.result and self.result.ok):
            return
        workshop.save_to_library(self.result, self.query, self.why)
        msg = "✓ Модель у бібліотеці Майстерні"
        if self.orc.project:
            rel = workshop.to_game(self.result, self.orc.project.root)
            msg += f" і в грі ({rel}) — агент поставить її на рівень під час будівництва"
        self.status.setText(msg)
        self.feedback.clear()
        self._fill_lib()
        self._sync()
