"""Оркестратор — «кабіна й маршрут» станції.

Тримає роз'єми, коридор етапів, бюджет і журнал. У цій версії він уміє
перевіряти роз'єми, створювати робочий простір гри й показувати, чого
бракує для старту. Виконання етапів агентом додається в розділі 3.
"""

from __future__ import annotations

from typing import Callable

from ..connectors import default_connectors
from . import config, secrets
from .connector import Connector, Status
from . import rules
from .feedback import Feedback
from .corridor import PAUSED, WAITING, Corridor
from .issues import ERROR, INFO, WARNING, Issue
from . import safe_io
from .passport import Passport
from .sources import SourceLibrary
from .workspace import GameProject
from .. import VERSION


class Orchestrator:
    def __init__(self, log: Callable[[str], None] | None = None):
        self.connectors: list[Connector] = default_connectors()
        self.corridor = Corridor()
        self.project: GameProject | None = None
        self.passport: Passport | None = None
        self.sources: SourceLibrary | None = None
        self.external_issues: list[Issue] = []   # від Godot і агента
        self._log_cb = log or (lambda _t: None)
        self._busy_depth: dict[str, int] = {}     # роз'єм працює просто зараз (вкладеність викликів)
        self._busy_fade: dict[str, float] = {}    # короткий «післясвіт», щоб швидкі виклики було видно
        self.load_settings()

    # --- хто з роз'ємів працює просто зараз (сині індикатори) ---------
    def busy(self, key: str):
        """Контекст: поки виконується, роз'єм `key` світиться синім у списку."""
        import time
        from contextlib import contextmanager

        @contextmanager
        def _mark():
            self._busy_depth[key] = self._busy_depth.get(key, 0) + 1
            try:
                yield
            finally:
                self._busy_depth[key] = self._busy_depth.get(key, 1) - 1
                if self._busy_depth[key] <= 0:
                    self._busy_depth.pop(key, None)
                    self._busy_fade[key] = time.monotonic() + 1.2   # «післясвіт», щоб короткий виклик помітив таймер (1 с)
        return _mark()

    def busy_connectors(self) -> set:
        """Ключі роз'ємів, що працюють зараз (або щойно відпрацювали) — читає головний потік."""
        import time
        now = time.monotonic()
        out = {k for k, d in list(self._busy_depth.items()) if d > 0}
        for k, t in list(self._busy_fade.items()):
            if now < t:
                out.add(k)
            else:
                self._busy_fade.pop(k, None)
        return out

    # --- журнал -------------------------------------------------------
    def log(self, text: str) -> None:
        self._log_cb(text)
        if self.project:
            self.project.log(text)

    # --- налаштування ---------------------------------------------------
    def active_connectors(self) -> list[Connector]:
        """Увімкнені в каталозі й готові в станції роз'єми."""
        return [c for c in self.connectors if c.enabled and c.ready_in_station]

    def connector(self, cid: str) -> Connector:
        return next(c for c in self.connectors if c.id == cid)

    def load_settings(self) -> None:
        data = config.load().get("connectors", {})
        for c in self.connectors:
            c.values.update(secrets.reveal(dict(data.get(c.id, {})), [x.key for x in c.settings if x.secret], c.id))
        self._sync_ollama()

    def _sync_ollama(self) -> None:
        from . import ai_client
        o = self.connector("ollama")
        ai_client.OLLAMA_SETTINGS.clear()
        ai_client.OLLAMA_SETTINGS.update({"url": o.value("url"), "model": o.value("model")})

    def save_settings(self) -> None:
        self._sync_ollama()
        data = config.load()
        # ключі API — у сховище паролів системи; у файлі налаштувань лише позначка 🔒
        data["connectors"] = {c.id: secrets.protect(dict(c.values), [x.key for x in c.settings if x.secret], c.id)
                              for c in self.connectors}
        config.save(data)

    # --- перевірки ------------------------------------------------------
    def check_all(self) -> dict[str, Status]:
        result = {}
        for c in self.active_connectors():
            r = c.check()
            result[c.id] = r.status
            self.log(f"Роз'єм «{c.name}»: {r.status.value} — {r.message}")
        return result

    def stage_needs(self, stage) -> list[str]:
        """Роз'єми, без яких етап не піде. Гра на Unity обходиться без Godot."""
        unity = self.project is not None and self.project.engine == "unity"
        return [cid for cid in stage.needs if not (unity and cid == "godot")]

    def missing_for_stage(self, stage_id: str | None = None) -> list[str]:
        """Яких роз'ємів бракує для етапу (за замовчуванням — поточного)."""
        stage = next((st for st in self.corridor.stages if st.id == stage_id), None) if stage_id else self.corridor.current()
        if not stage:
            return []
        return [self.connector(cid).name for cid in self.stage_needs(stage)
                if self.connector(cid).check().status != Status.READY]

    def missing_for_current_stage(self) -> list[str]:
        stage = self.corridor.current()
        if not stage:
            return []
        return [self.connector(cid).name for cid in self.stage_needs(stage)
                if self.connector(cid).check().status != Status.READY]

    # --- проєкт гри -----------------------------------------------------
    def open_project(self, name: str) -> GameProject:
        folder = self.connector("storage").value("folder")
        self.project = GameProject.create(folder, name)
        self.passport = Passport.load(self.project.root)
        self.sources = SourceLibrary(self.project.root)
        if not self.passport.values.get("title"):
            self.passport.values["title"] = name
        self.corridor = Corridor.load(self.project.root)
        rules.ensure(self.project.root)          # правила проєкту для агента — людина може правити
        self.refresh_chapters()
        self.external_issues = []
        self.log(f"Відкрито проєкт гри «{self.project.name}» у {self.project.root}")
        return self.project

    def close_project(self) -> None:
        """Жодна гра не відкрита (наприклад, відкриту щойно видалили)."""
        self.project = self.passport = self.sources = None
        self.corridor = Corridor()
        self.external_issues = []

    def refresh_sources(self) -> list[str]:
        """Автоматичне оновлення джерел задуму (посилання — раз на добу, файли — коли змінилися на диску)."""
        if not self.sources:
            return []
        changed = self.sources.refresh()
        if changed:
            from . import story as story_mod
            msg = "📚 Джерела оновилися: " + ", ".join(f"«{t}»" for t in changed)
            if self.project and (self.project.root / story_mod.STORY_FILE).exists():
                msg += " — якщо зміни важливі, перескладіть сюжет (дерево → «Сюжет з книги» → «Скласти заново»)"
            self.corridor.log("info", msg)
        return changed

    def refresh_chapters(self) -> list[dict]:
        """Розділи гри з сюжету (design/story.md) або з поля паспорта «Рівні»."""
        if not self.project:
            return []
        from . import story as story_mod
        path = self.project.root / story_mod.STORY_FILE
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        levels = self.passport.values.get("levels", "") if self.passport else ""
        scale = self.passport.values.get("scale", "") if self.passport else ""
        ch = story_mod.chapters(text, levels, scale)
        self.corridor.set_chapters(ch)
        return ch

    @property
    def feedback(self) -> Feedback:
        return Feedback(self.project.root if self.project else None)

    def add_feedback(self, entry: dict) -> dict | None:
        e = self.feedback.add(entry)
        if e:
            self.corridor.log("human", f"💬 Відгук гравця: оцінка {e['rating'] or '—'}"
                              + (f", {', '.join(e['tags'])}" if e["tags"] else "")
                              + (f" — «{e['text'][:80]}»" if e["text"] else ""))
        return e

    def on_passport_approved(self) -> bool:
        """Людина затвердила паспорт. Якщо агент чекав на це на «Задумі» — йдемо далі. True — можна продовжити."""
        run = self.corridor
        if self.passport and self.passport.approved and run.current() and run.current().id == "idea":
            run.log("human", "Ви затвердили паспорт гри")
            run.next_stage()
            if run.status == WAITING:
                run.set_status(PAUSED)
            return True
        return False

    # --- паспорт гри ------------------------------------------------------
    def auto_values(self) -> dict[str, str]:
        ai = self.connector("ai_model")
        return {
            "engine": "Unity" if self.project and self.project.engine == "unity" else "Godot 4",
            "platform": "Windows 64-bit",
            "ai_model": f"{ai.value('provider')} · {ai.value('model')}",
            "budget": ai.value("budget_usd"),
            "storage": str(self.project.root) if self.project else self.connector("storage").value("folder"),
            "game_version": f"01{VERSION[2:]}",
        }

    def game_info(self) -> dict:
        """Власник, права й заставка гри — з паспорта (розділ «Власник і права»)."""
        import datetime as _dt
        v = self.passport.values if self.passport else {}
        owner = (v.get("owner") or "").strip() or (self.connector("git").value("author") or "").strip() \
            or "Автор гри"
        title = (v.get("title") or "").strip().strip("«»\"") or (self.project.name if self.project else "Гра")
        return {
            "title": title,
            "owner": owner,
            "year": (v.get("owner_year") or "").strip() or str(_dt.date.today().year),
            "site": (v.get("owner_site") or "").strip(),
            "contact": (v.get("owner_contact") or "").strip(),
            "rights": (v.get("rights_text") or "").strip() or "Усі права захищено.",
            "splash": (v.get("splash") or "Показувати") != "Не показувати",
            "made_with": "Haviton",
            "camera": (v.get("camera") or "").strip(),          # вид з паспорта: від першої особи, згори…
        }

    def unity_project(self, log=lambda _t: None) -> dict:
        """Готує проєкт Unity з поточної гри (нова папка; наявні проєкти не чіпає)."""
        from ..bridge import unity_project
        u = self.connector("unity")
        self.write_game_info()
        return unity_project.create(self.project.root, self.game_info()["title"], u.projects_dir(), u.version(), log)

    def write_game_info(self) -> None:
        """Переносить дані власника в гру (godot/haviton/game_info.json) — гра читає їх під час запуску."""
        if not self.project:
            return
        godot_dir = self.project.root / "godot"
        if godot_dir.exists():
            safe_io.write_json(godot_dir / "haviton" / "game_info.json", self.game_info())

    def save_passport(self, passport: Passport) -> None:
        if not self.project:
            return
        passport.values.update(self.auto_values())
        self.passport = passport
        passport.save(self.project.root, self.sources.to_markdown() if self.sources else "")
        self.write_game_info()
        q_done, q_total = passport.quick_progress()
        state = "затверджено" if passport.approved else "чернетка"
        self.log(f"Паспорт гри збережено: обов'язкові {q_done}/{q_total}, {state}.")

    def passport_summary(self) -> str:
        if not self.passport:
            return "Паспорт: гра не вибрана"
        q_done, q_total = self.passport.quick_progress()
        a_done, a_total = self.passport.filled_total()
        state = "✓ затверджено" if self.passport.approved else "не затверджено"
        need = "" if q_done >= q_total else f" · обов'язкові {q_done}/{q_total}"
        return f"Паспорт: {state}{need} · полів {a_done}/{a_total}"

    # --- помилки й попередження --------------------------------------------
    def add_issue(self, issue: Issue) -> None:
        self.external_issues.append(issue)

    def clear_issues(self, source: str | None = None) -> None:
        self.external_issues = [i for i in self.external_issues if source and i.source != source]

    def collect_issues(self) -> list[Issue]:
        """Усе, що зараз заважає або варто знати: роз'єми, джерела, паспорт + повідомлення Godot/агента."""
        issues: list[Issue] = []
        for c in self.active_connectors():
            r = c.check()
            if r.status == Status.ERROR:
                issues.append(Issue(ERROR, "Станція", f"Роз'єм «{c.name}»: {r.message}"))
            elif r.status == Status.NOT_CONFIGURED:
                issues.append(Issue(WARNING, "Станція", f"Роз'єм «{c.name}» не налаштовано: {r.message}"))
        if self.sources:
            for s in self.sources.sources:
                if s.status == "помилка":
                    issues.append(Issue(WARNING, "Станція", f"Джерело «{s.title}»: {s.message}"))
        if self.passport:
            missing = self.passport.missing_quick()
            if missing:
                issues.append(Issue(WARNING, "Станція", "Паспорт гри: не заповнено " + ", ".join(missing)))
            elif not self.passport.approved:
                issues.append(Issue(INFO, "Станція", "Паспорт гри заповнено — його можна затвердити"))
        elif not self.project:
            issues.append(Issue(INFO, "Станція", "Створіть або відкрийте гру, щоб почати"))
        return issues + self.external_issues

    # --- компілятор ------------------------------------------------------------------
    def build_game(self, log=None) -> dict:
        """Зібрати .exe та інсталятор гри (довго — викликати у фоновому потоці)."""
        if not self.project:
            return {"ok": False, "report": "Спершу відкрийте гру"}
        comp = self.connector("compiler")
        self.write_game_info()
        with self.busy("compiler"):          # 🔵 компілятор збирає інсталятор
            res = comp.build(self.project.root, self.connector("godot").value("godot_path"), self.project.name,
                             log=log or (lambda _t: None), info=self.game_info())
        return res

    # --- бюджет ---------------------------------------------------------------------
    def spent_usd(self) -> float:
        """Скільки коштувала ця гра: агент + чат ШІ-асистента."""
        if not self.project:
            return 0.0
        from .chat import ChatHistory
        chat = ChatHistory(self.project.root)
        ai = self.connector("ai_model")
        return ai.cost(self.corridor.tokens_in + chat.tokens_in, self.corridor.tokens_out + chat.tokens_out)

    def budget_left(self) -> float:
        return self.connector("ai_model").budget() - self.spent_usd()

    def raise_budget(self, plus: float = 10.0) -> float:
        ai = self.connector("ai_model")
        ai.values["budget_usd"] = f"{ai.budget() + plus:g}"
        self.save_settings()
        return ai.budget()

    # --- версії гри (Git) ---------------------------------------------------------
    def _git_ready(self) -> str:
        git = self.connector("git")
        if not self.project:
            return "Спершу відкрийте гру"
        if not git.enabled:
            return "Увімкніть роз'єм «Git · версії гри» в каталозі роз'ємів"
        if git.check().status != Status.READY:
            return git.check().message
        return ""

    def save_version(self, message: str = "", push: bool = False) -> str:
        """Записати версію локально. Надсилання на GitHub — окремо (push_version), у фоні."""
        problem = self._git_ready()
        if problem:
            return problem
        msg = message or f"Версія гри: {self.corridor.label()}"
        with self.busy("git"):               # 🔵 Git зберігає версію
            report = self.connector("git").save_version(self.project.root, msg, push=push)
        self.log(report)
        return report

    def wants_push(self) -> bool:
        git = self.connector("git")
        return bool(self.project and git.enabled and git.value("remote").strip())

    def push_version(self) -> str:
        """Надіслати версії на GitHub (довго — викликати у фоновому потоці)."""
        if self._git_ready():
            return ""
        with self.busy("git"):               # 🔵 Git надсилає на GitHub
            return self.connector("git").push(self.project.root)

    def version_history(self, limit: int = 50) -> list[tuple[str, str, str]]:
        return [] if self._git_ready() else self.connector("git").history(self.project.root, limit)

    def move_object(self, level_index: int, oid: str, pos: list) -> str:
        """Людина пересунула об'єкт у «Сцені»: записуємо в рівень і в design/manual_edits.json,
        щоб агент у наступних колах зберіг цю позицію."""
        import json as _json
        from . import safe_io
        if not self.project or len(pos) != 3:
            return ""
        path = self.project.root / "godot" / "haviton" / "level.json"
        try:
            doc = _json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return "Рівня ще немає"
        levels = doc.get("levels") or [{"objects": doc.get("objects", []), "chapter": 1}]
        if not 0 <= level_index < len(levels):
            return ""
        lv = levels[level_index]
        obj = next((o for o in lv.get("objects", []) if str(o.get("id")) == oid), None)
        if obj is None:
            return f"Об'єкт {oid} не знайдено в рівні"
        new = [round(float(pos[0]), 2), round(float(obj.get("position", pos)[1]), 2), round(float(pos[2]), 2)]
        obj["position"] = new
        if not obj.get("of"):                      # пересунули головного — гурт іде за ним
            from . import casting, groups
            groups.spread(lv, casting.moved_ids(self.project.root))
        if doc.get("levels"):
            doc["objects"] = doc["levels"][0].get("objects", [])
        safe_io.write_text(path, _json.dumps(doc, ensure_ascii=False, indent=2))
        edits_path = self.project.root / "design" / "manual_edits.json"
        try:
            edits = _json.loads(edits_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            edits = {}
        edits[f"{int(lv.get('chapter', 1))}|{oid}"] = new
        edits_path.parent.mkdir(parents=True, exist_ok=True)
        edits_path.write_text(_json.dumps(edits, ensure_ascii=False, indent=2), encoding="utf-8")
        self.corridor.log("human", f"✋ Ви пересунули «{oid}» у рівні {level_index + 1} → {new} — агент це збереже")
        return f"✋ «{oid}» пересунуто → {new}"

    def delete_object(self, level_index: int, oid: str) -> str:
        """Людина прибрала об'єкт у «Карті»: прибираємо з рівня й позначаємо в design/manual_removed.json,
        щоб агент не повертав його в наступних колах."""
        import json as _json
        from . import safe_io
        if not self.project or not oid:
            return ""
        path = self.project.root / "godot" / "haviton" / "level.json"
        try:
            doc = _json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return "Рівня ще немає"
        levels = doc.get("levels") or [{"objects": doc.get("objects", []), "chapter": 1}]
        if not 0 <= level_index < len(levels):
            return ""
        lv = levels[level_index]
        objs = lv.get("objects", [])
        keep = [o for o in objs if str(o.get("id")) != oid]
        if len(keep) == len(objs):
            return f"Об'єкт {oid} не знайдено в рівні"
        lv["objects"] = keep
        if doc.get("levels"):
            doc["objects"] = doc["levels"][0].get("objects", [])
        safe_io.write_text(path, _json.dumps(doc, ensure_ascii=False, indent=2))
        rm_path = self.project.root / "design" / "manual_removed.json"
        try:
            removed = _json.loads(rm_path.read_text(encoding="utf-8"))
            if not isinstance(removed, list):
                removed = []
        except (OSError, ValueError):
            removed = []
        tag = f"{int(lv.get('chapter', 1))}|{oid}"
        if tag not in removed:
            removed.append(tag)
        rm_path.parent.mkdir(parents=True, exist_ok=True)
        rm_path.write_text(_json.dumps(removed, ensure_ascii=False, indent=2), encoding="utf-8")
        self.corridor.log("human", f"➖ Ви прибрали «{oid}» з рівня {level_index + 1} — агент більше його не ставитиме")
        return f"➖ «{oid}» прибрано"

    def compare_version(self, commit: str) -> str:
        problem = self._git_ready()
        return problem or self.connector("git").compare(self.project.root, commit)

    def restore_version(self, commit: str) -> str:
        problem = self._git_ready()
        if problem:
            return problem
        report = self.connector("git").restore(self.project.root, commit)
        self.log(report)
        if report.startswith("Гру повернуто"):
            self.open_project(self.project.root.name)     # перечитати паспорт, джерела, хід агента
        return report

    # --- контекст для ШІ-асистента ----------------------------------------------
    def game_context(self) -> str:
        """Що вже є в грі — для ШІ-асистента: стан агента, рівні, сюжет, правила, відгуки."""
        if not self.project:
            return ""
        from collections import Counter

        from ..bridge.level_view import load_levels
        from . import rules as rules_mod, story as story_mod
        run = self.corridor
        stage = run.current()
        out = [f"Агент: {run.chapter_label.lower()} з {run.chapter_count} «{run.version_title}», коло {run.lap}, етап "
               f"«{stage.title if stage else '—'}», стан: {run.status}."]
        if run.last_errors:
            out.append("Останні помилки агента: " + "; ".join(run.last_errors[:3])[:600])
        levels = load_levels(self.project.root / "godot")
        if levels:
            out.append("Збудовані рівні:")
            for i, lvl in enumerate(levels, 1):
                objs = [o for o in lvl.get("objects", []) if isinstance(o, dict)]
                roles = Counter(str(o.get("role", "obstacle")) for o in objs)
                shapes = Counter(str(o.get("shape", "")) for o in objs if o.get("shape") in
                                 ("tree", "pine", "rock", "bush", "character"))
                scripts = sorted({str(o["script"]).rsplit("/", 1)[-1] for o in objs if o.get("script")})
                line = (f"{i}. «{lvl.get('title', '')}» (небо {lvl.get('sky', 'day')}, музика {lvl.get('music', 'авто')}): "
                        f"{len(objs)} об'єктів — " + ", ".join(f"{k} {v}" for k, v in sorted(roles.items())))
                if shapes:
                    line += "; " + ", ".join(f"{k} {v}" for k, v in sorted(shapes.items()))
                if scripts:
                    line += "; скрипти: " + ", ".join(scripts)
                out.append(line)
        else:
            out.append("Рівнів ще немає — агент їх збудує на етапі «Будівництво».")
        story_path = self.project.root / story_mod.STORY_FILE
        if story_path.exists():
            out.append("Сюжет (design/story.md):\n" + story_path.read_text(encoding="utf-8")[:2500])
        own = rules_mod.own_rules(rules_mod.text(self.project.root))
        if own:
            out.append("Правила людини для агента: " + "; ".join(own))
        fb = self.feedback
        entries = fb.all()
        if entries:
            out.append(fb.wishes(entries))
        return "\n".join(out)

    def assistant_system(self, with_passport: bool = True, file: tuple[str, str] | None = None,
                         with_issues: bool = False, with_game: bool = False) -> str:
        parts = [
            "Ти — ШІ-асистент станції Haviton, яка допомагає людині без знання коду створювати 3D-ігри на рушії Godot 4. "
            "Відповідай українською, коротко й по суті, простими словами. Код пиши на GDScript (Godot 4) у блоках ```gdscript."
        ]
        if self.project:
            parts.append(f"Поточна гра: «{self.project.name}».")
        if with_passport and self.passport:
            parts.append("Паспорт гри:\n" + self.passport.to_markdown())
        if with_passport and self.sources and self.sources.sources:
            parts.append(self.sources.to_markdown())
        if with_game and self.project:
            parts.append("ЩО ВЖЕ Є В ГРІ:\n" + self.game_context())
        if file:
            name, text = file
            parts.append(f"Відкритий файл {name}:\n```\n{text[:12000]}\n```")
        if with_issues:
            issues = self.collect_issues()
            if issues:
                parts.append("Поточні помилки й попередження:\n" + "\n".join(
                    f"- [{i.level}] {i.source}: {i.message}" + (f" ({i.file}:{i.line})" if i.file else "")
                    for i in issues))
        return "\n\n".join(parts)

    def sources_summary(self) -> str:
        return self.sources.summary() if self.sources else "Джерела: гра не вибрана"
