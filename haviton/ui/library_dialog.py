"""Бібліотека ресурсів: пошук і завантаження моделей, текстур і звуків у папку гри."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout,
)

from ..connectors.library import _get


class _Sig(QObject):
    done = Signal(object, object)   # результат, помилка


class _Job(QRunnable):
    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.sig = _Sig()

    def run(self):
        try:
            self.sig.done.emit(self.fn(*self.args), None)
        except Exception as exc:  # noqa: BLE001
            self.sig.done.emit(None, exc)


class LibraryDialog(QDialog):
    def __init__(self, orchestrator, start: str = "polyhaven", log=None, parent=None):
        super().__init__(parent)
        self.orc = orchestrator
        self.log = log or (lambda _t: None)
        self.pool = QThreadPool.globalInstance()
        self.jobs: list[_Job] = []
        self.assets = []
        self.setWindowTitle("Бібліотека ресурсів")
        self.resize(980, 660)

        root = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.source = QComboBox()
        self.kinds: list[tuple[str, str]] = []
        for cid, kind, label in (("polyhaven", "models", "🧊 Poly Haven · 3D-моделі"),
                                 ("polyhaven", "textures", "🧱 Poly Haven · текстури"),
                                 ("polyhaven", "hdris", "🌅 Poly Haven · небо (HDRI)"),
                                 ("ambientcg", "textures", "🪵 ambientCG · текстури (CC0)"),
                                 ("ambientcg", "hdris", "🌄 ambientCG · небо (HDRI)"),
                                 ("ambientcg", "models", "🪨 ambientCG · 3D-моделі"),
                                 ("polypizza", "models", "🍕 Poly Pizza · моделі Kenney, Quaternius"),
                                 ("sketchfab", "models", "🗿 Sketchfab · 3D-моделі (CC)"),
                                 ("openverse", "textures", "🌐 Openverse · зображення"),
                                 ("openverse", "sounds", "🌐 Openverse · звуки й музика"),
                                 ("freesound", "sounds", "🔊 Freesound · звуки")):
            c = self.orc.connector(cid)
            if c and c.enabled:
                self.kinds.append((cid, kind))
                self.source.addItem(label)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Що шукаємо? Наприклад: barrel, rock, wood, footsteps, door")
        self.query.returnPressed.connect(self.search)
        btn = QPushButton("Шукати")
        btn.setObjectName("primary")
        btn.clicked.connect(self.search)
        bar.addWidget(self.source)
        bar.addWidget(self.query, 1)
        bar.addWidget(btn)
        root.addLayout(bar)

        gen = QHBoxLayout()
        self.gen_source = QComboBox()
        kinds = {"models": "3D-модель", "sounds": "звук", "textures": "текстура"}
        self.generators = [c for c in (self.orc.connector(x) for x in ("meshy", "tripo", "elevenlabs", "openai_images",
                                                                         "stability")) if c and c.enabled]
        for c in self.generators:
            self.gen_source.addItem(f"{c.icon} {c.name} · {kinds.get(getattr(c, 'GENERATES', ''), 'ресурс')}")
        self.gen_prompt = QLineEdit()
        self.gen_prompt.setPlaceholderText("✨ Створити з тексту: «old wooden pirate chest», «creaking door» …")
        self.gen_prompt.returnPressed.connect(self.generate)
        self.btn_gen = QPushButton("✨ Створити")
        self.btn_gen.clicked.connect(self.generate)
        gen.addWidget(self.gen_source)
        gen.addWidget(self.gen_prompt, 1)
        gen.addWidget(self.btn_gen)
        blender = self.orc.connector("blender")
        self.btn_blender = QPushButton("🟠 Підготувати моделі (Blender)")
        self.btn_blender.setToolTip("FBX/OBJ → .glb для гри; надто важкі моделі — спростити")
        self.btn_blender.clicked.connect(self.prepare_models)
        self.btn_blender.setVisible(bool(blender and blender.enabled))
        gen.addWidget(self.btn_blender)
        if self.generators or self.btn_blender.isVisible():
            root.addLayout(gen)
        else:
            for w in (self.gen_source, self.gen_prompt, self.btn_gen):
                w.hide()

        self.status = QLabel("Пошук англійською дає найкращі результати.")
        self.status.setObjectName("muted")
        root.addWidget(self.status)

        self.list = QListWidget()
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setIconSize(QSize(128, 128))
        self.list.setGridSize(QSize(170, 190))
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setWordWrap(True)
        self.list.setSpacing(6)
        self.list.currentRowChanged.connect(self._selected)
        root.addWidget(self.list, 1)

        bottom = QHBoxLayout()
        self.details = QLabel("")
        self.details.setWordWrap(True)
        self.credit = QLabel("")
        self.credit.setObjectName("muted")
        self.btn_get = QPushButton("↓  Завантажити в гру")
        self.btn_get.setObjectName("primary")
        self.btn_get.setEnabled(False)
        self.btn_get.clicked.connect(self.download)
        close = QPushButton("Закрити")
        close.clicked.connect(self.accept)
        bottom.addWidget(self.details, 1)
        bottom.addWidget(self.credit)
        bottom.addWidget(self.btn_get)
        bottom.addWidget(close)
        root.addLayout(bottom)

        for i, (cid, _k) in enumerate(self.kinds):
            if cid == start:
                self.source.setCurrentIndex(i)
                break
        self.source.currentIndexChanged.connect(self._source_changed)
        self._source_changed()

    # ------------------------------------------------------------------
    def _current(self):
        if not self.kinds:
            return None, None
        cid, kind = self.kinds[self.source.currentIndex()]
        return self.orc.connector(cid), kind

    def _source_changed(self, *_):
        conn, _k = self._current()
        credit_lines = {"polyhaven": "Powered by Poly Haven", "freesound": "Звуки з Freesound.org",
                   "ambientcg": "Матеріали з ambientCG.com (CC0)", "openverse": "Пошук Openverse — автори в титрах",
                   "sketchfab": "Моделі з Sketchfab — автори в титрах", "polypizza": "Моделі з Poly Pizza"}
        self.credit.setText(credit_lines.get(conn.id, conn.name) if conn else "")
        if not conn:
            self.status.setText("Увімкніть бібліотеку в каталозі роз'ємів: Poly Haven, ambientCG, Openverse, "
                                "Poly Pizza, Sketchfab чи Freesound.")
        elif conn.check().status.name == "NOT_CONFIGURED":
            self.status.setText(f"{conn.name}: {conn.check().message}")

    def _run(self, fn, done, *args):
        job = _Job(fn, *args)
        job.sig.done.connect(done)
        self.jobs.append(job)
        self.pool.start(job)

    def search(self):
        conn, kind = self._current()
        if not conn:
            return
        q = self.query.text().strip()
        self.status.setText("Шукаю…")
        self.list.clear()
        self.assets = []
        self._run(conn.search, self._found, q, kind)

    def _found(self, result, error):
        if error:
            self.status.setText(f"Помилка пошуку: {error}")
            return
        self.assets = result or []
        self.status.setText(f"Знайдено: {len(self.assets)}" if self.assets else "Нічого не знайдено — спробуйте інше слово англійською")
        for a in self.assets:
            it = QListWidgetItem(("🔊 " if a.kind == "sounds" else "") + a.name)
            it.setToolTip(f"{a.name}\nАвтор: {a.author}\nЛіцензія: {a.license}\n{a.info}")
            it.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            self.list.addItem(it)
            if a.thumb_url:
                self._run(lambda url=a.thumb_url: _get(url, timeout=20, raw=True),
                          lambda data, err, item=it: self._thumb(item, data, err))

    def _thumb(self, item, data, err):
        if err or not data:
            return
        img = QImage.fromData(data)
        if not img.isNull():
            item.setIcon(QIcon(QPixmap.fromImage(img).scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation)))

    def _selected(self, row):
        ok = 0 <= row < len(self.assets) and self.orc.project is not None
        self.btn_get.setEnabled(ok)
        if 0 <= row < len(self.assets):
            a = self.assets[row]
            self.details.setText(f"<b>{a.name}</b> · {a.author or '—'} · ліцензія {a.license}<br>"
                                 f"<span style='color:gray'>{a.info}</span>")

    def download(self):
        row = self.list.currentRow()
        conn, _k = self._current()
        if not (0 <= row < len(self.assets)) or not self.orc.project:
            return
        a = self.assets[row]
        self.status.setText(f"Завантажую «{a.name}»…")
        self.btn_get.setEnabled(False)
        self._run(conn.download, lambda res, err, asset=a: self._downloaded(asset, res, err), a, self.orc.project.root)

    def _downloaded(self, asset, files, err):
        self.btn_get.setEnabled(True)
        if err:
            self.status.setText(f"Не вдалося завантажити: {err}")
            return
        rel = files[0].relative_to(self.orc.project.root) if files else ""
        self.status.setText(f"✓ «{asset.name}» додано в гру: {rel} (файлів: {len(files)})")
        self.log(f"Ресурс «{asset.name}» ({asset.license}) додано: {rel}")

    def generate(self):
        if not self.generators or not self.orc.project:
            return
        prompt = self.gen_prompt.text().strip()
        if not prompt:
            self.gen_prompt.setFocus()
            return
        conn = self.generators[self.gen_source.currentIndex()]
        self.btn_gen.setEnabled(False)
        slow = getattr(conn, "GENERATES", "") == "models"
        self.status.setText(f"✨ {conn.name} створює «{prompt}»… " +
                            ("3D-модель — зазвичай 1–4 хвилини." if slow else "кілька секунд."))
        self._run(lambda: conn.generate(prompt, self.orc.project.root), self._generated)

    def _generated(self, files, err):
        self.btn_gen.setEnabled(True)
        if err:
            self.status.setText(f"Не вдалося створити: {err}")
            return
        rel = files[0].relative_to(self.orc.project.root) if files else ""
        self.status.setText(f"✓ Створено й додано в гру: {rel}")
        self.log(f"✨ Згенеровано ресурс: {rel}")

    def prepare_models(self):
        conn = self.orc.connector("blender")
        if not conn or not self.orc.project:
            return
        todo = conn.candidates(self.orc.project.root)
        if not todo:
            self.status.setText("🟠 Усі моделі гри вже в форматі .glb і не надто важкі — Blender не потрібен.")
            return
        self.btn_blender.setEnabled(False)
        self.status.setText(f"🟠 Blender обробляє моделей: {len(todo)}…")
        self._run(lambda: conn.process(self.orc.project.root), self._prepared)

    def _prepared(self, files, err):
        self.btn_blender.setEnabled(True)
        if err:
            self.status.setText(f"Blender: {err}")
            return
        self.status.setText(f"✓ Blender підготував моделей: {len(files)}" +
                            (" — " + ", ".join(p.name for p in files[:4]) if files else ""))
        self.log(f"🟠 Blender: підготовлено моделей {len(files)}")

    def wait(self, ms=60000):
        return self.pool.waitForDone(ms)
