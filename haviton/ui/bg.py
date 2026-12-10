"""Фонові завдання для вікон: довга робота в окремому потоці, результат — у головному."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Sig(QObject):
    done = Signal(object, object)       # результат, помилка


class _Job(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.sig = _Sig()

    def run(self):
        try:
            res = self.fn()
        except Exception as exc:  # noqa: BLE001 — помилку віддаємо в головний потік
            self.sig.done.emit(None, exc)
            return
        self.sig.done.emit(res, None)


_alive: set = set()


def run_bg(fn, on_done=None) -> None:
    """fn() у фоні; on_done(результат, помилка) — у головному потоці."""
    job = _Job(fn)
    _alive.add(job.sig)

    def finish(res, err):
        _alive.discard(job.sig)
        if on_done:
            on_done(res, err)

    job.sig.done.connect(finish)
    QThreadPool.globalInstance().start(job)
