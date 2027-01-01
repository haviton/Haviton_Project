"""Перенесення гри в Unity у фоні: кроки — у консоль, результат — сигналом."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Sig(QObject):
    line = Signal(str)
    done = Signal(dict)


class _Job(QRunnable):
    def __init__(self, orc):
        super().__init__()
        self.orc, self.sig = orc, _Sig()

    def run(self):
        try:
            res = self.orc.unity_project(self.sig.line.emit)
        except Exception as exc:  # noqa: BLE001 — причину покаже вікно
            res = {"ok": False, "report": f"Не вдалося підготувати проєкт Unity: {exc}"}
        self.sig.done.emit(res)


class UnityRunner(QObject):
    line = Signal(str)
    finished = Signal(dict)

    def __init__(self, orc, parent=None):
        super().__init__(parent)
        self.orc, self.busy, self._job = orc, False, None
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)

    def start(self) -> bool:
        if self.busy or not self.orc.project:
            return False
        self.busy = True
        self._job = _Job(self.orc)
        self._job.sig.line.connect(self.line)
        self._job.sig.done.connect(self._done)
        self.pool.start(self._job)
        return True

    def _done(self, res: dict):
        self.busy = False
        self.line.emit(("✓ " if res.get("ok") else "× ") + res.get("report", ""))
        self.finished.emit(res)

    def wait(self, ms: int = 600000) -> bool:
        return self.pool.waitForDone(ms)
