"""Вітрина ресурсів: для кожної потреби гри — 3–4 варіанти з роз'ємів; людина вибирає, ★ — порада агента."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThreadPool
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ..connectors.library import _get
from ..core import resources
from .library_dialog import _Job

AGENT_ITEM = "🤖  Хай вибере агент"
SKIP_ITEM = "🚫  Обійтися без цього"
# хто вміє створити ресурс, якого немає в бібліотеках (роз'єми з ключем)
MAKERS = {"model": ("tripo", "meshy"), "texture": ("openai_images", "stability"), "sound": ("elevenlabs",)}
MAKER_PROMPT = {"model": "{q}, stylized low poly game asset, single object",
                "texture": "{q}, seamless tileable texture, top-down view, game material", "sound": "{q}"}


class _Row(QFrame):
    """Одна потреба: заголовок і стрічка варіантів."""

    def __init__(self, dialog: "ResourceDialog", row: dict):
        super().__init__()
        self.dialog, self.row = dialog, row
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        head = QHBoxLayout()
        title = QLabel(f"<b>{resources.KIND_TITLE.get(row['kind'], row['kind'])}</b> — {row.get('why') or ''} "
                       f"<span style='color:gray'>(«{row['query']}»)</span>")
        title.setWordWrap(True)
        head.addWidget(title, 1)
        self.btn_listen = QPushButton("▶ Послухати")
        self.btn_listen.setToolTip("Грає вибраний варіант прямо тут; ще раз — стоп. Подвійний клік по варіанту — теж")
        self.btn_listen.clicked.connect(self._listen)
        self.btn_listen.setVisible(row["kind"] in ("music", "sound"))
        head.addWidget(self.btn_listen)
        btn_change = QPushButton("✎ Що змінити")
        btn_change.setToolTip("Напишіть своїми словами («спокійніше», «без барабанів», «темніша трава») — "
                              "агент знайде нові 3 варіанти")
        btn_change.clicked.connect(self._change)
        head.addWidget(btn_change)
        btn_other = QPushButton("Інше слово…")
        btn_other.setToolTip("Пошукати інші варіанти за своїм словом (англійською)")
        btn_other.clicked.connect(self._other)
        head.addWidget(btn_other)
        btn_own = QPushButton("📂 Свій файл")
        btn_own.setToolTip("Вказати файл з комп'ютера: " + ", ".join(resources.FILE_TYPES.get(row["kind"], ())))
        btn_own.clicked.connect(self._own)
        head.addWidget(btn_own)
        self.maker = dialog.maker_for(row["kind"])
        if self.maker is not None:
            btn_gen = QPushButton("✨ Згенерувати")
            btn_gen.setToolTip(f"Створити в {self.maker.name} за описом — витрачає кредити сервісу")
            btn_gen.clicked.connect(self._generate)
            head.addWidget(btn_gen)
        lay.addLayout(head)
        self.empty = QLabel("")
        self.empty.setWordWrap(True)
        self.empty.setObjectName("muted")
        lay.addWidget(self.empty)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setFlow(QListWidget.LeftToRight)
        self.list.setWrapping(False)
        self.list.setIconSize(QSize(96, 96))
        self.list.setGridSize(QSize(150, 150))
        self.list.setFixedHeight(170)
        self.list.setWordWrap(True)
        self.list.setMovement(QListWidget.Static)
        self.list.itemDoubleClicked.connect(lambda _it: self._listen())
        self.list.currentRowChanged.connect(lambda _r: self._show_pick())
        lay.addWidget(self.list)
        self.picked = QLabel("")
        self.picked.setObjectName("muted")
        lay.addWidget(self.picked)
        self.fill()

    def fill(self) -> None:
        self.list.clear()
        agent = QListWidgetItem(AGENT_ITEM)
        agent.setData(Qt.UserRole, None)
        self.list.addItem(agent)
        skip = QListWidgetItem(SKIP_ITEM)
        skip.setToolTip("Гра обійдеться без цього: проста фігура замість моделі, вбудований звук чи колір")
        skip.setData(Qt.UserRole, resources.SKIP)
        self.list.addItem(skip)
        star = self.row.get("star")
        if not self.row.get("options"):
            self.empty.setText("Нічого схожого в підключених бібліотеках не знайшлося. Спробуйте «Інше слово…», "
                               "«📂 Свій файл»" + (", «✨ Згенерувати»" if self.maker is not None else "")
                               + " або «🚫 Обійтися без цього» — агент не підставлятиме щось інше.")
        else:
            self.empty.setText("")
        for i, o in enumerate(self.row.get("options") or []):
            secs = f"\n{o['seconds']:.0f} с" if o.get("seconds") else ""
            text = ("★ " if i == star else "") + (o.get("name") or "")[:40] + secs + "\n" + (("📂 ваш файл" if (o.get("source") or "ваш файл") == "ваш файл" else "✨ " + o["source"])
                                                          if o.get("lib") == resources.LOCAL else o.get("lib", ""))
            it = QListWidgetItem(("🔊 " if self.row["kind"] in ("music", "sound") else "") + text)
            it.setToolTip(f"{o.get('name', '')}\nавтор: {o.get('author') or '—'} · ліцензія: {o.get('license', '')}\n"
                          f"{o.get('info', '')}")
            it.setData(Qt.UserRole, i)
            self.list.addItem(it)
            if o.get("thumb_url") and self.row["kind"] in ("texture", "model", "sky"):
                self.dialog.run(lambda url=o["thumb_url"]: _get(url, timeout=20, raw=True),
                                lambda data, err, item=it: self._thumb(item, data, err))
        self.list.setCurrentRow(star + 2 if isinstance(star, int) else 0)
        self._show_pick()

    def _thumb(self, item, data, err) -> None:
        if err or not data:
            return
        img = QImage.fromData(data)
        if not img.isNull():
            try:
                item.setIcon(QIcon(QPixmap.fromImage(img)))
            except RuntimeError:        # вікно вже закрили
                pass

    def pick(self):
        it = self.list.currentItem()
        idx = it.data(Qt.UserRole) if it else None
        if idx == resources.SKIP:
            return resources.SKIP
        opts = self.row.get("options") or []
        return opts[idx] if isinstance(idx, int) and 0 <= idx < len(opts) else resources.AUTO

    def add_option(self, opt: dict) -> None:
        """Свій чи згенерований файл — першим варіантом і одразу вибраним."""
        self.row["options"] = [opt] + list(self.row.get("options") or [])
        star = self.row.get("star")
        self.row["star"] = star + 1 if isinstance(star, int) else None
        self.fill()
        self.list.setCurrentRow(2)

    def _own(self) -> None:
        kind = self.row["kind"]
        types = " ".join("*" + e for e in resources.FILE_TYPES.get(kind, ()))
        path, _f = QFileDialog.getOpenFileName(self, "Свій файл", "", f"Підходить ({types})")
        if not path:
            return
        try:
            opt = resources.own_file(self.dialog.root, kind, path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Свій файл", f"Не вдалося взяти файл: {exc}")
            return
        self.add_option(opt)

    def _generate(self) -> None:
        q, ok = QInputDialog.getText(self, "✨ Згенерувати", f"Опис англійською (створить {self.maker.name}, "
                                     "витрачає кредити сервісу):", text=self.row["query"])
        if ok and q.strip():
            self.dialog.generate(self, self.maker, q.strip())

    def _show_pick(self) -> None:
        p = self.pick()
        if p == resources.SKIP:
            text = "Вибрано: обійтися без цього"
        elif isinstance(p, dict):
            text = f"Вибрано: «{p.get('name', '')}»" + (f" · {p['author']}" if p.get("author") else "") \
                + (f" · {p['license']}" if p.get("license") else "")
        else:
            text = "Вибере агент"
        self.picked.setText(text)

    def _listen(self) -> None:
        if self.row["kind"] not in ("music", "sound"):
            return
        p = self.pick()
        if not isinstance(p, dict):
            return
        src = p.get("preview_url") or ""
        if p.get("lib") == resources.LOCAL:
            own = self.dialog.root / resources.OWN_DIR / p.get("id", "")
            src = str(next((f for f in sorted(own.glob("*")) if f.is_file()), "")) if own.is_dir() else ""
        if src:
            playing = self.dialog.player.toggle(src)
            self.btn_listen.setText("■ Стоп" if playing else "▶ Послухати")

    def _change(self) -> None:
        text, ok = QInputDialog.getText(self, "✎ Що змінити", "Що змінити? (своїми словами)")
        if ok and text.strip():
            self.dialog.change(self, text.strip())

    def _other(self) -> None:
        word, ok = QInputDialog.getText(self, "Інше слово", "Що шукати (англійською)?", text=self.row["query"])
        if ok and word.strip():
            self.dialog.research(self, word.strip())


class ResourceDialog(QDialog):
    def __init__(self, orchestrator, parent=None):
        super().__init__(parent)
        self.orc = orchestrator
        self.root = orchestrator.project.root
        self.pool = QThreadPool.globalInstance()
        self.jobs: list[_Job] = []
        from .audio import Player
        self.player = Player(self)
        self.setWindowTitle("🎨 Вибір ресурсів гри")
        self.resize(980, 720)
        lay = QVBoxLayout(self)
        intro = QLabel("Агент знайшов варіанти для кожної потреби гри. <b>★</b> — що радить агент. Клацніть варіант, "
                       "який подобається, або лишіть «Хай вибере агент». Вибране запам'ятовується і не зміниться на "
                       "наступних колах, поки ви самі не скинете вибір (меню «Гра → Ресурси гри»).")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        self.body = QVBoxLayout(body)
        self.rows: list[_Row] = []
        for row in resources.load_candidates(self.root):
            r = _Row(self, row)
            self.rows.append(r)
            self.body.addWidget(r)
        if not self.rows:
            self.body.addWidget(QLabel("Варіантів поки немає — агент покаже їх перед будівництвом."))
        self.body.addStretch()
        scroll.setWidget(body)
        lay.addWidget(scroll, 1)
        bottom = QHBoxLayout()
        bottom.addWidget(QLabel("Надалі ресурси:"))
        self.mode = QComboBox()
        for key, title in resources.MODES.items():
            self.mode.addItem(title, key)
        self.mode.setCurrentIndex(max(0, self.mode.findData(resources.mode(self.root))))
        bottom.addWidget(self.mode)
        bottom.addStretch()
        self.status = QLabel("")
        self.status.setObjectName("muted")
        bottom.addWidget(self.status)
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.clicked.connect(self.reject)
        btn_ok = QPushButton("✓ Затвердити вибране")
        btn_ok.setObjectName("primary")
        btn_ok.clicked.connect(self._done)
        bottom.addWidget(btn_cancel)
        bottom.addWidget(btn_ok)
        lay.addLayout(bottom)

    def change(self, row_widget: _Row, text: str) -> None:
        """«✎ Що змінити»: слова людини → ШІ дає англійські слова пошуку → нові 3 варіанти з роз'ємів."""
        row = row_widget.row
        ai = self.orc.connector("ai_model")
        self.status.setText("✎ Агент розуміє правку…")

        def work():
            from ..core.ai_client import ask
            prompt = (f"Ресурс гри: {resources.KIND_TITLE.get(row['kind'], row['kind'])} — {row.get('why', '')}. "
                      f"Шукали «{row['query']}». Людина хоче змінити: «{text}». Дай нові слова для пошуку в "
                      "бібліотеках ресурсів — англійською, 1–5 слів, лише їх, без лапок і пояснень.")
            try:
                r = ask(ai.value("provider"), ai.value("model"), ai.value("api_key"),
                        "Ти підбираєш ресурси для гри.", [{"role": "user", "content": prompt}], max_tokens=40,
                        timeout=90)
                words = r.text.strip().strip('"«»').splitlines()[0][:60] if r.ok and r.text.strip() else ""
            except Exception:  # noqa: BLE001
                words = ""
            return words or text

        def done(words, err):
            self.status.setText("")
            if err or not words:
                return
            self.research(row_widget, words)

        self.run(work, done)

    def maker_for(self, kind: str):
        """Перший підключений роз'єм, що вміє створити ресурс цього типу (або None)."""
        for cid in MAKERS.get(kind, ()):
            try:
                c = self.orc.connector(cid)
            except StopIteration:
                continue
            try:
                if c.enabled and c.check().status.name == "READY":
                    return c
            except Exception:  # noqa: BLE001
                continue
        return None

    def generate(self, row_widget: _Row, maker, query: str) -> None:
        kind = row_widget.row["kind"]
        root = self.root
        self.status.setText(f"✨ {maker.name} створює «{query}»… (до кількох хвилин)")

        def work():
            prompt = MAKER_PROMPT.get(kind, "{q}").format(q=query)
            kw = {"duration": 3.0} if kind == "sound" else {}
            files = [Path(f) for f in maker.generate(prompt, root, **kw)]
            opt = resources.stage_files(root, kind, files, query, maker.name, author=maker.name,
                                        license_="згенеровано для вашої гри")
            for f in files:                     # оригінал уже в agent/own — у гру піде під час будівництва
                try:
                    f.unlink()
                    if f.parent != root / "assets" / "sounds" and not any(f.parent.iterdir()):
                        f.parent.rmdir()
                except OSError:
                    pass
            return opt

        def done(opt, err):
            if err or not opt:
                self.status.setText(f"{maker.name}: не вдалося — {err}")
                return
            self.status.setText(f"✨ Готово: «{query}» з {maker.name}")
            try:
                row_widget.add_option(opt)
            except RuntimeError:
                pass

        self.run(work, done)

    def run(self, fn, done) -> None:
        job = _Job(fn)
        job.sig.done.connect(done)
        self.jobs.append(job)
        self.pool.start(job)

    def research(self, row_widget: _Row, word: str) -> None:
        """Нові варіанти за словом людини з тих самих роз'ємів."""
        kind = row_widget.row["kind"]
        ids = {"texture": ("ambientcg", "polyhaven"), "model": ("polypizza", "sketchfab", "polyhaven"),
               "sky": ("polyhaven",)}.get(kind, ("freesound", "openverse"))
        lib_kind = {"texture": "textures", "model": "models", "sky": "hdris"}.get(kind, "sounds")
        conns = []
        for cid in ids:
            try:
                c = self.orc.connector(cid)
            except StopIteration:
                continue
            if c.enabled and c.check().status.name == "READY":
                conns.append(c)
        self.status.setText(f"Шукаю «{word}»…")

        def work():
            from ..connectors.library import license_ok
            out = []
            for c in conns:
                try:
                    found = c.search(word, lib_kind, 6)
                except Exception:  # noqa: BLE001
                    continue
                out += [resources.asset_to_dict(c.id, a) for a in found if license_ok(a.license)][:2]
            return out[:resources.PER_NEED]

        def done(opts, err):
            if err or not opts:
                self.status.setText(f"За словом «{word}» нічого не знайшлося")
                return
            self.status.setText("")
            row_widget.row.update(query=word, options=opts, star=None)
            row_widget.fill()
            row_widget.list.setCurrentRow(2)

        self.run(work, done)

    def done(self, r) -> None:      # noqa: D401 — зупинити звук, коли вікно закривається
        self.player.stop()
        super().done(r)

    def _done(self) -> None:
        picks = {r.row["key"]: r.pick() for r in self.rows}
        resources.choose(self.root, picks, self.mode.currentData())
        self.accept()


class GameResourcesDialog(QDialog):
    """«Ресурси гри»: що в грі, для чого, звідки, автор і ліцензія; замінити чи прибрати."""

    def __init__(self, orchestrator, log=lambda _t: None, parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget
        self.orc = orchestrator
        self.root = orchestrator.project.root
        self.log = log
        self.setWindowTitle("🎨 Ресурси гри")
        self.resize(1000, 600)
        lay = QVBoxLayout(self)
        intro = QLabel("Усе, що агент чи ви взяли в гру з роз'ємів. ✋ — вибрали ви. «Замінити» — на наступному "
                       "будівництві агент покаже нові варіанти; «Прибрати» — гра візьме просту фігуру чи свій звук "
                       "(файл переноситься в agent/removed, його можна повернути). Зміни видно після нового кола.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Для чого", "Назва", "Звідки", "Автор", "Ліцензія", "Файл"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.summary = QLabel("")
        self.summary.setObjectName("muted")
        row.addWidget(self.summary, 1)
        b_rep = QPushButton("↺ Замінити")
        b_rep.clicked.connect(self._replace)
        b_rem = QPushButton("🗑 Прибрати")
        b_rem.clicked.connect(self._remove)
        b_close = QPushButton("Закрити")
        b_close.clicked.connect(self.accept)
        for b in (b_rep, b_rem, b_close):
            row.addWidget(b)
        lay.addLayout(row)
        self.fill()

    def fill(self) -> None:
        from PySide6.QtWidgets import QTableWidgetItem
        self.items = resources.game_items(self.root)
        self.table.setRowCount(len(self.items))
        for r, it in enumerate(self.items):
            title = resources.KIND_TITLE.get(it["kind"], "📦 Ресурс")
            vals = [f"{'✋ ' if it.get('by_person') else ''}{title} — {it['why']}", it["name"], it["source"],
                    it["author"] or "—", it["license"] or "—", it["file"]]
            for c, v in enumerate(vals):
                cell = QTableWidgetItem(str(v))
                cell.setToolTip(str(v) + (f"\n{it['url']}" if it.get("url") else ""))
                self.table.setItem(r, c, cell)
        self.table.resizeColumnsToContents()
        counts: dict[str, int] = {}
        for it in self.items:
            counts[it["kind"] or "інше"] = counts.get(it["kind"] or "інше", 0) + 1
        names = {"texture": "текстур", "model": "моделей", "music": "музика", "sound": "звуків", "sky": "небо"}
        self.summary.setText(" · ".join(f"{names.get(k, k)}: {v}" for k, v in counts.items()) or "ресурсів поки немає")

    def _current(self):
        r = self.table.currentRow()
        return self.items[r] if 0 <= r < len(self.items) else None

    def _replace(self) -> None:
        it = self._current()
        if not it:
            return
        mode = resources.replace_later(self.root, it)
        self.log(f"🎨 «{it['name']}» ({it['why']}) — на наступному будівництві агент покаже нові варіанти "
                 f"(ресурси: {resources.MODES[mode]})")
        self.fill()

    def _remove(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        it = self._current()
        if not it:
            return
        if QMessageBox.question(self, "Прибрати ресурс", f"Прибрати «{it['name']}» ({it['why']}) з гри?\n"
                                "Файл перенесеться в agent/removed — його можна повернути.") != QMessageBox.Yes:
            return
        try:
            resources.remove(self.root, it)
            self.log(f"🗑 «{it['name']}» прибрано з гри (файл — в agent/removed)")
        except OSError as exc:
            QMessageBox.warning(self, "Прибрати ресурс", f"Не вдалося: {exc}")
        self.fill()
