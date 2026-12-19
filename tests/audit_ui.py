"""Аудит вікон: натискає кожен пункт меню, кнопку панелі, кнопку вкладок, картки, інспектора й діалогів.

Модальні вікна не чекають людини: діалоги відкриваються, у них натискаються кнопки, потім вони закриваються;
питання отримують «Так», вибір файлу — «скасовано». Кожна помилка Python записується з місцем, де сталася.
Результат — screenshots/audit_ui.txt. Два проходи: без відкритої гри і з відкритою грою.
"""

import faulthandler
import os
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.makedirs(os.path.join(ROOT, "screenshots"), exist_ok=True)
OUT = open(os.path.join(ROOT, "screenshots", "audit_ui.txt"), "w", encoding="utf-8", buffering=1)
faulthandler.dump_traceback_later(900, exit=True, file=OUT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = tmp

from PySide6.QtGui import QAction, QDesktopServices  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (QAbstractButton, QApplication, QDialog, QFileDialog, QInputDialog,  # noqa: E402
                               QMessageBox, QPushButton, QToolButton)

app = QApplication(sys.argv)

LOG: list[str] = []
ERRORS: list[str] = []
current = ["—"]


def say(text):
    print(text)
    OUT.write(text + "\n")
    LOG.append(text)


def hook(et, ev, tb):
    msg = "".join(traceback.format_exception(et, ev, tb))
    ERRORS.append(f"[{current[0]}]\n{msg}")
    say(f"   ⛔ ПОМИЛКА у «{current[0]}»: {et.__name__}: {ev}")
    say("      " + "      ".join(traceback.format_exception(et, ev, tb)[-3:]))


sys.excepthook = hook

# ------------------------------------------------------------------ модальні вікна не чекають людини
MESSAGES: list[str] = []
_depth = [0]
SKIP_DIALOG_BUTTONS = ("Видал", "Повернути до", "Відновити", "Скасувати повернення", "Зібрати", "Грати",
                       "Вийти", "Імпорт", "Закрити", "Скасувати", "Cancel", "OK", "Зберегти")


def fake_exec(self, *a, **k):
    title = self.windowTitle() or type(self).__name__
    say(f"   ↳ діалог «{title}» ({type(self).__name__})")
    self.show()
    app.processEvents()
    if _depth[0] == 0:
        _depth[0] += 1
        try:
            texts_done = set()
            for _round in range(40):        # діалог може перебудувати кнопки після натискання — беремо їх заново
                pending = []
                for b in self.findChildren(QPushButton):
                    try:
                        t = b.text().strip()
                        if t and t not in texts_done and b.isVisible() and b.isEnabled():
                            pending.append(b)
                    except RuntimeError:
                        continue
                if not pending:
                    break
                b = pending[0]
                t = b.text().strip()
                texts_done.add(t)
                if any(s in t for s in SKIP_DIALOG_BUTTONS):
                    continue
                prev = current[0]
                current[0] = f"{title} → {t}"
                try:
                    b.click()
                    QTest.qWait(150)
                except Exception:  # noqa: BLE001
                    hook(*sys.exc_info())
                current[0] = prev
                if not self.isVisible():
                    break
        finally:
            _depth[0] -= 1
    self.reject() if self.isVisible() else None
    return 0


QDialog.exec = fake_exec
QDialog.exec_ = fake_exec


def _msg(kind):
    def f(parent, title, text="", *a, **k):
        MESSAGES.append(f"{kind}: {title} — {str(text)[:160]}")
        say(f"   ↳ {kind}: {str(text)[:160]!r}")
        return QMessageBox.Yes if kind == "питання" else QMessageBox.Ok
    return staticmethod(f)


QMessageBox.question = _msg("питання")
QMessageBox.information = _msg("інфо")
QMessageBox.warning = _msg("попередження")
QMessageBox.critical = _msg("помилка")
QMessageBox.about = _msg("про програму")
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getInt = staticmethod(lambda *a, **k: (0, False))
QInputDialog.getDouble = staticmethod(lambda *a, **k: (0.0, False))
QInputDialog.getMultiLineText = staticmethod(lambda *a, **k: ("", False))
QDesktopServices.openUrl = staticmethod(lambda *a, **k: say(f"   ↳ відкрити посилання {a[0].toString() if a else ''}") or True)
import subprocess  # noqa: E402
import webbrowser  # noqa: E402

_popen = subprocess.Popen


class _NoPopen:
    def __init__(self, args, *a, **k):
        say(f"   ↳ запуск програми {str(args)[:120]}")
        self.returncode = 0
        self.pid = 0

    def poll(self):
        return 0

    def wait(self, *a, **k):
        return 0

    def communicate(self, *a, **k):
        return b"", b""


webbrowser.open = lambda *a, **k: say(f"   ↳ браузер {a[:1]}") or True
if hasattr(os, "startfile"):
    os.startfile = lambda *a, **k: say(f"   ↳ відкрити теку {a[:1]}")

from haviton.ui import main_window as mw_mod  # noqa: E402
from haviton.ui.main_window import MainWindow  # noqa: E402

mw_mod.subprocess.Popen = _NoPopen        # «Відкрити теку» не запускає провідник

SKIP_ACTIONS = ("Вийти", "Вихід", "Старт агента", "Один крок", "Зібрати гру", "Грати")


def run_action(name, fn):
    current[0] = name
    faulthandler.dump_traceback_later(120, exit=True, file=OUT)    # одна дія не може висіти довше 2 хв
    t0 = time.monotonic()
    n_err = len(ERRORS)
    try:
        fn()
        for _ in range(4):
            app.processEvents()
            QTest.qWait(50)
    except Exception:  # noqa: BLE001
        hook(*sys.exc_info())
    faulthandler.cancel_dump_traceback_later()
    dt = time.monotonic() - t0
    mark = "⛔" if len(ERRORS) > n_err else "✓"
    say(f"{mark} {name}" + (f"  ({dt:.1f} с — повільно)" if dt > 3 else ""))


def walk_menus(win, label):
    say(f"\n=== Меню ({label}) ===")
    shortcuts = {}
    for top in win.menuBar().actions():
        menu = top.menu()
        if not menu:
            continue
        stack = [(top.text().replace("&", ""), menu)]
        while stack:
            path, m = stack.pop(0)
            for a in m.actions():
                if a.isSeparator():
                    continue
                name = f"{path} → {a.text().replace('&', '')}"
                if a.menu():
                    stack.append((name, a.menu()))
                    continue
                sc = a.shortcut().toString()
                if sc:
                    shortcuts.setdefault(sc, []).append(name)
                if any(s in a.text() for s in SKIP_ACTIONS):
                    say(f"· {name} — пропущено (довга дія, перевіряється окремо)")
                    continue
                if not a.isEnabled():
                    say(f"○ {name} — вимкнено")
                    continue
                run_action(name, a.trigger)
    for sc, names in shortcuts.items():
        if len(names) > 1:
            say(f"⚠ однакове скорочення {sc}: {names}")
            ERRORS.append(f"однакове скорочення {sc}: {names}")


def walk_buttons(win, label, root=None, where=""):
    root = root or win
    say(f"\n=== Кнопки ({label}{' · ' + where if where else ''}) ===")
    seen = set()
    for b in list(root.findChildren(QAbstractButton)):
        try:
            if isinstance(b, QToolButton) and isinstance(b.defaultAction(), QAction):
                t = b.defaultAction().text()
            else:
                t = b.text()
            t = t.strip().replace("&", "")
            if not t or t in seen or not b.isVisible():
                continue
        except RuntimeError:
            continue
        seen.add(t)
        if any(s in t for s in SKIP_ACTIONS) or t in ("▶  Старт", "Старт", "■  Зупинити"):
            say(f"· «{t}» — пропущено")
            continue
        if not b.isEnabled():
            say(f"○ «{t}» — вимкнена")
            continue
        run_action(f"кнопка «{t}»", b.click)


def live_texts(root):
    out = []
    for b in root.findChildren(QPushButton):
        try:
            t = b.text().strip()
            if t and b.isVisible() and b.isEnabled() and t not in out:
                out.append(t)
        except RuntimeError:
            continue
    return out


def find_button(root, text):
    for b in root.findChildren(QPushButton):
        try:
            if b.text().strip() == text and b.isVisible() and b.isEnabled():
                return b
        except RuntimeError:
            continue
    return None


def safe(fn, *a):
    try:
        fn(*a)
    except Exception:  # noqa: BLE001 — обхід не повинен падати через саму перевірку
        hook(*sys.exc_info())


def walk_tree(win, label):
    say(f"\n=== Дерево проєкту й інспектор ({label}) ===")
    from PySide6.QtCore import Qt
    keys = [(it.data(0, Qt.UserRole), it.text(0).strip()) for it in win._iter_items()]
    for data, name in keys:
        run_action(f"дерево: {name}", lambda data=data: win.select_in_tree(data))
        for t in live_texts(win.inspector):
            if any(s in t for s in SKIP_ACTIONS + ("Скласти заново",)):
                continue
            win.select_in_tree(data)             # дерево могло перебудуватися — знову вибираємо цей пункт
            app.processEvents()
            b = find_button(win.inspector, t)
            if b is not None:
                run_action(f"   інспектор «{name}» → «{t}»", b.click)


def walk_tabs(win, label):
    say(f"\n=== Вкладки ({label}) ===")
    for i in range(win.tabs.count()):
        run_action(f"вкладка «{win.tabs.tabText(i).strip()}»", lambda i=i: win.tabs.setCurrentIndex(i))
        walk_buttons(win, label, win.tabs.widget(i), win.tabs.tabText(i).strip())


os.environ["HAVITON_NO_READINESS"] = "1"     # вікно готовності перевіряємо окремо
win = MainWindow()
win.resize(1600, 950)
win.show()
app.processEvents()
win.orc.connector("storage").values["folder"] = os.path.join(tmp, "store")
godot = os.environ.get("HAVITON_TEST_GODOT", "")
if godot:
    win.orc.connector("godot").values["godot_path"] = godot
ai = win.orc.connector("ai_model")
ai.values["provider"] = "Тест (без ШІ)"

OUT.write("(дія, що зависла б, буде видна внизу файла)\n")
say(f"Аудит вікон Haviton · {time.strftime('%Y-%m-%d %H:%M')}")
# --- прохід 1: без гри ---
safe(walk_menus, win, "без гри")
safe(walk_tabs, win, "без гри")
safe(walk_tree, win, "без гри")

# --- прохід 2: з відкритою грою ---
win.orc.open_project("Аудит гри")
win.refresh_all()
app.processEvents()
safe(walk_menus, win, "з грою")
safe(walk_tabs, win, "з грою")
safe(walk_tree, win, "з грою")
say("\n=== Панелі ===")
for dock_name in ("chat", "console", "dock_console"):
    w = getattr(win, dock_name, None)
    if w is not None:
        safe(walk_buttons, win, "з грою", w, dock_name)

say(f"\nПідсумок: помилок {len(ERRORS)}, повідомлень {len(MESSAGES)}")
for e in ERRORS:
    say("\n--- " + e)
say("AUDIT DONE")
OUT.flush()
os._exit(0)
