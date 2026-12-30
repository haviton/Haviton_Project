"""Запуск агента з інтерфейсу: ▶ Старт (працює до вашого рішення), ⏸ Пауза, ▸❚ Один крок."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal

from ..core.agent import Agent, StepResult
from ..core.corridor import BUDGET, DONE, IDLE, PAUSED, RUNNING, STUCK, WAITING


class _Sig(QObject):
    done = Signal(object)


class _Job(QRunnable):
    def __init__(self, agent: Agent, snapshot: dict):
        super().__init__()
        self.agent, self.snapshot = agent, snapshot
        self.sig = _Sig()

    def run(self):
        try:
            res = self.agent.work(self.snapshot)
        except Exception as exc:  # noqa: BLE001 — інакше агент назавжди лишився б «зайнятим»
            res = StepResult("stuck", [("fail", f"Непередбачена помилка агента: {exc}")])
        self.sig.done.emit(res)


class AgentRunner(QObject):
    changed = Signal()
    event = Signal(str)          # рядок для вкладки «Агент»

    def __init__(self, orchestrator, parent=None):
        super().__init__(parent)
        self.orc = orchestrator
        self.agent = Agent(orchestrator)
        self.pool = QThreadPool.globalInstance()
        self.busy = False
        self.continuous = False
        self._pause_requested = False
        self._job = None

    @property
    def run(self):
        return self.orc.corridor

    def can_start(self) -> tuple[bool, str]:
        if not self.orc.project:
            return False, "Спершу відкрийте гру"
        if self.run.status == DONE:
            return False, "Гру завершено"
        from ..core import idea_source
        if idea_source.needed(self.orc):
            return False, "Спершу джерело задуму: відкрийте «Джерела задуму» (Ctrl+D), додайте текст і перегляньте паспорт"
        if self.run.status == WAITING:
            return False, "Агент чекає вашого рішення"
        if not self.orc.connector("ai_model").is_free() and self.orc.budget_left() <= 0:
            if self.run.status != BUDGET:
                self.run.set_status(BUDGET)
                self.run.log("fail", f"Бюджет вичерпано: витрачено ${self.orc.spent_usd():.2f} з "
                                     f"${self.orc.connector('ai_model').budget():g}")
            return False, "Бюджет на цю гру вичерпано — збільште ліміт"
        stage = self.run.current()
        missing = self.orc.missing_for_stage(stage.id) if stage else []
        if missing:
            return False, "Бракує роз'ємів: " + ", ".join(missing)
        return True, ""

    def start(self):
        self._launch(continuous=True)

    def step_once(self):
        self._launch(continuous=False)

    def pause(self):
        if self.busy:
            self._pause_requested = True
            self.event.emit("⏸ Пауза після поточного кроку…")
        else:
            self.continuous = False
            if self.run.status == RUNNING:
                self.run.set_status(PAUSED)
        self.changed.emit()

    def _launch(self, continuous: bool):
        if self.busy:
            return
        ok, why = self.can_start()
        if not ok:
            self.event.emit(f"⚠ {why}")
            self.changed.emit()
            return
        self.continuous = continuous
        self._pause_requested = False
        if self.run.status in (IDLE, PAUSED, STUCK, BUDGET):
            self.run.set_status(RUNNING)
        self._step()

    def _step(self):
        stage = self.run.current()
        if stage is None:
            return
        self.busy = True
        self.event.emit(f"▶ {self.run.label()} · етап «{stage.title}»")
        self.changed.emit()
        self._job = _Job(self.agent, self.agent.snapshot())
        self._job.sig.done.connect(self._done)
        self.pool.start(self._job)

    def _done(self, result: StepResult):
        self.busy = False
        before = len(self.run.events)
        self.agent.apply(result)
        for e in self.run.events[before:]:
            mark = {"ok": "✓", "fail": "×", "back": "↺", "human": "👤", "ai": "◆", "scope": "⚠"}.get(e.kind, "·")
            self.event.emit(f"{mark} [{e.stage}] {e.text}")
        if self.run.status == RUNNING and not self.orc.connector("ai_model").is_free() and self.orc.budget_left() <= 0:
            self.run.set_status(BUDGET)
            self.run.log("fail", f"Бюджет вичерпано: витрачено ${self.orc.spent_usd():.2f} з "
                                 f"${self.orc.connector('ai_model').budget():g} — агента зупинено")
            self.event.emit(f"× {self.run.events[-1].text}")
        status = self.run.status
        if status == RUNNING and self.continuous and not self._pause_requested:
            QTimer.singleShot(250, self._step)
        elif status == RUNNING:
            self.run.set_status(PAUSED)
        self.changed.emit()

    def wait(self, ms: int = 120000) -> bool:
        return self.pool.waitForDone(ms)
