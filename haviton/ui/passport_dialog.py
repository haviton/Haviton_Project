"""Вікно «Паспорт гри»: 13 розділів, швидкий і детальний режими, затвердження."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit,
    QPushButton, QRadioButton, QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from ..core.passport import (
    AUTO, CHOICE, CRITERIA_TITLE, DONE_CRITERIA, FILE, LONG, SECTIONS, SOURCE, Field, Passport,
)


_AUTO_KEYS = {f.key for s in SECTIONS for f in s.fields if f.kind == AUTO}


def _nonempty(values: dict[str, str]) -> dict[str, str]:
    """Поля людини без порожніх і автоматичних — для перевірки, чи змінився затверджений паспорт."""
    return {k: v for k, v in values.items() if v and k not in _AUTO_KEYS}


class PassportDialog(QDialog):
    def __init__(self, passport: Passport, auto_values: dict[str, str], save_cb, parent=None,
                 source_titles: list[str] | None = None, from_source: dict[str, str] | None = None, note: str = "", step: bool = False):
        super().__init__(parent)
        self.from_source = {k: v for k, v in (from_source or {}).items() if v}      # перенесене з джерела — позначаємо 📖
        self.source_titles = source_titles or []
        self.passport = passport
        self.auto_values = auto_values
        self.save_cb = save_cb
        self.widgets: dict[str, QWidget] = {}
        self.rows: dict[str, tuple[QLabel, QWidget]] = {}
        self.forms: dict[str, QFormLayout] = {}
        self._approved_values = _nonempty(passport.values)

        self.setWindowTitle("Крок 2 з 3 · Паспорт гри" if step else "Паспорт гри")
        self.resize(1000, 700)
        root = QVBoxLayout(self)
        self.banner = QLabel()
        self.banner.setWordWrap(True)
        told = [note] if note else []
        if self.from_source:
            told.insert(0, f"📖 З джерела задуму перенесено полів: {len(self.from_source)}. Перегляньте їх (позначені 📖), виправте, що не так, і затвердьте паспорт.")
        self.banner.setText(" ".join(told))
        self.banner.setVisible(bool(told))
        root.addWidget(self.banner)

        # --- верхня панель: режим і прогрес ---
        top = QHBoxLayout()
        self.rb_quick = QRadioButton("Спрощений (10 обов'язкових полів)")
        self.rb_detail = QRadioButton("Детальний (усі поля)")
        group = QButtonGroup(self)
        group.addButton(self.rb_quick)
        group.addButton(self.rb_detail)
        (self.rb_quick if passport.mode == "quick" else self.rb_detail).setChecked(True)
        self.rb_quick.toggled.connect(self._apply_mode)
        top.addWidget(QLabel("Режим:"))
        top.addWidget(self.rb_quick)
        top.addWidget(self.rb_detail)
        top.addStretch()
        self.progress = QLabel()
        top.addWidget(self.progress)
        root.addLayout(top)

        # --- розділи ліворуч, поля праворуч ---
        body = QHBoxLayout()
        self.section_list = QListWidget()
        self.section_list.setFixedWidth(290)
        self.pages = QStackedWidget()
        for s in SECTIONS:
            n = sum(1 for f in s.fields if f.key in self.from_source)
            self.section_list.addItem(f"📖{n}  {s.title}" if n else s.title)
        self.section_list.addItem(CRITERIA_TITLE)
        self._build_pages()
        self.section_list.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.section_list.setCurrentRow(0)
        body.addWidget(self.section_list)
        body.addWidget(self.pages, 1)
        root.addLayout(body, 1)

        self.status = QLabel()
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        # --- кнопки ---
        buttons = QHBoxLayout()
        btn_save = QPushButton("Зберегти")
        btn_save.clicked.connect(self._save)
        btn_export = QPushButton("Експорт .txt")
        btn_export.clicked.connect(self._export_txt)
        self.btn_approve = QPushButton("✓  Затвердити паспорт")
        self.btn_approve.setObjectName("primary")
        self.btn_approve.clicked.connect(self._approve)
        btn_close = QPushButton("Закрити")
        btn_close.clicked.connect(self._close)
        buttons.addWidget(btn_save)
        buttons.addWidget(btn_export)
        buttons.addStretch()
        buttons.addWidget(self.btn_approve)
        buttons.addWidget(btn_close)
        root.addLayout(buttons)

        self._apply_mode()
        self._refresh()

    # ---------- побудова ----------
    def _build_pages(self) -> None:
        """Сторінки будуються лише з полів поточного режиму, щоб не було порожніх місць."""
        quick = self.rb_quick.isChecked()
        current = self.pages.currentIndex()
        while self.pages.count():
            w = self.pages.widget(0)
            self.pages.removeWidget(w)
            w.deleteLater()
        self.widgets.clear()
        self.rows.clear()
        for sec in SECTIONS:
            self.pages.addWidget(self._build_section_page(sec, quick))
        self.pages.addWidget(self._build_criteria_page())
        if current >= 0:
            self.pages.setCurrentIndex(current)

    def _build_section_page(self, section, quick: bool) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setAlignment(Qt.AlignTop)
        title = QLabel(f"<b>{section.title}</b>")
        lay.addWidget(title)
        if section.intro:
            # Без переносу рядків: короткий текст із переносом резервує висоту під кілька рядків
            # і лишає під собою порожнечу.
            intro = QLabel(section.intro)
            intro.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            lay.addWidget(intro)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setFormAlignment(Qt.AlignLeft | Qt.AlignTop)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignTop)
        for f in section.fields:
            if quick and not f.quick:
                continue
            mine = f.key in self.from_source and self.passport.values.get(f.key, "").strip() == self.from_source[f.key].strip()
            label = QLabel(("📖 " if mine else "") + f.label + (" *" if f.quick else ""))
            label.setToolTip(f.hint)
            w = self._make_widget(f)
            w.setToolTip(f.hint)
            form.addRow(label, w)
            self.rows[f.key] = (label, w)
        self.forms[section.key] = form
        lay.addLayout(form, 0)
        lay.addStretch(1)
        note = QLabel("* — обов'язкове в спрощеному режимі. Наведіть мишу на поле, щоб побачити підказку.")
        note.setStyleSheet("color: #9a9ca5;")
        lay.addWidget(note)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        return scroll

    def _make_widget(self, f: Field) -> QWidget:
        value = self.passport.values.get(f.key, "")
        if f.kind == AUTO:
            w = QLineEdit(self.auto_values.get(f.key, ""))
            w.setReadOnly(True)
            w.setPlaceholderText("заповнює станція")
            self.widgets[f.key] = w
            return w
        if f.kind == LONG:
            w = QPlainTextEdit(value)
            w.setPlaceholderText(f.example)
            w.setFixedHeight(80)
            w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            w.textChanged.connect(self._refresh)
            self.widgets[f.key] = w
            return w
        if f.kind == SOURCE:
            w = QComboBox()
            w.setEditable(True)        # вибрати назву з «Джерела задуму» АБО вписати своє
            w.addItem("")
            w.addItems(self.source_titles)
            w.setCurrentText(value)
            if not self.source_titles:
                w.setPlaceholderText("спершу додайте джерела в меню «Гра → Джерела задуму»")
            w.currentTextChanged.connect(self._refresh)
            self.widgets[f.key] = w
            return w
        if f.kind == CHOICE:
            w = QComboBox()
            w.setEditable(True)
            w.addItem("")
            w.addItems(f.choices)
            w.setCurrentText(value)
            w.lineEdit().setPlaceholderText(f.example)
            w.currentTextChanged.connect(self._refresh)
            self.widgets[f.key] = w
            return w
        edit = QLineEdit(value)
        edit.setPlaceholderText(f.example or f.hint)
        edit.textChanged.connect(self._refresh)
        self.widgets[f.key] = edit
        if f.kind == FILE:
            holder = QWidget()
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(edit)
            btn = QPushButton("Вибрати…")
            folder = f.key in ("ref_images", "own_files")
            btn.clicked.connect(lambda _=False, e=edit, d=folder: self._browse(e, d))
            row.addWidget(btn)
            return holder
        return edit

    def _build_criteria_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(QLabel(f"<b>{CRITERIA_TITLE}</b>"))
        intro = QLabel("За цим переліком станція перевіряє гру перед збіркою. "
                       "Зніміть галочку, якщо критерій не потрібен.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.criteria_boxes: dict[str, QCheckBox] = {}
        for c in DONE_CRITERIA:
            cb = QCheckBox(c)
            cb.setChecked(self.passport.criteria.get(c, True))
            self.criteria_boxes[c] = cb
            lay.addWidget(cb)
        lay.addWidget(QLabel("Додаткові критерії (кожен з нового рядка):"))
        self.extra = QPlainTextEdit(self.passport.extra_criteria)
        self.extra.setFixedHeight(110)
        lay.addWidget(self.extra)
        lay.addStretch()
        return page

    # ---------- логіка ----------
    def _browse(self, edit: QLineEdit, folder: bool) -> None:
        if folder:
            path = QFileDialog.getExistingDirectory(self, "Виберіть папку", edit.text())
        else:
            path, _ = QFileDialog.getOpenFileName(
                self, "Виберіть файл", edit.text(), "Книги (*.pdf *.epub *.txt *.docx);;Усі файли (*)")
        if path:
            edit.setText(path)

    def _apply_mode(self) -> None:
        quick = self.rb_quick.isChecked()
        if self.widgets:
            self._collect()
            self._build_pages()
        # у спрощеному режимі показуємо лише розділи з обов'язковими полями (+ критерії)
        for i, s in enumerate(SECTIONS):
            has_quick = any(f.quick for f in s.fields)
            self.section_list.item(i).setHidden(quick and not has_quick)
        if self.section_list.currentItem() and self.section_list.currentItem().isHidden():
            self.section_list.setCurrentRow(0)

    def _collect(self) -> None:
        for key, w in self.widgets.items():
            if isinstance(w, QLineEdit) and w.isReadOnly():
                continue
            if isinstance(w, QPlainTextEdit):
                val = w.toPlainText()
            elif isinstance(w, QComboBox):
                val = w.currentText()
            else:
                val = w.text()
            self.passport.values[key] = val.strip()
        if hasattr(self, "criteria_boxes"):
            self.passport.criteria = {c: cb.isChecked() for c, cb in self.criteria_boxes.items()}
        if hasattr(self, "extra"):
            self.passport.extra_criteria = self.extra.toPlainText()
        self.passport.mode = "quick" if self.rb_quick.isChecked() else "detailed"

    def _refresh(self, *_args) -> None:
        if not hasattr(self, "criteria_boxes"):
            return
        self._collect()
        if self.passport.approved and _nonempty(self.passport.values) != self._approved_values:
            self.passport.unapprove()
        q_done, q_total = self.passport.quick_progress()
        a_done, a_total = self.passport.filled_total()
        self.progress.setText(f"Обов'язкові: {q_done}/{q_total}   ·   усього: {a_done}/{a_total}")
        if self.passport.approved:
            self.status.setText(f"Паспорт затверджено {self.passport.approved_at.replace('T', ' ')}. "
                                "Зміна будь-якого поля знімає затвердження.")
        elif self.passport.quick_complete():
            self.status.setText("Обов'язкові поля заповнено. Порожні поля агент запропонує сам на етапі «Задум».")
        else:
            self.status.setText("Бракує: " + ", ".join(self.passport.missing_quick()))

    def _export_txt(self) -> None:
        """Вивантажити весь паспорт у читабельний .txt (поточні значення з екрана)."""
        from pathlib import Path

        from ..core.passport import DONE_CRITERIA, SECTIONS
        vals = dict(self.passport.values)          # поточні значення з віджетів, без зміни стану
        for key, w in self.widgets.items():
            if isinstance(w, QPlainTextEdit):
                vals[key] = w.toPlainText().strip()
            elif isinstance(w, QComboBox):
                vals[key] = w.currentText().strip()
            elif isinstance(w, QLineEdit):
                vals[key] = w.text().strip()
        title = (vals.get("title") or "Паспорт гри").strip()
        lines = [f"ПАСПОРТ ГРИ: {title}", "=" * 44, ""]
        if self.passport.approved and self.passport.approved_at:
            lines += [f"Затверджено: {self.passport.approved_at.replace('T', ' ')}", ""]
        for sec in SECTIONS:
            body = []
            for f in sec.fields:
                v = vals.get(f.key) or self.auto_values.get(f.key, "")
                if v:
                    body.append(f"  {f.label}: {v}")
            if body:
                lines.append(sec.title.upper())
                lines += body
                lines.append("")
        done = [c for c in DONE_CRITERIA if self.passport.criteria.get(c)]
        if done or (getattr(self.passport, "extra_criteria", "") or "").strip():
            lines.append("КРИТЕРІЇ «ГОТОВО»")
            lines += [f"  ✓ {c}" for c in done]
            if (self.passport.extra_criteria or "").strip():
                lines.append(f"  + {self.passport.extra_criteria.strip()}")
            lines.append("")
        safe = "".join(ch if ch.isalnum() or ch in " _-()" else "_" for ch in title) or "passport"
        path, _ = QFileDialog.getSaveFileName(self, "Зберегти паспорт", safe + ".txt",
                                              "Текстові файли (*.txt)")
        if not path:
            return
        try:
            Path(path).write_text("\n".join(lines), encoding="utf-8")
            self.status.setText(f"Паспорт експортовано: {path}")
        except OSError as e:
            QMessageBox.warning(self, "Паспорт гри", f"Не вдалося зберегти файл: {e}")

    def _save(self) -> None:
        self._refresh()
        self.save_cb(self.passport)
        self._refresh()
        self.status.setText(self.status.text() + "  Збережено.")

    def _approve(self) -> None:
        self._collect()
        if not self.passport.quick_complete():
            QMessageBox.information(self, "Паспорт гри",
                                    "Спершу заповніть обов'язкові поля:\n" + "\n".join(self.passport.missing_quick()))
            return
        self.passport.approve()
        self._approved_values = _nonempty(self.passport.values)
        self.save_cb(self.passport)
        self._refresh()

    def _close(self) -> None:
        self._refresh()
        self.save_cb(self.passport)
        self.accept()
