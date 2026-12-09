"""Перевірка вікон без екрана: запускається в GitHub Actions перед збіркою інсталятора.

Також робить знімки вікон у папку screenshots/, щоб їх можна було переглянути без комп'ютера.
"""

import os
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = tmp
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

from PySide6.QtWidgets import QApplication  # noqa: E402

from haviton.app import STYLE  # noqa: E402
from haviton.core.passport import quick_fields  # noqa: E402
from haviton.core.sources import OK  # noqa: E402
from haviton.ui.connector_dialog import ConnectorDialog  # noqa: E402
from haviton.ui.main_window import MainWindow  # noqa: E402
from haviton.ui.passport_dialog import PassportDialog  # noqa: E402
from haviton.ui.sources_dialog import SourcesDialog  # noqa: E402

app = QApplication(sys.argv)
app.setStyle("Fusion")
app.setStyleSheet(STYLE)
f = app.font()
f.setFamily("Segoe UI")
app.setFont(f)


def shot(widget, name):
    widget.show()
    app.processEvents()
    widget.grab().save(os.path.join(SHOTS, name))


win = MainWindow()
win.orc.connector("storage").values["folder"] = os.path.join(tmp, "store")
win.orc.open_project("Острів скарбів")
win.refresh_all()

# --- джерела ---
book = os.path.join(tmp, "ostriv.txt")
with open(book, "w", encoding="utf-8") as f:
    f.write("Глава 1. Старий пірат у трактирі «Адмірал Бенбоу».\nГлава 2. Карта острова.")
docx = os.path.join(tmp, "notes.docx")
with zipfile.ZipFile(docx, "w") as z:
    z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Ідеї рівнів</w:t></w:r></w:p></w:body></w:document>")

src = SourcesDialog(win.orc.sources, log=win._append_log, parent=win)
src._read(win.orc.sources.add_file(book))
src._read(win.orc.sources.add_file(docx))
src._read(win.orc.sources.add_url("https://uk.wikipedia.org/wiki/Острів_скарбів"))
win.orc.sources.add_note("Мій задум", "Морська пригода для підлітків, без крові.")
src.wait_all(60000)
app.processEvents()
src.refresh()
for s in win.orc.sources.sources:
    print("джерело:", s.title, "|", s.describe())
statuses = {s.kind: s.status for s in win.orc.sources.sources}
assert statuses["file"] == OK and statuses["note"] == OK, "файли або нотатка не прочитані"
src.list.setCurrentRow(0)
shot(src, "2_dzherela.png")
src.accept()

# --- паспорт ---
dlg = PassportDialog(win.orc.passport, win.orc.auto_values(), win.orc.save_passport, win,
                     source_titles=win.orc.sources.titles())
assert "book_file" not in dlg.widgets, "у швидкому режимі не мало бути полів детального"
dlg.rb_detail.setChecked(True)
assert dlg.widgets["book_file"].count() == len(win.orc.sources.sources) + 1
dlg.widgets["source"].setText("Книга Стівенсона")
dlg.rb_quick.setChecked(True)
for f in quick_fields():
    w = dlg.widgets[f.key]
    if hasattr(w, "setPlainText"):
        w.setPlainText("тест")
    elif hasattr(w, "setCurrentText"):
        w.setCurrentText("Пригода")
    else:
        w.setText("тест")
shot(dlg, "3_pasport_shvydkyi.png")
dlg.rb_detail.setChecked(True)
dlg.section_list.setCurrentRow(0)
shot(dlg, "4_pasport_detalnyi.png")
dlg.rb_quick.setChecked(True)
dlg._approve()
assert win.orc.passport.values.get("source") == "Книга Стівенсона", "поле загубилося при перемиканні режиму"
assert win.orc.passport.approved, "паспорт не затверджено"
dlg._close()

win.refresh_all()
assert "затверджено" in win.passport_label.text()
win.orc.check_all()
win.refresh_all()
win.select_in_tree(("passport",))
win.tabs.setCurrentIndex(0)
shot(win, "0_redaktor_ohliad.png")
win.select_in_tree(("connector", "ai_model"))
win.tabs.setCurrentIndex(1)
shot(win, "0_redaktor_scena.png")
win.select_in_tree(("stage", 1))
win.tabs.setCurrentIndex(2)
win.console.setCurrentIndex(0)
shot(win, "0_redaktor_hra.png")
win.tabs.setCurrentIndex(0)
shot(ConnectorDialog(win.orc.connector("ai_model"), win), "5_rozyem_shi.png")
md = open(os.path.join(win.orc.project.root, "design", "passport.md"), encoding="utf-8").read()
assert "Джерела задуму" in md
# --- усі розділи паспорта (новий, порожній паспорт: сірим видно приклади) ---
from haviton.core.passport import Passport  # noqa: E402

view = PassportDialog(Passport(), win.orc.auto_values(), lambda _p: None, win,
                      source_titles=win.orc.sources.titles())
view.rb_detail.setChecked(True)
for i in range(view.section_list.count()):
    view.section_list.setCurrentRow(i)
    shot(view, f"pasport_{i + 1:02d}.png")
view.reject()

print("UI OK:", win.passport_label.text(), "|", win.sources_label.text())
