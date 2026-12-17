"""Вітрина ресурсів: для кожної потреби гри — 3–4 варіанти з роз'ємів; людина вибирає, ★ — порада агента."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QThreadPool, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from ..connectors.library import _get
from ..core import resources
from .library_dialog import _Job

AGENT_ITEM = "🤖  Хай вибере агент"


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
        self.btn_listen.setToolTip("Відкриє вибраний звук у браузері")
        self.btn_listen.clicked.connect(self._listen)
        self.btn_listen.setVisible(row["kind"] in ("music", "sound"))
        head.addWidget(self.btn_listen)
        btn_other = QPushButton("Інше слово…")
        btn_other.setToolTip("Пошукати інші варіанти за своїм словом (англійською)")
        btn_other.clicked.connect(self._other)
        head.addWidget(btn_other)
        lay.addLayout(head)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setFlow(QListWidget.LeftToRight)
        self.list.setWrapping(False)
        self.list.setIconSize(QSize(96, 96))
        self.list.setGridSize(QSize(150, 150))
        self.list.setFixedHeight(170)
        self.list.setWordWrap(True)
        self.list.setMovement(QListWidget.Static)
        lay.addWidget(self.list)
        self.fill()

    def fill(self) -> None:
        self.list.clear()
        agent = QListWidgetItem(AGENT_ITEM)
        agent.setData(Qt.UserRole, None)
        self.list.addItem(agent)
        star = self.row.get("star")
        for i, o in enumerate(self.row.get("options") or []):
            secs = f"\n{o['seconds']:.0f} с" if o.get("seconds") else ""
            text = ("★ " if i == star else "") + (o.get("name") or "")[:40] + secs + f"\n{o.get('lib', '')}"
            it = QListWidgetItem(("🔊 " if self.row["kind"] in ("music", "sound") else "") + text)
            it.setToolTip(f"{o.get('name', '')}\nавтор: {o.get('author') or '—'} · ліцензія: {o.get('license', '')}\n"
                          f"{o.get('info', '')}")
            it.setData(Qt.UserRole, i)
            self.list.addItem(it)
            if o.get("thumb_url") and self.row["kind"] in ("texture", "model", "sky"):
                self.dialog.run(lambda url=o["thumb_url"]: _get(url, timeout=20, raw=True),
                                lambda data, err, item=it: self._thumb(item, data, err))
        self.list.setCurrentRow(star + 1 if isinstance(star, int) else 0)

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
        opts = self.row.get("options") or []
        return opts[idx] if isinstance(idx, int) and 0 <= idx < len(opts) else resources.AUTO

    def _listen(self) -> None:
        p = self.pick()
        url = p.get("preview_url") if isinstance(p, dict) else ""
        if url:
            QDesktopServices.openUrl(QUrl(url))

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
        self.setWindowTitle("🎨 Вибір ресурсів гри")
        self.resize(980, 720)
        lay = QVBoxLayout(self)
        intro = QLabel("Агент знайшов варіанти для кожної потреби гри. <b>★</b> — що радить агент. Клацніть варіант, "
                       "який подобається, або лишіть «Хай вибере агент». Вибране запам'ятовується і не зміниться на "
                       "наступних колах, поки ви самі не скинете вибір (меню «Гра → Ресурси гри»).")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        scroll = QScrollArea()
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
        btn_ok = QPushButton("✓ Готово — будувати")
        btn_ok.setObjectName("primary")
        btn_ok.clicked.connect(self._done)
        bottom.addWidget(btn_cancel)
        bottom.addWidget(btn_ok)
        lay.addLayout(bottom)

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
            row_widget.list.setCurrentRow(1)

        self.run(work, done)

    def _done(self) -> None:
        picks = {r.row["key"]: r.pick() for r in self.rows}
        resources.choose(self.root, picks, self.mode.currentData())
        self.accept()
