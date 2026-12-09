"""Перевірка вікон без екрана: запускається в GitHub Actions перед збіркою інсталятора."""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = tmp

from PySide6.QtWidgets import QApplication  # noqa: E402

from haviton.core.passport import quick_fields  # noqa: E402
from haviton.ui.main_window import MainWindow  # noqa: E402
from haviton.ui.passport_dialog import PassportDialog  # noqa: E402

app = QApplication(sys.argv)
win = MainWindow()
win.orc.connector("storage").values["folder"] = os.path.join(tmp, "store")
win.orc.open_project("Тестова гра")
win.refresh_all()

dlg = PassportDialog(win.orc.passport, win.orc.auto_values(), win.orc.save_passport, win)
dlg.rb_detail.setChecked(True)
dlg.rb_quick.setChecked(True)
for f in quick_fields():
    w = dlg.widgets[f.key]
    if hasattr(w, "setPlainText"):
        w.setPlainText("тест")
    elif hasattr(w, "setCurrentText"):
        w.setCurrentText("тест")
    else:
        w.setText("тест")
dlg._approve()
assert win.orc.passport.approved, "паспорт не затверджено"
dlg._close()
win.refresh_all()
assert "затверджено" in win.passport_label.text()
print("UI OK:", win.passport_label.text())
