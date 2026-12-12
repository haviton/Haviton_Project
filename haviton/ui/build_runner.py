"""Збирання гри у фоні: кроки компілятора йдуть у консоль, результат — у журнал і рядок стану."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Sig(QObject):
    line = Signal(str)
    done = Signal(dict)


class _Job(QRunnable):
    def __init__(self, orc):
        super().__init__()
        self.orc = orc
        self.sig = _Sig()

    def run(self):
        try:
            res = self.orc.build_game(log=self.sig.line.emit)
        except Exception as exc:  # noqa: BLE001
            res = {"ok": False, "report": f"Помилка збирання: {exc}"}
        self.sig.done.emit(res)


class BuildRunner(QObject):
    line = Signal(str)
    finished = Signal(dict)

    def __init__(self, orc, parent=None):
        super().__init__(parent)
        self.orc = orc
        self.busy = False
        self._job = None
        self.last: dict = {}
        # Окремий потік лише для збирання: на планшеті з 2 ядрами спільний пул зайнятий агентом
        # (запит до ШІ триває хвилини), і збирання чекало б у черзі, нічого не показуючи.
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)

    def start(self) -> bool:
        if self.busy or not self.orc.project:
            return False
        self.busy = True
        self.line.emit("📦 Збираю гру: пакет Godot, .exe й інсталятор…")
        self._job = _Job(self.orc)
        self._job.sig.line.connect(self.line)
        self._job.sig.done.connect(self._done)
        self.pool.start(self._job)
        return True

    def _done(self, res: dict):
        self.busy = False
        self.last = res
        self.line.emit(("✓ " if res.get("ok") else "× ") + res.get("report", ""))
        self.finished.emit(res)

    def wait(self, ms: int = 900000) -> bool:
        return self.pool.waitForDone(ms)
