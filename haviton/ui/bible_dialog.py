"""Вікно «Характеристика гри»: розділи, персонажі, об'єкти, місця, предмети — до будівництва.

Біля персонажів і об'єктів — ескіз від того самого ШІ, що й агент (підписка чи ключ розробника):
правите опис → «↻ Новий ескіз» → «✓ Прийняти». Прийнятий ескіз Майстерня Blender перетворює на модель.
"""
from __future__ import annotations

import copy
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
    QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from ..core import bible, workshop
from . import theme
from .bg import run_bg

try:
    from PySide6.QtSvg import QSvgRenderer
except ImportError:                     # без модуля SVG — ескізи збережуться, але не покажуться
    QSvgRenderer = None

ALIVE_LABELS = [("людина", "🧍 людина"), ("чотирилапе", "🐺 чотирилапе"), ("птах", "🐦 птах"),
                ("котиться", "⚪ котиться"), ("стрибає", "🦘 стрибає"), ("", "річ (не рухається)")]
SKETCH_PX = 220


def svg_image(svg: str, size: int = SKETCH_PX) -> QImage | None:
    """SVG → картинка (для показу й для Майстерні, яка порівнює модель з ескізом)."""
    if not svg or QSvgRenderer is None:
        return None
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not r.isValid():
        return None
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    vb = r.viewBoxF()
    if vb.isEmpty():
        r.render(p, QRectF(0, 0, size, size))
    else:
        k = min(size / vb.width(), size / vb.height())
        w, h = vb.width() * k, vb.height() * k
        r.render(p, QRectF((size - w) / 2, (size - h) / 2, w, h))
    p.end()
    return img


class BibleDialog(QDialog):
    """approve_requested → після accept(): розробник натиснув «Затвердити й далі»."""

    def __init__(self, orc, parent=None, log=print):
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)      # можна розгорнути на весь екран
        self.orc = orc
        self.root = orc.project.root
        self.log = log
        self.b = bible.load(self.root) or bible.normalize({"status": bible.DRAFT})
        self.was_approved = self.b.get("status") == bible.APPROVED
        self._alive = True
        self._sketch_q: list[str] = []          # id записів у черзі на ескіз
        self._model_q: list[str] = []           # id записів у черзі на модель
        self._busy_sketch = ""
        self._busy_model = ""
        self._status_txt = ""
        self.rows: dict[str, dict] = {}         # id → віджети рядка
        self.setWindowTitle("Характеристика гри · Haviton")
        self.resize(1120, 820)
        lay = QVBoxLayout(self)
        intro = QLabel(
            "Агент " + ("прочитав книгу" if self.b.get("source") == "book" else "склав за паспортом") +
            " і підготував чернетку. Почніть зі вкладки «🎬 Сценарій» — це твір по сценах: перевірте порядок, "
            "репліки й цитати. Далі — розділи, персонажі (з ескізами), об'єкти, місця, предмети. "
            "Розділи й сцени гри братимуть усе звідси."
            + ("" if self.was_approved else " Коли все гаразд — «Затвердити й далі ▶» внизу праворуч."))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        lay.addWidget(intro)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)
        self.lists: dict[str, QVBoxLayout] = {}
        self._build_scenes_tab()
        for sec, title in bible.SECTIONS:
            page = QWidget()
            pl = QVBoxLayout(page)
            pl.setContentsMargins(4, 6, 4, 4)
            top = QHBoxLayout()
            add = QPushButton("+ Додати")
            add.clicked.connect(lambda _=False, s=sec: self._add(s))
            more = QPushButton("💡 Запропонувати ще")
            more.setToolTip("Агент запропонує ще кілька записів, що пасують до сюжету")
            more.clicked.connect(lambda _=False, s=sec, b=more: self._propose(s, b))
            top.addWidget(add)
            top.addWidget(more)
            if sec in bible.SKETCHED:
                allb = QPushButton("🎨 Намалювати всі ескізи")
                allb.clicked.connect(lambda _=False, s=sec: self._sketch_all(s))
                top.addWidget(allb)
            if sec == "chapters" and self.was_approved:
                note = QLabel("Розділи вже в роботі — змінювати їх тут не можна (лише через нове коло з «Задуму»).")
                note.setObjectName("muted")
                top.addWidget(note)
                add.setEnabled(False)
                more.setEnabled(False)
            top.addStretch()
            pl.addLayout(top)
            sc = QScrollArea()
            sc.setWidgetResizable(True)
            sc.setFrameShape(QFrame.NoFrame)
            body = QWidget()
            bl = QVBoxLayout(body)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.addStretch()
            sc.setWidget(body)
            pl.addWidget(sc, 1)
            self.lists[sec] = bl
            self.tabs.addTab(page, title)
        bottom = QHBoxLayout()
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        bottom.addWidget(self.status, 1)
        save = QPushButton("💾 Зберегти")
        save.clicked.connect(self._save)
        close = QPushButton("Закрити")
        close.clicked.connect(self.reject)
        self.ok = QPushButton("✓ Зберегти зміни" if self.was_approved else "Затвердити й далі ▶")
        self.ok.setObjectName("primary")
        self.ok.clicked.connect(self._approve)
        bottom.addWidget(save)
        bottom.addWidget(close)
        bottom.addWidget(self.ok)
        lay.addLayout(bottom)
        for sc in self.b.get("scenes") or []:
            self._add_scene_card(sc)
        self._renumber_scenes()
        for sec, _t in bible.SECTIONS:
            for e in self.b.get(sec) or []:
                self._add_row(sec, e)
        self._update_tabs()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(500)
        self._tick()

    # ================================================================ сценарій (розкадровка)
    def _build_scenes_tab(self):
        self.scene_cards: dict[str, dict] = {}
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(4, 6, 4, 4)
        hint = QLabel("Сценарій — твір по сценах у порядку подій. Кожна сцена показує, що відбувається, що робить "
                      "гравець, як вона виглядає, дослівні репліки з твору й цитату-джерело. Саме за цим будуватиметься гра.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        pl.addWidget(hint)
        self.story_overview = QLabel("")     # розкадровка: порядок сцен і їхні середовища — весь план до збірки
        self.story_overview.setWordWrap(True)
        self.story_overview.setObjectName("h2")
        pl.addWidget(self.story_overview)
        top = QHBoxLayout()
        add = QPushButton("+ Сцена")
        add.clicked.connect(self._add_scene)
        self.scenes_btn = QPushButton("🎬 Розписати сценарій з твору")
        self.scenes_btn.setToolTip("Агент прочитає твір і розкладе його на сцени з репліками й цитатами")
        self.scenes_btn.clicked.connect(self._propose_scenes)
        tale_btn = QPushButton("📖 Текст твору з діалогами")
        tale_btn.setToolTip("Показати очищений текст твору; репліки персонажів виділено кольором")
        tale_btn.clicked.connect(self._show_tale)
        scen_btn = QPushButton("📜 Сценарій (кольоровий)")
        scen_btn.setToolTip("Весь сценарій по розділах: синій — опис, зелений — подія, червоний — діалог; "
                            "з редагуванням і перевіркою агентом")
        scen_btn.clicked.connect(self._show_scenario)
        top.addWidget(add)
        top.addWidget(self.scenes_btn)
        top.addWidget(tale_btn)
        top.addWidget(scen_btn)
        top.addStretch()
        pl.addLayout(top)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        self.scene_body = QVBoxLayout(body)
        self.scene_body.setContentsMargins(0, 0, 0, 0)
        self.scene_body.addStretch()
        sc.setWidget(body)
        pl.addWidget(sc, 1)
        self.tabs.addTab(page, "🎬 Сценарій")

    SPEAKER_COLORS = ["#e8b04b", "#5aa9e6", "#7ec46a", "#e07a7a", "#b48ee6", "#4dc8c0", "#d98cc0", "#c0a060"]

    def _set_scenes(self, scenes: list) -> None:
        """Замінити сцени новими й оновити картки/вкладки."""
        for sid in list(self.scene_cards):
            self._remove_scene(sid)
        self.b["scenes"] = []
        for sc in scenes:
            self.b["scenes"].append(sc)
            self._add_scene_card(sc)
        self._renumber_scenes()
        self._update_tabs()

    def _show_scenario(self):
        """Спливаюче вікно сценарію: кольоровий перегляд → Внести зміни → Перевірити (агент) → Підтвердити."""
        if not (self.b.get("scenes") or []):
            QMessageBox.information(self, "Сценарій", "Сценарію ще нема — натисніть «Розписати сценарій з твору».")
            return
        from PySide6.QtWidgets import QStackedWidget, QTextBrowser
        dlg = QDialog(self)
        dlg.setWindowTitle("Сценарій · Haviton")
        dlg.resize(800, 760)
        v = QVBoxLayout(dlg)
        info = QLabel("Сценарій гри по розділах.  🔵 синій — опис сцени,  🟢 зелений — подія,  🔴 червоний — діалог.\n"
                      "«Внести зміни» → редагуєш текст → «Перевірити» (агент виправить помилки) → «Підтвердити».")
        info.setWordWrap(True)
        info.setObjectName("muted")
        v.addWidget(info)
        stack = QStackedWidget()
        view = QTextBrowser()
        view.setHtml(bible.scenario_html(self.b))
        editor = QPlainTextEdit()
        editor.setPlaceholderText("## Розділ 1\n[опис] …\n[подія] …\n[діалог] Імʼя: …")
        stack.addWidget(view)
        stack.addWidget(editor)
        v.addWidget(stack, 1)
        st = QLabel("")
        st.setObjectName("muted")
        v.addWidget(st)

        b_edit = QPushButton("✏ Внести зміни")
        b_check = QPushButton("🔍 Перевірити")
        b_save = QPushButton("💾 Зберегти")
        b_confirm = QPushButton("✓ Підтвердити")
        b_confirm.setObjectName("primary")
        b_close = QPushButton("Закрити")
        for b in (b_check, b_save):
            b.setVisible(False)
        row = QHBoxLayout()
        row.addWidget(b_edit)
        row.addWidget(b_check)
        row.addWidget(b_save)
        row.addStretch()
        row.addWidget(b_confirm)
        row.addWidget(b_close)
        v.addLayout(row)

        def to_edit():
            editor.setPlainText(bible.scenario_text(self.b))
            stack.setCurrentIndex(1)
            b_edit.setVisible(False)
            b_check.setVisible(True)
            b_save.setVisible(True)
            st.setText("Редагування: міняй текст, додавай рядки [опис]/[подія]/[діалог]. Тоді «Перевірити» або «Зберегти».")

        def to_view(msg=""):
            view.setHtml(bible.scenario_html(self.b))
            stack.setCurrentIndex(0)
            b_edit.setVisible(True)
            b_check.setVisible(False)
            b_save.setVisible(False)
            st.setText(msg)

        def apply_text():
            self._set_scenes(bible.parse_scenario_text(editor.toPlainText()))

        def on_save():
            apply_text()
            self._save()
            to_view("Збережено.")

        def on_confirm():
            if stack.currentIndex() == 1:
                apply_text()
            self.b["scenario_confirmed"] = True
            self._save()
            dlg.accept()

        def on_check():
            if self._no_ai():
                return
            apply_text()                         # спершу зберегти правки у сцени
            prov, model, key = self._ai()
            from ..core.ai_client import ask
            edited = editor.toPlainText()
            tale = self.orc.sources.to_markdown()[:6000] if getattr(self.orc, "sources", None) else ""
            pas = self.orc.passport.to_markdown()[:2000] if self.orc.passport else ""
            prompt = bible.scenario_review_prompt(edited, pas, tale)
            b_check.setEnabled(False)
            b_check.setText("⏳ перевіряю…")

            def job():
                return ask(prov, model, key, "Ти режисер гри за літературним твором. Пиши українською. Суворо тримай формат JSON.",
                           [{"role": "user", "content": prompt}], max_tokens=8000, timeout=400)

            def done(reply, err):
                self._count(reply)
                if not self._alive:
                    return
                b_check.setEnabled(True)
                b_check.setText("🔍 Перевірити")
                scenes = bible.parse_scenes(reply.text) if reply is not None and reply.ok else []
                if not scenes:
                    st.setText("⚠ Агент не зміг перевірити" + (f": {err}" if err else "") + " — правки збережено, спробуйте ще.")
                    return
                self._set_scenes(scenes)
                editor.setPlainText(bible.scenario_text(self.b))
                view.setHtml(bible.scenario_html(self.b))
                st.setText(f"✓ Агент перевірив і виправив — {len(scenes)} сцен. Можна ще змінити або «Підтвердити».")
            run_bg(job, done)

        b_edit.clicked.connect(to_edit)
        b_save.clicked.connect(on_save)
        b_confirm.clicked.connect(on_confirm)
        b_check.clicked.connect(on_check)
        b_close.clicked.connect(dlg.reject)
        dlg.exec()

    def _show_tale(self):
        tale = self.orc.sources.to_markdown() if getattr(self.orc, "sources", None) else ""
        if not tale.strip():
            QMessageBox.information(self, "Текст твору", "Джерела (посилання чи файл) ще немає — додайте твір "
                                                        "у «Джерела».")
            return
        import html as _html
        speakers = {}                            # ім'я мовця → колір
        for sc in self.b.get("scenes") or []:
            for ln in sc.get("lines") or []:
                w = (ln.get("who") or "").strip()
                if w and w not in speakers:
                    speakers[w] = self.SPEAKER_COLORS[len(speakers) % len(self.SPEAKER_COLORS)]
        body = _html.escape(tale)
        # підсвічуємо кожну дослівну репліку кольором її мовця
        pairs = []
        for sc in self.b.get("scenes") or []:
            for ln in sc.get("lines") or []:
                t = (ln.get("text") or "").strip()
                if t:
                    pairs.append((t, speakers.get((ln.get("who") or "").strip(), "#e8b04b")))
        for t, col in sorted(pairs, key=lambda x: -len(x[0])):     # довші репліки першими, щоб не рвати коротші
            esc = _html.escape(t)
            if esc in body:
                body = body.replace(esc, f'<span style="background:{col}40;color:{col};'
                                         f'border-radius:3px">{esc}</span>')
        legend = " &nbsp; ".join(f'<span style="color:{c}">●</span> {_html.escape(w)}' for w, c in speakers.items())
        html_doc = (f"<div style='margin-bottom:8px'>{legend}</div>" if legend else "") + \
                   "<div style='white-space:pre-wrap; line-height:1.5'>" + body + "</div>"
        dlg = QDialog(self)
        dlg.setWindowTitle("Текст твору з діалогами · Haviton")
        dlg.resize(760, 720)
        v = QVBoxLayout(dlg)
        info = QLabel("Очищений текст твору. Кольором — репліки персонажів, які агент узяв у сценарій. "
                      "Так видно, що діалог у грі — справжні слова з твору.")
        info.setWordWrap(True)
        info.setObjectName("muted")
        v.addWidget(info)
        from PySide6.QtWidgets import QTextBrowser
        tb = QTextBrowser()
        tb.setHtml(html_doc)
        v.addWidget(tb, 1)
        close = QPushButton("Закрити")
        close.clicked.connect(dlg.accept)
        r = QHBoxLayout()
        r.addStretch()
        r.addWidget(close)
        v.addLayout(r)
        dlg.exec()

    def _add_scene(self):
        ch = 1
        sc = bible.new_scene(ch)
        self.b.setdefault("scenes", []).append(sc)
        self._add_scene_card(sc)
        self._update_tabs()

    def _remove_scene(self, sid: str):
        self.b["scenes"] = [s for s in self.b.get("scenes") or [] if s.get("id") != sid]
        w = self.scene_cards.pop(sid, {}).get("frame")
        if w:
            w.setParent(None)
            w.deleteLater()
        self._renumber_scenes()
        self._update_tabs()

    def _move_scene(self, sid: str, d: int):
        rows = self.b.get("scenes") or []
        i = next((k for k, s in enumerate(rows) if s.get("id") == sid), -1)
        j = i + d
        if i < 0 or not 0 <= j < len(rows):
            return
        rows[i], rows[j] = rows[j], rows[i]
        w = self.scene_cards[sid]["frame"]
        self.scene_body.removeWidget(w)
        self.scene_body.insertWidget(j, w)
        self._renumber_scenes()

    ENV_BADGE = {"home": "🏠 Хата", "path": "🛤 Стежка", "forest": "🌲 Ліс",
                 "clearing": "🌿 Галявина", "water": "💧 Вода"}

    def _refresh_storyboard(self):
        ## Розкадровка: середовище кожної сцени + послідовність усього розділу (план, за яким будуватиметься гра).
        from ..core import bible
        seq = []
        for s in self.b.get("scenes") or []:
            env = bible.scene_env(s)
            badge = self.ENV_BADGE.get(env, "🌿 Галявина")
            c = self.scene_cards.get(s["id"])
            if c and c.get("env"):
                c["env"].setText(badge)
            seq.append(badge)
        n = len(seq)
        if n:
            self.story_overview.setText("🎬 Розкадровка: " + "  →  ".join(seq)
                                        + f"    ({n} сцен = {n} подій у грі по порядку, кожна у своєму середовищі)")
        else:
            self.story_overview.setText("Розкадровки ще нема — додайте сцени або натисніть «Розписати сценарій з твору».")

    def _renumber_scenes(self):
        for i, s in enumerate(self.b.get("scenes") or [], 1):
            c = self.scene_cards.get(s["id"])
            if c:
                c["num"].setText(f"Сцена {i}")
        self._refresh_storyboard()

    def _scene_set(self, sc: dict, key: str, val):
        if key == "chapter":
            try:
                sc["chapter"] = max(1, int(str(val).strip() or 1))
            except ValueError:
                sc["chapter"] = 1
        elif key == "lines":                     # «Ім'я: репліка» по рядку → [{who, text}]
            out = []
            for ln in str(val).splitlines():
                ln = ln.strip()
                if not ln:
                    continue
                if ":" in ln:
                    who, text = ln.split(":", 1)
                    out.append({"who": who.strip(), "text": text.strip()})
                else:
                    out.append({"who": "", "text": ln})
            sc["lines"] = out[:8]
        else:
            sc[key] = val
        if key in ("place", "look", "action"):   # середовище сцени могло змінитися — оновити розкадровку
            self._refresh_storyboard()

    def _add_scene_card(self, sc: dict):
        fr = QFrame()
        fr.setObjectName("card")
        g = QVBoxLayout(fr)
        g.setContentsMargins(10, 8, 10, 8)
        head = QHBoxLayout()
        num = QLabel("Сцена")
        num.setObjectName("h2")
        head.addWidget(num)
        head.addWidget(QLabel("Розділ:"))
        chp = QLineEdit(str(sc.get("chapter", 1)))
        chp.setFixedWidth(44)
        chp.textChanged.connect(lambda t: self._scene_set(sc, "chapter", t))
        head.addWidget(chp)
        place = QLineEdit(sc.get("place", ""))
        place.setPlaceholderText("Місце: де відбувається сцена")
        place.textChanged.connect(lambda t: self._scene_set(sc, "place", t))
        head.addWidget(place, 1)
        env_lbl = QLabel("")                 # середовище цієї сцени у грі (обчислюється з місця/опису)
        env_lbl.setObjectName("muted")
        head.addWidget(env_lbl)
        for txt, d in (("↑", -1), ("↓", 1)):
            b = QPushButton(txt)
            b.setFixedWidth(30)
            b.clicked.connect(lambda _=False, dd=d, sid=sc["id"]: self._move_scene(sid, dd))
            head.addWidget(b)
        x = QPushButton("✕")
        x.setFixedWidth(30)
        x.clicked.connect(lambda _=False, sid=sc["id"]: self._remove_scene(sid))
        head.addWidget(x)
        g.addLayout(head)
        who = QLineEdit(sc.get("who", ""))
        who.setPlaceholderText("Хто в сцені: імена через кому")
        who.textChanged.connect(lambda t: self._scene_set(sc, "who", t))
        g.addWidget(who)
        g.addWidget(self._scene_text(sc, "action", "Що відбувається за твором", 46))
        g.addWidget(self._scene_text(sc, "player", "Що робить гравець у цій сцені", 40))
        g.addWidget(self._scene_text(sc, "look", "Як сцена виглядає (обстановка, предмети, світло, настрій)", 52))
        g.addWidget(QLabel("Діалог (Ім'я: репліка — дослівно з твору; без розмови — порожньо):"))
        q = QPlainTextEdit("\n".join((f"{ln['who']}: {ln['text']}" if ln.get("who") else ln["text"])
                                      for ln in sc.get("lines") or []))
        q.setPlaceholderText(self._dialog_hint(sc))
        who.textChanged.connect(lambda _t, w=q: w.setPlaceholderText(self._dialog_hint(sc)))
        q.setFixedHeight(56)
        q.textChanged.connect(lambda w=q: self._scene_set(sc, "lines", w.toPlainText()))
        g.addWidget(q)
        if sc.get("cite"):
            cite = QLabel("📖 З твору: «" + sc["cite"] + "»")
            cite.setWordWrap(True)
            cite.setObjectName("muted")
            g.addWidget(cite)
        self.scene_cards[sc["id"]] = {"frame": fr, "num": num, "env": env_lbl}
        self.scene_body.insertWidget(self.scene_body.count() - 1, fr)

    @staticmethod
    def _dialog_hint(sc: dict) -> str:
        """Приклад запису діалогу з іменами саме цієї сцени — для будь-якого твору."""
        names = [n.strip() for n in str(sc.get("who") or "").split(",") if n.strip()]
        one = names[0] if names else "Ім'я персонажа"
        two = names[1] if len(names) > 1 else "Інший персонаж"
        return f"{one}: що каже\n{two}: що відповідає"

    def _scene_text(self, sc: dict, key: str, ph: str, h: int) -> QPlainTextEdit:
        w = QPlainTextEdit(str(sc.get(key, "")))
        w.setPlaceholderText(ph)
        w.setFixedHeight(h)
        w.textChanged.connect(lambda k=key, ww=w: self._scene_set(sc, k, ww.toPlainText()))
        return w

    def _propose_scenes(self):
        if self._no_ai():
            return
        prov, model, key = self._ai()
        from ..core.ai_client import ask
        from ..core import story as story_mod
        p = self.root / story_mod.STORY_FILE
        st = p.read_text(encoding="utf-8")[:9000] if p.exists() else ""
        tale = self.orc.sources.to_markdown()[:12000] if getattr(self.orc, "sources", None) else ""
        pas = self.orc.passport.to_markdown()[:3000] if self.orc.passport else ""
        prompt = bible.scenario_prompt(st, pas, tale)
        self.scenes_btn.setEnabled(False)
        self.scenes_btn.setText("⏳ розписую сценарій…")

        def job():
            return ask(prov, model, key, "Ти режисер гри за літературним твором. Пиши українською. Суворо тримай формат.",
                       [{"role": "user", "content": prompt}], max_tokens=8000, timeout=400)

        def done(reply, err):
            self._count(reply)
            if not self._alive:
                return
            self.scenes_btn.setEnabled(True)
            self.scenes_btn.setText("🎬 Розписати сценарій з твору")
            scenes = bible.parse_scenes(reply.text) if reply is not None and reply.ok else []
            if not scenes:
                self.status.setText("⚠ Сценарій не вийшов" + (f": {err or reply.text[:160]}" if (err or reply) else ""))
                return
            for sid in list(self.scene_cards):          # замінюємо старі сцени новими
                self._remove_scene(sid)
            self.b["scenes"] = []
            for sc in scenes:
                self.b["scenes"].append(sc)
                self._add_scene_card(sc)
            self._renumber_scenes()
            self._update_tabs()
            self.status.setText(f"🎬 Агент розписав {len(scenes)} сцен — перевірте порядок, репліки й цитати")

        run_bg(job, done)

    # ================================================================ рядки
    def _add(self, sec: str):
        e = bible.new_entry(sec, "Новий" if sec != "chapters" else "")
        if sec == "chapters":
            e["title"] = f"Розділ {len(self.b.get('chapters') or []) + 1}"
        self.b.setdefault(sec, []).append(e)
        self._add_row(sec, e)
        self._update_tabs()

    def _remove(self, sec: str, eid: str):
        self.b[sec] = [e for e in self.b.get(sec) or [] if e.get("id") != eid]
        w = self.rows.pop(eid, {}).get("frame")
        if w:
            w.setParent(None)
            w.deleteLater()
        self._update_tabs()

    def _move(self, sec: str, eid: str, d: int):
        rows = self.b.get(sec) or []
        i = next((k for k, e in enumerate(rows) if e.get("id") == eid), -1)
        j = i + d
        if i < 0 or not 0 <= j < len(rows):
            return
        rows[i], rows[j] = rows[j], rows[i]
        bl = self.lists[sec]
        w = self.rows[eid]["frame"]
        bl.removeWidget(w)
        bl.insertWidget(j, w)
        self._renumber()

    def _renumber(self):
        for i, e in enumerate(self.b.get("chapters") or [], 1):
            r = self.rows.get(e["id"])
            if r and r.get("num"):
                r["num"].setText(f"{i}.")

    def _update_tabs(self):
        self.tabs.setTabText(0, f"🎬 Сценарій ({len(self.b.get('scenes') or [])})")
        for i, (sec, title) in enumerate(bible.SECTIONS):
            self.tabs.setTabText(i + 1, f"{title} ({len(self.b.get(sec) or [])})")
        self._renumber()

    def _line(self, e: dict, key: str, ph: str, width: int = 0) -> QLineEdit:
        w = QLineEdit(str(e.get(key, "")))
        w.setPlaceholderText(ph)
        if width:
            w.setFixedWidth(width)
        w.textChanged.connect(lambda t, k=key: self._set(e, k, t))
        return w

    def _text(self, e: dict, key: str, ph: str, h: int = 64) -> QPlainTextEdit:
        w = QPlainTextEdit(str(e.get(key, "")))
        w.setPlaceholderText(ph)
        w.setFixedHeight(h)
        w.textChanged.connect(lambda k=key, ww=w: self._set(e, k, ww.toPlainText()))
        return w

    def _set(self, e: dict, key: str, val):
        if key == "chapters":
            val = bible._chapters_of(val)
        if key == "en":
            val = bible._en(e.get("name", ""), val)
        e[key] = val
        if key == "desc" and e.get("approved"):
            e["approved"] = False            # опис змінено — ескіз варто перемалювати й прийняти знову
            self._refresh_row(e)

    def _add_row(self, sec: str, e: dict):
        fr = QFrame()
        fr.setObjectName("card")
        g = QGridLayout(fr)
        g.setContentsMargins(10, 8, 10, 8)
        r: dict = {"frame": fr, "sec": sec}
        ro = sec == "chapters" and self.was_approved
        if sec == "chapters":
            num = QLabel("")
            num.setObjectName("h2")
            r["num"] = num
            g.addWidget(num, 0, 0)
            t = self._line(e, "title", "Назва розділу")
            t.setReadOnly(ro)
            g.addWidget(t, 0, 1)
            m = self._line(e, "mood", "Настрій і музика: тривожно, весело, казково…")
            m.setReadOnly(ro)
            g.addWidget(m, 0, 2)
            sm = self._text(e, "summary", "Що відбувається, де, мета гравця, перешкоди")
            sm.setReadOnly(ro)
            g.addWidget(sm, 1, 1, 1, 2)
            if not ro:
                tools = QVBoxLayout()
                for txt, d in (("↑", -1), ("↓", 1)):
                    b = QPushButton(txt)
                    b.setFixedWidth(34)
                    b.clicked.connect(lambda _=False, dd=d, eid=e["id"]: self._move("chapters", eid, dd))
                    tools.addWidget(b)
                x = QPushButton("✕")
                x.setFixedWidth(34)
                x.setToolTip("Прибрати розділ")
                x.clicked.connect(lambda _=False, eid=e["id"]: self._remove("chapters", eid))
                tools.addWidget(x)
                g.addLayout(tools, 0, 3, 2, 1)
            g.setColumnStretch(1, 2)
            g.setColumnStretch(2, 1)
        else:
            head = QHBoxLayout()
            head.addWidget(self._line(e, "name", "Назва українською"), 2)
            if "en" in e:
                en = self._line(e, "en", "english name", 150)
                en.setToolTip("Англійська назва для 3D (Майстерня й дизайн розділів)")
                head.addWidget(en)
            if sec == "characters":
                role = QComboBox()
                role.addItems(list(bible.ROLES))
                role.setCurrentIndex(bible.ROLES.index(e.get("role", "нейтральний"))
                                     if e.get("role") in bible.ROLES else 3)
                role.currentTextChanged.connect(lambda t: self._set(e, "role", t))
                head.addWidget(role)
                alive = QComboBox()
                for _k, lab in ALIVE_LABELS:
                    alive.addItem(lab)
                keys = [k for k, _l in ALIVE_LABELS]
                alive.setCurrentIndex(keys.index(e.get("alive", "")) if e.get("alive", "") in keys else 0)
                alive.setToolTip("Як рухається: Майстерня зробить скелет і рухи")
                alive.currentIndexChanged.connect(lambda i: self._set(e, "alive", keys[i]))
                head.addWidget(alive)
            ch = QLineEdit(", ".join(str(x) for x in e.get("chapters") or []))
            ch.setPlaceholderText("розділи: 1, 2")
            ch.setToolTip("У яких розділах з'являється (порожньо — у всіх)")
            ch.setFixedWidth(110)
            ch.textChanged.connect(lambda t: self._set(e, "chapters", t))
            head.addWidget(ch)
            x = QPushButton("✕")
            x.setFixedWidth(34)
            x.setToolTip("Прибрати")
            x.clicked.connect(lambda _=False, s=sec, eid=e["id"]: self._remove(s, eid))
            head.addWidget(x)
            left = QVBoxLayout()
            left.addLayout(head)
            ph = {"characters": "Зовнішність: зріст, кольори, одяг, що в руках, характер…",
                  "objects": "Вигляд: матеріал, кольори, розмір, деталі…",
                  "places": "Земля, рослини, небо, пора дня, погода…",
                  "items": "Що це й навіщо герою…"}[sec]
            left.addWidget(self._text(e, "desc", ph, 84 if sec in bible.SKETCHED else 56))
            g.addLayout(left, 0, 0)
            g.setColumnStretch(0, 1)
            if sec in bible.SKETCHED:
                right = QVBoxLayout()
                pics = QHBoxLayout()
                pic = QLabel("ескізу ще немає")
                pic.setAlignment(Qt.AlignCenter)
                pic.setFixedSize(QSize(SKETCH_PX, SKETCH_PX))
                pic.setStyleSheet(f"background: white; color: #777; border: 1px solid {theme.C['border']}; "
                                  "border-radius: 6px;")
                pics.addWidget(pic)
                model = QLabel("")
                model.setAlignment(Qt.AlignCenter)
                model.setFixedSize(QSize(150, 112))
                model.setToolTip("Модель Майстерні Blender за прийнятим ескізом")
                model.setVisible(False)
                pics.addWidget(model, 0, Qt.AlignTop)
                right.addLayout(pics)
                nav = QHBoxLayout()
                prev = QPushButton("‹")
                prev.setFixedWidth(30)
                prev.clicked.connect(lambda _=False, eid=e["id"]: self._pick(eid, -1))
                ver = QLabel("")
                ver.setAlignment(Qt.AlignCenter)
                nxt = QPushButton("›")
                nxt.setFixedWidth(30)
                nxt.clicked.connect(lambda _=False, eid=e["id"]: self._pick(eid, 1))
                nav.addWidget(prev)
                nav.addWidget(ver, 1)
                nav.addWidget(nxt)
                right.addLayout(nav)
                btns = QHBoxLayout()
                draw = QPushButton("🎨 Ескіз")
                draw.clicked.connect(lambda _=False, eid=e["id"]: self._queue_sketch(eid))
                acc = QPushButton("✓ Прийняти")
                acc.setObjectName("primary")
                acc.clicked.connect(lambda _=False, eid=e["id"]: self._accept(eid))
                btns.addWidget(draw)
                btns.addWidget(acc)
                right.addLayout(btns)
                note = QLabel("")
                note.setObjectName("muted")
                note.setWordWrap(True)
                note.setFixedWidth(SKETCH_PX + 156)
                right.addWidget(note)
                g.addLayout(right, 0, 1)
                r.update({"pic": pic, "model": model, "ver": ver, "prev": prev, "next": nxt, "draw": draw,
                          "acc": acc, "note": note})
        self.rows[e["id"]] = r
        bl = self.lists[sec]
        bl.insertWidget(bl.count() - 1, fr)
        if sec in bible.SKETCHED:
            self._refresh_row(e)

    def _refresh_row(self, e: dict):
        r = self.rows.get(e.get("id"))
        if not r or "pic" not in r:
            return
        sk = e.get("sketches") or []
        i = e.get("pick", -1)
        img = svg_image(bible.sketch(e))
        if img is not None:
            r["pic"].setPixmap(QPixmap.fromImage(img))
        else:
            r["pic"].setPixmap(QPixmap())
            r["pic"].setText("ескізу ще немає" if not sk else "ескіз не відкрився")
        r["ver"].setText(f"ескіз {i + 1} з {len(sk)}" if sk else "")
        r["prev"].setEnabled(i > 0)
        r["next"].setEnabled(0 <= i < len(sk) - 1)
        busy = e["id"] in (self._busy_sketch,) or e["id"] in self._sketch_q
        changed = bool(sk) and sk[i].get("desc", "") != e.get("desc", "") if 0 <= i < len(sk) else False
        r["draw"].setText("⏳ малюю…" if busy else ("↻ Новий ескіз" if sk else "🎨 Намалювати ескіз"))
        r["draw"].setEnabled(not busy)
        r["acc"].setEnabled(bool(sk) and not e.get("approved"))
        r["acc"].setText("✓ Прийнято" if e.get("approved") else "✓ Прийняти")
        shot = e.get("model_shot") or ""
        if shot and Path(shot).is_file():
            pm = QPixmap(shot)
            r["model"].setPixmap(pm.scaled(150, 112, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            r["model"].setVisible(True)
        else:
            r["model"].setVisible(False)
        if e["id"] == self._busy_model:
            note = "🛠 Майстерня Blender будує модель за ескізом…"
        elif e["id"] in self._model_q:
            note = "🛠 модель у черзі Майстерні"
        elif e.get("approved") and e.get("model"):
            note = "✓ ескіз прийнято · модель готова" + (f" ({e['model_note']})" if e.get("model_note") else "")
        elif e.get("approved"):
            note = "✓ ескіз прийнято" + (f" · {e['model_note']}" if e.get("model_note") else "")
        elif changed:
            note = "Опис змінено — натисніть «↻ Новий ескіз»"
        else:
            note = ""
        r["note"].setText(note)

    def _pick(self, eid: str, d: int):
        hit = bible.entry_by_id(self.b, eid)
        if not hit:
            return
        e = hit[1]
        n = e.get("pick", -1) + d
        if 0 <= n < len(e.get("sketches") or []):
            e["pick"] = n
            e["approved"] = False
            self._refresh_row(e)

    # ================================================================ ШІ
    def _ai(self):
        ai = self.orc.connector("ai_model")
        return ai.value("provider"), ai.value("model"), ai.value("api_key")

    def _context(self) -> str:
        from ..core import story as story_mod
        p = self.root / story_mod.STORY_FILE
        st = p.read_text(encoding="utf-8")[:6000] if p.exists() else ""
        pas = self.orc.passport.to_markdown()[:4000] if self.orc.passport else ""
        return ("Ти — агент станції Haviton: допомагаєш розробнику скласти характеристику 3D-гри. Пиши українською. "
                "Суворо дотримуйся формату відповіді.\n\n" + pas + ("\n\n" + st if st else ""))

    def _count(self, reply):
        run = getattr(self.orc, "corridor", None)
        if run is not None and reply is not None:
            run.tokens_in += getattr(reply, "input_tokens", 0)
            run.tokens_out += getattr(reply, "output_tokens", 0)
            try:
                run.save()
            except Exception:  # noqa: BLE001
                pass

    def _no_ai(self) -> bool:
        prov = str(self._ai()[0] or "")
        if prov.startswith("Тест"):
            QMessageBox.information(self, "Характеристика", "Вибрано «Тест (без ШІ)» — ескізи малює ШІ-агент. "
                                                           "Виберіть Claude у роз'ємі «ШІ-модель».")
            return True
        return False

    def _propose(self, sec: str, btn: QPushButton):
        if self._no_ai():
            return
        prov, model, key = self._ai()
        from ..core.ai_client import ask
        prompt = bible.propose_prompt(self.b, sec)
        sysmsg = self._context()
        btn.setEnabled(False)
        btn.setText("⏳ думаю…")

        def job():
            return ask(prov, model, key, sysmsg, [{"role": "user", "content": prompt}], max_tokens=3000, timeout=300)

        def done(reply, err):
            self._count(reply)
            if not self._alive:
                return
            btn.setEnabled(True)
            btn.setText("💡 Запропонувати ще")
            rows = bible.parse_more(reply.text, sec) if reply is not None and reply.ok else []
            if not rows:
                self.status.setText("⚠ Агент нічого не запропонував" + (f": {err or reply.text[:160]}"
                                                                        if (err or reply) else ""))
                return
            have = {(e.get("name") or e.get("title", "")).lower() for e in self.b.get(sec) or []}
            n = 0
            for e in rows:
                if (e.get("name") or e.get("title", "")).lower() in have:
                    continue
                self.b.setdefault(sec, []).append(e)
                self._add_row(sec, e)
                n += 1
            self._update_tabs()
            self.status.setText(f"💡 Агент додав {n} — поправте або приберіть зайве")

        run_bg(job, done)

    def _sketch_all(self, sec: str):
        if self._no_ai():
            return
        for e in self.b.get(sec) or []:
            if not e.get("sketches") and e["id"] not in self._sketch_q and e["id"] != self._busy_sketch:
                self._sketch_q.append(e["id"])
                self._refresh_row(e)
        self._next_sketch()

    def _queue_sketch(self, eid: str):
        if self._no_ai():
            return
        if eid not in self._sketch_q and eid != self._busy_sketch:
            self._sketch_q.append(eid)
        hit = bible.entry_by_id(self.b, eid)
        if hit:
            self._refresh_row(hit[1])
        self._next_sketch()

    def _next_sketch(self):
        if self._busy_sketch or not self._sketch_q:
            return
        eid = self._sketch_q.pop(0)
        hit = bible.entry_by_id(self.b, eid)
        if not hit:
            self._next_sketch()
            return
        sec, e = hit
        prev = bible.sketch(e)
        last_desc = (e["sketches"][e["pick"]].get("desc", "") if e.get("sketches") and e.get("pick", -1) >= 0 else "")
        change = (f"новий опис: «{e.get('desc', '')}»" if prev and last_desc != e.get("desc", "")
                  else ("інший варіант" if prev else ""))
        style = self.b.get("style") or (self.orc.passport.values.get("visual_style", "") if self.orc.passport else "")
        prompt = bible.sketch_prompt(sec, e, style, prev, change)
        desc = e.get("desc", "")
        prov, model, key = self._ai()
        from ..core.ai_client import ask
        self._busy_sketch = eid
        self._refresh_row(e)

        def job():
            return ask(prov, model, key, bible.SKETCH_SYSTEM, [{"role": "user", "content": prompt}],
                       max_tokens=8000, timeout=300)

        def done(reply, err):
            self._count(reply)
            self._busy_sketch = ""
            svg = bible.extract_svg(reply.text) if reply is not None and reply.ok else ""
            cur = bible.entry_by_id(self.b, eid)
            if cur and svg:
                ce = cur[1]
                ce.setdefault("sketches", []).append({"svg": svg, "desc": desc})
                ce["sketches"] = ce["sketches"][-8:]
                ce["pick"] = len(ce["sketches"]) - 1
                ce["approved"] = False
                self._persist()
            if self._alive:
                if cur:
                    self._refresh_row(cur[1])
                if not svg:
                    why = str(err) if err else (reply.text[:160] if reply is not None and not reply.ok else
                                                "ШІ не дала коректного SVG")
                    self.status.setText(f"⚠ Ескіз «{cur[1].get('name', '') if cur else ''}» не вийшов: {why}")
            self._next_sketch()

        run_bg(job, done)

    # ================================================================ прийняти → модель
    def _blender(self) -> str:
        try:
            b = self.orc.connector("blender")
            flag = str(b.value("workshop") or "так").strip().lower()
            return b.find() if b.enabled and flag not in ("ні", "no", "0", "false") else ""
        except Exception:  # noqa: BLE001
            return ""

    def _accept(self, eid: str):
        hit = bible.entry_by_id(self.b, eid)
        if not hit or not bible.sketch(hit[1]):
            return
        e = hit[1]
        e["approved"] = True
        svg = bible.sketch(e)
        f = bible.sketch_file(self.root, e, "svg")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(svg, encoding="utf-8")
        img = svg_image(svg, 512)
        if img is not None:
            img.save(str(bible.sketch_file(self.root, e, "png")))
        if self._blender():
            if eid not in self._model_q and eid != self._busy_model:
                self._model_q.append(eid)
            e["model_note"] = ""
        else:
            e["model_note"] = "Blender не підключено — агент підбере модель з бібліотек за описом"
        self._persist()
        self._refresh_row(e)
        self._next_model()

    def _next_model(self):
        if self._busy_model or not self._model_q:
            return
        eid = self._model_q.pop(0)
        hit = bible.entry_by_id(self.b, eid)
        exe = self._blender()
        if not hit or not exe:
            self._next_model()
            return
        sec, e = hit
        prov, model, key = self._ai()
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
        query, why = e["en"], bible.workshop_why(e)
        alive = e.get("alive", "") if sec == "characters" else ""
        svg, png = bible.sketch(e), bible.sketch_png(self.root, e)
        style = self.b.get("style") or ""
        out = self.root / "agent" / "workshop"
        root = self.root
        self._busy_model = eid
        self._refresh_row(e)

        def say(t):
            self._status_txt = t

        def job():
            res = workshop.build(ask_fn, exe, query, why, out, style, see=see_fn, say=say, alive=alive,
                                 sketch_svg=svg, sketch_png=png)
            if not res.ok:
                return res, "", ""
            lib = workshop.save_to_library(res, query, why, style)
            rel = workshop.to_game(res, root)
            shots = sorted(lib.glob("*.png"))
            return res, rel, str(shots[0]) if shots else ""

        def done(out_, err):
            self._busy_model = ""
            self._status_txt = ""
            cur = bible.entry_by_id(self.b, eid)
            if cur:
                ce = cur[1]
                res, rel, shot = out_ if out_ else (None, "", "")
                if rel:
                    ce["model"], ce["model_shot"] = rel, shot
                    ce["model_note"] = f"{res.triangles} трикутників, {res.seconds:.0f} с"
                    self.log(f"🛠 Майстерня: модель «{ce['name']}» за ескізом готова ({rel})")
                else:
                    why_ = str(err) if err else "; ".join(getattr(res, "notes", []) or [])[:160]
                    ce["model_note"] = f"модель не вийшла ({why_}) — агент спробує на будівництві"
                self._persist()
                if self._alive:
                    self._refresh_row(ce)
            self._next_model()

        run_bg(job, done)

    # ================================================================ збереження
    def _persist(self):
        """Зберегти, не затираючи статус, якщо вікно вже закрили (фонові ескізи й моделі доходять у файл)."""
        if self._alive:
            bible.save(self.root, self.b)
            return
        fresh = bible.load(self.root) or self.b
        for sec in bible.SKETCHED:
            for e in self.b.get(sec) or []:
                hit = bible.entry_by_id(fresh, e["id"])
                if hit:
                    for k in ("sketches", "pick", "approved", "model", "model_note", "model_shot"):
                        hit[1][k] = copy.deepcopy(e.get(k))
        bible.save(self.root, fresh)

    def keyPressEvent(self, ev):
        """Enter у полі не натискає «+ Сцена» чи іншу кнопку: інакше з'являються порожні сцени."""
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
            ev.accept()
            return
        super().keyPressEvent(ev)

    def _save(self):
        bible.save(self.root, self.b)
        self.status.setText("💾 Збережено")

    def _tick(self):
        sk = sum(1 for s in bible.SKETCHED for e in self.b.get(s) or [] if e.get("sketches"))
        acc = sum(1 for s in bible.SKETCHED for e in self.b.get(s) or [] if e.get("approved"))
        mod = sum(1 for s in bible.SKETCHED for e in self.b.get(s) or [] if e.get("model"))
        total = sum(len(self.b.get(s) or []) for s in bible.SKETCHED)
        busy = ""
        if self._busy_model and self._status_txt:
            busy = " · ⏳ " + self._status_txt
        elif self._busy_sketch:
            hit = bible.entry_by_id(self.b, self._busy_sketch)
            busy = f" · ⏳ ШІ малює ескіз «{hit[1].get('name', '') if hit else ''}»" + \
                   (f" (ще в черзі: {len(self._sketch_q)})" if self._sketch_q else "")
        if not self.status.text().startswith(("⚠", "💡", "💾")) or busy:
            self.status.setText(f"Ескізів: {sk} з {total} · прийнято: {acc} · моделей: {mod}{busy}")

    def _approve(self):
        empty = [e for e in self.b.get("chapters") or [] if not e.get("title", "").strip()]
        if not self.b.get("chapters") or empty:
            self.tabs.setCurrentIndex(0)
            QMessageBox.information(self, "Характеристика", "Потрібен хоча б один розділ гри з назвою.")
            return
        if self._busy_sketch or self._sketch_q or self._busy_model or self._model_q:
            self.status.setText("⚠ Ще малюються ескізи чи будуються моделі — вони дійдуть у гру й після затвердження")
        if self.was_approved:
            bible.save(self.root, self.b)
        else:
            self.b["status"] = bible.APPROVED
            bible.save(self.root, self.b)
        self.accept()

    def done(self, r):
        self._alive = False
        if self._timer:
            self._timer.stop()
        if not r:                               # «Закрити» — правки однаково зберігаємо
            fresh_status = (bible.load(self.root) or {}).get("status", self.b.get("status"))
            self.b["status"] = fresh_status
            bible.save(self.root, self.b)
        super().done(r)
