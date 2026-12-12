"""Коридор-спіраль: гра росте версіями й колами, а не прямою лінією.

  версія (v1 Прототип → v2 Вміст → v3 Полірування)
    └─ коло (1, 2, 3 …): Задум → Дизайн → Будівництво → Перевірка → Оцінка
         ├─ малий цикл: Перевірка не пройшла → назад у Будівництво (ліміт спроб)
         └─ великий цикл: на Оцінці людина повертає з побажаннями → нове коло з Дизайну (або Задуму)

Стан зберігається в папці гри: agent/run.json.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from . import safe_io


class StageState(str, Enum):
    WAITING = "очікує"
    ACTIVE = "в роботі"
    CHECKING = "перевірка"
    DONE = "готово"
    FAILED = "не пройшов перевірку"


@dataclass
class Stage:
    id: str
    title: str
    goal: str
    check: str
    needs: list[str]
    state: StageState = StageState.WAITING


def default_stages() -> list[Stage]:
    return [
        Stage("idea", "Задум", "Агент доповнює паспорт гри, ви затверджуєте", "Паспорт гри затверджено", ["ai_model"]),
        Stage("design", "Дизайн", "Дизайн-документ цієї версії гри",
              "Є розділи: рівні, механіки, перемога, поразка, керування", ["ai_model"]),
        Stage("build", "Будівництво", "Агент будує сцену в Godot і пише код", "Об'єкти в сцені, код записано",
              ["ai_model", "godot"]),
        Stage("check", "Перевірка", "Godot перевіряє код, станція шукає помилки", "Немає помилок у коді й сцені", ["godot"]),
        Stage("review", "Оцінка", "Ви дивитеся результат і вирішуєте",
              "Версію прийнято або повернуто з побажаннями", []),
    ]


VERSIONS = [
    ("v1", "Прототип", "Сірі фігури замість моделей, але всю гру видно від початку до кінця."),
    ("v2", "Вміст", "Справжні моделі, текстури й звуки з бібліотек."),
    ("v3", "Полірування", "Меню, ефекти, баланс і виправлення."),
]

MAX_ATTEMPTS = 3

# стани агента
IDLE = "очікує старту"
RUNNING = "працює"
PAUSED = "пауза"
WAITING = "чекає вашого рішення"
STUCK = "застряг — потрібна допомога"
BUDGET = "бюджет вичерпано"
DONE = "гру завершено"


@dataclass
class RunEvent:
    time: str
    version: int
    lap: int
    stage: str
    kind: str          # info | ok | fail | back | human | ai | scope
    text: str


@dataclass
class Corridor:
    stages: list[Stage] = field(default_factory=default_stages)
    version: int = 0           # індекс у VERSIONS
    lap: int = 1
    stage: int = 0             # індекс поточного етапу
    attempts: int = 0          # спроби в малому циклі
    status: str = IDLE
    feedback: str = ""         # побажання людини для наступного кола
    last_errors: list[str] = field(default_factory=list)
    design_file: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    events: list[RunEvent] = field(default_factory=list)
    laps_total: int = 1
    scope_hint: str = ""       # «зменш обсяг» — додається до запитів агента, поки розділ не прийнято
    chapters: list[dict] = field(default_factory=list)   # розділи сюжету [{title, goal}]; version — номер розділу
    root: Path | None = field(default=None, repr=False)

    # ---------------------------------------------------------------- збереження
    @property
    def file(self) -> Path | None:
        return self.root / "agent" / "run.json" if self.root else None

    @classmethod
    def load(cls, project_root: Path | None) -> "Corridor":
        c = cls(root=Path(project_root) if project_root else None)
        if not c.file or not c.file.exists():
            return c
        data, note = safe_io.read_json(c.file, default=None)
        if not isinstance(data, dict):
            return c
        for k in ("version", "lap", "stage", "attempts", "status", "feedback", "last_errors", "design_file",
                  "tokens_in", "tokens_out", "laps_total", "scope_hint", "chapters"):
            if k in data:
                setattr(c, k, data[k])
        try:     # пошкоджені чи старі значення не повинні валити програму
            c.stage = min(max(int(c.stage), 0), len(c.stages) - 1)
            if not isinstance(c.chapters, list):
                c.chapters = []
            c.version = min(max(int(c.version), 0), max(len(c.chapters), 1) - 1)
            c.lap, c.attempts = max(int(c.lap), 1), max(int(c.attempts), 0)
            c.tokens_in, c.tokens_out = max(int(c.tokens_in), 0), max(int(c.tokens_out), 0)
        except (TypeError, ValueError):
            c.stage, c.version, c.lap, c.attempts = 0, 0, 1, 0
        if c.status not in (IDLE, RUNNING, PAUSED, WAITING, STUCK, BUDGET, DONE):
            c.status = PAUSED
        fields = set(RunEvent.__dataclass_fields__)
        c.events = [RunEvent(**{k: e.get(k) for k in fields}) for e in data.get("events", []) if isinstance(e, dict)]
        if c.status == RUNNING:
            c.status = PAUSED          # програму закрили посеред роботи
        infl = Path(project_root) / "agent" / "inflight.json"
        if infl.exists():              # крок обірвався (вимкнули світло, закрили) — оплачені токени враховуємо
            try:
                d = json.loads(infl.read_text(encoding="utf-8"))
                c.tokens_in += max(int(d.get("tin", 0)), 0)
                c.tokens_out += max(int(d.get("tout", 0)), 0)
                c.events.append(RunEvent(dt.datetime.now().strftime("%d.%m %H:%M:%S"), c.version, c.lap,
                                         c.stages[c.stage].title, "info",
                                         f"Крок обірвався — враховано витрачені токени: ↑{d.get('tin', 0)} ↓{d.get('tout', 0)}"))
            except (OSError, ValueError, TypeError):
                pass
            infl.unlink(missing_ok=True)
            c.save()
        c._update_states()
        return c

    def save(self) -> None:
        if not self.file:
            return
        self.file.parent.mkdir(parents=True, exist_ok=True)
        data = {k: getattr(self, k) for k in ("version", "lap", "stage", "attempts", "status", "feedback",
                                               "last_errors", "design_file", "tokens_in", "tokens_out", "laps_total",
                                               "scope_hint", "chapters")}
        data["events"] = [asdict(e) for e in self.events[-500:]]
        safe_io.write_json(self.file, data, backup=True)

    # ---------------------------------------------------------------- стан
    def _update_states(self) -> None:
        for i, s in enumerate(self.stages):
            if self.status == DONE or i < self.stage:
                s.state = StageState.DONE
            elif i == self.stage:
                s.state = StageState.FAILED if self.status == STUCK else StageState.ACTIVE
            else:
                s.state = StageState.WAITING

    def current(self) -> Stage | None:
        return None if self.status == DONE else self.stages[self.stage]

    def progress(self) -> tuple[int, int]:
        return sum(1 for s in self.stages if s.state == StageState.DONE), len(self.stages)

    # Гра будується розділами: кожен розділ сюжету проходить усі п'ять етапів (version — номер розділу).
    @property
    def chapter_count(self) -> int:
        return max(len(self.chapters), 1)

    def _chapter(self) -> dict:
        if self.chapters:
            return self.chapters[min(self.version, len(self.chapters) - 1)]
        return {"title": "Уся гра", "goal": "Гра цілком (сюжет ще не поділено на розділи)"}

    @property
    def version_code(self) -> str:
        return f"ch{self.version + 1}"

    @property
    def version_title(self) -> str:
        return str(self._chapter().get("title", ""))

    @property
    def version_goal(self) -> str:
        return str(self._chapter().get("goal", ""))

    @property
    def chapter_label(self) -> str:
        return f"Розділ {self.version + 1}"

    def set_chapters(self, chapters: list[dict]) -> None:
        """Розділи з сюжету. Уже пройдені розділи не губляться, навіть якщо сюжет скоротили."""
        if chapters and chapters != self.chapters:
            keep = self.chapters[:self.version]          # пройдені розділи лишаються як були
            self.chapters = keep + chapters[len(keep):]
            self.save()

    def label(self) -> str:
        if self.status == DONE:
            return f"Гру завершено · розділів: {self.chapter_count}"
        return f"Розділ {self.version + 1}/{self.chapter_count} «{self.version_title}» · коло {self.lap}"

    # ---------------------------------------------------------------- переходи
    def log(self, kind: str, text: str) -> RunEvent:
        stage_title = self.stages[self.stage].title if self.status != DONE else "—"
        e = RunEvent(dt.datetime.now().strftime("%d.%m %H:%M:%S"), self.version, self.lap, stage_title, kind, text)
        self.events.append(e)
        self.save()
        return e

    def goto(self, stage_id: str, reason: str = "", kind: str = "info") -> None:
        idx = next(i for i, s in enumerate(self.stages) if s.id == stage_id)
        back = idx <= self.stage and stage_id != self.stages[self.stage].id
        self.stage = idx
        self._update_states()
        if reason:
            self.log("back" if back else kind, reason)
        self.save()

    def next_stage(self) -> None:
        self.attempts = 0
        self.last_errors = []
        if self.stage < len(self.stages) - 1:
            self.stage += 1
        self._update_states()
        self.save()

    def new_lap(self, feedback: str, to_stage: str = "design") -> None:
        """Великий цикл: людина повернула версію з побажаннями."""
        self.feedback = feedback
        self.lap += 1
        self.laps_total += 1
        self.attempts = 0
        self.last_errors = []
        self.status = PAUSED
        self.goto(to_stage)
        self.log("back", f"Нове коло {self.lap}: повернення до етапу «{self.stages[self.stage].title}». "
                         f"Побажання: {feedback}")
        from . import scope
        msg = scope.on_new_lap(self)
        if msg:
            self.log("scope", msg)

    def accept_version(self) -> bool:
        """Розділ прийнято. Повертає True, якщо є наступний розділ (він почнеться з «Задуму»)."""
        self.log("ok", f"{self.chapter_label} «{self.version_title}» прийнято")
        self.feedback = ""
        self.scope_hint = ""
        self.attempts = 0
        self.last_errors = []
        if self.version + 1 >= self.chapter_count:
            self.status = DONE
            self._update_states()
            self.save()
            return False
        self.version += 1
        self.lap = 1
        self.laps_total += 1
        self.status = PAUSED
        self.goto("idea")
        self.log("info", f"Починаємо {self.chapter_label.lower()} «{self.version_title}»: {self.version_goal}")
        return True

    def unstick(self, hint: str) -> None:
        """Людина допомогла агенту, що застряг: нові спроби з її підказкою."""
        self.feedback = (self.feedback + "\n" + hint).strip() if hint else self.feedback
        self.attempts = 0
        self.status = PAUSED
        self._update_states()
        self.log("human", "Ваша підказка: " + hint if hint else "Ви попросили спробувати ще раз")

    def set_status(self, status: str) -> None:
        self.status = status
        self._update_states()
        self.save()
