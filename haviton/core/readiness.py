"""Готовність станції до роботи: чи вистачить роз'ємів і їхньої сили, щоб гра вийшла якісною.

Перевірка швидка й без мережі (лише налаштування, наявність програм і місце на диску), тому
її можна робити при кожному запуску. Підсумок — один із трьох кольорів:
  * GREEN  — готові до якісної роботи;
  * YELLOW — мінімальні вимоги є, але результат буде скромнішим (і що змінити);
  * RED    — гру з такими роз'ємами не збудувати (і що підключити).
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .connector import Status

GREEN, YELLOW, RED = "green", "yellow", "red"
_RANK = {GREEN: 0, YELLOW: 1, RED: 2}

HEADLINES = {
    GREEN: "Ви готові до якісної роботи",
    YELLOW: "Мінімальні вимоги досягнуто — гру буде збудовано, але якість можна покращити",
    RED: "Вимоги не відповідають побудові гри — результату не буде досягнуто",
}
SUMMARIES = {
    GREEN: "Усі потрібні роз'єми підключено, ШІ-агент достатньо сильний для цієї роботи. Можна починати.",
    YELLOW: "Гра вийде, але помітно простішою: нижче написано, що саме змінити, щоб покращити результат.",
    RED: "З такими налаштуваннями агент не зможе збудувати гру або вийде лише порожня заготовка. "
         "Підключіть те, що позначено червоним, і перевірте ще раз.",
}

# моделі, яким агентна робота (дизайн рівнів, скрипти Godot, виправлення помилок) дається погано
WEAK_MODEL_WORDS = ("haiku", "mini", "nano", "small", "tiny", "lite", "3.5", "gpt-3", "flash-8b")
# локальні моделі Ollama: за розміром у назві (7b, 8b, 14b …)
STRONG_LOCAL_B = 30


@dataclass
class Item:
    level: str
    title: str          # що перевіряли
    text: str           # що знайшли
    fix: str = ""       # що змінити (для жовтого й червоного)
    connector: str = ""  # який роз'єм відкрити, щоб виправити


@dataclass
class Report:
    items: list[Item] = field(default_factory=list)

    @property
    def level(self) -> str:
        return max((i.level for i in self.items), key=_RANK.get, default=GREEN)

    @property
    def headline(self) -> str:
        return HEADLINES[self.level]

    @property
    def summary(self) -> str:
        return SUMMARIES[self.level]

    def of(self, level: str) -> list[Item]:
        return [i for i in self.items if i.level == level]

    def text(self) -> str:
        """Звичайний текст звіту (для журналу)."""
        mark = {GREEN: "🟢", YELLOW: "🟡", RED: "🔴"}
        lines = [f"{mark[self.level]} {self.headline}"]
        for i in sorted(self.items, key=lambda x: -_RANK[x.level]):
            lines.append(f"  {mark[i.level]} {i.title}: {i.text}" + (f" → {i.fix}" if i.fix else ""))
        return "\n".join(lines)


def _local_size_b(model: str) -> float | None:
    import re
    m = re.search(r"(\d+(?:\.\d+)?)\s*b\b", model.lower())
    return float(m.group(1)) if m else None


def _ai(orc) -> Item:
    c = orc.connector("ai_model")
    prov = c.value("provider") or ""
    model = (c.value("model") or "").strip()
    title = "ШІ-агент"
    if prov.startswith("Тест"):
        return Item(RED, title, "вибрано «Тест (без ШІ)» — агент не думає, а бере готові заготовки; "
                                "справжньої гри за паспортом не вийде",
                    "У роз'ємі «ШІ-модель» виберіть «Claude (моя підписка)» або «Anthropic (Claude)» з ключем",
                    "ai_model")
    if prov.startswith("Claude (моя"):
        from . import claude_cli
        try:
            ver = claude_cli.version()
        except Exception:  # noqa: BLE001 — будь-яка біда з запуском = не встановлено
            ver = ""
        if not ver:
            return Item(RED, title, "вибрано вашу підписку Claude, але Claude Code на цьому ПК не встановлено",
                        claude_cli.HINT, "ai_model")
        if any(w in model.lower() for w in WEAK_MODEL_WORDS):
            return Item(YELLOW, title, f"підписка Claude, але модель «{model}» слабка для будівництва гри",
                        "У роз'ємі «ШІ-модель» вкажіть сильнішу модель (Opus або Sonnet)", "ai_model")
        return Item(GREEN, title, f"Claude через вашу підписку (Claude Code {ver}) — сильний агент. "
                                  "Витрачаються ліміти підписки")
    if prov.startswith("Ollama"):
        o = orc.connector("ollama")
        lm = (o.value("model") or "").strip()
        size = _local_size_b(lm)
        if not lm:
            return Item(RED, title, "вибрано Ollama, але модель не вказано",
                        "У роз'ємі Ollama вкажіть модель або виберіть Claude у роз'ємі «ШІ-модель»", "ollama")
        if size is None or size < STRONG_LOCAL_B:
            return Item(YELLOW, title, f"локальна модель «{lm}» — безкоштовно, але для агента слабка: дизайн "
                                       "буде бідніший, а скрипти частіше з помилками",
                        "Для якісної гри виберіть у роз'ємі «ШІ-модель» Claude (підписка або ключ)", "ai_model")
        return Item(YELLOW, title, f"локальна модель «{lm}» — працюватиме, але повільно й слабше за Claude",
                    "Для найкращого результату виберіть Claude у роз'ємі «ШІ-модель»", "ai_model")
    # ключ API (Anthropic / OpenAI)
    if not c.value("api_key"):
        return Item(RED, title, f"вибрано «{prov}», але API-ключ не вставлено",
                    "Вставте ключ у роз'ємі «ШІ-модель» або виберіть «Claude (моя підписка)»", "ai_model")
    try:
        float(c.value("budget_usd"))
    except ValueError:
        return Item(RED, title, "бюджет у роз'ємі «ШІ-модель» — не число", "Вкажіть бюджет числом, напр. 20",
                    "ai_model")
    if not model:
        return Item(YELLOW, title, "модель не вказано — буде взято стандартну", "Вкажіть модель у роз'ємі", "ai_model")
    if any(w in model.lower() for w in WEAK_MODEL_WORDS):
        return Item(YELLOW, title, f"модель «{model}» дешева, але слабка для будівництва гри",
                    "Вкажіть сильнішу модель (для Claude — Opus або Sonnet)", "ai_model")
    return Item(GREEN, title, f"{prov}, модель «{model}» — сильний агент (оплата за токени з ключа)")


def _godot(orc) -> Item:
    g = orc.connector("godot")
    r = g.check()
    if r.status == Status.READY:
        return Item(GREEN, "Рушій Godot", r.message)
    return Item(RED, "Рушій Godot", f"{r.message} — без рушія гру не зібрати й не перевірити",
                "Встановіть Godot 4 (godotengine.org) і вкажіть шлях у роз'ємі Godot", "godot")


def _godot_helper(orc) -> Item:
    """Гра на Unity: Godot не обов'язковий, але без нього дещо поки недоступне."""
    if orc.connector("godot").check().status == Status.READY:
        return Item(GREEN, "Помічник Godot", "є — бот пройде рівні, агент подивиться на знімки, у станції видно живу сцену")
    return Item(YELLOW, "Помічник Godot", "не підключено. Гра в Unity збереться й без нього, але поки що без знімків для агента, "
                "без проходження рівнів ботом і без живої сцени в станції",
                "Не обов'язково. Щоб мати ці перевірки, встановіть Godot 4 і вкажіть шлях у роз'ємі Godot", "godot")


def _unity(orc) -> Item:
    r = orc.connector("unity").check()
    if r.status == Status.READY:
        return Item(GREEN, "Рушій Unity", r.message)
    return Item(YELLOW, "Рушій Unity", f"{r.message} — рівні будуються, але відкрити гру в Unity не вийде",
                "Встановіть Unity через Unity Hub, увійдіть там у свій акаунт і перевірте роз'єм Unity", "unity")


def _storage(orc) -> tuple[Item, Item | None]:
    s = orc.connector("storage")
    r = s.check()
    if r.status != Status.READY:
        return Item(RED, "Папка ігор", r.message, "Вкажіть папку для ігор у роз'ємі «Сховище»", "storage"), None
    try:
        free_gb = shutil.disk_usage(Path(s.value("folder"))).free / 1e9
    except OSError:
        return Item(GREEN, "Папка ігор", r.message), None
    disk = None
    if free_gb < 2:
        disk = Item(RED, "Місце на диску", f"вільно лише {free_gb:.1f} ГБ — моделі, текстури й збірка не вмістяться",
                    "Звільніть щонайменше 10 ГБ або виберіть папку на іншому диску", "storage")
    elif free_gb < 10:
        disk = Item(YELLOW, "Місце на диску", f"вільно {free_gb:.0f} ГБ — на одну-дві гри вистачить",
                    "Для спокійної роботи краще мати 10 ГБ і більше", "storage")
    return Item(GREEN, "Папка ігор", f"{r.message}" + (f", вільно {free_gb:.0f} ГБ" if free_gb >= 10 else "")), disk


def _has_key(c) -> bool:
    return any(c.value(s.key) for s in c.settings if s.secret)


def _world(orc) -> list[Item]:
    """Звідки візьмуться моделі світу й текстури."""
    out = []
    b = orc.connector("blender")
    workshop_on = (b.value("workshop") or "так").strip().lower() not in ("ні", "no", "0", "false")
    blender_ok = b.enabled and bool(b.find())
    by_id = {c.id: c for c in orc.connectors}

    def on(cid: str, need_key: bool = False) -> bool:
        c = by_id.get(cid)
        return bool(c and c.enabled and (not need_key or _has_key(c)))

    # те саме, що агент шукає (agent.MODEL_LIBS) + генератори моделей; Poly Haven працює без ключа
    model_libs = [n for cid, n, k in (("polypizza", "Poly Pizza", True), ("sketchfab", "Sketchfab", True),
                                      ("polyhaven", "Poly Haven", False), ("meshy", "Meshy", True),
                                      ("tripo", "Tripo", True)) if on(cid, k)]
    tex_libs = [n for cid, n in (("polyhaven", "Poly Haven"), ("ambientcg", "ambientCG")) if on(cid)]

    if blender_ok and workshop_on:
        out.append(Item(GREEN, "Моделі світу", "Майстерня Blender увімкнена — агент сам будує хати, дерева й "
                                               "персонажів в одному стилі, живих — зі скелетом і рухом"))
    elif blender_ok:
        out.append(Item(YELLOW, "Моделі світу", "Blender є, але Майстерню вимкнено — моделі братимуться з "
                                                "бібліотек різних авторів, стиль буде різнобійний",
                        "У роз'ємі Blender поставте «Майстерня: так»", "blender"))
    elif model_libs:
        out.append(Item(YELLOW, "Моделі світу", "Blender не підключено — моделі лише з бібліотек ("
                        + ", ".join(model_libs) + "): стиль різнобійний, живі персонажі без власних рухів",
                        "Встановіть безкоштовний Blender (blender.org) і вкажіть шлях у роз'ємі Blender", "blender"))
    else:
        out.append(Item(RED, "Моделі світу", "немає ні Blender, ні бібліотек моделей — світ складатиметься з "
                                             "сірих кубів і циліндрів замість хат, дерев і героїв",
                        "Встановіть безкоштовний Blender (blender.org) і вкажіть шлях у роз'ємі Blender", "blender"))

    if tex_libs:
        out.append(Item(GREEN, "Текстури й небо", ", ".join(tex_libs) + " — безкоштовно, без ключа"))
    else:
        out.append(Item(YELLOW, "Текстури й небо", "бібліотеки текстур вимкнено — земля й стіни будуть "
                                                   "одноколірні, небо стандартне",
                        "Увімкніть Poly Haven або ambientCG у каталозі роз'ємів", "polyhaven"))

    sound = [n for cid, n, k in (("freesound", "Freesound", True), ("openverse", "Openverse", False),
                                 ("elevenlabs", "ElevenLabs", True)) if on(cid, k)]
    if sound:
        out.append(Item(GREEN, "Звуки й музика", ", ".join(sound)))
    else:
        out.append(Item(YELLOW, "Звуки й музика", "немає джерела звуків — гра буде тиха",
                        "Увімкніть Openverse (без ключа) або вставте ключ Freesound", "openverse"))
    return out


def _total_ram_gb() -> float | None:
    """Обсяг оперативної пам'яті в ГБ (без зовнішніх залежностей). None — не вдалося визначити."""
    import os
    try:
        if os.name == "nt":
            import ctypes

            class _MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            ms = _MS()
            ms.dwLength = ctypes.sizeof(_MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
                return ms.ullTotalPhys / 1e9
        else:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
    except (OSError, ValueError, AttributeError):
        return None
    return None


def _hardware() -> list[Item]:
    """Мінімальні вимоги до комп'ютера — пам'ять і орієнтир по відеокарті (детальніше в «Системних вимогах»)."""
    out = []
    ram = _total_ram_gb()
    if ram is not None:
        if ram < 7.5:
            out.append(Item(RED, "Оперативна пам'ять", f"{ram:.0f} ГБ — замало; станція й гра будуть нестабільні",
                            "Потрібно щонайменше 8 ГБ, рекомендовано 16 ГБ (див. «Довідка → Системні вимоги»)"))
        elif ram < 15.0:
            out.append(Item(YELLOW, "Оперативна пам'ять", f"{ram:.0f} ГБ — працюватиме, але впритул",
                            "Рекомендовано 16 ГБ для спокійної роботи"))
        else:
            out.append(Item(GREEN, "Оперативна пам'ять", f"{ram:.0f} ГБ"))
    # відеокарту надійно виміряти без запуску гри не можна — лишаємо орієнтир
    out.append(Item(GREEN, "Відеокарта", "для повної графіки (Forward+) — окрема відеокарта з Vulkan (GTX 1060/RTX "
                                         "чи новіша); на слабкій гра перемкнеться на простий режим. Деталі — "
                                         "«Довідка → Системні вимоги»"))
    return out


def assess(orc) -> Report:
    """Повна перевірка готовності (без мережі; Claude Code питаємо лише про версію)."""
    rep = Report()
    rep.items.append(_ai(orc))
    if getattr(getattr(orc, "project", None), "engine", "") == "unity":
        rep.items += [_unity(orc), _godot_helper(orc)]
    else:
        rep.items.append(_godot(orc))
    store, disk = _storage(orc)
    rep.items.append(store)
    if disk:
        rep.items.append(disk)
    rep.items.extend(_world(orc))
    rep.items.extend(_hardware())
    return rep
