"""Запуск станції Haviton."""

from __future__ import annotations

import datetime
import faulthandler
import os
import sys
import threading
import traceback
from pathlib import Path

from PySide6.QtCore import QLockFile, QSettings, QThreadPool, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import APP_NAME, VERSION
from .core import config
from .ui import theme
from .ui.main_window import MainWindow

STYLE = theme.STYLE
_fault_file = None


def crash_log_path():
    return config.config_dir() / "crash.log"


def _write_crash(kind: str, text: str) -> None:
    try:
        with open(crash_log_path(), "a", encoding="utf-8") as f:
            f.write(f"\n===== {datetime.datetime.now():%Y-%m-%d %H:%M:%S} · Haviton {VERSION} · {kind} =====\n{text}\n")
    except OSError:
        pass


def _excepthook(exc_type, exc, tb):
    """Непередбачена помилка: пишемо в crash.log і пояснюємо людині, замість тихого зникнення вікна."""
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    _write_crash("помилка", text)
    sys.__stderr__ and sys.__stderr__.write(text)
    app = QApplication.instance()
    if app is not None and threading.current_thread() is threading.main_thread():
        QMessageBox.critical(None, APP_NAME,
                             f"Сталася помилка: {exc_type.__name__}: {exc}\n\n"
                             f"Подробиці записано у файл:\n{crash_log_path()}\n\n"
                             "Haviton продовжить роботу; якщо щось поводиться дивно — перезапустіть його.")


def _thread_hook(args):
    _write_crash("помилка у фоновому потоці",
                 "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))


def install_crash_handlers() -> None:
    global _fault_file
    sys.excepthook = _excepthook
    threading.excepthook = _thread_hook
    try:   # аварійне падіння (не Python-помилка) теж лишить слід
        _fault_file = open(config.config_dir() / "crash_native.log", "a", encoding="utf-8")
        faulthandler.enable(file=_fault_file)
    except (OSError, RuntimeError, ValueError):
        pass


def world_test() -> int:
    """Перевірка збірки: чи складає програма світ для Unity сама, без Godot (код виходу 0 — так)."""
    import tempfile

    from . import worldgen
    from .core import demo
    with tempfile.TemporaryDirectory() as tmp:
        game = Path(tmp) / "g" / "godot"
        demo.write(game)
        r = worldgen.build(game, 1, Path(tmp) / "out")
        size = (Path(tmp) / "out" / "world.bytes").stat().st_size if r["ok"] else 0
    if sys.stdout:
        print("HAVITON_WORLDTEST", "OK" if size > 1_000_000 else "FAIL", size, r["why"], flush=True)
    return 0 if size > 1_000_000 else 5


def main() -> int:
    install_crash_handlers()
    if "--worldtest" in sys.argv:
        return world_test()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    icon_path = Path(__file__).resolve().parent / "ui" / "haviton.png"
    if icon_path.is_file():                 # логотип Haviton у заголовку вікна й на панелі завдань
        app.setWindowIcon(QIcon(str(icon_path)))
    theme.apply(app, QSettings("haviton", "Haviton").value("theme", "light"))
    from .ui.fit import DialogFitter
    fitter = DialogFitter(app)             # вікна не вищі за екран: нижні кнопки завжди видно
    app.installEventFilter(fitter)

    # Одна копія Haviton: дві копії писали б той самий проєкт і Git одночасно.
    lock = QLockFile(str(config.config_dir() / "haviton.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(200):
        QMessageBox.information(None, APP_NAME, "Haviton уже відкрито. Перейдіть до відкритого вікна "
                                                "(панель завдань Windows).")
        return 0

    # фонові завдання (агент, бібліотеки, оновлення, чат) не мають чекати одне одного навіть на 2 ядрах
    pool = QThreadPool.globalInstance()
    pool.setMaxThreadCount(max(8, pool.maxThreadCount()))
    win = MainWindow()
    win.show()
    if "--selftest" in sys.argv:            # перевірка збірки: вікно відкрилося — і вийти (CI, macOS)
        QTimer.singleShot(3000, app.quit)
        app.exec()
        print("HAVITON_SELFTEST_OK", flush=True)
        lock.unlock()
        os._exit(0)
    code = app.exec()
    lock.unlock()
    if QThreadPool.globalInstance().activeThreadCount():
        # фоновий запит до ШІ ще йде — не чекаємо його (стан уже збережено при закритті)
        try:                                # у Haviton.exe без консолі sys.stdout = None
            if sys.stdout:
                sys.stdout.flush()
        except Exception:  # noqa: BLE001
            pass
        os._exit(code)
    return code
