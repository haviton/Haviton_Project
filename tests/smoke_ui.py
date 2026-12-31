"""Перевірка вікон без екрана: запускається в GitHub Actions перед збіркою інсталятора.

Також робить знімки вікон у папку screenshots/, щоб їх можна було переглянути без комп'ютера.
"""

import faulthandler
import json
import os
import sys
import tempfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(os.path.join(ROOT, "screenshots"), exist_ok=True)
_LOG = open(os.path.join(ROOT, "screenshots", "test_log.txt"), "w", encoding="utf-8", buffering=1)
_T0 = time.monotonic()


class _Tee:
    """Журнал перевірки й у консоль, й у файл (файл іде в гілку screenshots навіть при зависанні)."""

    def __init__(self, stream):
        self.stream = stream

    def write(self, text):
        self.stream.write(text)
        _LOG.write(text)
        self.stream.flush()
        return len(text)

    def flush(self):
        self.stream.flush()
        _LOG.flush()


sys.stdout = _Tee(sys.stdout)
faulthandler.dump_traceback_later(int(os.environ.get("HAVITON_TEST_WATCHDOG", "1800")), exit=True, file=_LOG)

sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("HAVITON_NO_GATES", "1")
if os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = tmp
SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from haviton.core.passport import quick_fields  # noqa: E402
from haviton.core.sources import OK  # noqa: E402
from haviton.ui.connector_dialog import ConnectorDialog  # noqa: E402
from haviton.ui.main_window import MainWindow  # noqa: E402
from haviton.ui.passport_dialog import PassportDialog  # noqa: E402
from haviton.ui.sources_dialog import SourcesDialog  # noqa: E402

app = QApplication(sys.argv)
from haviton.core import config as _cfg_mod  # noqa: E402

_c0 = _cfg_mod.load()
_c0["stop_at_stages"] = False          # тут агент проходить коло сам; зупинки перевіряє tests/test_core.py
_cfg_mod.save(_c0)
from haviton.ui import theme  # noqa: E402

theme.apply(app)
f = app.font()
f.setFamily("Segoe UI")
app.setFont(f)


def shot(widget, name):
    print(f"[{time.monotonic() - _T0:6.0f} с] знімок {name}")
    widget.show()
    app.processEvents()
    widget.grab().save(os.path.join(SHOTS, name))


os.environ["HAVITON_NO_READINESS"] = "1"     # вікно готовності перевіряємо окремо
win = MainWindow()
win.orc.connector("storage").values["folder"] = os.path.join(tmp, "store")
win.orc.open_project("Острів скарбів")
win.refresh_all()

# --- джерела ---
print(f"[{time.monotonic() - _T0:6.0f} с] крок: джерела")
book = os.path.join(tmp, "ostriv.txt")
with open(book, "w", encoding="utf-8") as f:
    f.write("Глава 1. Старий пірат у трактирі «Адмірал Бенбоу».\nГлава 2. Карта острова.\n"
            + "Джим Гокінс знаходить у скрині Біллі Бонса карту острова, де пірат Флінт сховав скарб. "
              "Сквайр Трелоні купує шхуну «Іспаньйола», а кок Джон Сільвер набирає команду з піратів.\n" * 4)
docx = os.path.join(tmp, "notes.docx")
with zipfile.ZipFile(docx, "w") as z:
    z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Ідеї рівнів</w:t></w:r></w:p></w:body></w:document>")

src = SourcesDialog(win.orc.sources, log=win._append_log, parent=win)
src._read(win.orc.sources.add_file(book))
src._read(win.orc.sources.add_file(docx))
src._read(win.orc.sources.add_url("https://uk.wikipedia.org/wiki/Острів_скарбів"))
win.orc.sources.add_note("Мій задум", "Морська пригода для підлітків, без крові.")
src.wait_all(60000)
app.processEvents()
src.refresh()
for s in win.orc.sources.sources:
    print("джерело:", s.title, "|", s.describe())
statuses = {s.kind: s.status for s in win.orc.sources.sources}
assert statuses["file"] == OK and statuses["note"] == OK, "файли або нотатка не прочитані"
src.list.setCurrentRow(0)
shot(src, "2_dzherela.png")
src.accept()

# --- крок 1 нової гри: без достатнього джерела далі не пускає; з ним — переносить відоме в паспорт ---
from haviton.core.passport import Passport as _Pp  # noqa: E402
from haviton.core.sources import SourceLibrary as _Sl  # noqa: E402

_gl = _Sl(__import__("pathlib").Path(tmp) / "nova_hra")
_went = []
_gd = SourcesDialog(_gl, parent=win, gate=True, on_next=lambda done: (_went.append(1), done()))
assert not _gd.btn_next.isEnabled() and "Почніть із джерела" in _gd.verdict.text(), "порожньо — далі не можна"
_nt = _gl.add_note("Моя казка", "Жив собі хлопчик і мав собаку.")
_gd.refresh(select=_nt.id)
_gd._next()
assert not _gd.btn_next.isEnabled() and "Замало тексту" in _gd.verdict.text() and not _went, "замало — просить доповнити"
assert not _gd.btn_edit.isHidden(), "свій текст можна доповнити"
shot(_gd, "2a_dzherelo_zamalo.png")
_long = " ".join(f"Подія{chr(1072 + i % 32)}{chr(1072 + i // 32)} сталася з хлопчиком у лісі." for i in range(120))
_gl.update_note(_nt.id, "Моя казка", _long)
_gd.refresh(select=_nt.id)
assert _gd.btn_next.isEnabled() and _gd.verdict.text().startswith("✓"), "досить тексту — «Далі» відкрито"
shot(_gd, "2b_dzherelo_dosyt.png")
_gd._next()
assert _went and _gd.result() == 1, "«Далі» переносить дані й закриває вікно"
_pp = _Pp()
_mv = {"hero": "Хлопчик із собакою", "idea": "Пошук собаки в лісі"}
_pp.values.update(_mv)
_pd = PassportDialog(_pp, {}, lambda _p: None, win, from_source=_mv, step=True)
assert _pd.rows["hero"][0].text().startswith("📖") and not _pd.rows["emotion"][0].text().startswith("📖"), "перенесене позначено"
assert "Перегляньте" in _pd.banner.text() and "Крок 2" in _pd.windowTitle(), "паспорт пояснює, що перенесено"
shot(_pd, "2c_pasport_z_dzherela.png")
_pd.reject()

# --- крок 3: налаштування агента ---
from haviton.ui.agent_settings_dialog import AgentSettingsDialog as _Asd  # noqa: E402
from haviton.core import agent_settings as _ags  # noqa: E402

_sd = _Asd(win.orc, win, step=True)
assert "Крок 3" in _sd.windowTitle() and len(_sd.gfx) == 13 and all(c.isChecked() for c in _sd.gfx.values()), "рекомендоване ввімкнено"
shot(_sd, "2d_nalashtuvannia_ahenta.png")
_sd._preset(_ags.light())
assert not _sd.gfx["rays"].isChecked() and _sd.gfx["light"].isChecked(), "для слабкого комп'ютера"
_sd.rules.setPlainText("Діалоги короткі\nБез насильства")
_sd._save()
assert _ags.graphics(win.orc.project.root)["rays"] is False and _ags.confirmed(win.orc.project.root), "вибір збережено"
from haviton.core import rules as _rl  # noqa: E402
assert _rl.own_rules(_rl.text(win.orc.project.root)) == ["Діалоги короткі", "Без насильства"], "правила записано"

# --- демо нових можливостей: відкривається без ШІ ---
_before = win.orc.project.name if win.orc.project else ""
win.open_demo()
assert (win.orc.project.root / "godot" / "haviton" / "level.json").is_file(), "демо-рівень записано"
win.game_link.stop()
if _before:
    win.orc.open_project(_before)
    win.refresh_all()

# --- видалення гри: у кошик, відкрита гра закривається ---
from haviton.ui.delete_dialog import DeleteGameDialog as _Del  # noqa: E402
from haviton.core.workspace import GameProject as _Gp  # noqa: E402

_store = win.orc.connector("storage").value("folder")
_keep = win.orc.project.root.name
_bad = _Gp.create(_store, "Невдала гра").root
win.orc.open_project(_bad.name)
_dd = _Del(_store, win, _bad.name, win._release_game, print)
_dd._confirm = lambda _titles: True
assert not _dd.btn_delete.isEnabled(), "без вибору видаляти нічого"
for _i in range(_dd.list.count()):
    if _dd.list.item(_i).data(Qt.UserRole) == _bad.name:
        _dd.list.item(_i).setSelected(True)
shot(_dd, "2g_vydalyty_hru.png")
_dd._delete()
assert _dd.deleted == [_bad.name] and not _bad.exists(), "гру перенесено в кошик"
assert win.orc.project is None and _keep in _Gp.list_projects(_store), "відкрита закрита, інші на місці"
_dd.close()
win.orc.open_project(_keep)
win.refresh_all()

# --- вікна вміщаються в екран ---
from PySide6.QtCore import QRect as _QRect  # noqa: E402
from PySide6.QtWidgets import QDialog as _QDialog  # noqa: E402
from haviton.ui.fit import DialogFitter as _Fitter, fitted as _fitted  # noqa: E402

assert _fitted(_QRect(0, 0, 1280, 672), _QRect(80, 40, 1120, 850), 0, 30) == _QRect(80, 0, 1120, 642), "високе вікно — рівно в екран"
_fl = _Fitter(app)
app.installEventFilter(_fl)
_big = _QDialog(win)
_big.resize(3000, 3000)
_big.show()
QTest.qWait(200)
assert _big.screen().availableGeometry().contains(_big.frameGeometry()), f"вікно вилізло за екран: {_big.frameGeometry()}"
_big.close()
app.removeEventFilter(_fl)

# --- «Характеристика гри»: Enter у полі не додає порожньої сцени ---
from haviton.core import bible as _bb0  # noqa: E402
from haviton.ui.bible_dialog import BibleDialog as _Bd0  # noqa: E402

_b0 = _Bd0(win.orc, win)
_b0._add_scene()
_b0.show()
_n0 = len(_b0.b["scenes"])
from PySide6.QtWidgets import QLineEdit as _QLe  # noqa: E402
_le = next(iter(_b0.scene_cards.values()))["frame"].findChild(_QLe)
_le.setFocus()
QTest.keyClick(_le, Qt.Key_Return)
assert len(_b0.b["scenes"]) == _n0, "Enter додав порожню сцену"
assert "далі" in _b0.ok.text(), "кнопка продовження"
_b0.reject()
_bb0.path(win.orc.project.root).unlink(missing_ok=True)      # «Закрити» зберігає правки — прибираємо по собі

# --- «Правила агента» в дереві проєкту: подвійний клік відкриває вікно на вкладці правил ---
from PySide6.QtCore import QTimer as _QTimer  # noqa: E402

win.refresh_all()
win.select_in_tree(("rules",))
_it = win.tree.currentItem()
assert _it.text(0).endswith("(2)"), f"лічильник правил у дереві: {_it.text(0)}"
shot(win, "2e_pravyla_v_derevi.png")
_seen = []


def _in_dialog():
    d = QApplication.activeModalWidget()
    _seen.append((type(d).__name__, d.tabs.currentIndex()))
    shot(d, "2f_moi_pravyla.png")
    d.rules.setPlainText("Діалоги короткі\nБез насильства\nВороги повільні")
    d.btn_ok.click()


_QTimer.singleShot(300, _in_dialog)
win.tree.itemDoubleClicked.emit(_it, 0)
assert _seen == [("AgentSettingsDialog", 2)], f"відкрилося не те: {_seen}"
assert win.tree.currentItem().text(0).endswith("(3)"), "після збереження лічильник оновився"
_ags.save(win.orc.project.root, _ags.recommended())
_rl.set_own(win.orc.project.root, [])

# --- паспорт ---
print(f"[{time.monotonic() - _T0:6.0f} с] крок: паспорт")
dlg = PassportDialog(win.orc.passport, win.orc.auto_values(), win.orc.save_passport, win,
                     source_titles=win.orc.sources.titles())
assert "book_file" in dlg.widgets, "детальний режим за замовчуванням: усі поля присутні"
assert dlg.widgets["book_file"].count() == len(win.orc.sources.sources) + 1
dlg.rb_quick.setChecked(True)
assert "book_file" not in dlg.widgets, "спрощений режим: нема детальних полів"
dlg.rb_detail.setChecked(True)
dlg.widgets["source"].setCurrentText("Книга Стівенсона")
dlg.rb_quick.setChecked(True)
for f in quick_fields():
    w = dlg.widgets[f.key]
    if hasattr(w, "setPlainText"):
        w.setPlainText("тест")
    elif hasattr(w, "setCurrentText"):
        w.setCurrentText("Пригода")
    else:
        w.setText("тест")
shot(dlg, "3_pasport_shvydkyi.png")
dlg.rb_detail.setChecked(True)
dlg.section_list.setCurrentRow(0)
shot(dlg, "4_pasport_detalnyi.png")
dlg.rb_quick.setChecked(True)
dlg._approve()
assert win.orc.passport.values.get("source") == "Книга Стівенсона", "поле загубилося при перемиканні режиму"
assert win.orc.passport.approved, "паспорт не затверджено"
# Експорт паспорта у .txt
import tempfile as _tf
from PySide6.QtWidgets import QFileDialog as _QFD
_txt = os.path.join(_tf.gettempdir(), "pasport_export_test.txt")
_QFD.getSaveFileName = staticmethod(lambda *a, **k: (_txt, "txt"))
dlg._export_txt()
assert os.path.exists(_txt), "експорт паспорта .txt не створив файл"
_body = open(_txt, encoding="utf-8").read()
assert "ПАСПОРТ ГРИ:" in _body and "Книга Стівенсона" in _body, "у .txt є заголовок і значення полів"
dlg._close()

win.refresh_all()
assert "затверджено" in win.passport_label.text()
win.orc.check_all()

# --- приклад коду гри й помилки від Godot (для знімків; у роботі їх створюватиме агент і Godot) ---
print(f"[{time.monotonic() - _T0:6.0f} с] крок: приклад коду гри й помилки від Godot (для знімків; у роботі їх створюватиме агент і Godot)")
from haviton.core.issues import ERROR, Issue  # noqa: E402

godot_dir = win.orc.project.root / "godot"
(godot_dir / "scripts").mkdir(parents=True, exist_ok=True)
(godot_dir / "scripts" / "player.gd").write_text("""extends CharacterBody3D
## Герой: юнга Джим. Ходить, стрибає, підбирає предмети.

@export var speed: float = 5.0
@export var jump_velocity: float = 4.5
var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var coins := 0

signal coin_collected(total: int)


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= gravity * delta
	if Input.is_action_just_pressed("jump") and is_on_floor():
		velocity.y = jump_velocity

	var input_dir := Input.get_vector("left", "right", "forward", "back")
	var direction := (transform.basis * Vector3(input_dir.x, 0, input_dir.y)).normalized()
	velocity.x = direction.x * speed
	velocity.z = direction.z * speed
	move_and_slide()


func collect_coin() -> void:
	coins += 1
	coin_collected.emit(coins)
	$Sounds/Coin.play()  # звук монети
""", encoding="utf-8")
(godot_dir / "project.godot").write_text('config_version=5\n\n[application]\nconfig/name="Острів скарбів"\n', encoding="utf-8")
win.orc.add_issue(Issue(ERROR, "Godot", "Вузол «Sounds/Coin» не знайдено в сцені player.tscn",
                        "godot/scripts/player.gd", 28))
win.refresh_all()

win.select_in_tree(("passport",))
win.tabs.setCurrentIndex(0)
shot(win, "0_redaktor_ohliad.png")
win.select_in_tree(("connector", "ai_model"))
win.tabs.setCurrentIndex(1)
shot(win, "0_redaktor_scena.png")
win.select_in_tree(("stage", 1))
win.show_issues()
win.open_code_location("godot/scripts/player.gd", 28)
shot(win, "0_redaktor_kod.png")

# --- каталог роз'ємів, бібліотека ресурсів, версії ---
print(f"[{time.monotonic() - _T0:6.0f} с] крок: каталог роз'ємів, бібліотека ресурсів, версії")
from haviton.ui.catalog_dialog import CatalogDialog  # noqa: E402
from haviton.ui.library_dialog import LibraryDialog  # noqa: E402

for cid in ("polyhaven", "freesound", "git"):
    win.orc.connector(cid).set_enabled(True)
win.orc.save_settings()
# «Версія» має бути активною, коли гра відкрита й Git увімкнений — навіть якщо перевірка
# якогось роз'єму кидає виняток під час оновлення (саме так кнопка лишалась сірою).
win.refresh_all()
assert win.btn_version.isEnabled(), "кнопка «Версія» активна при відкритій грі та Git"
_boom = win.orc.connector("git")
_orig_check = _boom.check
_boom.check = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
try:
    try:
        win.refresh_all()          # навіть якщо оновлення далі спіткнеться на збої перевірки…
    except Exception:  # noqa: BLE001
        pass
    assert win.btn_version.isEnabled(), "«Версія» ввімкнена рано — до рендеру карток, тож збій нижче її не гасить"
finally:
    _boom.check = _orig_check

# Дерево: згорнутий вузол «Роз'єми» лишається згорнутим після оновлення (не скидається expandAll).
win.refresh_all()
_con = next((i for i in win._iter_items() if win._node_key(i) == ("connectors",)), None)
assert _con is not None and _con.childCount() > 0, "у дереві є вузол «Роз'єми» з роз'ємами"
assert _con.isExpanded(), "спершу «Роз'єми» розгорнуті"
win._tree_clicked(_con)
assert not _con.isExpanded(), "клік по «Роз'єми» згортає вузол"
win.refresh_all()
_con2 = next((i for i in win._iter_items() if win._node_key(i) == ("connectors",)), None)
assert _con2 is not None and not _con2.isExpanded(), "згорнутий стан зберігається після оновлення"
win._tree_clicked(_con2)
assert _con2.isExpanded(), "повторний клік знову розгортає"
cat = CatalogDialog(win.orc, lambda _c: None, lambda _c: None, win)
shot(cat, "8_katalog.png")
cat.cats.setCurrentRow(3)   # 3D-моделі
shot(cat, "8_katalog_3d.png")
cat.accept()

lib = LibraryDialog(win.orc, "polyhaven", parent=win)
lib.query.setText("barrel")
lib.search()
lib.wait(90000)
QTest.qWait(300)
lib.wait(60000)
QTest.qWait(300)
print("Poly Haven barrel:", len(lib.assets), lib.status.text())
if lib.assets:
    lib.list.setCurrentRow(0)
    shot(lib, "9_biblioteka.png")
    lib.download()
    lib.wait(180000)
    QTest.qWait(300)
    print("завантаження:", lib.status.text())
    credits_path = win.orc.project.root / "assets" / "credits.json"
    assert credits_path.exists(), "немає assets/credits.json після завантаження"
    shot(lib, "9_biblioteka_zavantazheno.png")
lib.accept()

# --- генерація з тексту (без ключів: перевіряємо вікно й зрозуміле повідомлення) ---
print(f"[{time.monotonic() - _T0:6.0f} с] крок: генерація з тексту (без ключів: перевіряємо вікно й зрозуміле повідомлення)")
for cid in ("meshy", "elevenlabs"):
    win.orc.connector(cid).set_enabled(True)
gen = LibraryDialog(win.orc, "polyhaven", parent=win)
assert gen.generators, "Meshy/ElevenLabs не з'явилися в бібліотеці"
gen.gen_prompt.setText("old wooden pirate chest")
gen.generate()
gen.wait(30000)
QTest.qWait(300)
print("генерація без ключа:", gen.status.text())
assert "ключ" in gen.status.text().lower(), "мало бути повідомлення про ключ"
shot(gen, "18_heneratsiia.png")
gen.accept()
print("Ollama:", win.orc.connector("ollama").check().message)

print(f"[{time.monotonic() - _T0:6.0f} с] крок: вітрина ресурсів (вибір людиною, ★ агента)")
from haviton.core import resources as _res  # noqa: E402
from haviton.ui.resource_dialog import ResourceDialog  # noqa: E402
_rows = [
    {"key": "texture:grass", "kind": "texture", "query": "grass", "why": "трава — земля", "main": True, "star": 1,
     "options": [{"lib": "ambientcg", "id": f"Grass00{i}", "name": f"Grass 00{i}", "kind": "textures", "license": "CC0",
                  "thumb_url": f"https://acg-media.struffelproductions.com/file/ambientCG-Web/media/thumbnail/256-JPG-242424/Grass00{i}.jpg",
                  "author": "ambientCG"} for i in range(1, 4)]},
    {"key": "sound:music", "kind": "music", "event": "music", "query": "calm forest music", "why": "музика лісу",
     "main": True, "star": 0,
     "options": [{"lib": "openverse", "id": "m1", "name": "Forest Morning", "kind": "sounds", "license": "CC BY 4.0",
                  "seconds": 142.0, "preview_url": "https://example.org/m1.mp3"},
                 {"lib": "freesound", "id": "m2", "name": "Calm loop", "kind": "sounds", "license": "CC0", "seconds": 60.0}]},
    {"key": "model:hare", "kind": "model", "query": "hare", "why": "заєць — герой", "main": True, "star": None,
     "options": []},
]
_res.save_candidates(win.orc.project.root, _rows)
rd = ResourceDialog(win.orc, parent=win)
rd.show()
QTest.qWait(2500)
assert len(rd.rows) == 3 and rd.rows[0].list.count() == 5, "у вітрині мали бути рядки й варіанти"
shot_rows = rd.rows[1].picked.text()
assert "Forest Morning" in shot_rows, f"під рядком видно, що вибрано: {shot_rows}"
assert rd.rows[0].pick()["id"] == "Grass002", "за замовчуванням вибрано ★ агента"
assert "Нічого схожого" in rd.rows[2].empty.text(), "порожній рядок чесно каже, що нічого не знайдено"
shot(rd, "41_vybir_resursiv.png")
_own = win.orc.project.root / "my_hare.glb"
_own.write_bytes(b"glTF")
rd.rows[2].add_option(_res.own_file(win.orc.project.root, "model", _own))
assert rd.rows[2].pick()["lib"] == _res.LOCAL, "свій файл одразу вибрано"
rd.scroll.ensureWidgetVisible(rd.rows[2])
QTest.qWait(300)
shot(rd, "41b_svii_fail.png")
rd.rows[1].list.setCurrentRow(0)               # «хай вибере агент»
rd._done()
assert _res.chosen(win.orc.project.root, "model:hare")["lib"] == _res.LOCAL
assert _res.chosen(win.orc.project.root, "texture:grass")["id"] == "Grass002"
assert _res.chosen(win.orc.project.root, "sound:music") is None
_res.reset_choices(win.orc.project.root)
_res.set_mode(win.orc.project.root, "agent")
from haviton.ui.resource_dialog import GameResourcesDialog  # noqa: E402
grd = GameResourcesDialog(win.orc, parent=win)
grd.show()
QTest.qWait(400)
print("ресурси гри:", grd.summary.text())
shot(grd, "42_resursy_hry.png")
grd.accept()

print("версія:", win.orc.save_version("Перша версія з ресурсами"))
hist = win.orc.connector("git").history(win.orc.project.root)
assert hist, "Git не зберіг версію"
win.refresh_all()

# --- живий зв'язок з Godot ---
print(f"[{time.monotonic() - _T0:6.0f} с] крок: живий зв'язок з Godot")
os.environ["HAVITON_NO_CINEMA"] = "1"            # кіно перед рівнем з’їдало б натискання перевірки меню
godot_exe = os.environ.get("HAVITON_TEST_GODOT")
if godot_exe:
    g = win.orc.connector("godot")
    g.values["godot_path"] = godot_exe
    g.values["render_driver"] = os.environ.get("HAVITON_TEST_DRIVER", "opengl3_angle")
    win.refresh_all()
    got = []
    win.godot.message.connect(lambda m: got.append(m))
    assert win.godot.start(), win.godot.state
    for _ in range(120):
        QTest.qWait(500)
        if win.godot.connected:
            break
    print("Godot:", win.godot.state, win.godot.godot_version)
    assert win.godot.connected, f"Godot не вийшов на зв'язок: {win.godot.state}\n{win.godot_log.toPlainText()[-2000:]}"
    win.tabs.setCurrentWidget(win.scene_tab)
    win.refresh_all()
    model = next((win.orc.project.root / "assets").rglob("*.gltf"), None)
    if model:
        win.godot.spawn_model(model)
    for _ in range(80):
        QTest.qWait(500)
        if any(m.get("type") == "spawned" for m in got) and win.scene_view.image is not None:
            break
    print("Godot повідомлення:", [m.get("type") for m in got][-6:], "кадр:", win.scene_view.image is not None,
          f"{win.godot.fps:.1f} к/с")
    assert any(m.get("type") == "spawned" for m in got), "модель не з'явилася в сцені Godot"
    win.godot.orbit(-60, 8)
    n0 = getattr(win.godot, "frames_received", 0)
    for _ in range(40):          # чекаємо кілька свіжих кадрів після повороту камери
        QTest.qWait(250)
        if getattr(win.godot, "frames_received", 0) >= n0 + 4:
            break
    win.refresh_all()
    win.select_in_tree(("scene",))
    win.console.setCurrentWidget(win.godot_log)
    shot(win, "0_scena_godot.png")
    shot(win.scene_tab, "10_scena_zblyzka.png")

    # --- пробний кадр світу: Godot знімає сцену з фактичних файлів, вікно з правками й підтвердженням ---
    print(f"[{time.monotonic() - _T0:6.0f} с] крок: пробний кадр світу")
    from haviton.core import agent as _agm, world_preview as _wp  # noqa: E402
    from haviton.ui.preview_dialog import PreviewDialog  # noqa: E402
    _pa = _agm.Agent.__new__(_agm.Agent)
    _pa._say = lambda t: None
    _proot = win.orc.project.root
    _pdesign = ("## Рівні\n1. Галявина\n\n## Моделі\n- hare | заєць — герой\n- pine tree | ялинка\n"
                "- kitchen table | стіл\n")
    _ps = {"root": str(_proot), "title": "Тест", "design_text": _pdesign, "chapter": 1, "lap": 1,
           "assets": [], "textures": [], "sounds": [], "skies": [], "texture_notes": {}, "sound_notes": {}, "sky_note": {},
           "godot_exe": godot_exe}
    _pa._refresh_files(_ps)
    _rnd = _pa._preview_render(_ps, 1)
    _wp.save_state(_proot, {"stamp": "smoke", "status": "pending", "rounds": [_rnd]})
    print("пробний кадр:", _rnd["images"], _rnd["why"])
    pdlg = PreviewDialog(_proot, parent=win)
    pdlg.edit.setPlainText("трава темніша, замість ялинок берези")
    pdlg.show()
    QTest.qWait(800)
    shot(pdlg, "43_probnyi_kadr.png")
    assert pdlg.table.rowCount() == len(_rnd["items"]) and pdlg.rounds.count() == 1, "у вікні кадру — список ресурсів"
    pdlg._change()
    assert pdlg.result_kind == "change" and "берези" in pdlg.feedback
    # Майстерня моделей: вікно відкривається, без Blender чесно пише, що його бракує; з бібліотеки — знімки
    from haviton.core import workshop as _wsm  # noqa: E402
    from haviton.ui.workshop_dialog import WorkshopDialog  # noqa: E402
    _wres = _wsm.Result(True, "smoke_well", str(_proot / "x.glb"), [], "from hv_blender import *\nfinish('a','b')\n",
                        [2.0, 2.0, 2.5], 100)
    (_proot / "x.glb").write_bytes(b"glTF")
    _wsm.save_to_library(_wres, "smoke well", "перевірка")
    wdlg = WorkshopDialog(win.orc, parent=win)
    wdlg.what.setText("хата-мазанка з синіми віконницями")
    wdlg.show()
    QTest.qWait(500)
    assert wdlg.lib.count() >= 1, "бібліотека Майстерні видна у вікні"
    if not wdlg._blender():
        assert "Blender не знайдено" in wdlg.status.text() and not wdlg.make_btn.isEnabled()
    shot(wdlg, "50_maisternia.png")
    wdlg.close()
    # вікно «Готовність до роботи» — три кольори
    from haviton.core import readiness as _rdm  # noqa: E402
    _rep = _rdm.Report([_rdm.Item(_rdm.GREEN, "Рушій Godot", "Godot 4.5"),
                        _rdm.Item(_rdm.YELLOW, "Моделі світу", "лише з бібліотек", "Встановіть Blender", "blender"),
                        _rdm.Item(_rdm.RED, "ШІ-агент", "вибрано «Тест (без ШІ)»", "Виберіть Claude", "ai_model")])
    rdlg = win._readiness_dialog(_rep, gate=True)
    rdlg.show()
    QTest.qWait(300)
    from PySide6.QtWidgets import QPushButton as _QPB  # noqa: E402
    assert rdlg.go_btn.text() == "Все одно почати", "готовність: при червоному — «Все одно почати»"
    assert sum(b.text() == "Налаштувати" for b in rdlg.findChildren(_QPB)) == 2, "готовність: «Налаштувати» біля жовтого й червоного"
    shot(rdlg, "51_gotovnist.png")
    rdlg.close()
    win._show_ready_chip(_rep)
    assert "Не готово" in win.ready_button.text(), "готовність: позначка в рядку стану"
    # --- «Характеристика гри»: розділи, персонажі з ескізами, об'єкти, місця, предмети ---
    from haviton.core import bible as _bbm  # noqa: E402
    from haviton.core.corridor import WAITING as _W  # noqa: E402
    _svg = ('<svg viewBox="0 0 512 512"><rect width="512" height="512" fill="#eef"/>'
            '<ellipse cx="256" cy="300" rx="150" ry="110" fill="#888"/><circle cx="256" cy="170" r="80" fill="#999"/>'
            '<polygon points="200,110 215,40 240,100" fill="#777"/><polygon points="272,100 297,40 312,110" fill="#777"/>'
            '<circle cx="230" cy="160" r="10" fill="#222"/><circle cx="282" cy="160" r="10" fill="#222"/>'
            '<path d="M226 200 Q256 225 286 200" stroke="#222" stroke-width="6" fill="none"/></svg>')
    _bd = _bbm.normalize({
        "status": _bbm.DRAFT, "source": "book",
        "chapters": [{"title": "Хатинка", "summary": "Колобок тікає з хати баби й діда", "mood": "весело"},
                     {"title": "Ліс", "summary": "зустріч із вовком на стежці", "mood": "тривожно"}],
        "characters": [{"name": "Вовк", "en": "grey wolf", "desc": "веселий сірий вовк", "role": "ворог",
                        "alive": "чотирилапе", "chapters": [2], "sketches": [{"svg": _svg, "desc": "сірий вовк"},
                                                                              {"svg": _svg, "desc": "веселий сірий вовк"}],
                        "pick": 1},
                       {"name": "Колобок", "en": "kolobok", "desc": "круглий жовтий хлібчик", "role": "герой",
                        "alive": "котиться"}],
        "objects": [{"name": "Хата баби", "en": "old cottage", "desc": "біла мазанка під солом'яним дахом"}],
        "places": [{"name": "Ліс", "desc": "ялинки, стежка, вечір"}],
        "items": [{"name": "Ромашка", "en": "daisy", "desc": "квітка-бонус"}],
        "scenes": [{"chapter": 1, "place": "Хата", "who": "дід, баба, колобок", "action": "баба пече колобка",
                    "player": "стрибни у вікно", "look": "тепла хата, піч, підвіконня",
                    "lines": [{"who": "Дід", "text": "Спече, бабо, колобка"}], "cite": "Просить дід: Спече, бабо, колобка"},
                   {"chapter": 2, "place": "Стежка", "who": "колобок, вовк", "action": "зустріч із вовком",
                    "player": "прокотись повз вовка", "look": "лісова стежка, ялинки",
                    "lines": [{"who": "Вовк", "text": "Колобок, я тебе з'їм!"}], "cite": "Назустріч вовк"}]})
    _bbm.save(win.orc.project.root, _bd)
    from haviton.ui.bible_dialog import BibleDialog  # noqa: E402
    bdlg = BibleDialog(win.orc, win, log=print)
    bdlg.show()
    QTest.qWait(500)
    # вкладка «Сценарій» — сцени казки з репліками й цитатами
    assert bdlg.tabs.tabText(0).startswith("🎬 Сценарій") and len(bdlg.scene_cards) == 2, "сценарій: картки сцен"
    assert bdlg.b["scenes"][1]["lines"][0]["who"] == "Вовк", "сценарій: репліка з мовцем"
    assert "Розкадровка" in bdlg.story_overview.text(), "розкадровка: стрічка є"
    assert "🏠" in bdlg.story_overview.text() and "🛤" in bdlg.story_overview.text(), "розкадровка: середовища сцен (хата, стежка)"
    assert bdlg.scene_cards[bdlg.b["scenes"][0]["id"]]["env"].text().startswith("🏠"), "бейдж середовища на сцені"
    shot(bdlg, "58_scenario.png")
    # Вікно «Сценарій (кольоровий)» — відкриття без блокування
    from PySide6.QtWidgets import QDialog as _QDlg
    _exec_orig = _QDlg.exec
    _QDlg.exec = lambda self: 0
    try:
        bdlg._show_scenario()
    finally:
        _QDlg.exec = _exec_orig
    from haviton.core import bible as _bbl
    _shtml = _bbl.scenario_html(bdlg.b)
    assert "Розділ 1" in _shtml and _bbl.SCENARIO_DIALOG in _shtml, "вікно сценарію: кольоровий текст по розділах"
    _back = _bbl.parse_scenario_text(_bbl.scenario_text(bdlg.b))
    assert len(_back) == len(bdlg.b["scenes"]), "сценарій: редагований текст round-trip зберігає сцени"

    # Зупинка «Характеристика»: перемикач є, метод не падає.
    assert hasattr(win, "act_stop_stages") and win.act_stop_stages.isCheckable(), "перемикач «Зупинятись на етапах» у меню"
    win._stage_gate_shown = "characters"
    win._maybe_design_gate(win.orc.corridor)  # з прапорцем — тихо, без модального вікна
    # Дві зупинки: методи вікон, сигнали картки й самі вікна конструюються.
    assert all(callable(getattr(win, m, None)) for m in
               ("open_characters", "approve_characters", "open_map", "approve_map")), "методи зупинок Персонажі/Карта"
    _dc = win.overview.decision
    assert all(hasattr(_dc, s) for s in ("open_characters", "approve_characters", "open_map", "approve_map")), \
        "сигнали картки для зупинок"
    assert all(callable(getattr(win, m, None)) for m in ("open_scenario", "approve_scenario")), "методи зупинки Сценарій"
    assert all(hasattr(_dc, s) for s in ("open_scenario", "approve_scenario")), "сигнали картки для сценарію"
    from haviton.ui.scenario_dialog import ScenarioDialog as _ScDlg
    _scd = _ScDlg(win.orc)
    assert _scd.b_confirm.text().startswith("✓") and _scd.view is not None, "вікно Сценарію: кольоровий перегляд і підтвердження"
    _scd.close()
    from haviton.ui.map_dialog import MapDialog as _MapDlg
    from haviton.ui.characters_dialog import CharactersDialog as _ChDlg
    _md = _MapDlg(win.orc)
    assert _md.btn_del and _md.btn_move and _md.btn_add and _md.btn_confirm.text().startswith("✓"), "вікно Карти: кнопки"
    assert _md.btn_redo.isEnabled() and _md.wish is not None, "вікно Карти: «Переліпити»"
    _md._selected = ""
    _md._redo()
    assert "виберіть" in _md.status.text(), "«Переліпити» без вибору — підказка"
    assert win.act_lookup.isChecked(), "довідка з інтернету типово ввімкнена"
    assert not win.act_model_libs.isChecked(), "бібліотеки моделей типово вимкнено — агент ліпить сам"
    _md.close()
    _chd = _ChDlg(win.orc, win.agent)
    assert _chd.btn_send and _chd.msg is not None and _chd.btn_confirm.text().startswith("✓"), "вікно Персонажів: розмова з агентом"
    _chd.close()
    # живі індикатори роз'ємів: 🔵 поки роз'єм працює
    with win.orc.busy("godot"):
        win._fill_tree()
        assert any(it.text(0).startswith("🔵") for _cid, (it, _n, _m) in win._conn_items.items()), "активний роз'єм світиться 🔵"
    win.orc._busy_depth.clear(); win.orc._busy_fade.clear()
    win._fill_tree()
    assert not any(it.text(0).startswith("🔵") for _cid, (it, _n, _m) in win._conn_items.items()), "вільні роз'єми — без 🔵"
    _s0 = _bd["scenes"][0]["id"]
    bdlg._move_scene(_s0, 1)
    assert bdlg.b["scenes"][0]["place"] == "Стежка", "сценарій: зміна порядку сцен"
    bdlg._add_scene()
    assert len(bdlg.b["scenes"]) == 3, "сценарій: + Сцена"
    bdlg._remove_scene(bdlg.b["scenes"][-1]["id"])
    bdlg.tabs.setCurrentIndex(2)
    QTest.qWait(300)
    _wolf = _bd["characters"][0]["id"]
    assert not bdlg.rows[_wolf]["pic"].pixmap().isNull(), "характеристика: ескіз SVG показано"
    assert bdlg.rows[_wolf]["ver"].text() == "ескіз 2 з 2", "характеристика: версії ескізу"
    shot(bdlg, "52_kharakterystyka.png")
    bdlg._pick(_wolf, -1)
    assert bdlg.rows[_wolf]["ver"].text() == "ескіз 1 з 2", "характеристика: попередній ескіз"
    bdlg._add("items")
    assert len(bdlg.b["items"]) == 2, "характеристика: + Додати"
    bdlg._remove("items", bdlg.b["items"][-1]["id"])
    bdlg.tabs.setCurrentIndex(1)
    QTest.qWait(200)
    shot(bdlg, "53_kharakterystyka_rozdily.png")
    bdlg.reject()
    _keep_status = win.orc.corridor.status
    _keep_stage = win.orc.corridor.current().id if win.orc.corridor.current() else None
    win.orc.corridor.goto("idea")
    win.orc.corridor.set_status(_W)
    win.refresh_all()
    win.tabs.setCurrentIndex(0)
    QTest.qWait(200)
    assert win.overview.decision.mode == "bible", "характеристика: картка рішення на «Огляді»"
    shot(win, "54_kharakterystyka_kartka.png")
    # --- етап 4: умови використання (дві колонки, галочка, гейт платних роз'ємів) ---
    from haviton.ui.terms_dialog import TermsDialog  # noqa: E402
    from haviton.core import terms as _tmu  # noqa: E402
    tdlg = TermsDialog(win, gate=True)
    tdlg.show()
    QTest.qWait(200)
    assert not tdlg.ok.isEnabled(), "умови: «Підтвердити» вимкнено без галочки"
    tdlg.agree.setChecked(True)
    assert tdlg.ok.isEnabled(), "умови: галочка вмикає «Підтвердити»"
    shot(tdlg, "56_umovy.png")
    tdlg.reject()
    from haviton.ui.terms_dialog import TextDialog  # noqa: E402
    rqd = TextDialog("Системні вимоги", _tmu.REQUIREMENTS_UK, parent=win)
    rqd.show()
    QTest.qWait(150)
    shot(rqd, "57_systemni_vymohy.png")
    rqd.reject()
    (win.orc.project.root / _bbm.FILE).unlink()
    if _keep_stage:
        win.orc.corridor.goto(_keep_stage)
    win.orc.corridor.set_status(_keep_status)
    win.refresh_all()
    from haviton.ui.connector_dialog import ConnectorDialog  # noqa: E402
    cdlg = ConnectorDialog(win.orc.connector("godot"), win)
    cdlg.show()
    cdlg._live()
    for _ in range(240):
        QTest.qWait(500)
        if cdlg.btn_live.isEnabled():
            break
    print("перевірка наживо:", cdlg.live_text.text()[:120])
    shot(cdlg, "44_rozyem_nazhyvo.png")
    cdlg._cancel()

    # --- покажчик роз'єму на справжніх даних: Poly Haven (без ключа) → увесь каталог → пошук потреб ---
    print(f"[{time.monotonic() - _T0:6.0f} с] крок: покажчик Poly Haven")
    from haviton.core import asset_index as _ai  # noqa: E402
    _ph = win.orc.connector("polyhaven")
    _ph.set_enabled(True)
    try:
        print("покажчик:", _ai.refresh(_ph))
        _fa = _agm.Agent.__new__(_agm.Agent)
        _fa._say = lambda t: None
        _fs = {"root": str(win.orc.project.root), "title": "Тест"}
        for _q, _w in (("pine tree", "ялинка"), ("wooden chair", "стілець"), ("rock", "камінь"), ("hare", "заєць"),
                       ("kitchen table", "стіл")):
            _lg: list = []
            _c = _fa._find(_fs, "models", _q, _w, [_ph], _lg)
            print(f"  «{_q}» →", [c[1].name for c in _c[:4]], "|", _lg[-1][1][:160] if _lg else "")
    except Exception as _exc:  # noqa: BLE001
        print("покажчик Poly Haven не вдався (мережа?):", _exc)
    pdl = ConnectorDialog(_ph, win)
    pdl.show()
    pdl._live()
    for _ in range(120):
        QTest.qWait(500)
        if pdl.btn_live.isEnabled():
            break
    QTest.qWait(300)
    print("Poly Haven наживо:", pdl.live_text.text()[:160], "|", pdl.idx_label.text()[:160])
    shot(pdl, "45_pokazhchyk_rozyemu.png")
    pdl._cancel()

    # --- агент проходить коридор-спіраль (тестовий режим моделі, справжній Godot) ---
    print(f"[{time.monotonic() - _T0:6.0f} с] крок: агент проходить коридор-спіраль (тестовий режим моделі, справжній Godot)")
    from haviton.core.corridor import DONE as R_DONE, STUCK as R_STUCK, WAITING as R_WAITING  # noqa: E402

    ai = win.orc.connector("ai_model")
    ai.values["provider"] = "Тест (без ШІ)"
    win.refresh_all()

    def run_agent(label, limit=900):
        win.agent.start()
        for _ in range(limit):
            QTest.qWait(500)
            if not win.agent.busy and win.orc.corridor.status in (R_WAITING, R_STUCK, R_DONE):
                break
        run = win.orc.corridor
        print(f"[{label}] {run.label()} · етап {run.current().title if run.current() else '—'} · {run.status}")
        for e in run.events[-8:]:
            lines = e.text.splitlines()
            print("    ", e.kind, "|", e.stage, "|", " ⏎ ".join(lines[:4] if e.kind == "fail" else lines[:1])[:400])
        return run

    run = run_agent("коло 1")
    story_md = win.orc.project.root / "design" / "story.md"
    print("сюжет:", [e.text for e in run.events if "сюжет" in e.text][-1:])
    assert story_md.exists(), "сюжет з книги не складено"
    lvl = json.loads((win.orc.project.root / "godot" / "haviton" / "level.json").read_text(encoding="utf-8"))
    with_script = [o["id"] for o in lvl["objects"] if o.get("script")]
    print("рівні:", [(x["title"], x.get("sky"), x.get("music"), len(x["objects"])) for x in lvl.get("levels", [])])
    assert len(lvl.get("levels", [])) == 2, "розділ 1 мав дати 2 рівні з дизайн-документа"
    assert all(x.get("chapter") == 1 for x in lvl["levels"]), "рівні мали належати розділу 1"
    print("розділи гри:", [c["title"] for c in win.orc.corridor.chapters], "·", win.orc.corridor.label())
    assert len(win.orc.corridor.chapters) == 3, "сюжет мав поділитися на 3 розділи"
    roles = {o["role"] for x in lvl["levels"] for o in x["objects"]}
    shapes = {o.get("shape") for x in lvl["levels"] for o in x["objects"]}
    assert {"terrain", "water"} <= roles and {"tree", "pine", "rock", "character"} <= shapes, \
        f"бракує ландшафту чи живих персонажів: {roles} {shapes}"
    print("об'єкти з поведінкою ШІ:", with_script)
    assert with_script and (win.orc.project.root / "godot" / "scripts" / "coin_spin.gd").exists(), \
        "скрипт поведінки не підключено до рівня"
    assert run.status == R_WAITING and run.current().id == "review", f"агент мав дійти до оцінки: {run.status}"
    assert any(e.kind == "back" for e in run.events), "малий цикл (повернення до будівництва) не спрацював"
    for _ in range(20):
        QTest.qWait(250)
    win.tabs.setCurrentIndex(0)
    win.console.setCurrentWidget(win.agent_log)
    win.select_in_tree(("corridor",))
    shot(win, "11_spiral_ocinka.png")
    win.refresh_all()
    win.select_in_tree(("story",))
    win._open_story()
    shot(win, "16_siuzhet.png")
    win.tabs.setCurrentWidget(win.scene_tab)
    shot(win.scene_tab, "11_scena_prototyp.png")
    win.scene_tab.refresh_levels()
    assert win.scene_tab.levels.count() == 2, "у сцені мав бути перемикач із 2 рівнями розділу 1"
    win.scene_tab.levels.setCurrentIndex(1)
    vm = []
    win.godot.message.connect(lambda m: vm.append(m))
    frames_before = getattr(win.godot, "frames_received", 0)
    win.scene_tab._show_level(1)                 # рівень 2: пагорби, ставок, ліс, живі пірати
    for _ in range(80):                          # на сервері Godot малює програмно — чекаємо кілька свіжих кадрів
        QTest.qWait(250)
        done = any(m.get("type") == "focused" for m in vm)
        if done and getattr(win.godot, "frames_received", 0) - frames_before >= 4:
            break
    shot(win.scene_tab, "34_scena_riven2.png")
    print("відповіді сцени:", [(m.get("type"), m.get("count")) for m in vm if m.get("type") != "pong"][-6:],
          "кадрів:", getattr(win.godot, "frames_received", 0) - frames_before)
    print("журнал Godot (сцена):", " ⏎ ".join(win.godot_log.toPlainText().splitlines()[-12:])[:1500])
    # --- ручне пересування об'єкта мишею («✋ Пересувати») ---
    win.scene_tab.btn_move.setChecked(True)
    picked = ""
    for u, v in [(0.5, 0.5), (0.45, 0.55), (0.55, 0.45), (0.4, 0.6), (0.6, 0.6), (0.5, 0.65), (0.35, 0.5), (0.65, 0.5)]:
        win.godot.pick(u, v)
        for _ in range(16):
            QTest.qWait(250)
            got = [m for m in vm if m.get("type") == "picked"]
            if got:
                break
        picked = got[-1].get("id", "") if got else ""
        vm[:] = [m for m in vm if m.get("type") != "picked"]
        if picked:
            win.godot.drag(u + 0.08, v)
            QTest.qWait(600)
            shot(win.scene_tab, "42_scena_peresuvannia.png")
            win.godot.drop()
            break
    if not picked:                                 # точно в об'єкт не влучили — вибираємо камінь за id
        from haviton.bridge.level_view import load_levels as _ll
        movable = [o["id"] for o in _ll(win.orc.project.root / "godot")[1]["objects"]
                   if o.get("role") in ("obstacle", "decor", "enemy", "pickup")]
        print("пересуваю за id:", movable[:1])
        if movable:
            win.godot.send({"cmd": "pick", "u": 0.5, "v": 0.5, "id": movable[0]})
            QTest.qWait(800)
            win.godot.drag(0.62, 0.5)
            QTest.qWait(800)
            shot(win.scene_tab, "42_scena_peresuvannia.png")
            win.godot.drop()
            picked = movable[0]
    for _ in range(20):
        if not picked or (win.orc.project.root / "design" / "manual_edits.json").exists():
            break
        QTest.qWait(250)
    print("пересування:", picked or "не влучили в об'єкт",
          (win.orc.project.root / "design" / "manual_edits.json").read_text(encoding="utf-8")[:200]
          if (win.orc.project.root / "design" / "manual_edits.json").exists() else "—")
    if picked:
        assert (win.orc.project.root / "design" / "manual_edits.json").exists(), "ручну позицію мало бути записано"
    win.scene_tab.btn_move.setChecked(False)
    win.scene_tab._show_level(0)
    QTest.qWait(3000)                            # сцена повертається до рівня 1 і знову «засинає»

    # --- вкладка «Гра»: справжня гра з рівня агента ---
    print(f"[{time.monotonic() - _T0:6.0f} с] крок: вкладка «Гра»: справжня гра з рівня агента")
    auto = [e.text for e in win.orc.corridor.events if "Автотест" in e.text]
    print("автотест:", auto[-1:] )
    assert auto, "автотест рівня не запускався"
    assert "рівень 2" in auto[-1] and "відтворено" in auto[-1], f"бот мав пройти рівні розділу зі звуком: {auto[-1]}"
    gm = []
    win.game_link.message.connect(lambda m: gm.append(m))
    win.orc.passport.values.update({"owner": "Haviton Games", "owner_site": "https://havit.in.ua"})
    win.orc.save_passport(win.orc.passport)          # власник із паспорта переходить у гру
    info = json.loads((win.orc.project.root / "godot" / "haviton" / "game_info.json").read_text(encoding="utf-8"))
    print("власник у грі:", info.get("owner"), info.get("year"), info.get("rights"))
    assert info.get("owner") == "Haviton Games", "власник не перенісся в гру"
    win.tabs.setCurrentWidget(win.game_tab)
    win.game_tab._play(hidden=True)
    for _ in range(120):
        QTest.qWait(500)
        if win.game_link.connected and win.game_view.image is not None:
            break
    print("Гра:", win.game_link.state, "кадр:", win.game_view.image is not None)
    assert win.game_link.connected, f"гра не вийшла на зв'язок: {win.game_link.state}"
    QTest.qWait(1500)

    def press(action, wait=700):
        win.game_link.key(action, True)
        QTest.qWait(150)
        win.game_link.key(action, False)
        QTest.qWait(wait)

    def screens():
        return [m.get("screen") for m in gm if m.get("event") == "screen"]

    def wait_screen(name, ms=8000):           # у CI гра малює кілька кадрів за секунду — чекаємо
        # на машині без відеокарти відповідь запізнюється: поспішний повторний Enter проскакував на наступний екран
        for _ in range(ms // 250 * (3 if os.environ.get("CI") else 1)):
            if screens() and screens()[-1] == name:
                return True
            QTest.qWait(250)
        return False

    def selected():
        sel = [m.get("index") for m in gm if m.get("event") == "select"]
        return len(sel), (sel[-1] if sel else 0)

    def goto(n):
        # стрілками до пункту n; після кожного натискання чекаємо, доки гра повідомить новий пункт.
        # Спершу дочекатися, щоб гра повідомила вибраний пункт ЦЬОГО екрана (інакше пізнє повідомлення
        # «пункт 0» сприймається як відповідь на натискання — і курсор проскакує на один пункт далі)
        for _ in range(20):
            last_screen = max((i for i, m in enumerate(gm) if m.get("event") == "screen"), default=-1)
            if any(m.get("event") == "select" for m in gm[last_screen + 1:]):
                break
            QTest.qWait(150)
        for _ in range(20):
            count, cur = selected()
            if cur == n:
                return True
            press("back" if cur < n else "forward", 150)
            # без відеокарти гра відповідає з великою затримкою: натиснути вдруге = проскочити пункт
            for _ in range(100 if os.environ.get("CI") else 16):
                if selected()[0] > count:
                    break
                QTest.qWait(200)
        return False

    def choose(n, screen_name):
        # стрілками до пункту n, потім Enter — і чекаємо потрібний екран
        start = screens()[-1]
        for _ in range(5):
            goto(n)
            press("accept", 300)
            if wait_screen(screen_name, 4000):
                return True
            if screens()[-1] != start:          # відкрився не той екран — назад і ще раз
                press("pause")
                wait_screen(start)
        return False

    for _ in range(20):                            # попередження й заставка → головне меню
        if screens() and screens()[-1] == "menu":
            break
        if screens() and screens()[-1] == "epilepsy":
            shot(win.game_tab, "24_epilepsiia.png")
        if screens() and screens()[-1] == "splash":
            shot(win.game_tab, "25_zastavka.png")
        if screens() and screens()[-1] == "epilepsy":
            press("accept", 900)                   # попередження пропускаємо клавішею
        else:
            QTest.qWait(500)                       # заставка сама переходить у меню за 3 с
    print("екрани гри:", screens())
    assert "epilepsy" not in screens(), f"попередження про епілепсію знято: {screens()}"   # заставку міг не застати канал
    assert screens()[-1] == "menu", "гра мала дійти до головного меню"
    shot(win.game_tab, "20_menu_holovne.png")
    assert choose(1, "levels"), f"екран рівнів не відкрився: {screens()}"     # Рівні
    QTest.qWait(1500)                             # дочекатися кадру з новим екраном
    shot(win.game_tab, "26_menu_rivni.png")
    press("pause")
    assert wait_screen("menu"), f"Esc мав повернути в меню: {screens()}"
    assert choose(2, "settings"), f"налаштування не відкрилися: {screens()}"
    press("right")                                # гучність звуків +10 %
    QTest.qWait(1200)
    shot(win.game_tab, "21_menu_nalashtuvannia.png")
    assert choose(4, "keys"), f"екран клавіш не відкрився: {screens()}"
    QTest.qWait(1500)
    shot(win.game_tab, "35_menu_klavishi.png")
    press("pause")
    assert wait_screen("settings"), f"Esc мав повернути в налаштування: {screens()}"
    assert goto(5), "не вдалося дійти до пункту «Мова»"
    press("right", 300)                           # Мова → English: екран перемальовується англійською
    for _ in range(30):
        if any(m.get("event") == "lang" for m in gm):
            break
        QTest.qWait(250)
    langs = [m.get("lang") for m in gm if m.get("event") == "lang"]
    assert langs[-1:] == ["en"], f"мова мала стати англійською: {langs}"
    QTest.qWait(2500)
    shot(win.game_tab, "40_english.png")
    press("right", 300)                           # назад українською
    QTest.qWait(1200)
    press("pause")                                # Esc — назад у меню
    assert wait_screen("menu"), f"Esc мав повернути в меню: {screens()}"
    assert choose(3, "credits"), f"титри не відкрилися: {screens()}"
    QTest.qWait(1500)                             # дочекатися кадру з новим екраном
    shot(win.game_tab, "22_menu_tytry.png")
    press("pause")
    assert wait_screen("menu"), f"Esc мав повернути в меню: {screens()}"
    goto(0)                                        # «Грати» → спершу сценка розділу (кадри історії)
    press("accept", 300)
    if wait_screen("chapter", 5000):
        QTest.qWait(1200)
        shot(win.game_tab, "37_scenka.png")
    for _ in range(6):
        if screens() and screens()[-1] == "play":
            break
        press("accept", 700)
    assert wait_screen("play"), f"гра не почалася з меню: {screens()}"
    QTest.qWait(800)
    shot(win.game_tab, "38_sertsia.png")           # серця героя в рядку зверху
    press("attack", 500)                           # удар (J) — у грі нічого не має зламатися
    press("inventory", 300)                        # I — предмети й кроки завдання
    assert wait_screen("inventory"), f"екран предметів не відкрився: {screens()}"
    QTest.qWait(1200)
    shot(win.game_tab, "39_predmety.png")
    press("accept", 300)
    assert wait_screen("play"), f"з предметів мало повернути в гру: {screens()}"
    QTest.qWait(1500)
    press("interact", 400)                        # F — поговорити з капітаном поруч
    assert wait_screen("dialog"), f"розмова з персонажем не почалася: {screens()}"
    QTest.qWait(1500)
    shot(win.game_tab, "36_rozmova.png")
    for _ in range(6):
        if screens()[-1] == "play":
            break
        press("accept", 900)
    assert wait_screen("play"), f"розмова мала закінчитися: {screens()}"
    win.game_link.key("forward", True)
    QTest.qWait(1600)
    win.game_link.key("forward", False)
    QTest.qWait(1500)
    shot(win, "14_hra.png")
    shot(win.game_tab, "14_hra_zblyzka.png")
    if screens()[-1] == "lose":                   # героя міг піймати патрульний — «Спробувати знову»
        press("accept", 300)
        assert wait_screen("play"), f"«Спробувати знову» не повернуло в гру: {screens()}"
    press("pause", 300)                           # Esc у грі — пауза
    assert wait_screen("pause"), f"Esc мав поставити паузу: {screens()}"
    shot(win.game_tab, "23_menu_pauza.png")
    # --- відгук гравця прямо з гри ---
    assert choose(2, "feedback"), f"екран відгуку не відкрився: {screens()}"
    press("right", 1500)                          # оцінка 4 → 5
    assert goto(2), "не вдалося дійти до позначки «Важко»"
    press("accept")                               # позначка «Важко»
    QTest.qWait(1500)
    assert goto(6), "не вдалося дійти до поля коментаря"
    press("accept")                               # поле коментаря — гра просить текст
    for _ in range(24):
        if win.game_view.text_mode:
            break
        QTest.qWait(250)
    assert win.game_view.text_mode, "вкладка «Гра» не перейшла в режим тексту"
    win.game_view.setFocus()
    QTest.keyClicks(win.game_view, "super gra")
    QTest.qWait(1500)
    QTest.keyClick(win.game_view, Qt.Key_Return)
    for _ in range(24):
        if not win.game_view.text_mode:
            break
        QTest.qWait(250)
    shot(win.game_tab, "29_vidhuk_u_hri.png")
    assert choose(7, "thanks"), f"відгук не надіслано: {screens()}"
    for _ in range(20):
        if win.orc.feedback.all():
            break
        QTest.qWait(250)
    fb_all = win.orc.feedback.all()
    print("відгук з гри:", fb_all[-1:] )
    # оцінку перемикали стрілкою (4 → 5); на повільному сервері натискання може загубитися — головне, що відгук дійшов
    assert fb_all and fb_all[-1]["rating"] in (4, 5) and "Важко" in fb_all[-1]["tags"], "відгук не дійшов до Haviton"
    assert fb_all[-1]["text"] == "super gra", f"коментар, набраний у вкладці «Гра», не дійшов: {fb_all[-1]['text']!r}"
    QTest.qWait(1200)
    shot(win.game_tab, "30_vidhuk_diakuiemo.png")
    press("pause")                                # назад у паузу
    assert wait_screen("pause"), f"мала повернутися пауза: {screens()}"
    assert choose(0, "play"), f"«Продовжити» не повернуло в гру: {screens()}"
    for idx, name in ((1, "27_riven2_landshaft.png"),):
        n_before = len(screens())
        win.game_tab.refresh_levels()
        win.game_tab.levels.setCurrentIndex(idx)
        win.game_tab._pick_level(idx)                           # перемикач рівнів у вкладці «Гра»
        for _ in range(60):
            QTest.qWait(250)
            if len(screens()) > n_before and screens()[-1] == "play":
                break
        assert screens()[-1] == "play", f"рівень {idx + 1} не відкрився: {screens()}"
        QTest.qWait(3500)                         # назва рівня зникає, вода й персонажі рухаються
        win.game_link.key("forward", True)
        QTest.qWait(900)
        win.game_link.key("forward", False)
        QTest.qWait(1200)
        shot(win.game_tab, name)
    print("події гри:", [m.get("event") or m.get("type") for m in gm][-8:], "· екрани:", screens())
    win.game_link.stop()
    QTest.qWait(500)

    from haviton.ui.feedback_dialog import FeedbackDialog
    fdlg = FeedbackDialog(win.orc, win)
    fdlg.show()
    QTest.qWait(400)
    shot(fdlg, "31_vidhuky.png")
    fdlg.close()
    win.select_in_tree(("rules",))
    win._open_rules_file()
    QTest.qWait(300)
    shot(win, "32_pravyla_agenta.png")
    win.tabs.setCurrentWidget(win.overview)
    win.refresh_all()
    win.overview.decision.feedback.setPlainText("Додай більше ящиків-укриттів на шляху до маяка")
    assert not win.overview.decision.b3.isHidden(), "на картці оцінки мала бути кнопка «З відгуків гравців»"
    win.overview.decision.b3.click()
    wishes = win.overview.decision.feedback.toPlainText()
    print("побажання:", wishes.replace("\n", " ⏎ ")[:300])
    assert "Відгуки гравців (1)" in wishes and "ящиків" in wishes, "відгуки не перейшли в побажання"
    QTest.qWait(300)
    shot(win, "33_pobazhannia_z_vidhukiv.png")
    win.overview.decision._b2()          # «Повернути на доопрацювання»
    assert win.orc.feedback.new() == [], "враховані відгуки мали позначитися"
    run = run_agent("коло 2")
    assert run.lap == 2 and run.status == R_WAITING, "нове коло не відпрацювало"
    for _ in range(20):
        QTest.qWait(250)
    win.tabs.setCurrentIndex(0)
    shot(win, "12_kolo2.png")
    win.tabs.setCurrentWidget(win.scene_tab)
    shot(win.scene_tab, "12_scena_kolo2.png")

    win.overview.decision._b1()          # «Прийняти розділ» → розділ 2 проходить усі п'ять етапів
    run = run_agent("розділ 2")
    lvl2 = json.loads((win.orc.project.root / "godot" / "haviton" / "level.json").read_text(encoding="utf-8"))
    print("після розділу 2:", run.label(), "·", [(x.get("chapter"), x.get("title")) for x in lvl2["levels"]])
    assert run.version == 1 and run.status == R_WAITING and run.current().id == "review", \
        f"розділ 2 мав дійти до оцінки: {run.label()} · {run.status}"
    assert [x.get("chapter") for x in lvl2["levels"]] == [1, 1, 2], "розділ 2 мав додати свій рівень після розділу 1"
    assert [x["title"] for x in lvl2["levels"][:2]] == [x["title"] for x in lvl["levels"]], "розділ 1 мав лишитися"
    assert any("Розділ 2" in e.text and e.stage == "Задум" for e in run.events), "розділ 2 мав пройти «Задум»"
    for _ in range(24):
        QTest.qWait(250)
    win.tabs.setCurrentWidget(win.scene_tab)
    shot(win.scene_tab, "13_scena_v2.png")
    win.tabs.setCurrentIndex(0)
    shot(win, "13_v2_ohliad.png")
    # --- вікно влазить у вузький екран планшета (1280 логічних пікселів по горизонталі) ---
    from PySide6.QtWidgets import QWidget as _QW  # noqa: E402
    _need = win.minimumSizeHint().width()
    _wide = sorted(((w.minimumSizeHint().width(), type(w).__name__, w.objectName(),
                     (getattr(w, "text", lambda: "")() or "")[:50] if callable(getattr(w, "text", None)) else "")
                    for w in win.findChildren(_QW) if w.isVisibleTo(win) and w.minimumSizeHint().width() > 700),
                   reverse=True)[:12]
    print("мінімальна ширина вікна:", _need, "· найширші:", _wide)
    assert _need <= 1280, f"вікно ширше за екран планшета: {_need} px · {_wide}"
    # --- гру завершено: зрозуміло, що далі (Пограти, Зібрати, Нове коло), «Старт» з поясненням ---
    _ks = run.status
    run.set_status(R_DONE)
    win.refresh_all()
    QTest.qWait(200)
    _dc = win.overview.decision
    assert _dc.mode == "done" and not _dc.b_play.isHidden() and not _dc.b_build.isHidden(), \
        "завершена гра: кнопки «Пограти» й «Зібрати гру» на «Огляді»"
    assert "завершено" in win.btn_play.text() and "Пограти" in win.btn_play.toolTip(), \
        "завершена гра: «Старт» пояснює, що робити"
    shot(win, "55_gru_zaversheno.png")
    run.set_status(_ks)
    win.refresh_all()
    assert win.overview.decision.b_play.isHidden(), "на інших картках кнопок завершеної гри немає"
    # --- ліміт бюджету ---
    print(f"[{time.monotonic() - _T0:6.0f} с] крок: ліміт бюджету")
    from haviton.core.corridor import BUDGET as R_BUDGET  # noqa: E402

    ai.values["provider"] = "Anthropic (Claude)"
    ai.values["budget_usd"] = "5"
    run = win.orc.corridor
    keep = (run.tokens_in, run.tokens_out, run.status)
    run.tokens_in, run.tokens_out = 1_200_000, 40_000      # ≈ $7 за цінами з налаштувань
    run.set_status("пауза")
    ok, why = win.agent.can_start()
    print("бюджет:", f"${win.orc.spent_usd():.2f}", ok, why)
    assert not ok and run.status == R_BUDGET, "агент мав зупинитися через бюджет"
    win.refresh_all()
    win.tabs.setCurrentIndex(0)
    shot(win, "15_biudzhet.png")
    run.tokens_in, run.tokens_out = keep[0], keep[1]
    run.set_status(keep[2])
    ai.values["budget_usd"] = "20"
    win.refresh_all()

    # --- вікно ходу збирання (без справжнього збирання): відсотки й кроки ---
    d = win.build_dialog
    d.begin()
    for ln in ("📦 Збираю гру: пакет Godot, .exe й інсталятор…", "1/4 Пакую файли гри (42)…",
               "1/4 Пакет гри: game.pck (12.3 МБ)", "2/4 Запуск гри: Гра.exe (рушій Godot) + game.pck",
               "2/4 Перевіряю зібрану гру: бот проходить 2 рівн. (до 2 хв)"):
        d.add_line(ln)
    for _ in range(20):
        d._update_time()
    assert 38 <= d.bar.value() <= 80, d.bar.value()
    shot(d, "43_zbyrannia.png")
    d._tick.stop()
    d.hide()

    # --- компілятор: перевіряється окремим кроком (tests/build_game.py) на цьому ж проєкті ---
    print(f"[{time.monotonic() - _T0:6.0f} с] крок: компілятор: перевіряється окремим кроком (tests/build_game.py) на цьому ж проєкті")
    import json  # noqa: E402
    with open(os.path.join(SHOTS, "build_job.json"), "w", encoding="utf-8") as f:
        json.dump({"root": str(win.orc.project.root), "godot": godot_exe, "title": win.orc.project.name}, f,
                  ensure_ascii=False)
    import shutil as _sh  # noqa: E402
    agent_shots = sorted((win.orc.project.root / "logs" / "shots").glob("*.png"))
    print("знімки, які бачив агент:", [p.name for p in agent_shots])
    for i, p in enumerate(agent_shots[:2]):        # що агент бачив на перевірці (очима героя / згори)
        _sh.copy2(p, os.path.join(SHOTS, f"41_ahent_bachyt_{i + 1}.png"))
    win.tabs.setCurrentWidget(win.game_tab)
    shot(win, "17_hra_knopka_zibraty.png")

    # --- історія версій і повернення ---
    print(f"[{time.monotonic() - _T0:6.0f} с] крок: історія версій")
    from PySide6.QtWidgets import QMessageBox  # noqa: E402
    from haviton.ui.versions_dialog import VersionsDialog  # noqa: E402
    asked = []
    QMessageBox.information = staticmethod(lambda *a, **k: asked.append(a[2] if len(a) > 2 else "") or QMessageBox.Ok)
    win.agent.busy = True                     # перемикання гри посеред кроку агента має бути заборонене
    root_before = win.orc.project.root
    win._open_project("Інша гра")
    win.agent.busy = False
    assert win.orc.project.root == root_before and asked, "гру перемкнуло посеред роботи агента"
    print("перемикання під час роботи:", asked[-1][:70])
    level_file = win.orc.project.root / "godot" / "haviton" / "level.json"
    level_now = level_file.read_text(encoding="utf-8")
    vd = VersionsDialog(win.orc, win)
    n_versions = vd.list.count()
    print("версій в історії:", n_versions, "·", vd.list.item(n_versions - 1).text())
    assert n_versions >= 2, "в історії мало бути кілька версій"
    vd.list.setCurrentRow(n_versions - 1)      # найперша версія — ще без рівня
    shot(vd, "19_istoriia_versii.png")
    vd.restore(confirm=False)
    print("повернення:", vd.restored)
    assert vd.restored.startswith("Гру повернуто"), vd.restored
    assert not level_file.exists() or level_file.read_text(encoding="utf-8") != level_now, "файли не повернулися"
    back_to = next(i for i in range(vd.list.count()) if "Стан перед поверненням" in vd.list.item(i).text())
    vd.list.setCurrentRow(back_to)
    vd.restore(confirm=False)                  # і назад — повернення теж можна скасувати
    assert level_file.read_text(encoding="utf-8") == level_now, "не вдалося скасувати повернення"
    print("скасування повернення:", vd.restored)
    vd.reject()
    win.orc.open_project(win.orc.project.root.name)
    win.refresh_all()

    print("крок: зупиняю Godot")
    win.godot.stop()
    QTest.qWait(500)
    print("крок: Godot зупинено")
    win.console.setCurrentIndex(0)
else:
    print("HAVITON_TEST_GODOT не задано — перевірку Godot пропущено")

# --- ШІ-асистент ---
print(f"[{time.monotonic() - _T0:6.0f} с] крок: ШІ-асистент")
from haviton.core.chat import ASSISTANT, SYSTEM, USER, ChatMessage  # noqa: E402

win.chat.input.setPlainText("Привіт")
win.chat.send()
win.chat.wait(30000)
QTest.qWait(200)
last = win.chat.history.messages[-1]
assert last.role == SYSTEM and "API-ключ" in last.text, f"без ключа мала бути підказка, а є: {last}"

# приклад розмови для знімка (без ключа справжня модель не відповідає)
win.chat.clear()
win.chat._add_bubble(ChatMessage(USER, "Запропонуй 3 ідеї рівнів для нашої гри"))
win.chat._add_bubble(ChatMessage(ASSISTANT, """Ось три рівні для «Острова скарбів»:

1. **Трактир «Адмірал Бенбоу»** — Джим шукає скриню пірата, ховаючись від Чорного Пса.
2. **Шхуна «Іспаньйола»** — підслухати змову в бочці з яблуками й не видати себе.
3. **Острів** — знайти скарб за картою, обминаючи пастки й людей Сільвера.

Для схованки в бочці знадобиться простий сценарій:

```gdscript
func _on_barrel_entered(body):
	if body.is_in_group("player"):
		body.hidden = true
```"""))
win.chat.history.tokens_in, win.chat.history.tokens_out = 1840, 312
win.dock_chat.raise_()
win.refresh_all()
win.tabs.setCurrentIndex(0)
win.console.setCurrentIndex(0)
shot(win, "0_shi_asystent.png")
shot(win.dock_chat, "7_shi_panel.png")

from PySide6.QtWidgets import QToolBar  # noqa: E402

toolbar = win.findChild(QToolBar)
shot(toolbar, "6_peremykach_svitla.png")
win.theme_switch.click()          # перемикаємо тему так, як це зробить людина
QTest.qWait(400)
assert win.theme_switch.isChecked()
from haviton.ui import theme as _t  # noqa: E402
assert _t.MODE == "dark", "перемикач не ввімкнув темну тему"
shot(toolbar, "6_peremykach_temna.png")
shot(win, "0_temna_shi.png")
win.tabs.setCurrentWidget(win.code_view)
shot(win, "0_temna_kod.png")
win.tabs.setCurrentIndex(0)
win.console.setCurrentIndex(0)
shot(win, "0_temna_ohliad.png")
win.theme_switch.click()
QTest.qWait(400)
assert _t.MODE == "light"
win.tabs.setCurrentIndex(0)
shot(ConnectorDialog(win.orc.connector("ai_model"), win), "5_rozyem_shi.png")
md = open(os.path.join(win.orc.project.root, "design", "passport.md"), encoding="utf-8").read()
assert "Джерела задуму" in md
# --- усі розділи паспорта (новий, порожній паспорт: сірим видно приклади) ---
print(f"[{time.monotonic() - _T0:6.0f} с] крок: усі розділи паспорта (новий, порожній паспорт: сірим видно приклади)")
from haviton.core.passport import Passport  # noqa: E402

view = PassportDialog(Passport(), win.orc.auto_values(), lambda _p: None, win,
                      source_titles=win.orc.sources.titles())
view.rb_detail.setChecked(True)
for i in range(view.section_list.count()):
    view.section_list.setCurrentRow(i)
    shot(view, f"pasport_{i + 1:02d}.png")
view.reject()

print("UI OK:", win.passport_label.text(), "|", win.sources_label.text())
sys.stdout.flush()
os._exit(0)   # не чекаємо фонових потоків Qt — перевірку завершено
