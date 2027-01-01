extends Node3D
## Haviton Game — ігрове середовище: будує гру з рівня res://haviton/level.json.
## Цей файл створює й оновлює станція Haviton. Не змінюйте його вручну.
##
## Ролі об'єктів рівня:
##   player  — герой (ходить, стрибає, камера за спиною)
##   enemy   — патрульний: ходить туди-сюди (patrol: [dx, dy, dz]); торкнувся героя — поразка
##   goal    — ціль: герой торкнувся — перемога
##   pickup  — монета чи предмет: зібрати
##   hazard  — небезпека (вода, шипи): торкнувся — поразка
##   ground, obstacle — тверді об'єкти; decor — лише для краси (без зіткнень)
##
## Екрани: головне меню → гра → пауза (Esc) / перемога / поразка; налаштування гучності; титри.
## Керування меню: стрілки або W/S — вибір, Enter або пробіл — підтвердити, Esc — назад; мишею теж.
##
## Запуск з Haviton: -- --haviton-port=N [--haviton-hidden]
## Автоперевірка рівня: -- --haviton-autotest (друкує HAVITON_AUTOTEST_OK або HAVITON_AUTOTEST_FAIL)

const LEVEL_PATH := "res://haviton/level.json"
const CREDITS_PATH := "res://haviton/credits.json"
const INFO_PATH := "res://haviton/game_info.json"
const EPILEPSY_TEXT := "У дуже невеликої кількості людей спалахи світла, мерехтіння чи яскраві візерунки " + \
	"в іграх можуть спричинити епілептичні напади — навіть якщо раніше такого ніколи не бувало.\n\n" + \
	"Якщо під час гри ви відчуєте запаморочення, порушення зору, посмикування м'язів, судоми, " + \
	"втрату орієнтації чи свідомості — негайно припиніть гру й зверніться до лікаря.\n\n" + \
	"Грайте в добре освітленому приміщенні, не сидьте надто близько до екрана й робіть перерви щогодини."
const SETTINGS_PATH := "user://settings.cfg"
const SAVE_PATH := "user://save.json"        # збережена гра: рівень, контрольна точка, предмети
const FEEDBACK_PATH := "user://feedback.json"
const BIND_ACTIONS := [["hv_forward", "Вперед"], ["hv_back", "Назад"], ["hv_left", "Ліворуч"],
	["hv_right", "Праворуч"], ["hv_jump", "Стрибок"], ["hv_attack", "Удар"], ["hv_interact", "Поговорити"],
	["hv_cam_left", "Камера ліворуч"], ["hv_cam_right", "Камера праворуч"]]
const QUALITY := ["низька", "середня", "висока"]
const CONTROLS_HINT := "W/S — вперед/назад · A/D чи стрілки — поворот · пробіл — стрибок · J/клік — удар · F — поговорити · Esc — меню"
const FB_TAGS := ["Легко", "Важко", "Цікаво", "Нудно", "Є помилки"]
const ACCENT := Color(0.91, 0.47, 0.17)
const SPEED := 5.5
const SFX_NAMES := ["step", "jump", "coin", "win", "lose", "click", "hit", "splash"]
const RATE := 22050
const MUSIC_RATE := 11025
const MOODS := {
	"calm": {"tempo": 78, "roots": [0, 9, 5, 7], "minor": [false, true, false, false], "drums": false, "every": 2},
	"happy": {"tempo": 112, "roots": [0, 7, 9, 5], "minor": [false, false, true, false], "drums": true, "every": 1},
	"tense": {"tempo": 128, "roots": [0, 0, 8, 10], "minor": [true, true, false, false], "drums": true, "every": 1},
	"mystery": {"tempo": 70, "roots": [0, 5, 0, 7], "minor": [true, true, true, true], "drums": false, "every": 2},
	"epic": {"tempo": 96, "roots": [0, 8, 3, 10], "minor": [true, false, false, false], "drums": true, "every": 1},
}
const Props = preload("res://haviton/props.gd")
const Dress = preload("res://haviton/dress.gd")
const House = preload("res://haviton/house.gd")
const Extras = preload("res://haviton/extras.gd")
const Director = preload("res://haviton/director.gd")
const World = preload("res://haviton/world.gd")
const CAMERA_ONLY_LAYER := 2      # шар лише для камери: велика декорація, крізь яку можна ходити
# ------------------------------------------------------------------ англійська мова гри
const EN := {
	"Грати": "Play",
	"Продовжити": "Continue",
	"Нова гра (з початку)": "New game",
	"Рівні": "Levels",
	"Налаштування": "Settings",
	"Титри": "Credits",
	"Вийти": "Quit",
	"Пауза": "Paused",
	"Почати рівень знову": "Restart level",
	"Залишити відгук": "Leave feedback",
	"Головне меню": "Main menu",
	"Наступний рівень": "Next level",
	"Грати знову": "Play again",
	"Спробувати знову": "Try again",
	"Поразка": "Defeat",
	"Перемога!": "Victory!",
	"Гру пройдено!": "Game complete!",
	"Рівень пройдено": "Level complete",
	"Почати": "Start",
	"Далі": "Next",
	"Назад": "Back",
	"Назад до гри": "Back to game",
	"Клавіші керування": "Controls",
	"Клавіші": "Controls",
	"Скинути до стандартних": "Reset to defaults",
	"Попередження про епілепсію": "Photosensitivity warning",
	"Haviton представляє": "Haviton presents",
	"Зібрано в Haviton": "Made with Haviton",
	"Пройдіть рівень, щоб відкрити наступний": "Finish a level to unlock the next one",
	"Предмети й завдання": "Items and quest",
	"поки нічого": "nothing yet",
	"Ваш відгук": "Your feedback",
	"Надіслати": "Send",
	"Дякуємо!": "Thank you!",
	"Відкрити папку з відгуками": "Open feedback folder",
	"Легко": "Easy",
	"Важко": "Hard",
	"Цікаво": "Fun",
	"Нудно": "Boring",
	"Є помилки": "Buggy",
	"Небезпека!": "Danger!",
	"Ви впали!": "You fell!",
	"Контрольна точка": "Checkpoint",
	"Ворога переможено": "Enemy defeated",
	"Усі кроки завдання виконано — до цілі!": "All quest steps done — head to the goal!",
	"виконано ✓ — до цілі!": "done ✓ — head to the goal!",
	"◀ ▶ або A/D — змінити значення": "◀ ▶ or A/D — change value",
	"Герой не вміє плавати!": "The hero can't swim!",
	"Вперед": "Forward",
	"Назад ": "Back ",
	"Ліворуч": "Left",
	"Праворуч": "Right",
	"Стрибок": "Jump",
	"Удар": "Attack",
	"Поговорити": "Talk",
	"Камера ліворуч": "Camera left",
	"Камера праворуч": "Camera right",
	"Enter / F — далі · Esc — закінчити": "Enter / F — next · Esc — end",
	"W/S — вперед/назад · A/D чи стрілки — поворот · пробіл — стрибок · J/клік — удар · F — поговорити · Esc — меню": "W/S — forward/back · A/D or arrows — turn · Space — jump · J/click — attack · F — talk · Esc — menu",
	"Стрілки й Enter — оцінка та позначки; коментар — клацніть і пишіть": "Arrows and Enter — rating and tags; comment — click and type",
	"Коментар (необов'язково): що сподобалось, що ні": "Comment (optional): what you liked and didn't",
	"Відгук передано в Haviton — агент врахує його в наступному колі.": "Feedback sent to Haviton — the agent will use it next round.",
	"Зроблено в Haviton · рушій Godot Engine (MIT)": "Made with Haviton · Godot Engine (MIT)",
	"Ресурси:": "Assets:",
	"Enter — змінити клавішу, потім натисніть нову (Esc — скасувати).": "Enter — change key, then press a new one (Esc — cancel).",
	"Грайте в добре освітленому приміщенні, не сидьте надто близько до екрана й робіть перерви щогодини.": "Play in a well-lit room, don't sit too close to the screen and take a break every hour.",
	"Натисніть будь-яку клавішу, щоб продовжити": "Press any key to continue",
	"Бос": "Boss"
}
const EN_PREFIX := {
	"Знайдено: ": "Found: ",
	"Відчинено: ": "Opened: ",
	"Потрібно: ": "Need: ",
	"Спершу знайдіть: ": "First find: ",
	"Спершу переможіть: ": "First defeat: ",
	"Спершу: ": "First: ",
	"Виконано! Далі: ": "Done! Next: ",
	"Виконано! ": "Done! ",
	"Предмети: ": "Items: ",
	"Завдання: ": "Quest: ",
	"F / X — поговорити: ": "F / X — talk to ",
	"Вас дістав ворог!": "An enemy got you!",
	"J — удар": "J — attack",
	"J чи клік — удар · суперник замахнувся — відійдіть": "J or click — attack · when the foe winds up, step back",
	"Відгук збережено у файлі:": "Feedback saved to file:",
	"Монети: ": "Coins: "
}
const EN_SUBS := [
	["Розділ ", "Chapter "],
	["Рівень ", "Level "],
	["Монети: ", "Coins: "],
	["Зібрано монет: ", "Coins collected: "],
	[" пройдено!", " complete!"],
	["Усі права захищено.", "All rights reserved."],
	["бос!", "the boss!"],
	[" влучив", " hits you"],
	["ворог!", "an enemy!"],
	["Боса «", "Boss «"],
	["» переможено!", "» defeated!"],
	["  · закрито", "  · locked"],
	["Оцінка:", "Rating:"],
	["Повний екран:", "Fullscreen:"],
	["Якість графіки:", "Graphics:"],
	["Звуки:", "Sounds:"],
	["Музика:", "Music:"],
	["Мова:", "Language:"],
	["◀ так ▶", "◀ yes ▶"],
	["◀ ні ▶", "◀ no ▶"],
	["◀ низька ▶", "◀ low ▶"],
	["◀ середня ▶", "◀ medium ▶"],
	["◀ висока ▶", "◀ high ▶"],
	["натисніть нову клавішу…", "press a new key…"],
	["Надішліть цей файл автору гри.", "Send this file to the game's author."]
]

const JUMP := 5.0

var ws := WebSocketPeer.new()
var connected := false
var streaming := true
var stream_fps := 15.0
var _frame_timer := 0.0
var _awaiting_ack := false
var _ack_wait := 0.0

var player: CharacterBody3D
var cam: Camera3D
var cam_yaw := 0.0
var cam_mode := "third"              # з паспорта: first / third / top / side / iso
var player_eye := 1.5
var player_vis: Node3D = null
var goal_count := 0
var goals := []
var coins_total := 0
var coins := 0
var state := "menu"         # menu | play | pause | win | lose | settings | credits
var enemies := []            # [{node, a, b, t, speed}]
var spawn_point := Vector3(0, 1, 2)
var hud: Label
var hint: Label
var banner: Label
var title := ""
var overlay: Control              # затемнення й панель меню
var menu_box: VBoxContainer
var menu_title: Label
var menu_text: Label
var menu_items := []              # [{button, action, kind}]
var menu_index := 0
var menu_back := ""               # куди веде Esc з поточного екрана
var screen := ""
var settings := {"sfx": 0.8, "music": 0.6, "fullscreen": false, "quality": 2, "minimap": true, "lang": ""}
var key_binds := {}               # дія → фізична клавіша, яку обрав гравець
var _defaults := {}               # дія → клавіші за замовчуванням
var _binding := ""                # дія, для якої чекаємо нову клавішу
var _hidden := false              # гра у вкладці Haviton (вікно сховане)
var _came_from := "menu"
var info := {}                    # власник і права з паспорта гри (game_info.json)
var menu_footer: Label
var menu_cover: TextureRect      # заставка меню — знімок гри, який агент зробив на «Перевірці»
var menu_dim: ColorRect
var menu_center: CenterContainer
var menu_top_title: Label         # назва гри вгорі екрана (на заставці)
var _over_game := false           # меню поверх гри (пауза, перемога) — тоді видно саму гру, без заставки
const COVER_PATH := "res://haviton/cover.png"
var _screen_token := 0
var _taps := []                    # натискання між кадрами: не губляться навіть за низької частоти кадрів
var _jump_tap := false
var _small := false                # невелике вікно — меню щільніше
var _screen_frame := -1            # кадр, у якому відкрито екран: та сама клавіша не діє двічі

var autotest := false
var _test_time := 0.0
var _test_report := []

var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity", 9.8)

# рівні, світ, персонажі
var level_doc := {}
var levels := []                  # [{title, objects, sky, music}]
var level_index := 0
var level_title := ""
var unlocked := 1                 # скільки рівнів відкрито (зберігається в settings.cfg)
var env: Environment
var sun: DirectionalLight3D
var sky_mat: ProceduralSkyMaterial
var floor_mesh: MeshInstance3D
var rigs := []                    # живі персонажі: [{rig, body, prev, kind, anim, phase, cur}]
var water_depth := 0              # у скількох водоймах зараз герой
var _anim_time := 0.0
var _banner_token := 0
var _test_switching := false
var _test_from := 0               # автотест лише рівнів поточного розділу (номери рівнів у грі, з 1)
var _test_to := 0

# розмови, предмети, завдання, контрольні точки
var npcs := []                    # [{node, name, lines}]
var items := []                   # [{node, item}] — ще не підібрані предмети
var inventory := []               # назви підібраних предметів
var gates := []                   # [{body, requires}] — двері/брами, що відчиняються предметом
var quest := ""                   # завдання рівня
var quest_label: Label
var dialog_panel: PanelContainer
var dialog_name: Label
var dialog_text: Label
var _dialog: Dictionary = {}      # поточна розмова {lines, index, name}
var _near_npc: Dictionary = {}
var _hint_token := 0
var _axis_held := {}              # стіки геймпада: «натиснуто» лише раз, доки стік не повернувся
var _joy := {}                    # дія → події геймпада
var sky_res: Sky
# --- здоров'я, бій, збереження, сценки
var hearts := 3
var max_hearts := 3
var _invuln := 0.0                # після удару герой кілька миттєвостей невразливий (блимає)
var _knock := Vector3.ZERO        # відкидання героя після удару
var _attack_cd := 0.0
var _swing := 0.0                 # анімація удару рукою
var boss_label: Label
var save_data := {}
var _slides := []                 # кадри сценки перед розділом
var _slide := 0
# --- жива природа й інтерфейс гри
var day_cycle := 0.0              # секунд на добу (0 — без зміни дня й ночі)
var _day_t := 0.3                 # 0..1: 0.25 — полудень, 0.75 — північ
var weather: CPUParticles3D
var air_fx: CPUParticles3D        # порошинки, листя, світлячки довкола героя (палітра)
var _weather_kind := ""
var swayers := []                 # дерева й кущі, що гойдаються на вітрі: [{n, p, a}]
var critters := []                # тварини-мешканці: [{node, home, target, wait, speed, radius}]
var minimap: SubViewportContainer
var mini_cam: Camera3D
var _mini_timer := 0.0
var quest_steps := []             # [{text, item, count, talk, defeat}]
var quest_step := 0
var lang := "uk"
var voice: AudioStreamPlayer      # озвучені репліки й кадри сценок (ElevenLabs через Haviton)                  # мова гри: uk | en (тексти рівнів — поля *_en, які дописує Haviton)
var _talked := []
var _defeated := []
const DAY_TOP := Color(0.32, 0.52, 0.88)
const DAY_HOR := Color(0.70, 0.80, 0.92)
const EVE_TOP := Color(0.32, 0.30, 0.55)
const EVE_HOR := Color(0.98, 0.62, 0.42)
const NIGHT_TOP := Color(0.02, 0.03, 0.09)
const NIGHT_HOR := Color(0.10, 0.13, 0.25)

# звук
var sfx := {}                     # назва → AudioStream
var sfx_pool := []
var music: AudioStreamPlayer
var sound_stats := {"files": 0, "synth": 0, "played": 0}
var _step_timer := 0.0

# відгук гравця
var fb := {"rating": 4, "tags": [], "text": ""}
var fb_input: LineEdit
var _extra_nodes := []                # рядки-контейнери меню, які треба прибрати разом із пунктами
var _fb_from := "pause"
var _last_text := ""


func _ready() -> void:
	var port := 0
	var hidden := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--haviton-port="):
			port = int(a.get_slice("=", 1))
		elif a == "--haviton-hidden":
			hidden = true
			_hidden = true
		elif a.begins_with("--haviton-test-from="):
			_test_from = int(a.get_slice("=", 1))
		elif a.begins_with("--haviton-test-to="):
			_test_to = int(a.get_slice("=", 1))
		elif a == "--haviton-autotest":
			autotest = true
	_setup_input()
	_load_settings()
	# перший запуск: англійська — лише якщо система англійська І гру вже перекладено (є поля *_en)
	var translated := FileAccess.file_exists(LEVEL_PATH) and FileAccess.get_file_as_string(LEVEL_PATH).contains("_en\"")
	lang = str(settings["lang"]) if str(settings["lang"]) in ["uk", "en"] else \
		("en" if OS.get_locale_language() == "en" and translated else "uk")
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--haviton-lang="):
			lang = a.get_slice("=", 1)
	_load_save()
	_build_world()
	level_index = _start_level()
	var ok := _build_level()
	_apply_display()
	_setup_audio()
	_build_hud()
	_load_info()
	_build_menu()
	if autotest:
		if Engine.has_meta("hv_test_report"):        # звіт попередніх рівнів цього ж автотесту
			_test_report = Engine.get_meta("hv_test_report")
			sound_stats["played"] = int(Engine.get_meta("hv_test_played", 0))
		state = "play"            # бот одразу грає, без меню
		_hide_menu()
		if not ok:
			_finish_test(false)
		return
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--haviton-shot="):      # знімки рівня для агента: очима героя й згори — і вийти
			state = "play"
			_hide_menu()
			_take_shots(a.get_slice("=", 1))
			return
		if a.begins_with("--haviton-menu-shot="):  # знімок головного меню (заставка) — для перевірки й вийти
			_show_screen("menu")
			_menu_shot(a.get_slice("=", 1))
			return
	if Engine.has_meta("hv_skip_menu") and _needs_chapter_screen():
		Engine.remove_meta("hv_skip_menu")
		_show_screen("chapter")                # новий розділ — спершу його сюжет
	elif Engine.has_meta("hv_skip_menu"):     # «Почати знову» — одразу в гру, без меню
		Engine.remove_meta("hv_skip_menu")
		state = "play"
		_hide_menu()
		_show_level_banner()
		_send({"type": "game", "event": "screen", "screen": "play"})
	elif Engine.has_meta("hv_intro_done"):     # попередження й заставку показуємо раз за запуск гри
		_show_screen("menu")
	elif bool(info.get("splash", true)):
		_show_screen("splash")
	else:
		_show_screen("menu")
	if hidden:
		Engine.max_fps = 30   # картинку однаково передаємо в Haviton ~25 к/с
		DisplayServer.window_set_position(Vector2i(-32000, -32000))
	if port > 0:
		ws.outbound_buffer_size = 1 << 23
		ws.connect_to_url("ws://127.0.0.1:%d" % port)


# ------------------------------------------------------------------ керування
func _add_action(name: String, keys: Array) -> void:
	if not InputMap.has_action(name):
		InputMap.add_action(name)
	InputMap.action_erase_events(name)      # після перезавантаження рівня клавіші не дублюються
	_defaults[name] = keys
	for k in keys:
		var ev := InputEventKey.new()
		ev.physical_keycode = k
		InputMap.action_add_event(name, ev)


func _setup_input() -> void:
	_add_action("hv_left", [KEY_A, KEY_LEFT])
	_add_action("hv_right", [KEY_D, KEY_RIGHT])
	_add_action("hv_forward", [KEY_W, KEY_UP])
	_add_action("hv_back", [KEY_S, KEY_DOWN])
	_add_action("hv_jump", [KEY_SPACE])
	_add_action("hv_restart", [KEY_R])
	_add_action("hv_cam_left", [KEY_Q])
	_add_action("hv_cam_right", [KEY_E])
	_add_action("hv_accept", [KEY_ENTER, KEY_KP_ENTER])
	_add_action("hv_pause", [KEY_ESCAPE, KEY_P])
	_add_action("hv_interact", [KEY_F])
	_add_action("hv_attack", [KEY_J, KEY_K])
	_add_action("hv_inventory", [KEY_I, KEY_TAB])
	_add_action("hv_map", [KEY_M])
	var click := InputEventMouseButton.new()      # удар і лівою кнопкою миші
	click.button_index = MOUSE_BUTTON_LEFT
	InputMap.action_add_event("hv_attack", click)
	# геймпад: лівий стік / хрестовина — рух і меню, A — стрибок і вибір, X — поговорити, Start — пауза,
	# правий стік — камера
	_add_joy("hv_left", [[JOY_AXIS_LEFT_X, -1.0], JOY_BUTTON_DPAD_LEFT])
	_add_joy("hv_right", [[JOY_AXIS_LEFT_X, 1.0], JOY_BUTTON_DPAD_RIGHT])
	_add_joy("hv_forward", [[JOY_AXIS_LEFT_Y, -1.0], JOY_BUTTON_DPAD_UP])
	_add_joy("hv_back", [[JOY_AXIS_LEFT_Y, 1.0], JOY_BUTTON_DPAD_DOWN])
	_add_joy("hv_jump", [JOY_BUTTON_A])
	_add_joy("hv_accept", [JOY_BUTTON_A])
	_add_joy("hv_interact", [JOY_BUTTON_X])
	_add_joy("hv_attack", [JOY_BUTTON_Y, JOY_BUTTON_RIGHT_SHOULDER])
	_add_joy("hv_inventory", [JOY_BUTTON_LEFT_SHOULDER])
	_add_joy("hv_pause", [JOY_BUTTON_START, JOY_BUTTON_B])
	_add_joy("hv_restart", [JOY_BUTTON_BACK])
	_add_joy("hv_cam_left", [[JOY_AXIS_RIGHT_X, -1.0]])
	_add_joy("hv_cam_right", [[JOY_AXIS_RIGHT_X, 1.0]])


func _add_joy(name: String, evs: Array) -> void:
	_joy[name] = evs
	for e in evs:
		if typeof(e) == TYPE_ARRAY:
			var m := InputEventJoypadMotion.new()
			m.axis = int(e[0])
			m.axis_value = float(e[1])
			InputMap.action_add_event(name, m)
		else:
			var b := InputEventJoypadButton.new()
			b.button_index = int(e)
			InputMap.action_add_event(name, b)


# ------------------------------------------------------------------ світ
func _build_world() -> void:
	env = Environment.new()
	sky_mat = ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.28, 0.5, 0.86)
	sky_mat.sky_horizon_color = Color(0.68, 0.8, 0.93)
	sky_mat.ground_horizon_color = Color(0.68, 0.8, 0.93)
	sky_mat.ground_bottom_color = Color(0.4, 0.46, 0.42)
	sky_mat.sun_angle_max = 24.0
	var sky := Sky.new()
	sky_res = sky
	sky.sky_material = sky_mat
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_color = Color(0.62, 0.63, 0.66)
	env.ambient_light_energy = 0.3
	# AGX — м'який кінотон без пересвічення (раніше FILMIC+1.6 вибілював картинку)
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_white = 1.0
	env.tonemap_exposure = 1.0
	# тонкий серпанок лише вдалині, щоб обрій м'якшав, а не вибілював увесь рівень
	env.fog_enabled = true
	env.fog_light_color = Color(0.74, 0.82, 0.92)
	env.fog_density = 0.0018
	env.fog_sky_affect = 0.0
	env.fog_aerial_perspective = 0.3
	# глибина в кутах і біля стін (працює в повному режимі Forward+)
	env.ssao_enabled = true
	env.ssao_radius = 1.6
	env.ssao_intensity = 2.2
	env.ssao_power = 1.5
	env.glow_enabled = true
	env.glow_intensity = 0.5
	env.glow_bloom = 0.1
	env.glow_hdr_threshold = 1.1
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.32
	env.adjustment_contrast = 1.12
	env.adjustment_brightness = 0.98
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-52, -43, 0)
	sun.light_energy = 1.35
	sun.light_color = Color(1.0, 0.97, 0.9)       # тепле сонячне світло
	sun.shadow_enabled = true
	sun.shadow_blur = 1.2                          # м'які краї тіней
	sun.directional_shadow_max_distance = 140.0
	sun.light_angular_distance = 1.2
	add_child(sun)
	if World.ready():                              # літній ранок: сонце, хмари, серпанок (спільне з вікном «Карта»)
		World.light(env, sky_mat, sun)
	# велика підлога (на випадок, якщо рівень її не має)
	var floor_body := StaticBody3D.new()
	var col := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(80, 1, 80)
	col.shape = shape
	col.position = Vector3(0, -0.5, 0)
	floor_body.add_child(col)
	floor_mesh = MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(80, 80)
	floor_mesh.mesh = pm
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.34, 0.52, 0.26)
	m.roughness = 1.0
	floor_mesh.material_override = m
	floor_body.add_child(floor_mesh)
	add_child(floor_body)


## Ролі, де модель краще виглядає згладженою (персонажі, тваринки) — ящики й хати лишаємо гранчастими.
const SMOOTH_ROLES := ["player", "npc", "enemy", "boss", "critter"]


func _smooth_mesh(mesh: Mesh) -> ArrayMesh:
	## Згладжене затінення: усереднюємо нормалі у спільних вершинах — low-poly виглядає обтічніше без зайвих полігонів.
	var out := ArrayMesh.new()
	for s in mesh.get_surface_count():
		if mesh.surface_get_primitive_type(s) != Mesh.PRIMITIVE_TRIANGLES:
			return null                      # нестандартна поверхня — не чіпаємо модель
		var arr: Array = mesh.surface_get_arrays(s)
		var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var norms = arr[Mesh.ARRAY_NORMAL]
		var mat := mesh.surface_get_material(s)
		if norms == null or verts.size() == 0 or norms.size() != verts.size():
			out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		else:
			var acc := {}
			for i in verts.size():
				var v: Vector3 = verts[i]
				var k := "%d_%d_%d" % [roundi(v.x * 1000.0), roundi(v.y * 1000.0), roundi(v.z * 1000.0)]
				acc[k] = acc.get(k, Vector3.ZERO) + norms[i]
			var nn := PackedVector3Array()
			nn.resize(verts.size())
			for i in verts.size():
				var v: Vector3 = verts[i]
				var k := "%d_%d_%d" % [roundi(v.x * 1000.0), roundi(v.y * 1000.0), roundi(v.z * 1000.0)]
				var g: Vector3 = acc[k]
				nn[i] = g.normalized() if g.length() > 0.0001 else norms[i]
			arr[Mesh.ARRAY_NORMAL] = nn
			out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		if mat:
			out.surface_set_material(out.get_surface_count() - 1, mat)
	return out


func _smooth_tree(node: Node) -> void:
	for mi in node.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = (mi as MeshInstance3D).mesh
		if m:
			var sm := _smooth_mesh(m)
			if sm and sm.get_surface_count() == m.get_surface_count():
				(mi as MeshInstance3D).mesh = sm


func _mesh_for(o: Dictionary) -> Node3D:
	if o.has("asset"):
		var path := str(o["asset"])
		var doc := GLTFDocument.new()
		var st := GLTFState.new()
		if doc.append_from_file(path, st) == OK:
			var n = doc.generate_scene(st)
			if n is Node3D:
				if str(o.get("role", "")) in SMOOTH_ROLES:   # персонажів робимо обтічними
					_smooth_tree(n)
				if o.get("fit", false):          # модель з бібліотеки — під розмір size, на землю
					return Props.fit_model(n, _size(o), -_size(o).y * 0.5)
				return n
		push_warning("Haviton: не вдалося завантажити модель " + path)
	var prop_shape := str(o.get("shape", "box"))
	if prop_shape in ["house", "fence", "well", "gate", "basket"]:
		return World.make_building(prop_shape, o, _face_of(o))
	if prop_shape == "sculpt":                        # виліпила станція: корабель, дракон, ракета…
		var sc := Props.sculpted(str(o.get("file", "")), _size(o).y, -_size(o).y * 0.5, Color.from_string(str(o.get("tint", "")), Color(0, 0, 0, 0)))
		if sc:
			if o.has("turn"):
				var tw := Node3D.new()
				sc.rotation.y = PI * 0.5 * float(o["turn"])
				tw.add_child(sc)
				return tw
			return sc
	if prop_shape in World.FURNITURE:
		return World.make_furniture(prop_shape, o)
	if str(o.get("mat", "")) != "" and prop_shape in ["box", "cylinder"] and World.ready():
		return World.make_solid(o)
	if prop_shape in ["hidden", "path"]:             # стежка намальована на самій землі
		return Node3D.new()
	if prop_shape in ["tree", "pine", "rock", "bush", "character", "animal", "kolobok"]:
		return _prop(prop_shape, o)
	var size := _size(o)
	var mesh: PrimitiveMesh
	match str(o.get("shape", "box")):
		"sphere":
			var sm := SphereMesh.new()
			sm.radius = size.x * 0.5
			sm.height = size.y
			mesh = sm
		"cylinder":
			var cm := CylinderMesh.new()
			cm.top_radius = size.x * 0.5
			cm.bottom_radius = size.x * 0.5
			cm.height = size.y
			mesh = cm
		"capsule":
			var km := CapsuleMesh.new()
			km.radius = size.x * 0.5
			km.height = max(size.y, size.x)
			mesh = km
		_:
			var bm := BoxMesh.new()
			bm.size = size
			mesh = bm
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color.from_string(str(o.get("color", "#9aa0aa")), Color(0.6, 0.62, 0.66))
	mat.roughness = 0.85
	# картинка поверх фігури, повторюється кожні 2 м (без розтягування)
	_apply_tex(mat, str(o.get("texture", "")), 0.5)
	mi.material_override = mat
	return mi


var _textures := {}


func _apply_floor(path: String) -> void:
	## Текстура великої підлоги рівня (плитка кухні, трава, пісок…); без неї — звичайний колір.
	if not floor_mesh:
		return
	var m := floor_mesh.material_override as StandardMaterial3D
	if not m:
		return
	if not _apply_tex(m, path, 0.25):
		m.albedo_texture = null
		m.normal_enabled = false
		m.albedo_color = Color(0.34, 0.52, 0.26)
		m.uv1_triplanar = false
		m.uv1_world_triplanar = false


func _apply_tex(m: StandardMaterial3D, path: String, scale: float) -> bool:
	## Текстура з бібліотеки гри: колір без підфарбовування, чітка під кутом (анізотропна фільтрація),
	## з рельєфом (карта нормалей), повторюється по світу, а не розтягується. scale 0.25 — плитка 4 м.
	var tex := _texture(path)
	if not tex:
		return false
	m.albedo_texture = tex
	m.albedo_color = Color.WHITE
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_scale = Vector3(scale, scale, scale)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	var nrm := _texture(path.get_basename() + "_normal." + path.get_extension())
	m.normal_enabled = nrm != null
	if nrm:
		m.normal_texture = nrm
		m.normal_scale = 0.9
	return true


func _texture(path: String) -> Texture2D:
	if not path.begins_with("res://") or not FileAccess.file_exists(path):
		return null
	if _textures.has(path):
		return _textures[path]
	var img := Image.new()
	var bytes := FileAccess.get_file_as_bytes(path)
	var err := ERR_FILE_UNRECOGNIZED
	match path.get_extension().to_lower():
		"png":
			err = img.load_png_from_buffer(bytes)
		"jpg", "jpeg":
			err = img.load_jpg_from_buffer(bytes)
		"webp":
			err = img.load_webp_from_buffer(bytes)
	if err != OK:
		return null
	img.generate_mipmaps()
	var tex := ImageTexture.create_from_image(img)
	_textures[path] = tex
	return tex


func _size(o: Dictionary) -> Vector3:
	var s = o.get("size", [1, 1, 1])
	return Vector3(float(s[0]), float(s[1]), float(s[2]))


func _pos(o: Dictionary) -> Vector3:
	var p = o.get("position", [0, 0, 0])
	return Vector3(float(p[0]), float(p[1]), float(p[2]))


func _on_feet(o: Dictionary, pos: Vector3) -> Vector3:
	## Персонаж із висотою центру «0» стояв по пояс у підлозі: ставимо ногами на землю (у воді — як задано).
	var half := _size(o).y * 0.5
	if water_depth == 0 and not bool(o.get("afloat", false)) and pos.y > -0.3 and pos.y < half - 0.15:
		pos.y = half
	return pos


func _collision_for(o: Dictionary) -> CollisionShape3D:
	var col := CollisionShape3D.new()
	var size := _size(o)
	match str(o.get("shape", "box")):
		"sphere":
			var s := SphereShape3D.new()
			s.radius = size.x * 0.5
			col.shape = s
		"cylinder":
			var c := CylinderShape3D.new()
			c.radius = size.x * 0.5
			c.height = size.y
			col.shape = c
		"capsule":
			var k := CapsuleShape3D.new()
			k.radius = size.x * 0.5
			k.height = max(size.y, size.x)
			col.shape = k
		"character":
			var ch := CapsuleShape3D.new()
			ch.radius = clampf(size.y * 0.19, 0.1, 1.0)
			ch.height = maxf(size.y, ch.radius * 2.0)
			col.shape = ch
		"tree", "pine":
			var tr := CylinderShape3D.new()
			tr.radius = maxf(size.x * 0.12, 0.1)
			tr.height = size.y
			col.shape = tr
		"hidden", "path":                              # коробки, які вже є частиною хати, землі чи криниці
			return col
		"sculpt":
			if bool(o.get("walk", false)):               # міст, причал, палуба — ходимо по самій формі
				var probe := Props.sculpted(str(o.get("file", "")), size.y, -size.y * 0.5)
				if probe:
					var faces := PackedVector3Array()
					for mi in probe.find_children("*", "MeshInstance3D", true, false):
						for v in (mi as MeshInstance3D).mesh.get_faces():
							faces.append(Props._to_root(mi) * v)
					probe.free()
					var tri := ConcavePolygonShape3D.new()
					tri.backface_collision = true
					tri.set_faces(faces)
					col.shape = tri
					return col
			var sb := BoxShape3D.new()
			sb.size = Vector3(size.x * 0.86, size.y, size.z * 0.86)
			col.shape = sb
		"fence":
			var fb := BoxShape3D.new()
			fb.size = Vector3(maxf(size.x, 0.25), size.y, maxf(size.z, 0.25))
			col.shape = fb
		"rock", "bush":
			var rb := BoxShape3D.new()
			rb.size = size * 0.85
			col.shape = rb
		_:
			var b := BoxShape3D.new()
			b.size = size
			col.shape = b
	return col


func _build_level() -> bool:
	if not FileAccess.file_exists(LEVEL_PATH):
		_report("немає файла рівня " + LEVEL_PATH)
		return false
	var data = JSON.parse_string(FileAccess.get_file_as_string(LEVEL_PATH))
	if typeof(data) != TYPE_DICTIONARY:
		_report("файл рівня пошкоджено")
		return false
	level_doc = data
	title = str(data.get("title", ""))
	levels = []
	var raw_levels = data.get("levels", [])
	if typeof(raw_levels) == TYPE_ARRAY:
		for l in raw_levels:
			if typeof(l) == TYPE_DICTIONARY and typeof(l.get("objects", null)) == TYPE_ARRAY:
				levels.append(l)
	if levels.is_empty():
		levels.append({"title": "", "objects": data.get("objects", [])})
	level_index = clampi(level_index, 0, levels.size() - 1)
	var lv: Dictionary = levels[level_index]
	level_title = str(_L(lv, "title"))
	quest = str(_L(lv, "quest"))
	quest_steps = []
	for st in lv.get("quest_steps", []):
		if typeof(st) == TYPE_DICTIONARY and str(st.get("text", "")) != "":
			quest_steps.append(st)
	quest_step = 0
	_directed = Director.plan(lv)        # режисер доповнює рівень за змістом сцен
	for k in ["sky", "weather", "music"]:
		if _directed.has(k):
			lv[k] = _directed[k]
	day_cycle = clampf(float(lv.get("day_cycle", 0)), 0.0, 3600.0)
	if day_cycle > 0.0 and lv.get("day_cycle", 0) is bool:
		day_cycle = 240.0
	_weather_kind = str(lv.get("weather", ""))
	var own_sky := World.ready() and World.mood(env, sky_mat, sun, lv)     # космос, печера, дно моря мають своє небо
	if not own_sky:
		var sky_kind := str(lv.get("sky", "day"))
		if World.ready() and not World.fx_of(lv.get("look", {})).is_empty() and str(World.fx_of(lv["look"]).get("light", "day")) != "day":
			sky_kind = "day"                       # пору дня вибрала палітра — панорама з бібліотеки їй заважала б
		_apply_sky(sky_kind)
	if World.ready():
		World.palette(env, sky_mat, sun, lv, not _weak_gpu() and int(settings.get("quality", 2)) >= 2, day_cycle <= 0.0)
		if air_fx:
			air_fx.queue_free()
		air_fx = World.air(lv.get("look", {}), _weak_gpu())
		if air_fx:
			add_child(air_fx)
	var farea = lv.get("floor_area", null)
	if typeof(farea) == TYPE_ARRAY and farea.size() == 4 and str(lv.get("ground", "")) != "" and not World.ready():
		_apply_floor(str(lv.get("ground", "")))      # хата без даху: довкола двір, підлога — лише в стінах
		var pmat := StandardMaterial3D.new()
		pmat.roughness = 0.9
		if _apply_tex(pmat, str(lv.get("floor", "")), 0.5):
			add_child(Dress.floor_patch(farea, pmat))
	else:
		farea = null
		_apply_floor(str(lv.get("floor", "")))
	var objects := []
	for o in lv.get("objects", []):
		if typeof(o) == TYPE_DICTIONARY:
			objects.append(o)
	# опорні точки гри: біля них і на шляху героя до цілі рельєф лишається рівним
	var anchors := []
	var start := Vector3(0, 0, 2)
	var targets := []
	for o in objects:
		var r := str(o.get("role", "obstacle"))
		if r in ["terrain", "water", "decor"]:
			continue
		anchors.append(_pos(o))
		if r == "player":
			start = _pos(o)
		elif r == "goal":
			targets.append(_pos(o))
	var paths := []
	for t in targets:
		paths.append([start, t])
	_world = {}
	if World.ready():                              # світ до обрію: земля, гаї, село (а в хаті — ще й підлога)
		_world = World.build(lv, objects, mini(int(settings.get("quality", 2)), 1 if _weak_gpu() else 2), null)
		add_child(_world["node"])
		if floor_mesh:
			floor_mesh.visible = false
	var walls_built := []
	extras = Extras.new()
	add_child(extras)
	extras.setup(self, lv)
	for o in objects:
		var role := str(o.get("role", "obstacle"))
		var pos := _pos(o)
		if not _world.is_empty() and not bool(o.get("afloat", false)) and role in ["decor", "obstacle", "critter"] and pos.y - _size(o).y * 0.5 < 0.4:
			pos.y += World.height(_world["plan"], pos.x, pos.z)         # дерево на пагорбі стоїть на пагорбі
		var node: Node3D = null
		if extras.movable(o):
			extras.make_thing(o, pos)
			continue
		match role:
			"ride":
				node = extras.make_ride(o, pos)
			"terrain" when not _world.is_empty():
				pass                                  # рельєф уже є частиною світу
			"terrain":
				node = _make_terrain(o, anchors, paths)
				var tpath := str(o.get("texture", ""))
				if _texture(tpath):              # трава/камінь з бібліотеки поверх рельєфу
					for mi in node.find_children("*", "MeshInstance3D", true, false):
						var tm: StandardMaterial3D = (mi as MeshInstance3D).material_override
						if tm:
							# без цього колір рельєфу (зелений) фарбував текстуру — і її не було видно
							tm.vertex_color_use_as_albedo = false
							_apply_tex(tm, tpath, 0.25)
				add_child(node)
				if floor_mesh:
					floor_mesh.visible = false
			"water":
				node = _make_water(o)
				add_child(node)
			"player":
				var pvis := _character_visual(o, true)
				player = CharacterBody3D.new()
				player.name = "Player"
				var pcol := CollisionShape3D.new()
				var cap := CapsuleShape3D.new()
				cap.radius = 0.3
				cap.height = 1.6
				pcol.shape = cap
				player.add_child(pcol)
				player.add_child(pvis)
				add_child(player)
				player.position = pos
				spawn_point = pos
				node = player
				_register_rig(pvis, player, "player")
				player_eye = clampf(_size(o).y * 0.9, 0.3, 2.0)
				player_vis = pvis
			"enemy", "boss":
				var is_boss := role == "boss"
				if is_boss and not o.has("behavior"):
					o = o.duplicate()
					o["behavior"] = "chase"
				var evis := _character_visual(o, false)
				var area := Area3D.new()
				area.add_child(evis)
				area.add_child(_collision_for(o))
				add_child(area)
				pos = _on_feet(o, pos)
				area.position = pos
				var pv = o.get("patrol", [2, 0, 0])
				var b := pos + Vector3(float(pv[0]), float(pv[1]), float(pv[2]))
				var alert := Label3D.new()             # «!» — ворог помітив героя
				alert.text = "!"
				alert.modulate = Color(1, 0.3, 0.2)
				alert.font_size = 96
				alert.outline_size = 12
				alert.billboard = BaseMaterial3D.BILLBOARD_ENABLED
				alert.position = Vector3(0, _size(o).y * 0.5 + 0.6, 0)
				alert.visible = false
				area.add_child(alert)
				enemies.append({"node": area, "a": pos, "b": b, "t": randf(), "speed": float(o.get("speed", 0.35)),
					"chase": str(o.get("behavior", "patrol")) == "chase", "sight": clampf(float(o.get("sight", 6.0)), 1.0, 30.0),
					"mode": "patrol", "lost": 0.0, "alert": alert, "home": pos, "boss": is_boss,
					"hp": _fair_hp(o, is_boss), "max_hp": _fair_hp(o, is_boss), "act": "", "act_t": 1.5, "broken": 0,
					"name": str(o.get("name", "Бос" if is_boss else "Ворог"))})
				node = area
				_register_rig(evis, area, "enemy")
			"npc":
				var no: Dictionary = o.duplicate()
				if not (o.has("asset") or str(o.get("shape", "")) in ["animal", "kolobok", "sculpt"]):
					no["shape"] = "character"
				no["color"] = str(o.get("color", "#3f7fd9"))
				var nvis := _character_visual(no, false)
				var nb := StaticBody3D.new()
				nb.add_child(nvis)
				nb.add_child(_collision_for(no))
				add_child(nb)
				nb.position = _on_feet(o, pos)
				var who := str(o.get("name", "Персонаж"))
				var tag := Label3D.new()             # ім'я над головою
				tag.text = who
				tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
				tag.position = Vector3(0, _size(o).y * 0.5 + 0.45, 0)
				tag.font_size = 48
				tag.outline_size = 10
				nb.add_child(tag)
				var lines = _L(o, "dialog")
				if typeof(lines) == TYPE_STRING:
					lines = [lines]
				var voices = _L(o, "dialog_voice")
				var nalert := Label3D.new()           # «!» — ворожий персонаж реагує на героя
				nalert.text = "!"
				nalert.billboard = BaseMaterial3D.BILLBOARD_ENABLED
				nalert.modulate = Color(1.0, 0.2, 0.15)
				nalert.font_size = 80
				nalert.outline_size = 12
				nalert.position = Vector3(0, _size(o).y * 0.5 + 0.95, 0)
				nalert.visible = false
				nb.add_child(nalert)
				npcs.append({"node": nb, "name": who, "lines": lines,
						"voices": voices if typeof(voices) == TYPE_ARRAY else [],
						"menace": bool(o.get("menace", false)), "home": nb.position, "alert": nalert})
				node = nb
				_register_rig(nvis, nb, "npc")
			"item":
				var it := Area3D.new()
				var io: Dictionary = o.duplicate()
				io["color"] = str(o.get("color", "#ffcc33"))
				it.add_child(_mesh_for(io))
				it.add_child(_collision_for(o))
				add_child(it)
				it.position = pos
				var iname := str(o.get("item", o.get("id", "предмет")))
				items.append({"node": it, "item": iname})
				it.body_entered.connect(_on_item.bind(it, iname))
				node = it
			"checkpoint":
				var cp := Area3D.new()
				var pole := CylinderMesh.new()
				pole.top_radius = 0.05
				pole.bottom_radius = 0.05
				pole.height = 1.8
				cp.add_child(_part(pole, Color(0.45, 0.31, 0.19), Vector3(1.15, 0.9, 0)))
				for fl in [[0.62, 0.0, Color(0.96, 0.94, 0.88)], [0.045, -0.24, Color(0.80, 0.14, 0.14)], [0.03, -0.17, Color(0.80, 0.14, 0.14)], [0.03, 0.22, Color(0.80, 0.14, 0.14)]]:
					var flag := BoxMesh.new()              # рушник на жердині: збереження
					flag.size = Vector3(0.26, float(fl[0]), 0.035 if float(fl[0]) > 0.1 else 0.045)
					cp.add_child(_part(flag, fl[2], Vector3(1.33, 1.42 + float(fl[1]), 0)))
				var cps := CollisionShape3D.new()
				var cpb := BoxShape3D.new()
				cpb.size = Vector3(2.0, 2.0, 2.0)
				cps.shape = cpb
				cps.position = Vector3(0, 1, 0)
				cp.add_child(cps)
				add_child(cp)
				cp.position = Vector3(pos.x, maxf(pos.y - 0.9, 0.0), pos.z)
				cp.body_entered.connect(_on_checkpoint.bind(cp))
				node = cp
			"goal":
				var g := Area3D.new()
				g.add_child(_mesh_for(o))
				g.add_child(_collision_for(o))
				add_child(g)
				g.position = pos
				g.set_meta("requires", str(o.get("requires", "")))
				goal_count += 1
				goals.append(g)
				g.body_entered.connect(_on_goal.bind(g))
				node = g
			"pickup":
				var c := Area3D.new()
				c.add_child(_mesh_for(o))
				c.add_child(_collision_for(o))
				add_child(c)
				c.position = pos
				coins_total += 1
				c.body_entered.connect(_on_coin.bind(c))
				node = c
			"hazard":
				var h := Area3D.new()
				h.add_child(_mesh_for(o))
				h.add_child(_collision_for(o))
				add_child(h)
				h.position = pos
				h.body_entered.connect(_on_hazard.bind(h))
				node = h
			"critter":                       # тварина-мешканець: сама блукає довкола, нікому не шкодить
				var co: Dictionary = o.duplicate()
				if not str(co.get("shape", "")) in ["animal", "sculpt"] and not co.has("asset"):
					co["shape"] = "animal"
				var holder := Node3D.new()
				var cvis := _character_visual(co, false)
				holder.add_child(cvis)
				add_child(holder)
				holder.position = pos
				critters.append({"node": holder, "o": co, "home": pos, "target": pos, "wait": randf_range(0.5, 2.0),
					"speed": clampf(float(o.get("speed", 1.2)), 0.2, 6.0), "radius": clampf(float(o.get("radius", 4.0)), 1.0, 30.0)})
				_register_rig(cvis, holder, "critter")
				node = holder
			"decor":
				var visual := _mesh_for(o)
				add_child(visual)
				visual.position = pos
				node = visual
				_register_rig(visual, visual, "decor")
				var dsz := _size(o)
				if (dsz.x > 1.5 and dsz.z > 1.0) or (dsz.x > 1.0 and dsz.z > 1.5) or (dsz.y > 1.5 and maxf(dsz.x, dsz.z) > 1.5):
					# велика декорація (стріха, навіс) не заважає ходити, але камера її «бачить» і не ховається за нею
					var cam_body := StaticBody3D.new()
					cam_body.collision_layer = CAMERA_ONLY_LAYER
					cam_body.collision_mask = 0
					cam_body.add_child(_collision_for(o))
					visual.add_child(cam_body)
			_:
				var body := StaticBody3D.new()
				body.add_child(_mesh_for(o))
				body.add_child(_collision_for(o))
				add_child(body)
				body.position = pos
				node = body
				if str(o.get("requires", "")) != "":   # брама/двері: відчиняються, якщо є потрібний предмет
					var near := Area3D.new()
					var ns := CollisionShape3D.new()
					var nbx := BoxShape3D.new()
					nbx.size = _size(o) + Vector3(1.6, 0.6, 1.6)
					ns.shape = nbx
					near.add_child(ns)
					body.add_child(near)
					var need := str(o["requires"])
					gates.append({"body": body, "requires": need})
					near.body_entered.connect(_on_gate.bind(body, need))
		if node and str(o.get("shape", "")) in ["tree", "pine", "bush"]:
			var sv: Node3D = node
			if node is CollisionObject3D:
				for ch in node.get_children():
					if ch is Node3D and not ch is CollisionShape3D:
						sv = ch
						break
			var amp: float = {"tree": 0.022, "pine": 0.012, "bush": 0.035}[str(o["shape"])]
			swayers.append({"n": sv, "p": randf() * TAU, "a": amp})
		if node and o.has("script"):
			_attach_script(node, str(o["script"]))
		if node and str(o.get("label", "")) != "":     # підпис над об'єктом (пробний кадр світу)
			var lb := Label3D.new()
			lb.text = str(o["label"])
			lb.billboard = BaseMaterial3D.BILLBOARD_ENABLED
			lb.position = Vector3(0, _size(o).y * 0.5 + 0.5, 0)
			lb.font_size = 72
			lb.outline_size = 14
			lb.modulate = Color(str(o.get("label_color", "#ffffff")))
			node.add_child(lb)
		if node and (House.is_wall(o) or House.is_ceiling(o)):
			walls_built.append([node, o])
	house = House.build(House.rect_of(lv.get("room", lv.get("floor_area", null))), objects, start, House.style_of(lv))
	if not house.is_empty():
		add_child(house["node"])
		var hr: Rect2 = house["rect"]
		for w in walls_built:            # низькі стіни по краю замінює справжня стіна
			if House.is_ceiling(w[1]):    # своя стеля приміщення вже є, друга лише закриває вид згори
				(w[0] as Node3D).queue_free()
				continue
			var wp: Vector3 = (w[0] as Node3D).position
			if minf(minf(wp.x - hr.position.x, hr.end.x - wp.x), minf(wp.z - hr.position.y, hr.end.y - wp.z)) < 0.6:
				(w[0] as Node3D).queue_free()
	extras.build_grid(objects)
	extras.events.bind()
	_first_words()
	for n in npcs:
		extras.voice_for(n["node"], {"name": n["name"]})
	for c in critters:
		extras.voice_for(c["node"], c.get("o", {}))
	_dress_level(lv, objects, farea)
	var cp_key := "hv_cp_%d" % level_index
	if player and Engine.has_meta(cp_key) and not autotest:     # «Спробувати знову» — з контрольної точки
		var cpv = Engine.get_meta(cp_key)
		player.position = Vector3(float(cpv[0]), float(cpv[1]) + 1.0, float(cpv[2]))
	_setup_weather(_weather_kind)
	if _directed.has("air") and air_fx == null and not _weak_gpu():
		air_fx = Director.air(str(_directed["air"]))
		add_child(air_fx)
	if day_cycle > 0.0:
		_day_t = 0.3
		_apply_daylight()
	max_hearts = clampi(int(level_doc.get("hearts", 3)), 1, 10)
	hearts = max_hearts
	_restore_save()
	if player == null:
		_report("немає героя (role: player)")
	if goal_count == 0:
		_report("немає цілі (role: goal)")
	cam = Camera3D.new()
	cam.fov = 60
	add_child(cam)
	cam.make_current()
	if _weak_gpu() and not Engine.has_meta("hv_light"):    # планшет чи ноутбук без окремої відеокарти — одразу легший режим
		Engine.set_meta("hv_light", 2)
	if get_node_or_null("Late") == null:
		var late := Late.new()
		late.name = "Late"
		late.game = self
		late.process_priority = 1000
		add_child(late)
	if int(Engine.get_meta("hv_light", 0)) > 0:       # наступні рівні — одразу з полегшеною картинкою
		_lighten.call_deferred(int(Engine.get_meta("hv_light", 0)))
	if player:
		_open_view()
		_update_camera(1.0)
	return player != null and goal_count > 0


func _open_view() -> void:
	## Герой починає спиною до стіни (на призьбі, біля хати) — повертаємо камеру туди, звідки його видно.
	if autotest or cam_mode != "third" or not is_inside_tree():
		return
	await get_tree().physics_frame
	await get_tree().physics_frame
	if not is_instance_valid(player) or cam_yaw != 0.0:
		return
	var space := get_world_3d().direct_space_state
	var t := player.global_position + Vector3(0, 0.5, 0)
	for a in [0.0, 0.6, -0.6, 1.1, -1.1, 1.57, -1.57, 2.2, -2.2]:
		if not _cam_blocked(space, t, t + Basis(Vector3.UP, a) * Vector3(0, 1.6, 5.0)):
			cam_yaw = a
			if player_vis:
				player_vis.rotation.y = 0.0
			break
	_update_camera(1.0)


var extras = null                      # кіно, польоти, обхід, фізика, звуки (extras.gd)
var _directed := {}                    # що додав режисер (director.gd)
var house := {}                        # хата довкола дії в приміщенні (house.gd)
var _world := {}                       # світ довкола рівня (world.gd): {"node", "plan"}; порожньо — дія в хаті


func _face_of(o: Dictionary) -> Vector3:
	## Куди дивляться двері хати: до найближчої стежки, а як її нема — до героя.
	if _world.is_empty():
		return _pos(o) + Vector3(0, 0, -1)
	var p := _pos(o)
	var roads: Array = (_world["plan"]["paths"] as Array).filter(func(q): return float(q[2]) > 0.56)
	var c := World.closest(Vector2(p.x, p.z), roads)
	return Vector3(c.x, 0, c.y)


func _dress_level(lv: Dictionary, objects: Array, farea) -> void:
	## Трава, квіти, камінці навколо й обрій із дерев і пагорбів (лише на рівній землі, не на рельєфі).
	var kind := str(lv.get("scatter", ""))
	var zones_raw = lv.get("zones", [])
	var has_zones := typeof(zones_raw) == TYPE_ARRAY and not (zones_raw as Array).is_empty()
	if not _world.is_empty() or not floor_mesh or not floor_mesh.visible:
		return
	var bounds := Rect2()
	var first := true
	var blocked := []
	for o in objects:
		var p := _pos(o)
		var pt := Vector2(p.x, p.z)
		if first:
			bounds = Rect2(pt, Vector2.ZERO)
			first = false
		else:
			bounds = bounds.expand(pt)
		var role := str(o.get("role", "obstacle"))
		if role in ["obstacle", "decor", "ground", "goal", "npc", "hazard", "checkpoint"] or o.has("asset"):
			var sz := _size(o)
			blocked.append(Rect2(pt - Vector2(sz.x, sz.z) * 0.5, Vector2(sz.x, sz.z)).grow(0.25))
	if first:
		return
	if typeof(farea) == TYPE_ARRAY:
		blocked.append(Rect2(Vector2(float(farea[0]), float(farea[1])),
				Vector2(float(farea[2]) - float(farea[0]), float(farea[3]) - float(farea[1]))).grow(0.3))
	var q := int(settings.get("quality", 1))
	var seed := 1000 + level_index * 31
	var base_kind := kind if kind != "" else "clearing"
	# розсип по ВСІЙ видимій землі (а не лише смугою навколо об'єктів) — щоб не було порожніх країв
	var ground := bounds.grow(8.0)
	if floor_mesh.mesh is PlaneMesh:
		var fs: Vector2 = (floor_mesh.mesh as PlaneMesh).size
		ground = Rect2(floor_mesh.position.x - fs.x * 0.5, floor_mesh.position.z - fs.y * 0.5, fs.x, fs.y)
	_tint_floor(base_kind)               # земля — під колір трави свого середовища
	add_child(Dress.scatter(base_kind, ground, blocked, q, seed))
	if has_zones:                        # дерева й кущі вздовж шляху — для різноманіття
		var zi := 0
		for z in (zones_raw as Array):
			if typeof(z) != TYPE_DICTIONARY:
				zi += 1
				continue
			var cc = z.get("c", [0, 0])
			var ctr := Vector2.ZERO
			if typeof(cc) == TYPE_ARRAY and (cc as Array).size() >= 2:
				ctr = Vector2(float(cc[0]), float(cc[1]))
			var rr := float(z.get("r", 10.0))
			var env := str(z.get("env", "clearing"))
			add_child(Dress.zone_trees(env, ctr, rr, blocked, q, seed + zi * 17))
			zi += 1
	else:
		add_child(Dress.zone_trees(base_kind, ground.get_center(), minf(ground.size.x, ground.size.y) * 0.5,
				blocked, q, seed))
	add_child(Dress.horizon(base_kind, ground, q, seed))


func _tint_floor(kind: String) -> void:
	## Підлога (земля) набуває кольору трави свого середовища — щоб не була сірим «папером». Текстуру не чіпаємо.
	if not floor_mesh:
		return
	var m := floor_mesh.material_override as StandardMaterial3D
	if not m or m.albedo_texture != null:
		return
	m.albedo_color = (Dress._palette(kind).get("grass", Color(0.36, 0.6, 0.26)) as Color).darkened(0.12)


func _start_level() -> int:
	if Engine.has_meta("hv_level"):
		return int(Engine.get_meta("hv_level"))
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--haviton-level="):
			return maxi(int(a.get_slice("=", 1)) - 1, 0)
	if autotest:
		return maxi(_test_from - 1, 0)
	if save_data.has("level"):            # збережена гра — з того рівня, де гравець зупинився
		return maxi(int(save_data.get("level", 0)), 0)
	return maxi(unlocked - 1, 0)          # гра продовжується з останнього відкритого рівня


# ------------------------------------------------------------------ розділи (гра будується розділами, як книжка)
func _chapter_of(i: int) -> int:
	if i < 0 or i >= levels.size():
		return 1
	return int(levels[i].get("chapter", 1))


func _chapter_count() -> int:
	var seen := {}
	for l in levels:
		seen[int(l.get("chapter", 1))] = true
	return seen.size()


func _chapter_title(n: int) -> String:
	var ch = level_doc.get("chapters", [])
	if typeof(ch) == TYPE_ARRAY and n - 1 < ch.size() and typeof(ch[n - 1]) == TYPE_DICTIONARY:
		return str(_L(ch[n - 1], "title"))
	for l in levels:
		if int(l.get("chapter", 1)) == n:
			return str(_L(l, "chapter_title"))
	return ""


func _chapter_intro(n: int) -> String:
	var ch = level_doc.get("chapters", [])
	if typeof(ch) == TYPE_ARRAY and n - 1 < ch.size() and typeof(ch[n - 1]) == TYPE_DICTIONARY:
		return str(_L(ch[n - 1], "intro"))
	return ""


func _chapter_slides(n: int) -> Array:
	## Кадри сценки перед розділом: «cutscene» першого рівня розділу (агент пише 2–4 короткі кадри історії).
	for l in levels:
		if int(l.get("chapter", 1)) == n:
			var cs = _L(l, "cutscene")
			if typeof(cs) == TYPE_STRING and str(cs) != "":
				return [str(cs)]
			if typeof(cs) == TYPE_ARRAY:
				return cs.filter(func(x): return str(x).strip_edges() != "")
			return []
	return []


func _chapter_voices(n: int) -> Array:
	for l in levels:
		if int(l.get("chapter", 1)) == n:
			var v = _L(l, "cutscene_voice")
			return v if typeof(v) == TYPE_ARRAY else []
	return []


func _chapter_outro(i: int) -> String:
	## Чим скінчився розділ — показуємо на екрані перемоги останнього рівня розділу.
	if i < 0 or i >= levels.size():
		return ""
	var last := i + 1 >= levels.size() or _chapter_of(i + 1) != _chapter_of(i)
	return str(_L(levels[i], "outro")) if last else ""


func _needs_chapter_screen() -> bool:
	# перший рівень розділу, який гравець ще не бачив у цьому запуску — спершу екран розділу з сюжетом
	if autotest or (_chapter_count() < 2 and _chapter_slides(_chapter_of(level_index)).is_empty()):
		return false
	var n := _chapter_of(level_index)
	var first := level_index == 0 or _chapter_of(level_index - 1) != n
	return first and not Engine.has_meta("hv_ch_seen_%d" % n)


func _go_level(i: int, start_play: bool) -> void:
	Engine.remove_meta("hv_cp_%d" % clampi(i, 0, maxi(levels.size() - 1, 0)))
	Engine.set_meta("hv_level", clampi(i, 0, maxi(levels.size() - 1, 0)))
	if start_play:
		Engine.set_meta("hv_skip_menu", true)
	get_tree().reload_current_scene()


func _show_level_banner() -> void:
	if banner == null or (levels.size() <= 1 and level_title == ""):
		return
	var head := "Рівень %d" % (level_index + 1)
	if _chapter_count() > 1:
		head = "Розділ %d · %s" % [_chapter_of(level_index), head]
	banner.text = T(head) + (" · " + level_title if level_title != "" else "")
	_banner_token += 1
	var tok := _banner_token
	get_tree().create_timer(2.5).timeout.connect(func():
		if tok == _banner_token and banner:
			banner.text = "")


func _apply_sky(kind: String) -> void:
	if env == null:
		return
	if World.ready() and kind.begins_with("res://") and not "puresky" in kind.to_lower() and not "pure_sky" in kind.to_lower():
		var low := kind.to_lower()               # на панорамах міст і парків видно чужі будинки — беремо своє небо
		kind = "night" if "night" in low or "moon" in low else ("evening" if "sunset" in low or "dusk" in low or "evening" in low else "day")
	if kind.begins_with("res://"):        # небо з бібліотеки (HDRI-панорама)
		if FileAccess.file_exists(kind):
			var img := Image.load_from_file(kind)
			if img and not img.is_empty():
				var pano := PanoramaSkyMaterial.new()
				pano.panorama = ImageTexture.create_from_image(img)
				sky_res.sky_material = pano
				env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
				return
		push_warning("Haviton: небо не завантажилося, лишаю звичайне: " + kind)
		return
	match kind:
		"evening", "sunset":
			sky_mat.sky_top_color = Color(0.32, 0.30, 0.55)
			sky_mat.sky_horizon_color = Color(0.98, 0.62, 0.42)
			sky_mat.ground_horizon_color = Color(0.62, 0.46, 0.40)
			sun.light_color = Color(1.0, 0.72, 0.5)
			sun.light_energy = 0.9
			sun.rotation_degrees = Vector3(-20, -60, 0)
			env.ambient_light_color = Color(0.72, 0.6, 0.58)
			env.fog_light_color = Color(0.82, 0.62, 0.55)
		"night":
			sky_mat.sky_top_color = Color(0.02, 0.03, 0.09)
			sky_mat.sky_horizon_color = Color(0.10, 0.13, 0.25)
			sky_mat.ground_horizon_color = Color(0.08, 0.09, 0.15)
			sky_mat.ground_bottom_color = Color(0.02, 0.02, 0.04)
			sun.light_color = Color(0.6, 0.7, 1.0)
			sun.light_energy = 0.35
			env.ambient_light_color = Color(0.35, 0.4, 0.6)
			env.ambient_light_energy = 0.45
			env.fog_light_color = Color(0.08, 0.1, 0.18)
		"fog":
			env.fog_enabled = true
			env.fog_light_color = Color(0.75, 0.78, 0.82)
			env.fog_density = 0.035


# ------------------------------------------------------------------ живі персонажі




func _part(mesh: Mesh, color: Color, pos: Vector3) -> MeshInstance3D:
	return Props.part(mesh, color, pos)


func _make_humanoid(h: float, color: Color) -> Node3D:
	return Props.make_humanoid(h, color)


func _prop(shape: String, o: Dictionary) -> Node3D:
	return Props.make_prop(shape, o)


func _make_terrain(o: Dictionary, anchors: Array, paths: Array) -> Node3D:
	var a2 := []
	for a in anchors:
		a2.append(Vector2(a.x, a.z))
	var p2 := []
	for seg in paths:
		p2.append([Vector2(seg[0].x, seg[0].z), Vector2(seg[1].x, seg[1].z)])
	return Props.make_terrain(o, a2, p2)


func _character_visual(o: Dictionary, is_player: bool) -> Node3D:
	var shape := str(o.get("shape", "capsule"))
	if shape == "kolobok" or (Props.is_kolobok(o) and not o.has("asset")):
		var kd := clampf(maxf(_size(o).x, _size(o).y), 0.35, 1.6)
		if is_player:
			kd = maxf(kd, 0.62)                 # головного героя має бути добре видно
		var kn := Props.make_kolobok(kd, Color.from_string(str(o.get("color", "")), Color(0, 0, 0, 0)), -0.8 if is_player else -_size(o).y * 0.5)
		if kn:
			return kn
	if shape == "sculpt":
		var sh := clampf(_size(o).y, 0.3, 1.7) if is_player else _size(o).y
		var sn := Props.sculpted(str(o.get("file", "")), sh, -0.8 if is_player else -_size(o).y * 0.5)
		if sn:
			return sn
	if is_player and o.has("asset"):        # герой-модель: стоїть на дні капсули героя (0.8 м нижче центру)
		var po: Dictionary = o.duplicate()
		po["fit"] = false
		var pm := _mesh_for(po)
		if o.get("fit", false):
			return Props.fit_model(pm, _size(o), -0.8)
		return pm
	if shape == "animal":                   # тварина: герой — на дні капсули, інші — на дні свого розміру
		var acol := Color.from_string(str(o.get("color", "")), Color(0, 0, 0, 0))
		var ah := clampf(_size(o).y, 0.15, 6.0)
		if is_player:
			ah = clampf(_size(o).y if o.has("size") else 0.7, 0.3, 1.6)
		return Props.make_animal(str(o.get("kind", "rabbit")), ah, acol, -0.8 if is_player else -_size(o).y * 0.5)
	if o.has("asset") or not (is_player or shape in ["character", "capsule"]):
		return _mesh_for(o)
	var fallback := Color(0.94, 0.54, 0.17) if is_player else Color(0.9, 0.28, 0.3)
	var col := Color.from_string(str(o.get("color", "")), fallback)
	var h := 1.6 if is_player else clampf(_size(o).y, 0.6, 4.0)
	var feat: Dictionary = o.get("human", {}) if o.get("human") is Dictionary else {}
	return Props.make_humanoid(h, col, Props._SKIN, Color(0, 0, 0, 0), feat)


func _register_rig(visual: Node3D, body: Node3D, kind: String) -> void:
	var ap: AnimationPlayer = null
	var found := visual.find_children("*", "AnimationPlayer", true, false)
	if not found.is_empty():
		ap = found[0] as AnimationPlayer
	if visual.has_meta("humanoid") or ap != null:
		rigs.append({"rig": visual, "body": body, "prev": body.global_position, "kind": kind,
			"anim": ap, "phase": 0.0, "cur": ""})


func _animate_rigs(delta: float) -> void:
	_anim_time += delta
	_swing = maxf(_swing - delta, 0.0)
	for r in rigs:
		if not is_instance_valid(r["body"]) or not is_instance_valid(r["rig"]):
			continue                      # переможений ворог уже прибраний зі сцени
		var body: Node3D = r["body"]
		var rig: Node3D = r["rig"]
		var now := body.global_position
		var prev: Vector3 = r["prev"]
		var move := now - prev
		r["prev"] = now
		move.y = 0.0
		var speed := move.length() / maxf(delta, 0.0001)
		if r["kind"] != "player":                # згладжена швидкість: рух скриптом не збігається з кроком фізики, і лапи сіпались
			var vel: Vector3 = (r.get("vel", Vector3.ZERO) as Vector3).lerp(move / maxf(delta, 0.0001), minf(7.0 * delta, 1.0))
			r["vel"] = vel
			speed = vel.length()
			if rig.has_meta("humanoid") or r["kind"] == "enemy":
				_face_rig(r, rig, vel, speed, delta)
		var air := false
		if body is CharacterBody3D:
			air = not (body as CharacterBody3D).is_on_floor() and water_depth == 0
		if r["anim"] != null:
			_play_clip(r, speed, air)
			continue
		if not rig.has_meta("humanoid"):
			continue
		if rig.has_meta("still"):                # без ніг (корабель, привид, риба): плавно погойдується
			rig.position.y = sin(_anim_time * 1.8 + float(body.get_instance_id() % 7)) * 0.05 if r["kind"] != "decor" else 0.0
			rig.rotation.z = sin(_anim_time * 1.3) * 0.03 * (1.0 + k_of(speed)) if r["kind"] != "decor" else 0.0
			continue
		if rig.has_meta("roll"):                 # Колобок котиться туди, куди їде; зупинився — показує обличчя
			_roll_rig(r, rig, move, speed, air, delta)
			continue
		var k := clampf(speed / 3.5, 0.0, 1.0)
		var ph := float(r["phase"]) + delta * (3.0 + 9.0 * k)
		r["phase"] = ph
		var sw := sin(ph) * 0.8 * k
		var arm_l: Node3D = rig.get_meta("arm_l")
		var arm_r: Node3D = rig.get_meta("arm_r")
		var leg_l: Node3D = rig.get_meta("leg_l")
		var leg_r: Node3D = rig.get_meta("leg_r")
		var torso: Node3D = rig.get_meta("torso")
		var w := minf(12.0 * delta, 1.0)
		if rig.has_meta("animal"):
			if _animate_animal(rig, ph, k, air, w):
				continue
		if air:            # стрибок: ноги підібгані, руки вгору
			leg_l.rotation.x = lerpf(leg_l.rotation.x, 0.7, w)
			leg_r.rotation.x = lerpf(leg_r.rotation.x, -0.3, w)
			arm_l.rotation.z = lerpf(arm_l.rotation.z, -2.4, w)
			arm_r.rotation.z = lerpf(arm_r.rotation.z, 2.4, w)
		else:              # ходьба: ноги й руки навхрест; стоїть — легенько дихає
			leg_l.rotation.x = lerpf(leg_l.rotation.x, sw, w)
			leg_r.rotation.x = lerpf(leg_r.rotation.x, -sw, w)
			arm_l.rotation.x = lerpf(arm_l.rotation.x, -sw * 0.9, w)
			arm_r.rotation.x = lerpf(arm_r.rotation.x, sw * 0.9, w)
			arm_l.rotation.z = lerpf(arm_l.rotation.z, -0.08, w)
			arm_r.rotation.z = lerpf(arm_r.rotation.z, 0.08, w)
		torso.position.y = absf(sin(ph)) * 0.05 * k + sin(_anim_time * 2.2) * 0.012 * (1.0 - k)

	if _swing > 0.0:                      # удар: права рука (передня лапа) змахує вперед
		for r in rigs:
			if r["kind"] == "player" and is_instance_valid(r["rig"]) and r["rig"].has_meta("arm_r"):
				var arm: Node3D = r["rig"].get_meta("arm_r")
				arm.rotation.x = -2.4 * (_swing / 0.25)
	for e in enemies:                     # бос: рука піднімається на замаху й падає з ударом
		if not e["boss"] or not str(e["act"]) in ["wind", "rest"]:
			continue
		for r in rigs:
			if is_same(r["body"], e["node"]) and is_instance_valid(r["rig"]) and r["rig"].has_meta("arm_r"):
				var hand: Node3D = r["rig"].get_meta("arm_r")
				if str(e["act"]) == "wind":
					hand.rotation.x = lerpf(hand.rotation.x, -2.7, minf(9.0 * delta, 1.0))
				elif float(e["act_t"]) > 1.0:
					hand.rotation.x = -0.9


class Late extends Node:
	## Останній у кадрі: після скриптів ШІ ставить персонажів на землю й повертає обличчям, тож вони не миготять.
	var game: Node

	func _process(delta: float) -> void:
		game._ground_rigs(delta)


func _ground_rigs(delta: float) -> void:
	## Хто йде пагорбом — іде по його поверхні: і патруль, і той, кого водить скрипт (він пам'ятає лише свою початкову висоту).
	if _world.is_empty():
		return
	for r in rigs:
		if r["kind"] == "player" or not is_instance_valid(r["body"]) or not is_instance_valid(r["rig"]):
			continue
		var body: Node3D = r["body"]
		var rig: Node3D = r["rig"]
		if not rig.has_meta("humanoid") and r["kind"] == "decor":
			continue
		var p := body.global_position
		var h := World.height(_world["plan"], p.x, p.z)
		if not r.has("add"):
			r["add"] = h if r["kind"] in ["decor", "critter"] and p.y > h else 0.0     # цих на пагорб уже поставлено
			r["base_y"] = p.y - float(r["add"])
		var kept := p.y - float(r["add"])            # висоту ніхто не чіпав…
		var base := kept if absf(kept - float(r["base_y"])) <= absf(p.y - float(r["base_y"])) else p.y      # …або скрипт записав свою
		r["base_y"] = base
		r["add"] = h
		body.global_position.y = base + h
		if r.has("yaw"):
			rig.global_rotation.y = float(r["yaw"])
		if rig.has_meta("animal"):                   # чотирилапі нахиляються за схилом
			var f := -Vector3(sin(rig.global_rotation.y), 0, cos(rig.global_rotation.y)) * 0.6
			var tilt := atan2(World.height(_world["plan"], p.x + f.x, p.z + f.z) - World.height(_world["plan"], p.x - f.x, p.z - f.z), 1.2)
			rig.rotation.x = lerp_angle(rig.rotation.x, clampf(tilt, -0.6, 0.6), minf(6.0 * delta, 1.0))


func _face_rig(r: Dictionary, rig: Node3D, vel: Vector3, speed: float, delta: float) -> void:
	## Хто йде — дивиться туди, куди йде (а не їде боком); хто стоїть — на героя поруч або на стежку.
	if rig.has_meta("still") and r["kind"] == "decor":
		return                                    # корабель чи намет нікуди не дивиться
	var yaw := float(r.get("yaw", rig.global_rotation.y))
	var want := yaw
	if speed > 0.22:
		want = atan2(-vel.x, -vel.z)
	elif r["kind"] in ["npc", "decor"] and player and not _world.is_empty():
		var tp := player.global_position - rig.global_position
		want = atan2(-tp.x, -tp.z) if tp.length() < 9.0 else World.look_yaw(_world["plan"], rig.global_position)
		if not r.has("yaw"):
			yaw = want
	yaw = lerp_angle(yaw, want, minf(5.0 * delta, 1.0))
	r["yaw"] = yaw
	rig.global_rotation.y = yaw


func k_of(speed: float) -> float:
	return clampf(speed / 3.5, 0.0, 1.0) * 2.0


func _roll_rig(r: Dictionary, rig: Node3D, move: Vector3, speed: float, air: bool, delta: float) -> void:
	var rad := float(rig.get_meta("roll"))
	var ball: Node3D = rig.get_meta("torso")
	var base := float(r.get("base", ball.position.y))
	r["base"] = base
	var a := float(r.get("spin", 0.0))
	if speed > 0.25:
		a += move.length() / rad
	else:                                          # докочується обличчям уперед
		a = lerpf(a, roundf(a / TAU) * TAU, minf(9.0 * delta, 1.0))
	r["spin"] = a
	if r["kind"] == "player" and cam_mode != "first":          # стоїть — обертається обличчям до гравця, щоб його було видно
		r["still"] = 0.0 if speed > 0.25 else float(r.get("still", 1.0)) + delta
		var to_cam := cam_yaw + PI - (r["body"] as Node3D).rotation.y
		rig.rotation.y = lerp_angle(rig.rotation.y, to_cam if float(r["still"]) > 0.5 else 0.0, minf((3.0 if float(r["still"]) > 0.5 else 14.0) * delta, 1.0))
	var sq := 1.0 + (0.10 if air else sin(_anim_time * 2.4) * 0.012 + absf(sin(a)) * 0.03 * minf(speed, 1.0))
	var c := Vector3(0, rad, 0)
	ball.transform = Transform3D(Basis(Vector3.RIGHT, -a), Vector3.ZERO)
	ball.position = Vector3(0, base, 0) + c - ball.basis * c
	rig.scale = Vector3(1.0 / sqrt(sq), sq, 1.0 / sqrt(sq))


func _animate_animal(rig: Node3D, ph: float, k: float, air: bool, w: float) -> bool:
	## Хода тварин: чотирилапі — лапи навхрест, стрибуни (заєць, білка, жаба) — стрибками; птахи — як люди.
	var kind := str(rig.get_meta("animal"))
	if Props.ANIMALS.get(kind, {}).get("bird", false):
		return false
	var fl: Node3D = rig.get_meta("arm_l")
	var fr: Node3D = rig.get_meta("arm_r")
	var bl: Node3D = rig.get_meta("leg_l")
	var br: Node3D = rig.get_meta("leg_r")
	var torso: Node3D = rig.get_meta("torso")
	var sw := sin(ph) * 0.7 * k
	if air:
		rig.position.y = 0.0
		for leg in [fl, fr]:
			leg.rotation.x = lerpf(leg.rotation.x, -0.7, w)
		for leg in [bl, br]:
			leg.rotation.x = lerpf(leg.rotation.x, 0.8, w)
	elif str(rig.get_meta("gait")) == "hop":
		var hop := maxf(sin(ph), 0.0) * k
		for leg in [fl, fr]:
			leg.rotation.x = lerpf(leg.rotation.x, -hop * 0.6, w)
		for leg in [bl, br]:
			leg.rotation.x = lerpf(leg.rotation.x, hop * 0.9, w)
		rig.position.y = hop * 0.15            # стрибає вся тварина, а не лише тулуб
		return true
	else:
		rig.position.y = 0.0
		fl.rotation.x = lerpf(fl.rotation.x, sw, w)
		br.rotation.x = lerpf(br.rotation.x, sw, w)
		fr.rotation.x = lerpf(fr.rotation.x, -sw, w)
		bl.rotation.x = lerpf(bl.rotation.x, -sw, w)
	torso.position.y = absf(sin(ph)) * 0.03 * k + sin(_anim_time * 2.2) * 0.008 * (1.0 - k)
	return true


func _play_clip(r: Dictionary, speed: float, air: bool) -> void:
	# модель із бібліотеки зі своїми анімаціями: беремо jump / run / walk / idle за назвою
	var ap: AnimationPlayer = r["anim"]
	var names := ap.get_animation_list()
	var keys := ["jump"] if air else (["run", "walk"] if speed > 0.3 else ["idle"])
	if r["kind"] == "player" and _swing > 0.0:
		keys = ["attack", "punch", "slash", "hit"] + keys
	var want := ""
	for key in keys:
		for n in names:
			if str(key) in str(n).to_lower():
				want = str(n)
				break
		if want != "":
			break
	if want == "" and not names.is_empty():
		want = str(names[0])
	if want != "" and want != str(r["cur"]):
		var anim := ap.get_animation(want)
		if anim and not air:
			anim.loop_mode = Animation.LOOP_LINEAR
		ap.play(want, 0.2)
		r["cur"] = want


# ------------------------------------------------------------------ об'єкти й ландшафт



func _make_water(o: Dictionary) -> Node3D:
	var size := _size(o)
	var area := Area3D.new()
	area.name = "Water"
	area.position = _pos(o)
	var mi := World.water(o) if World.ready() else Props.water_mesh(o)
	area.add_child(mi)
	var depth := clampf(size.y, 0.3, 20.0)
	var col := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(size.x, depth, size.z)
	col.shape = bs
	col.position = Vector3(0, -depth * 0.5, 0)
	area.add_child(col)
	var deep := bool(o.get("deep", false))
	area.body_entered.connect(func(b): _water(b, 1, deep))
	area.body_exited.connect(func(b): _water(b, -1, false))
	return area


func _water(body: Node, step: int, deep: bool) -> void:
	if body != player:
		return
	if deep and step > 0:
		_on_touch(body, "lose", "Герой не вміє плавати!")
		return
	water_depth = maxi(water_depth + step, 0)
	if step > 0:
		play_sound("splash")


# ------------------------------------------------------------------ звук і музика
# Звуки з бібліотеки гри (level.json → sounds / music); чого немає — гра синтезує сама.
func _setup_audio() -> void:
	_bus("SFX")
	_bus("Music")
	var paths = level_doc.get("sounds", {})
	if typeof(paths) != TYPE_DICTIONARY:
		paths = {}
	for n in SFX_NAMES:
		var stream: AudioStream = null
		var path := str(paths.get(n, ""))
		if path != "":
			stream = _load_sound(path)
		if stream != null:
			sound_stats["files"] += 1
		else:
			stream = _synth(n)
			sound_stats["synth"] += 1
		sfx[n] = stream
	for i in 6:
		var pl := AudioStreamPlayer.new()
		pl.bus = "SFX"
		add_child(pl)
		sfx_pool.append(pl)
	voice = AudioStreamPlayer.new()
	voice.bus = "SFX"
	add_child(voice)
	music = AudioStreamPlayer.new()
	music.bus = "Music"
	add_child(music)
	var lv: Dictionary = levels[level_index] if not levels.is_empty() else {}
	var mus := str(lv.get("music", level_doc.get("music", "")))
	var ms: AudioStream = null
	if mus.begins_with("res://"):
		ms = _load_sound(mus)
		if ms != null:
			sound_stats["files"] += 1
	if ms == null:
		ms = _synth_music(_mood(mus), level_index + 1)
		sound_stats["synth"] += 1
	music.stream = ms
	music.finished.connect(func(): music.play())      # музика грає по колу
	music.play()


func play_sound(sound_name: String, pitch: float = 1.0) -> void:
	# можуть викликати й скрипти ШІ: game.play_sound("coin")
	if not sfx.has(sound_name) or sfx_pool.is_empty():
		return
	var pl: AudioStreamPlayer = sfx_pool[0]
	for p in sfx_pool:
		if not p.playing:
			pl = p
			break
	pl.stream = sfx[sound_name]
	pl.pitch_scale = clampf(pitch, 0.5, 2.0)
	pl.play()
	sound_stats["played"] += 1


func _load_sound(path: String) -> AudioStream:
	if not path.begins_with("res://") or not FileAccess.file_exists(path):
		return null
	match path.get_extension().to_lower():
		"mp3":
			var mp := AudioStreamMP3.new()
			mp.data = FileAccess.get_file_as_bytes(path)
			return mp
		"ogg":
			return AudioStreamOggVorbis.load_from_file(path)
		"wav":
			return AudioStreamWAV.load_from_file(path)
	return null


func _mood(text: String) -> String:
	var t := text.to_lower()
	if MOODS.has(t):
		return t
	for pair in [["спок", "calm"], ["весел", "happy"], ["радіс", "happy"], ["напруж", "tense"], ["погон", "tense"],
			["трив", "tense"], ["таєм", "mystery"], ["загад", "mystery"], ["епіч", "epic"], ["геро", "epic"]]:
		if str(pair[0]) in t:
			return str(pair[1])
	return ["calm", "happy", "tense", "mystery", "epic"][level_index % 5]


func _tone(buf: PackedFloat32Array, rate: int, at: float, dur: float, f0: float, f1: float, vol: float,
		wave: int = 0, attack: float = 0.005, decay: float = 1.5) -> PackedFloat32Array:
	# хвилі: 0 синус, 1 квадрат, 2 трикутник, 3 пила, 4 шум
	var start := int(at * rate)
	var n := int(dur * rate)
	var ph := 0.0
	var att := maxf(attack * rate, 1.0)
	for i in n:
		var idx := start + i
		if idx >= buf.size():
			break
		var t := float(i) / float(n)
		ph += lerpf(f0, f1, t) / rate
		var fr := ph - floorf(ph)
		var v := 0.0
		if wave == 0:
			v = sin(ph * TAU)
		elif wave == 1:
			v = 1.0 if fr < 0.5 else -1.0
		elif wave == 2:
			v = 4.0 * absf(fr - 0.5) - 1.0
		elif wave == 3:
			v = 2.0 * fr - 1.0
		else:
			v = randf() * 2.0 - 1.0
		buf[idx] += v * vol * minf(float(i) / att, 1.0) * pow(1.0 - t, decay)
	return buf


func _wav(buf: PackedFloat32Array, rate: int) -> AudioStreamWAV:
	var bytes := PackedByteArray()
	bytes.resize(buf.size() * 2)
	for i in buf.size():
		bytes.encode_s16(i * 2, int(clampf(buf[i], -1.0, 1.0) * 32000.0))
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = rate
	w.stereo = false
	w.data = bytes
	return w


func _synth(sound_name: String) -> AudioStream:
	var key := "hv_sfx_" + sound_name
	if Engine.has_meta(key):
		return Engine.get_meta(key)
	var lengths := {"step": 0.08, "jump": 0.24, "coin": 0.36, "win": 1.1, "lose": 0.85, "click": 0.06,
		"hit": 0.25, "splash": 0.5}
	var buf := PackedFloat32Array()
	buf.resize(int(float(lengths.get(sound_name, 0.2)) * RATE))
	match sound_name:
		"step":
			buf = _tone(buf, RATE, 0.0, 0.07, 0.0, 0.0, 0.18, 4, 0.002, 3.0)
			buf = _tone(buf, RATE, 0.0, 0.07, 140.0, 80.0, 0.22, 0, 0.002, 2.0)
		"jump":
			buf = _tone(buf, RATE, 0.0, 0.22, 320.0, 780.0, 0.28, 2, 0.004, 1.2)
		"coin":
			buf = _tone(buf, RATE, 0.0, 0.08, 988.0, 988.0, 0.16, 1, 0.002, 0.5)
			buf = _tone(buf, RATE, 0.07, 0.28, 1319.0, 1319.0, 0.16, 1, 0.002, 1.5)
		"win":
			var notes := [523.25, 659.25, 783.99, 1046.5]
			for i in notes.size():
				buf = _tone(buf, RATE, i * 0.12, 0.6 if i == 3 else 0.3, notes[i], notes[i], 0.22, 2, 0.004, 1.2)
		"lose":
			buf = _tone(buf, RATE, 0.0, 0.8, 440.0, 110.0, 0.22, 3, 0.01, 1.0)
		"click":
			buf = _tone(buf, RATE, 0.0, 0.05, 880.0, 880.0, 0.12, 0, 0.001, 2.0)
		"hit":
			buf = _tone(buf, RATE, 0.0, 0.18, 0.0, 0.0, 0.25, 4, 0.001, 2.5)
			buf = _tone(buf, RATE, 0.0, 0.22, 160.0, 60.0, 0.3, 0, 0.001, 1.5)
		"splash":
			buf = _tone(buf, RATE, 0.0, 0.48, 0.0, 0.0, 0.22, 4, 0.01, 1.6)
			buf = _tone(buf, RATE, 0.0, 0.2, 300.0, 120.0, 0.12, 0, 0.005, 1.5)
	var w := _wav(buf, RATE)
	Engine.set_meta(key, w)
	return w


func _note(semi: float, base: float = 220.0) -> float:
	return base * pow(2.0, semi / 12.0)


func _synth_music(mood: String, music_seed: int) -> AudioStream:
	# коротка мелодія по колу: акорди, бас, мелодія й (для бадьорих настроїв) барабани
	var key := "hv_music_%s_%d" % [mood, music_seed]
	if Engine.has_meta(key):
		return Engine.get_meta(key)
	var m: Dictionary = MOODS.get(mood, MOODS["calm"])
	var beat := 60.0 / float(m["tempo"])
	var bars := 4
	var buf := PackedFloat32Array()
	buf.resize(int(beat * 4.0 * bars * MUSIC_RATE))
	var rng := RandomNumberGenerator.new()
	rng.seed = music_seed
	var roots: Array = m["roots"]
	var minors: Array = m["minor"]
	var every := int(m["every"])
	for bar in bars:
		var root := int(roots[bar % roots.size()])
		var third := 3 if bool(minors[bar % minors.size()]) else 4
		var t0 := bar * 4.0 * beat
		for semi in [root, root + third, root + 7]:
			buf = _tone(buf, MUSIC_RATE, t0, beat * 4.0, _note(semi), _note(semi), 0.055, 2, 0.3, 0.35)
		for b in 4:
			var bf := _note(root - 12)
			buf = _tone(buf, MUSIC_RATE, t0 + b * beat, beat * 0.9, bf, bf, 0.14, 0, 0.01, 1.2)
			if bool(m["drums"]):
				if b % 2 == 0:
					buf = _tone(buf, MUSIC_RATE, t0 + b * beat, 0.16, 120.0, 45.0, 0.3, 0, 0.002, 2.0)
				else:
					buf = _tone(buf, MUSIC_RATE, t0 + b * beat, 0.1, 0.0, 0.0, 0.1, 4, 0.002, 2.5)
		var tones := [root, root + third, root + 7, root + 12, root + 10 if third == 3 else root + 9]
		var b2 := 0
		while b2 < 4:
			if rng.randf() > 0.2:
				var mf := _note(float(tones[rng.randi() % tones.size()]) + 12.0)
				buf = _tone(buf, MUSIC_RATE, t0 + b2 * beat, beat * every * 0.9, mf, mf, 0.09, 0, 0.01, 1.4)
			b2 += every
	var w := _wav(buf, MUSIC_RATE)
	Engine.set_meta(key, w)
	return w


func _build_hud() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	hud = Label.new()                       # рівень і монети — праворуч угорі
	hud.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	hud.offset_left = -560
	hud.offset_right = -18
	hud.offset_top = 12
	hud.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	hud.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART   # довге завдання переноситься, а не вилазить за край
	hud.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	hud.add_theme_font_size_override("font_size", 22)
	hud.add_theme_color_override("font_outline_color", Color.BLACK)
	hud.add_theme_constant_override("outline_size", 6)
	layer.add_child(hud)
	hint = Label.new()                      # підказка з клавішами — унизу
	hint.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	hint.offset_top = -36
	hint.offset_bottom = -10
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.text = T(CONTROLS_HINT)
	hint.add_theme_font_size_override("font_size", 15)
	hint.add_theme_color_override("font_color", Color(1, 1, 1, 0.85))
	hint.add_theme_color_override("font_outline_color", Color.BLACK)
	hint.add_theme_constant_override("outline_size", 5)
	layer.add_child(hint)
	_build_minimap(layer)
	boss_label = Label.new()                  # смужка здоров'я боса — вгорі по центру
	boss_label.set_anchors_preset(Control.PRESET_CENTER_TOP)
	boss_label.offset_top = 14
	boss_label.grow_horizontal = Control.GROW_DIRECTION_BOTH
	boss_label.add_theme_font_size_override("font_size", 22)
	boss_label.add_theme_color_override("font_color", Color(1.0, 0.45, 0.35))
	boss_label.add_theme_color_override("font_outline_color", Color(0, 0, 0))
	boss_label.add_theme_constant_override("outline_size", 6)
	boss_label.visible = false
	layer.add_child(boss_label)
	dialog_panel = PanelContainer.new()       # розмова з персонажем — внизу екрана
	dialog_panel.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	dialog_panel.offset_left = 60
	dialog_panel.offset_right = -60
	dialog_panel.offset_top = -170
	dialog_panel.offset_bottom = -46
	dialog_panel.add_theme_stylebox_override("panel", _panel_style())
	var dv := VBoxContainer.new()
	dialog_panel.add_child(dv)
	dialog_name = Label.new()
	dialog_name.add_theme_font_size_override("font_size", 20)
	dialog_name.add_theme_color_override("font_color", ACCENT)
	dv.add_child(dialog_name)
	dialog_text = Label.new()
	dialog_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	dialog_text.add_theme_font_size_override("font_size", 18)
	dv.add_child(dialog_text)
	var dn := Label.new()
	dn.text = "Enter / F — далі · Esc — закінчити"
	dn.add_theme_font_size_override("font_size", 13)
	dn.add_theme_color_override("font_color", Color(1, 1, 1, 0.6))
	dv.add_child(dn)
	dialog_panel.visible = false
	layer.add_child(dialog_panel)
	banner = Label.new()
	banner.set_anchors_preset(Control.PRESET_FULL_RECT)
	banner.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	banner.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	banner.add_theme_font_size_override("font_size", 44)
	banner.add_theme_color_override("font_outline_color", Color.BLACK)
	banner.add_theme_constant_override("outline_size", 10)
	layer.add_child(banner)
	_update_hud()


func _hide_title() -> void:
	if state == "play" and banner:
		banner.text = ""


func _update_hud() -> void:
	if hud == null:
		return
	var parts := []
	if max_hearts > 1:
		parts.append("♥".repeat(maxi(hearts, 0)) + "♡".repeat(maxi(max_hearts - hearts, 0)))
	if _chapter_count() > 1:
		parts.append("Розділ %d" % _chapter_of(level_index))
	if levels.size() > 1:
		parts.append("Рівень %d / %d" % [level_index + 1, levels.size()])
	if coins_total > 0:
		parts.append("Монети: %d / %d" % [coins, coins_total])
	if not inventory.is_empty():
		parts.append("Предмети: " + ", ".join(_inventory_lines()))
	var task := quest
	if quest_step < quest_steps.size():
		task = "(%d/%d) %s" % [quest_step + 1, quest_steps.size(), _step_text(quest_steps[quest_step])]
	elif not quest_steps.is_empty():
		task = "виконано ✓ — до цілі!"
	hud.text = "  ·  ".join(parts.map(func(x): return T(str(x)))) + ("\n" + T("Завдання: ") + task if task != "" else "")
	hud.visible = state == "play"
	if hint:
		hint.visible = state == "play"
	if boss_label:
		var boss_txt := ""
		for e in enemies:
			if e["boss"] and is_instance_valid(e["node"]):
				boss_txt = str(e["name"]) + "   " + "■".repeat(int(e["hp"])) + "□".repeat(int(e["max_hp"]) - int(e["hp"]))
		boss_label.text = boss_txt
		boss_label.visible = state == "play" and boss_txt != ""


# ------------------------------------------------------------------ гра
# ------------------------------------------------------------------ розмови, предмети, брами, контрольні точки
func _hint(text: String, seconds: float = 2.0) -> void:
	if banner == null:
		return
	banner.text = T(text)
	_hint_token += 1
	var tok := _hint_token
	get_tree().create_timer(seconds).timeout.connect(func():
		if tok == _hint_token and banner:
			banner.text = "")


func _update_near_npc() -> void:
	var best := {}
	var best_d := 2.4
	for n in npcs:
		if not is_instance_valid(n["node"]) or not (n["node"] as Node3D).visible:
			continue
		var d: float = (n["node"] as Node3D).global_position.distance_to(player.global_position)
		if d < best_d:
			best_d = d
			best = n
	for e in enemies:
		if e["boss"] and e["mode"] == "duel":      # посеред бою не до розмов
			best = {}
	if best != _near_npc:
		_near_npc = best
		if hint:
			hint.text = T(("F / X — поговорити: " + str(best["name"])) if not best.is_empty() else CONTROLS_HINT)


func _update_menace(delta: float) -> void:
	## Ворожий персонаж (menace) показує загрозу: реагує на героя знаком «!», дивиться на нього
	## й трохи суне назустріч — але прив'язаний до свого місця (не ловить, не блокує шлях, не шкодить).
	if state != "play" or player == null:
		return
	var speed := 0.9
	for n in npcs:
		if not n.get("menace", false) or not is_instance_valid(n["node"]):
			continue
		var nd: Node3D = n["node"]
		var home: Vector3 = n.get("home", nd.position)
		var to_p := player.global_position - nd.global_position
		to_p.y = 0.0
		var d := to_p.length()
		var near := d < 8.0
		if is_instance_valid(n["alert"]):
			(n["alert"] as Label3D).visible = near
		if d > 0.15:
			if _world.is_empty():                  # у новому світі обличчям до героя повертає _animate_rigs
				nd.rotation.y = lerp_angle(nd.rotation.y, atan2(to_p.x, to_p.z), clampf(delta * 4.0, 0.0, 1.0))
		var pos := nd.global_position
		if near and d > 2.2:                       # повільно суне до героя
			pos += to_p.normalized() * speed * delta
		else:                                      # інакше — повертається на своє місце
			var back := home - pos
			back.y = 0.0
			if back.length() > 0.05:
				pos += back.normalized() * minf(speed * delta, back.length())
		var off := pos - home
		off.y = 0.0
		if off.length() > 1.5:                     # прив'язка до місця (радіус 1.5 м)
			off = off.normalized() * 1.5
		nd.global_position = Vector3(home.x + off.x, nd.global_position.y, home.z + off.z)


func _dline(e) -> Dictionary:
	## Рядок розмови: або просто текст, або {who, text} — обмін між персонажами (хто що каже).
	if typeof(e) == TYPE_DICTIONARY:
		return {"who": str(e.get("who", "")), "text": str(e.get("text", ""))}
	return {"who": "", "text": str(e)}


var _story := []                 # репліки сцен без співрозмовника: звучать самі, щойно можна
var _told := {}                  # з ким розмову перед боєм уже показано


func _say_story(st: Dictionary, key: String) -> void:
	var lines = st.get(key, [])
	if typeof(lines) == TYPE_ARRAY and not (lines as Array).is_empty() and not autotest and not _shooting:
		_story.append({"lines": lines, "voices": st.get(key + "_voice", [])})


func _first_words() -> void:
	## Репліки сцен перед першим кроком — на початку рівня, один раз.
	var key := "hv_told_%d_start" % level_index
	if quest_step == 0 and not quest_steps.is_empty() and quest_steps[0].has("before") and not Engine.has_meta(key):
		Engine.set_meta(key, true)
		_say_story(quest_steps[0], "before")


func _tell_story() -> void:
	## Черга розмов сценарію: чекає, доки скінчиться кіно, подія чи поїздка.
	if _story.is_empty() or state != "play" or screen != "" or player == null or (extras and (extras.riding or extras.cinema or extras.events.busy)):
		return
	var now: Dictionary = _story.pop_front()
	_start_dialog({"name": "", "lines": now["lines"], "voices": now["voices"], "node": player, "story": true})


func _foe_ready(e: Dictionary) -> bool:
	## Бій починається на своєму кроці сценарію, а не поки герой ще розмовляє з іншими.
	for i in range(quest_step, quest_steps.size()):
		if str(quest_steps[i].get("defeat", "")) == str(e["name"]):
			return i == quest_step
	return true


func _before_fight(e: Dictionary) -> void:
	var key := "hv_told_%d_%d" % [level_index, absi(hash(str(e["name"])))]
	if Engine.has_meta(key):             # «Спробувати знову» — без повторної розмови
		return
	if quest_step < quest_steps.size() and str(quest_steps[quest_step].get("defeat", "")) == str(e["name"]):
		Engine.set_meta(key, true)
		_say_story(quest_steps[quest_step], "lines")


func _start_dialog(n: Dictionary) -> void:
	var lines: Array = n.get("lines", [])
	if quest_step < quest_steps.size() and not n.get("story", false):      # розмова саме цієї сцени, з репліками героя
		var now: Dictionary = quest_steps[quest_step]
		if str(now.get("talk", "")) != "" and str(now.get("talk", "")) == str(n.get("name", "")) and typeof(now.get("lines")) == TYPE_ARRAY \
				and not (now["lines"] as Array).is_empty():
			lines = now["lines"]
			n = n.merged({"voices": now.get("lines_voice", [])}, true)
	if lines.is_empty():
		lines = ["…"]
	_dialog = {"lines": lines, "i": 0, "name": str(n.get("name", "")), "voices": n.get("voices", []), "npc": n}
	state = "dialog"
	var d0 := _dline(lines[0])
	dialog_name.text = d0["who"] if d0["who"] != "" else str(_dialog["name"])
	dialog_text.text = d0["text"]
	_say_voice(_dialog["voices"], 0)
	_act_line(n, d0["text"])
	dialog_panel.visible = true
	play_sound("click")
	_screen_frame = Engine.get_process_frames()
	_send({"type": "game", "event": "screen", "screen": "dialog"})


func _dialog_input() -> void:
	if Engine.get_process_frames() == _screen_frame:
		return
	if _tap("hv_pause"):
		_end_dialog()
	elif _tap("hv_accept") or _tap("hv_jump") or _tap("hv_interact"):
		_dialog["i"] = int(_dialog["i"]) + 1
		if int(_dialog["i"]) >= (_dialog["lines"] as Array).size():
			_end_dialog()
		else:
			var dl := _dline(_dialog["lines"][_dialog["i"]])
			dialog_name.text = dl["who"] if dl["who"] != "" else str(_dialog["name"])
			dialog_text.text = dl["text"]
			play_sound("click", 1.1)
			_say_voice(_dialog["voices"], int(_dialog["i"]))
			_act_line(_dialog["npc"], dl["text"])


func _act_line(n: Dictionary, line: String) -> void:
	## Репліка: жест персонажа, а коли озвученого файлу нема — голос системи.
	Director.gesture(n.get("node", null), line)
	if not (voice and voice.playing) and extras:
		extras.speak(line, str(n.get("name", "")))


func _say_voice(voices, i: int) -> void:
	## Озвучений рядок (mp3 у грі), якщо Haviton його згенерував; інакше — тиша, як раніше.
	if voice == null:
		return
	voice.stop()
	if typeof(voices) != TYPE_ARRAY or i < 0 or i >= voices.size():
		return
	var st := _load_sound(str(voices[i]))
	if st:
		voice.stream = st
		voice.play()


func _end_dialog() -> void:
	if voice:
		voice.stop()
	if extras:
		extras.hush()
		extras.events.talked = str(_dialog.get("name", ""))
	_quest_check({"talk": str(_dialog.get("name", ""))})
	dialog_panel.visible = false
	_dialog = {}
	state = "play"
	_send({"type": "game", "event": "screen", "screen": "play"})


func _on_item(body: Node, node: Area3D, item_name: String) -> void:
	if body != player or state != "play" or not is_instance_valid(node):
		return
	inventory.append(item_name)
	for it in items:
		if it["node"] == node:
			items.erase(it)
			break
	node.queue_free()
	play_sound("coin", 0.8)
	_hint("Знайдено: " + item_name)
	_quest_check({"item": item_name})
	_write_save()
	_update_hud()
	_send({"type": "game", "event": "item", "item": item_name})


func _on_gate(body: Node, gate: StaticBody3D, need: String) -> void:
	if body != player or not is_instance_valid(gate):
		return
	if need in inventory:
		for g in gates:
			if g["body"] == gate:
				gates.erase(g)
				break
		gate.queue_free()
		play_sound("jump", 0.6)
		_hint("Відчинено: " + need)
	else:
		_hint("Потрібно: " + need)


func _on_goal(body: Node, goal: Area3D) -> void:
	if body != player or state != "play":
		return
	if not autotest and quest_step < quest_steps.size():
		_hint("Спершу: " + _step_text(quest_steps[quest_step]))
		return
	if not autotest:
		for e in enemies:
			if e["boss"] and is_instance_valid(e["node"]):
				_hint("Спершу переможіть: " + str(e["name"]))
				return
	var need := str(goal.get_meta("requires", ""))
	if need != "" and not need in inventory:
		_hint("Спершу знайдіть: " + need)
		return
	_on_touch(body, "win", "Перемога!")


func _on_checkpoint(body: Node, cp: Area3D) -> void:
	if body != player or autotest:
		return
	var key := "hv_cp_%d" % level_index
	var p := cp.global_position
	if Engine.has_meta(key) and Vector3(Engine.get_meta(key)[0], Engine.get_meta(key)[1], Engine.get_meta(key)[2]).distance_to(p) < 0.5:
		return
	Engine.set_meta(key, [p.x, p.y, p.z])
	hearts = max_hearts                  # контрольна точка відновлює здоров'я
	_update_hud()
	_write_save()
	if p.distance_to(spawn_point) < 2.5:
		return                           # стартова точка під ногами — без звуку й напису посеред екрана
	play_sound("click", 0.8)
	_hint("Контрольна точка")


func _sees(n: Node3D, sight: float) -> bool:
	var d := player.global_position.distance_to(n.global_position)
	if d > sight:
		return false
	var q := PhysicsRayQueryParameters3D.create(n.global_position + Vector3(0, 0.6, 0),
		player.global_position + Vector3(0, 0.4, 0), 1)
	q.exclude = [player.get_rid()]
	return get_world_3d().direct_space_state.intersect_ray(q).is_empty()


# ------------------------------------------------------------------ знімки для агента (агент бачить гру)
func _hide_world_labels(n: Node, hidden: Array) -> void:
	# ховає з кадру заставки всі плаваючі написи й підказки у 3D-світі (імена над головами, «!», підказки)
	for c in n.get_children():
		if (c is Label3D or c is Sprite3D) and c.visible:
			c.visible = false
			hidden.append(c)
		elif c is Node:
			_hide_world_labels(c, hidden)


var _shooting := false


func _take_shots(base: String) -> void:
	_shooting = true
	for a in OS.get_cmdline_user_args():      # знімок з іншого місця рівня: --haviton-at=x,z[,поворот камери]
		if a.begins_with("--haviton-at=") and player:
			var at := a.get_slice("=", 1).split(",")
			player.global_position = Vector3(float(at[0]), 1.0, float(at[1]))
			cam_yaw = float(at[2]) if at.size() > 2 else 0.001
			for i in 8:
				await get_tree().process_frame
			_update_camera(1.0)
			for i in 20:
				_update_camera(0.2)
	var fast := OS.get_cmdline_user_args().has("--haviton-fast")
	for i in (10 if fast else 40):            # тіні, небо й матеріали встигають з'явитися
		await get_tree().process_frame
	var ui_layer: CanvasLayer = hud.get_parent() as CanvasLayer if hud else null
	if ui_layer:                               # чистий кадр без написів і мапи — заставка головного меню
		ui_layer.visible = false
	var hidden3d: Array = []                   # підписи над головами й підказки — геть із заставки
	for n in get_tree().get_nodes_in_group("hv_worldlabel"):
		if n is Node3D and n.visible:
			n.visible = false
			hidden3d.append(n)
	_hide_world_labels(self, hidden3d)
	for n in [hud, hint, banner, minimap]:
		if n:
			n.visible = false
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(base + "_cover.png")
	if ui_layer:
		ui_layer.visible = true
	for n in hidden3d:
		if is_instance_valid(n):
			n.visible = true
	if minimap:
		minimap.visible = bool(settings.get("minimap", true))
	if hint:
		hint.visible = true
	if hud:
		hud.visible = true
	for i in 2:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(base + "_hero.png")
	if cam and player and not fast:           # огляд згори навскіс: видно весь рівень
		var box := AABB(player.global_position, Vector3.ZERO)
		for g in goals:
			box = box.expand(g.global_position)
		for e in enemies:
			if is_instance_valid(e["node"]):
				box = box.expand(e["node"].global_position)
		var c := box.get_center()
		var span := maxf(maxf(box.size.x, box.size.z), 12.0)
		if player_vis:
			player_vis.visible = true             # згори героя видно й від першої особи
		cam.global_position = c + Vector3(0, span * 0.9, span * 0.75)
		cam.look_at(c, Vector3.UP)
		set_process(false)                    # камера більше не біжить за героєм
		if not house.is_empty():              # згори видно, що в приміщенні, а не дах
			House.update(house, cam.global_position)
		for i in 15:
			await get_tree().process_frame
		get_viewport().get_texture().get_image().save_png(base + "_top.png")
	print("HAVITON_SCENE трикутників: %d, викликів малювання: %d" % [RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)])
	print("HAVITON_SHOTS_OK")
	get_tree().quit()


# ------------------------------------------------------------------ жива природа
func _nature(delta: float) -> void:
	for sw in swayers:                    # вітер гойдає дерева й кущі
		var n = sw["n"]
		if is_instance_valid(n):
			n.rotation.z = sin(_anim_time * 1.4 + float(sw["p"])) * float(sw["a"])
			n.rotation.x = cos(_anim_time * 1.1 + float(sw["p"])) * float(sw["a"]) * 0.6
	if day_cycle > 0.0 and state == "play":
		_day_t = fmod(_day_t + delta / day_cycle, 1.0)
		_apply_daylight()
	if air_fx and player:
		air_fx.global_position = player.global_position + Vector3(0, 2.4, 0)
	if weather and player:
		weather.global_position = player.global_position + Vector3(0, 9, 0)


func _apply_daylight() -> void:
	## Зміна дня й ночі: сонце ходить по небу, небо й світло плавно змінюють колір.
	if sun == null or env == null:
		return
	var elev := sin(_day_t * TAU)                       # 1 — полудень, -1 — північ
	var d := clampf(elev * 2.5 + 0.35, 0.0, 1.0)         # скільки «дня»
	var dusk := clampf(1.0 - absf(elev) * 4.0, 0.0, 1.0) # світанок / захід
	if sky_mat:
		sky_mat.sky_top_color = NIGHT_TOP.lerp(DAY_TOP, d).lerp(EVE_TOP, dusk * 0.6)
		sky_mat.sky_horizon_color = NIGHT_HOR.lerp(DAY_HOR, d).lerp(EVE_HOR, dusk * 0.7)
	sun.rotation_degrees.x = -clampf(elev, 0.06, 1.0) * 75.0 - 4.0
	sun.light_energy = lerpf(0.28, 1.15, d)
	sun.light_color = Color(0.6, 0.7, 1.0).lerp(Color(1, 0.97, 0.92), d).lerp(Color(1.0, 0.7, 0.45), dusk * 0.6)
	env.ambient_light_energy = lerpf(0.4, 1.0, d)


func _setup_weather(kind: String) -> void:
	if kind != "rain" and kind != "snow":
		return
	var low := int(settings.get("quality", 2)) == 0
	weather = CPUParticles3D.new()
	weather.local_coords = false
	weather.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	weather.emission_box_extents = Vector3(16, 0.5, 16)
	weather.direction = Vector3(0, -1, 0)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if kind == "rain":
		var q := QuadMesh.new()
		q.size = Vector2(0.03, 0.55)
		mat.albedo_color = Color(0.78, 0.85, 1.0, 0.5)
		mat.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y
		q.material = mat
		weather.mesh = q
		weather.amount = 260 if low else 700
		weather.lifetime = 1.1
		weather.gravity = Vector3(0, -30, 0)
		weather.initial_velocity_min = 8.0
		weather.initial_velocity_max = 11.0
		weather.spread = 4.0
		if not env.fog_enabled:          # у дощ — легкий туман і менше сонця
			env.fog_enabled = true
			env.fog_light_color = Color(0.62, 0.66, 0.72)
			env.fog_density = 0.012
		sun.light_energy *= 0.6
	else:
		var sph := SphereMesh.new()
		sph.radius = 0.045
		sph.height = 0.09
		sph.radial_segments = 6
		sph.rings = 3
		mat.albedo_color = Color(1, 1, 1, 0.9)
		sph.material = mat
		weather.mesh = sph
		weather.amount = 220 if low else 600
		weather.lifetime = 8.0
		weather.gravity = Vector3(0, -0.9, 0)
		weather.initial_velocity_min = 0.4
		weather.initial_velocity_max = 1.0
		weather.spread = 35.0
	add_child(weather)
	weather.emitting = true


func _move_critters(delta: float) -> void:
	for c in critters:
		if not is_instance_valid(c["node"]):
			continue
		var n: Node3D = c["node"]
		if player and n.global_position.distance_to(player.global_position) < 2.2:
			var away: Vector3 = n.global_position - player.global_position       # тікає від героя
			away.y = 0.0
			c["target"] = n.position + away.normalized() * 3.0
			c["wait"] = 0.0
		if float(c["wait"]) > 0.0:
			c["wait"] = float(c["wait"]) - delta
			continue
		var to: Vector3 = c["target"] - n.position
		to.y = 0.0
		if to.length() < 0.3:
			var r := float(c["radius"])
			c["target"] = c["home"] + Vector3(randf_range(-r, r), 0, randf_range(-r, r))
			c["wait"] = randf_range(1.0, 3.5)
			continue
		n.position += to.normalized() * float(c["speed"]) * delta
		n.rotation.y = lerp_angle(n.rotation.y, atan2(-to.x, -to.z), 8.0 * delta)


# ------------------------------------------------------------------ мінікарта, предмети, завдання
func _build_minimap(layer: CanvasLayer) -> void:
	if autotest:
		return
	minimap = SubViewportContainer.new()
	minimap.stretch = true
	minimap.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	minimap.offset_left = 14
	minimap.offset_right = 184
	minimap.offset_top = -214
	minimap.offset_bottom = -44
	var vp := SubViewport.new()
	vp.size = Vector2i(170, 170)
	vp.world_3d = get_viewport().find_world_3d()
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	minimap.add_child(vp)
	mini_cam = Camera3D.new()
	mini_cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	mini_cam.size = 42.0
	mini_cam.far = 200.0
	vp.add_child(mini_cam)
	var arrow := Label.new()              # герой — стрілка по центру
	arrow.name = "Arrow"
	arrow.text = "▲"
	arrow.add_theme_font_size_override("font_size", 18)
	arrow.add_theme_color_override("font_color", ACCENT)
	arrow.add_theme_color_override("font_outline_color", Color(0, 0, 0))
	arrow.add_theme_constant_override("outline_size", 5)
	arrow.position = Vector2(77, 72)
	arrow.pivot_offset = Vector2(8, 13)
	minimap.add_child(arrow)
	minimap.visible = false
	layer.add_child(minimap)


func _update_minimap(delta: float) -> void:
	if minimap == null or mini_cam == null:
		return
	minimap.visible = state == "play" and bool(settings.get("minimap", true)) and player != null
	if not minimap.visible:
		return
	_mini_timer -= delta
	if _mini_timer > 0.0:
		return
	_mini_timer = 0.15                    # карта оновлюється 6–7 разів на секунду — не гальмує гру
	mini_cam.global_position = player.global_position + Vector3(0, 60, 0)
	mini_cam.rotation = Vector3(-PI * 0.5, cam_yaw, 0)
	(minimap.get_child(0) as SubViewport).render_target_update_mode = SubViewport.UPDATE_ONCE
	var arrow := minimap.get_node_or_null("Arrow")
	if arrow:
		arrow.rotation = cam_yaw - player.rotation.y


func _inventory_lines() -> Array:
	var counts := {}
	for it in inventory:
		counts[str(it)] = int(counts.get(str(it), 0)) + 1
	var out := []
	for k in counts:
		out.append(k if int(counts[k]) == 1 else "%s ×%d" % [k, counts[k]])
	return out


func _step_text(st: Dictionary) -> String:
	var t := str(_L(st, "text"))
	var need := int(st.get("count", 1))
	if str(st.get("item", "")) != "" and need > 1:
		t += " (%d/%d)" % [mini(inventory.count(str(st["item"])), need), need]
	return t


func _quest_check(ev: Dictionary) -> void:
	## Багатокрокове завдання: «знайди 3 моркви» → «поговори з бабусею» → «перемож вовка».
	if ev.has("talk") and str(ev["talk"]) != "":
		_talked.append(str(ev["talk"]))
	if ev.has("defeat"):
		_defeated.append(str(ev["defeat"]))
	var advanced := false
	while quest_step < quest_steps.size():
		var st: Dictionary = quest_steps[quest_step]
		var done := false
		if advanced and st.has("before") and not st.get("_said", false):
			st["_said"] = true
			_say_story(st, "before")
		if str(st.get("item", "")) != "":
			done = inventory.count(str(st["item"])) >= int(st.get("count", 1))
		elif str(st.get("talk", "")) != "":
			done = str(st["talk"]) in _talked
		elif str(st.get("defeat", "")) != "":
			done = str(st["defeat"]) in _defeated
		if not done:
			break
		quest_step += 1
		advanced = true
		_talked.erase(str(st.get("talk", "")))      # та сама людина в пізнішій сцені — нова розмова
		_say_story(st, "after")
	if advanced:
		play_sound("coin", 1.35)
		_hint("Виконано! " + ("Далі: " + _step_text(quest_steps[quest_step]) if quest_step < quest_steps.size()
			else "Усі кроки завдання виконано — до цілі!"), 2.6)
	_update_hud()


# ------------------------------------------------------------------ здоров'я й бій
func _hurt(text: String, from: Vector3, respawn: bool) -> void:
	if _shooting:                         # знімок для агента: бос не має перемогти героя, поки знімаємо
		return
	## Мінус серце. Останнє серце — поразка. respawn — повернути героя на контрольну точку (пастка, падіння).
	if state != "play" or autotest or player == null or _invuln > 0.0 or (extras and extras.riding):
		return
	hearts -= 1
	_invuln = 1.3
	play_sound("hit", 0.8)
	_send({"type": "game", "event": "hurt", "hearts": hearts})
	if hearts <= 0:
		_on_touch(player, "lose", text)
		return
	_hint(text + "  ♥ " + str(hearts), 1.6)
	if respawn:
		_respawn()
	else:
		var away := player.global_position - from
		away.y = 0.0
		_knock = (away.normalized() if away.length() > 0.01 else -player.global_basis.z) * 8.0
		player.velocity.y = 3.0
	_update_hud()


func _respawn() -> void:
	var key := "hv_cp_%d" % level_index
	var to := spawn_point
	if Engine.has_meta(key):
		var cp = Engine.get_meta(key)
		to = Vector3(float(cp[0]), float(cp[1]) + 1.0, float(cp[2]))
	player.position = to
	player.velocity = Vector3.ZERO
	_knock = Vector3.ZERO


func _on_hazard(body: Node, h: Area3D) -> void:
	if body != player:
		return
	if max_hearts <= 1:
		_on_touch(body, "lose", "Небезпека!")
	else:
		_hurt("Небезпека!", h.global_position, true)


func _fall() -> void:
	if autotest or max_hearts <= 1 or hearts <= 1:
		_on_touch(player, "lose", "Ви впали!")
	elif _invuln > 0.0:
		_respawn()
	else:
		_hurt("Ви впали!", player.global_position, true)


func _fair_hp(o: Dictionary, boss: bool) -> int:
	## Здоров'я суперника посильне: бос витримує щонайбільше два удари на кожне серце героя.
	var hp := clampi(int(o.get("hp", 5 if boss else 1)), 1, 50)
	return mini(hp, maxi(3, clampi(int(level_doc.get("hearts", 3)), 1, 10) * 2)) if boss else hp


func _duel(e: Dictionary, n: Area3D, delta: float) -> void:
	## Поєдинок із босом: підходить → замахується (можна відійти) → б'є → на мить відкритий (бийте!).
	var to: Vector3 = player.global_position - n.global_position
	to.y = 0.0
	var d := to.length()
	e["act_t"] = float(e["act_t"]) - delta
	var left: float = e["act_t"]
	var mark: Label3D = e["alert"]
	match str(e["act"]):
		"wind":
			if left <= 0.0:
				e["act"] = "rest"
				e["act_t"] = 1.3
				play_sound("jump", 0.7)
				if d < 1.95 and (e.get("aim", to) as Vector3).dot(to.normalized()) > 0.35:      # б'є туди, куди замахнувся: можна обійти збоку
					_hurt("%s влучив" % str(e["name"]), n.global_position, false)
		"rest":
			if left <= 0.0:
				e["act"] = ""
				e["act_t"] = 0.0
		_:
			if left > 0.0:                    # на початку бою герой має мить роздивитися
				pass
			elif d < 1.6:
				e["act"] = "wind"
				e["aim"] = to.normalized()
				e["act_t"] = 0.9
			else:
				n.position += extras.steer(e, n.position, player.global_position) * 2.3 * delta
	if d < 1.0 and d > 0.01:                 # не заходить у героя
		n.position -= to.normalized() * (1.0 - d)
	mark.text = "!" if str(e["act"]) == "wind" else (T("J — удар") if str(e["act"]) == "rest" or d < 3.0 else "")
	mark.font_size = 120 if str(e["act"]) == "wind" else 56
	mark.modulate = Color(1, 0.3, 0.2) if str(e["act"]) == "wind" else Color(1, 0.95, 0.6)
	mark.visible = mark.text != ""


func _face_foe() -> void:
	## Удар сам повертає героя до найближчого суперника: цілитися клавішами повороту важко.
	var best := 3.2
	for e in enemies:
		if is_instance_valid(e["node"]):
			var d: Vector3 = (e["node"] as Node3D).global_position - player.global_position
			d.y = 0.0
			if d.length() < best and d.length() > 0.05:
				best = d.length()
				player.rotation.y = atan2(-d.x, -d.z)


func _attack() -> void:
	if _attack_cd > 0.0 or player == null:
		return
	_face_foe()
	_attack_cd = 0.45
	_swing = 0.25
	play_sound("jump", 1.7)
	var fwd := -player.global_basis.z
	fwd.y = 0.0
	fwd = fwd.normalized()
	extras.strike(fwd)
	for e in enemies.duplicate():
		if not is_instance_valid(e["node"]):
			continue
		var n: Area3D = e["node"]
		var d := n.global_position - player.global_position
		d.y = 0.0
		var reach := 1.9 + (0.8 if e["boss"] else 0.0)
		if d.length() < reach and (d.length() < 0.7 or fwd.dot(d.normalized()) > 0.25):
			_damage_enemy(e, fwd)


func _damage_enemy(e: Dictionary, dir: Vector3) -> void:
	var n: Area3D = e["node"]
	e["hp"] = int(e["hp"]) - 1
	play_sound("hit", 1.3)
	n.position += dir * (0.6 if e["boss"] else 1.2)
	if e["boss"]:                          # влучний удар збиває замах, але не тричі поспіль
		if str(e["act"]) == "wind" and int(e["broken"]) < 2:
			e["act"] = "rest"
			e["act_t"] = 0.6
			e["broken"] = int(e["broken"]) + 1
		elif str(e["act"]) == "wind":
			e["broken"] = 0
	if e["chase"]:
		e["mode"] = "chase"
	var tw := create_tween()             # спалах: ворог на мить стискається
	tw.tween_property(n, "scale", Vector3(1.2, 0.8, 1.2), 0.06)
	tw.tween_property(n, "scale", Vector3.ONE, 0.12)
	_send({"type": "game", "event": "enemy_hit", "hp": e["hp"], "boss": e["boss"]})
	if int(e["hp"]) <= 0:
		enemies.erase(e)
		n.queue_free()
		play_sound("coin", 0.6)
		_hint(("Боса «%s» переможено!" % str(e["name"])) if e["boss"] else "Ворога переможено", 1.8)
		_quest_check({"defeat": str(e["name"])})
	_update_hud()


# ------------------------------------------------------------------ збереження гри (між запусками)
func _has_progress() -> bool:
	return FileAccess.file_exists(SAVE_PATH) and (int(save_data.get("level", 0)) > 0
		or save_data.get("checkpoint") != null or not (save_data.get("inventory", []) as Array).is_empty())


func _load_save() -> void:
	save_data = {}
	if autotest or not FileAccess.file_exists(SAVE_PATH):
		return
	var data = JSON.parse_string(FileAccess.get_file_as_string(SAVE_PATH))
	if typeof(data) == TYPE_DICTIONARY:
		save_data = data


func _write_save() -> void:
	if autotest or player == null:
		return
	var key := "hv_cp_%d" % level_index
	save_data = {"level": level_index, "checkpoint": Engine.get_meta(key) if Engine.has_meta(key) else null,
		"inventory": inventory, "title": title, "saved": Time.get_datetime_string_from_system()}
	var f := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(save_data))


func _restore_save() -> void:
	## Після запуску гри: та сама контрольна точка й ті самі предмети, що й минулого разу.
	if autotest or player == null:
		return
	if not Engine.has_meta("hv_save_applied"):
		Engine.set_meta("hv_save_applied", true)
		if int(save_data.get("level", -1)) == level_index:
			var cp = save_data.get("checkpoint")
			if typeof(cp) == TYPE_ARRAY and cp.size() == 3:
				Engine.set_meta("hv_cp_%d" % level_index, cp)
				player.position = Vector3(float(cp[0]), float(cp[1]) + 1.0, float(cp[2]))
			for it in save_data.get("inventory", []):
				if not str(it) in inventory:
					inventory.append(str(it))
			for it in items.duplicate():          # уже підібрані предмети не лежать удруге
				if str(it["item"]) in inventory and is_instance_valid(it["node"]):
					it["node"].queue_free()
					items.erase(it)
	_write_save()


# Поведінка, яку написав ШІ: скрипт «extends Node» з полями target (об'єкт) і game (ця гра).
func _attach_script(node: Node3D, path: String) -> void:
	if not path.begins_with("res://scripts/") or not ResourceLoader.exists(path):
		_report("скрипт не знайдено: " + path)
		return
	var scr = load(path)
	if scr == null or not (scr is Script) or not scr.can_instantiate():
		_report("скрипт не завантажився: " + path)
		return
	var behaviour := Node.new()
	behaviour.name = "Behaviour"
	behaviour.set_script(scr)
	if behaviour.get_script() == null:
		_report("скрипт не підходить (потрібно extends Node): " + path)
		behaviour.free()
		return
	behaviour.set("target", node)
	behaviour.set("game", self)
	node.add_child(behaviour)


# Що можуть викликати скрипти ШІ
func win(text: String = "Перемога!") -> void:
	if player:
		_on_touch(player, "win", text)


func lose(text: String = "Поразка") -> void:
	if player:
		_on_touch(player, "lose", text)


func add_coin() -> void:
	if state != "play":
		return
	coins += 1
	play_sound("coin")
	_update_hud()
	_send({"type": "game", "event": "coin", "coins": coins, "total": coins_total})


func _on_touch(body: Node, result: String, text: String) -> void:
	if body != player or state != "play":
		return
	if autotest and result == "lose":
		return       # під час автоперевірки бот не зважає на патрульних
	state = result
	_last_text = text
	if result == "lose" and not autotest:
		var dkey := "hv_deaths_%d" % level_index
		Engine.set_meta(dkey, int(Engine.get_meta(dkey, 0)) + 1)
	play_sound(result)
	_send({"type": "game", "event": result, "text": text, "coins": coins, "level": level_index + 1})
	if not autotest:
		_show_screen(result, text)
	if autotest and result == "win":
		_test_report.append("рівень %d%s: бот дійшов до цілі" % [level_index + 1,
			(" «" + level_title + "»") if level_title != "" else ""])


func _on_coin(body: Node, coin: Area3D) -> void:
	if body != player or not is_instance_valid(coin):
		return
	coins += 1
	play_sound("coin", randf_range(0.95, 1.08))
	coin.queue_free()
	_update_hud()
	_send({"type": "game", "event": "coin", "coins": coins, "total": coins_total})


func _restart() -> void:
	Engine.set_meta("hv_level", level_index)      # «Грати знову» — той самий рівень
	Engine.set_meta("hv_skip_menu", true)
	get_tree().reload_current_scene()


func _patrol(e: Dictionary, n: Node3D, delta: float) -> void:
	## Як жива істота: спокійно йде до точки, зупиняється, озирається й іде назад — а не гойдається маятником.
	e["wait"] = float(e.get("wait", e["t"] * 1.5)) - delta
	if float(e["wait"]) > 0.0:
		return
	var goal: Vector3 = e["b"] if bool(e.get("out", true)) else e["a"]
	var to := goal - n.position
	to.y = 0.0                                    # висоту дає земля (_ground_rigs)
	var ln := (e["a"] as Vector3).distance_to(e["b"])
	var v := clampf(ln * float(e["speed"]) * 1.6, 0.7, 1.9)
	if to.length() <= v * delta:
		n.position = Vector3(goal.x, n.position.y, goal.z)
		e["out"] = not bool(e.get("out", true))
		e["wait"] = randf_range(0.9, 2.2)
	else:
		var ease_in := clampf(minf(to.length(), n.position.distance_to(e["a"] if bool(e.get("out", true)) else e["b"]) + 0.15) / 0.6, 0.3, 1.0)
		n.position += to.normalized() * v * ease_in * delta


func _physics_process(delta: float) -> void:
	_animate_rigs(delta)
	if state != "play" and player != null:
		player.velocity = Vector3.ZERO
		_jump_tap = false
		return
	if _shooting:                         # знімок: усі стоять там, де їх поставив агент
		return
	_invuln = maxf(_invuln - delta, 0.0)
	_attack_cd = maxf(_attack_cd - delta, 0.0)
	if extras and extras.riding:
		return
	_move_critters(delta)
	for e in enemies:
		if not is_instance_valid(e["node"]):
			continue
		var n: Area3D = e["node"]
		if e["boss"] and e["chase"] and player:
			if e["mode"] != "duel" and _foe_ready(e) and (_sees(n, float(e["sight"])) or n.global_position.distance_to(player.global_position) < 8.0):
				e["mode"] = "duel"
				_before_fight(e)
				play_sound("hit", 1.5)
				_hint("J чи клік — удар · суперник замахнувся — відійдіть", 4.0)
			if e["mode"] == "duel":
				_duel(e, n, delta)
			else:
				_patrol(e, n, delta)
			continue
		if player and n.overlaps_body(player):          # ворог дістав героя — мінус серце
			_hurt("Вас дістав ворог!", n.global_position, false)
		if e["chase"] and player:            # розумний вартовий: бачить героя — женеться, загубив — повертається
			if _sees(n, float(e["sight"])):
				if e["mode"] != "chase":
					play_sound("hit", 1.5)
				e["mode"] = "chase"
				e["lost"] = 0.0
			elif e["mode"] == "chase":
				e["lost"] = float(e["lost"]) + delta
				if float(e["lost"]) > 2.5:
					e["mode"] = "return"
		if e["mode"] == "chase":
			var to: Vector3 = player.global_position - n.global_position
			to.y = 0.0
			if to.length() > 0.1:
				n.position += extras.steer(e, n.position, player.global_position) * 2.6 * delta
		elif e["mode"] == "return":
			var home: Vector3 = e["a"]
			var back: Vector3 = home - n.position
			back.y = 0.0
			if back.length() < 0.2:
				e["mode"] = "patrol"
			else:
				n.position += extras.steer(e, n.position, home) * 1.8 * delta
		else:
			_patrol(e, n, delta)
		e["alert"].visible = e["mode"] == "chase"
	if player == null:
		return
	if state != "play":
		player.velocity = Vector3.ZERO
		return
	var swim := water_depth > 0
	if not player.is_on_floor():
		player.velocity.y -= gravity * delta * (0.3 if swim else 1.0)
		if swim:
			player.velocity.y = maxf(player.velocity.y, -1.5)
	var input := Vector2.ZERO
	if autotest:
		input = _bot_input()
	else:
		input = Input.get_vector("hv_left", "hv_right", "hv_forward", "hv_back")
		if _jump_tap and (player.is_on_floor() or swim):
			player.velocity.y = JUMP * (0.6 if swim else 1.0)
			play_sound("jump")
		_jump_tap = false
	var turns := _turns() and not autotest           # A/D повертають героя (камера за ним), а не ведуть боком
	if turns:
		input.x = 0.0
	var dir := (Basis(Vector3.UP, _move_yaw()) * Vector3(input.x, 0, input.y)).normalized()
	var spd := SPEED * (0.55 if swim else 1.0)       # у воді герой пливе повільніше
	player.velocity.x = dir.x * spd + _knock.x
	player.velocity.z = dir.z * spd + _knock.z
	_knock = _knock.lerp(Vector3.ZERO, minf(6.0 * delta, 1.0))
	if dir.length() > 0.1:
		player.rotation.y = lerp_angle(player.rotation.y, atan2(-dir.x, -dir.z), 10 * delta)
	elif turns and absf(Input.get_axis("hv_left", "hv_right")) > 0.1:
		player.rotation.y = lerp_angle(player.rotation.y, cam_yaw, 10 * delta)     # стоїть і обертається на місці
	player.move_and_slide()
	extras.push()
	_update_near_npc()
	_update_menace(delta)
	if player.is_on_floor() and dir.length() > 0.1 and not swim:
		_step_timer -= delta
		if _step_timer <= 0.0:
			play_sound("step", randf_range(0.85, 1.15))
			_step_timer = 0.32
	else:
		_step_timer = 0.05
	if player.global_position.y < -10:
		_fall()


func _process(delta: float) -> void:
	_handle_process(delta)
	_taps.clear()
	_tell_story()


var _fps_t := 0.0
var _fps_n := 0


func _watch_speed(delta: float) -> void:
	## Слабкий комп'ютер чи планшет: якщо гра йде повільно, сама полегшує картинку (без налаштувань гравця).
	if autotest or _hidden or state != "play" or _world.is_empty():
		return
	_fps_t += delta
	_fps_n += 1
	if _fps_t < 3.0:
		return
	var fps := _fps_n / _fps_t
	_fps_t = 0.0
	_fps_n = 0
	var lv := int(Engine.get_meta("hv_light", 0))
	if fps < 26.0 and lv < 4:
		Engine.set_meta("hv_light", lv + 1)
		_lighten(lv + 1)


func _weak_gpu() -> bool:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--haviton-weak="):
			return a.ends_with("1")
	var name := RenderingServer.get_video_adapter_name().to_lower()
	return RenderingServer.get_video_adapter_type() == RenderingDevice.DEVICE_TYPE_INTEGRATED_GPU and not "apple" in name


func _test_limit() -> float:
	## Скільки часу бот має на рівень: 20 с, а на довгій дорозі казки — за її довжиною.
	var far := 0.0
	for g in goals:
		if is_instance_valid(g):
			far = maxf(far, spawn_point.distance_to(g.global_position))
	return clampf(far / SPEED * 2.0 + 6.0, 20.0, 110.0)


func _lighten(lv: int) -> void:
	var vp := get_viewport()
	if lv >= 1:
		vp.msaa_3d = Viewport.MSAA_DISABLED
		env.volumetric_fog_enabled = false
		env.ssr_enabled = false
		env.ssao_enabled = false
	if lv >= 2:
		env.glow_enabled = false
		sun.directional_shadow_max_distance = 38.0
		sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
		for g in get_tree().get_nodes_in_group("hv_grass"):
			(g as GeometryInstance3D).visibility_range_end = 32.0
	if lv >= 3:
		vp.scaling_3d_scale = 0.75
		for g in get_tree().get_nodes_in_group("hv_grass"):
			var mm := (g as MultiMeshInstance3D).multimesh
			mm.visible_instance_count = mm.instance_count / 2
	if lv >= 4:
		vp.scaling_3d_scale = 0.6
		sun.shadow_enabled = false


func _handle_process(delta: float) -> void:
	_watch_speed(delta)
	if not autotest:
		if state == "dialog":
			_dialog_input()
		elif screen != "":
			_menu_input()
		elif _tap("hv_interact") and state == "play" and not _near_npc.is_empty():
			_start_dialog(_near_npc)
		elif _tap("hv_attack") and state == "play":
			_attack()
		elif _tap("hv_pause") and state == "play":
			_show_screen("pause")
		elif _tap("hv_restart") and state in ["play", "win", "lose"]:
			_restart()
			return
	if player and is_instance_valid(player):
		var blink := _invuln > 0.0 and int(_invuln * 10.0) % 2 == 0
		for ch in player.get_children():
			if ch is Node3D and not ch is CollisionShape3D:
				(ch as Node3D).visible = not blink
	_nature(delta)
	_update_minimap(delta)
	if not autotest and state == "play" and screen == "":
		if _tap("hv_inventory"):
			_show_screen("inventory")
		elif _tap("hv_map") and minimap:
			settings["minimap"] = not bool(settings.get("minimap", true))
			_save_settings()
	if Input.is_action_pressed("hv_cam_left"):
		cam_yaw += 1.8 * delta
	if Input.is_action_pressed("hv_cam_right"):
		cam_yaw -= 1.8 * delta
	if player and _turns() and not autotest and state == "play" and screen == "":
		cam_yaw -= Input.get_axis("hv_left", "hv_right") * 2.4 * delta
	if player and cam:
		_update_camera(delta)
	if autotest:
		_autotest_step(delta)
		return
	_bridge(delta)


func _turns() -> bool:
	## Від третьої й першої особи A/D повертають; вид згори, збоку й ізометрія — ходять по екрану.
	return not cam_mode in ["top", "side", "iso"]


func _move_yaw() -> float:
	## «Вперед» — це від камери вглиб екрана; у видах збоку й ізометрії камера стоїть під кутом.
	return cam_yaw + (PI * 0.5 if cam_mode == "side" else PI * 0.25 if cam_mode == "iso" else 0.0)


func _cam_blocked(space: PhysicsDirectSpaceState3D, from: Vector3, to: Vector3) -> bool:
	var rq := PhysicsRayQueryParameters3D.create(from, to + (to - from).normalized() * 0.3, 1 | CAMERA_ONLY_LAYER)
	rq.exclude = [player.get_rid()]
	return not space.intersect_ray(rq).is_empty()


func _update_camera(delta: float) -> void:
	if cam_mode == "first":
		# від першої особи: очі героя, погляд уперед (Q/E чи права кнопка миші — поворот), тіло не заважає
		if player_vis and player_vis.visible:
			player_vis.visible = false
		var eye := player.global_position + Vector3(0, player_eye - 0.8, 0)
		cam.global_position = eye
		cam.look_at(eye + Basis(Vector3.UP, cam_yaw) * Vector3(0, -0.12, -1.0), Vector3.UP)
		if not house.is_empty():
			House.update(house, cam.global_position)
		return
	var small := player_vis != null and player_vis.has_meta("roll")       # Колобок маленький — камера нижче й ближче
	var target := player.global_position + Vector3(0, 0.15 if small else 0.75, 0)
	var offset := Basis(Vector3.UP, cam_yaw) * (Vector3(0, 1.45, 3.9) if small else Vector3(0, 1.75, 5.0))
	match cam_mode:
		"top":
			offset = Basis(Vector3.UP, cam_yaw) * Vector3(0, 11.0, 2.0)
		"side":
			offset = Basis(Vector3.UP, cam_yaw) * Vector3(7.0, 2.2, 0.0)
		"iso":
			offset = Basis(Vector3.UP, cam_yaw + PI * 0.25) * Vector3(0, 7.5, 7.5)
	var want := target + offset
	# стіна чи стріха між героєм і камерою — пробуємо нижче й ближче (під навісом), інакше — до перешкоди
	var space := get_world_3d().direct_space_state if is_inside_tree() else null
	if space and _cam_blocked(space, target, want):
		var rot := Basis(Vector3.UP, cam_yaw)
		var found := false
		for alt in [Vector3(0, 1.0, 4.2), Vector3(0, 0.5, 2.6), Vector3(0, 1.6, 2.0)]:
			if not _cam_blocked(space, target, target + rot * alt):
				want = target + rot * alt
				found = true
				break
		if not found:
			var rq := PhysicsRayQueryParameters3D.create(target, want, 1 | CAMERA_ONLY_LAYER)
			rq.exclude = [player.get_rid()]
			var hit := space.intersect_ray(rq)
			if hit:
				want = (hit["position"] as Vector3) - (want - target).normalized() * 0.3
	var indoors := not house.is_empty() and cam_mode == "third" and House.inside(house, player.global_position)
	if indoors:
		want = House.keep_in(house, want, player.global_position)
	cam.global_position = cam.global_position.lerp(want, clamp(6.0 * delta, 0.0, 1.0))
	if indoors:
		cam.global_position = House.keep_in(house, cam.global_position, player.global_position)
	cam.look_at(target, Vector3.UP)
	if not house.is_empty():
		House.update(house, cam.global_position)


# ------------------------------------------------------------------ меню й екрани
func _load_info() -> void:
	if FileAccess.file_exists(INFO_PATH):
		var data = JSON.parse_string(FileAccess.get_file_as_string(INFO_PATH))
		if typeof(data) == TYPE_DICTIONARY:
			info = data
	if title == "" and info.get("title", "") != "":
		title = str(info["title"])
	var cm := str(info.get("camera", "")).to_lower()
	if "перш" in cm or "first" in cm:
		cam_mode = "first"
	elif "згори" in cm or "top" in cm:
		cam_mode = "top"
	elif "збоку" in cm or "side" in cm:
		cam_mode = "side"
	elif "ізометр" in cm or "iso" in cm:
		cam_mode = "iso"


func _copyright() -> String:
	var owner := str(info.get("owner", ""))
	if owner == "":
		return ""
	return "© %s %s. %s" % [info.get("year", ""), owner, info.get("rights", "Усі права захищено.")]


func _load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS_PATH) == OK:
		settings["sfx"] = clamp(float(cfg.get_value("audio", "sfx", settings["sfx"])), 0.0, 1.0)
		settings["music"] = clamp(float(cfg.get_value("audio", "music", settings["music"])), 0.0, 1.0)
		unlocked = clampi(int(cfg.get_value("progress", "unlocked", 1)), 1, 99)
		settings["fullscreen"] = bool(cfg.get_value("video", "fullscreen", false))
		settings["quality"] = clampi(int(cfg.get_value("video", "quality", 2)), 0, 2)
		settings["minimap"] = bool(cfg.get_value("video", "minimap", true))
		settings["lang"] = str(cfg.get_value("video", "lang", ""))
		for pair in BIND_ACTIONS:
			var code := int(cfg.get_value("keys", str(pair[0]), 0))
			if code > 0:
				_rebind(str(pair[0]), code)
	_apply_volume()


func _save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("audio", "sfx", settings["sfx"])
	cfg.set_value("audio", "music", settings["music"])
	cfg.set_value("progress", "unlocked", unlocked)
	cfg.set_value("video", "fullscreen", settings["fullscreen"])
	cfg.set_value("video", "quality", settings["quality"])
	cfg.set_value("video", "minimap", settings["minimap"])
	cfg.set_value("video", "lang", settings["lang"])
	for act in key_binds:
		cfg.set_value("keys", act, key_binds[act])
	cfg.save(SETTINGS_PATH)


func _bus(bus_name: String) -> int:
	var idx := AudioServer.get_bus_index(bus_name)
	if idx == -1:
		AudioServer.add_bus()
		idx = AudioServer.bus_count - 1
		AudioServer.set_bus_name(idx, bus_name)
		AudioServer.set_bus_send(idx, "Master")
	return idx


func _apply_volume() -> void:
	for key in ["sfx", "music"]:
		var idx := _bus("SFX" if key == "sfx" else "Music")
		var v: float = settings[key]
		AudioServer.set_bus_mute(idx, v <= 0.001)
		AudioServer.set_bus_volume_db(idx, linear_to_db(max(v, 0.001)))


func _panel_style() -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.08, 0.09, 0.11, 0.92)
	sb.set_corner_radius_all(18)
	sb.set_border_width_all(2)
	sb.border_color = Color(ACCENT, 0.8)
	sb.content_margin_left = 48
	sb.content_margin_right = 48
	sb.content_margin_top = 34
	sb.content_margin_bottom = 34
	sb.shadow_color = Color(0, 0, 0, 0.5)
	sb.shadow_size = 18
	return sb


func _button_style(selected: bool) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = ACCENT if selected else Color(1, 1, 1, 0.07)
	sb.set_corner_radius_all(10)
	sb.content_margin_left = 24
	sb.content_margin_right = 24
	sb.content_margin_top = 5 if _small else 10
	sb.content_margin_bottom = 5 if _small else 10
	return sb


func _build_menu() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 10
	add_child(layer)
	overlay = Control.new()
	overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	layer.add_child(overlay)
	menu_cover = TextureRect.new()
	menu_cover.set_anchors_preset(Control.PRESET_FULL_RECT)
	menu_cover.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	menu_cover.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	menu_cover.mouse_filter = Control.MOUSE_FILTER_IGNORE
	menu_cover.texture = _load_cover()
	menu_cover.visible = false
	overlay.add_child(menu_cover)
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.45)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	overlay.add_child(dim)
	menu_dim = dim
	for top in [true, false]:                # темніше вгорі (назва) й унизу (Haviton), щоб текст читався
		var g := Gradient.new()
		g.set_color(0, Color(0, 0, 0, 0.75))
		g.set_color(1, Color(0, 0, 0, 0.0))
		var gt := GradientTexture2D.new()
		gt.gradient = g
		gt.fill_from = Vector2(0.5, 0.0 if top else 1.0)
		gt.fill_to = Vector2(0.5, 1.0 if top else 0.0)
		var band := TextureRect.new()
		band.texture = gt
		band.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		band.stretch_mode = TextureRect.STRETCH_SCALE
		band.mouse_filter = Control.MOUSE_FILTER_IGNORE
		band.set_anchors_preset(Control.PRESET_TOP_WIDE if top else Control.PRESET_BOTTOM_WIDE)
		band.anchor_bottom = 0.35 if top else 1.0
		band.anchor_top = 0.0 if top else 0.8
		band.offset_top = 0
		band.offset_bottom = 0
		band.set_meta("hv_cover_band", true)
		band.visible = false
		overlay.add_child(band)
	menu_top_title = Label.new()
	menu_top_title.set_anchors_preset(Control.PRESET_TOP_WIDE)
	menu_top_title.anchor_top = 0.06
	menu_top_title.anchor_bottom = 0.06
	menu_top_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	menu_top_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	menu_top_title.add_theme_font_size_override("font_size", 64)
	menu_top_title.add_theme_color_override("font_color", Color(1, 0.95, 0.86))
	menu_top_title.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	menu_top_title.add_theme_constant_override("outline_size", 10)
	menu_top_title.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.6))
	menu_top_title.add_theme_constant_override("shadow_offset_y", 4)
	menu_top_title.visible = false
	overlay.add_child(menu_top_title)
	var center := CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	overlay.add_child(center)
	menu_center = center
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _panel_style())
	center.add_child(panel)
	menu_box = VBoxContainer.new()
	menu_box.add_theme_constant_override("separation", 12)
	menu_box.custom_minimum_size = Vector2(460, 0)
	panel.add_child(menu_box)
	menu_title = Label.new()
	menu_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	menu_title.add_theme_font_size_override("font_size", 46)
	menu_title.add_theme_color_override("font_color", Color(1, 0.95, 0.88))
	menu_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	menu_box.add_child(menu_title)
	menu_text = Label.new()
	menu_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	menu_text.add_theme_font_size_override("font_size", 19)
	menu_text.add_theme_color_override("font_color", Color(0.82, 0.84, 0.88))
	menu_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	menu_box.add_child(menu_text)
	menu_footer = Label.new()                 # власник і права внизу екрана
	menu_footer.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	menu_footer.offset_top = -64
	menu_footer.offset_bottom = -14
	menu_footer.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	menu_footer.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	menu_footer.add_theme_constant_override("outline_size", 4)
	menu_footer.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	menu_footer.add_theme_font_size_override("font_size", 15)
	menu_footer.add_theme_color_override("font_color", Color(0.85, 0.86, 0.9, 0.85))
	overlay.add_child(menu_footer)


func _menu_shot(path: String) -> void:
	for _i in 8:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(path)
	get_tree().quit()


## Знімок гри для заставки меню (Haviton кладе його в res://haviton/cover.png).
func _load_cover() -> Texture2D:
	if ResourceLoader.exists(COVER_PATH):
		var t = load(COVER_PATH)
		if t is Texture2D:
			return t
	if FileAccess.file_exists(COVER_PATH):
		var img := Image.load_from_file(COVER_PATH)
		if img and not img.is_empty():
			return ImageTexture.create_from_image(img)
	return null


func _hide_empty_text() -> void:
	menu_text.visible = menu_text.text != ""


## Заставка — на екранах до гри (меню, заставка, налаштування з меню); поверх гри — сама гра.
func _apply_cover(kind: String) -> void:
	if kind in ["pause", "win", "lose", "chapter", "inventory", "feedback", "thanks"]:
		_over_game = true
	elif kind in ["menu", "splash", "epilepsy"]:
		_over_game = false
	var on: bool = menu_cover != null and menu_cover.texture != null and not _over_game
	if menu_cover:
		menu_cover.visible = on
	if menu_dim:
		menu_dim.color = Color(0, 0, 0, 0.12 if on else 0.45)
	for n in overlay.get_children():
		if n.has_meta("hv_cover_band"):
			n.visible = on
	menu_text.visible = true
	if on and kind == "menu":
		_hide_empty_text.call_deferred()
	var top: bool = on and kind == "menu"          # головне меню: назва вгорі, меню під нею, Haviton внизу
	menu_top_title.visible = top
	menu_title.visible = not top
	var h := get_viewport().get_visible_rect().size.y
	menu_center.offset_top = h * 0.16 if top else 0.0
	menu_top_title.add_theme_font_size_override("font_size", 44 if _small else 64)


func _hide_menu() -> void:
	screen = ""
	if overlay:
		overlay.visible = false
	if hud:
		hud.visible = state == "play"
	if hint:
		hint.visible = state == "play"


func _clear_items() -> void:
	for it in menu_items:
		it["button"].queue_free()
	menu_items.clear()
	if fb_input and is_instance_valid(fb_input) and fb_input.has_focus():
		_send({"type": "game", "event": "text_input", "on": false})
	fb_input = null
	for n in _extra_nodes:
		if is_instance_valid(n):
			n.queue_free()
	_extra_nodes.clear()
	menu_index = 0


func _add_item(text: String, action: String, kind: String = "button", parent: Control = null) -> void:
	var b := Button.new()
	b.text = T(text)
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", 18 if _small else 24)
	b.add_theme_color_override("font_color", Color(0.95, 0.95, 0.97))
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_pressed_color", Color.WHITE)
	for st in ["normal", "hover", "pressed"]:
		b.add_theme_stylebox_override(st, _button_style(false))
	var i := menu_items.size()
	b.pressed.connect(_activate.bind(i))
	b.mouse_entered.connect(_select.bind(i))
	if parent:
		b.add_theme_font_size_override("font_size", 15 if _small else 18)
		parent.add_child(b)
	else:
		menu_box.add_child(b)
	menu_items.append({"button": b, "action": action, "kind": kind})


func _select(i: int) -> void:
	if menu_items.is_empty():
		return
	menu_index = wrapi(i, 0, menu_items.size())
	for k in menu_items.size():
		var b: Control = menu_items[k]["button"]
		var sel: bool = k == menu_index
		for st in ["normal", "hover", "pressed"]:
			b.add_theme_stylebox_override(st, _button_style(sel))
	_send({"type": "game", "event": "select", "index": menu_index})


func _show_screen(kind: String, text: String = "") -> void:
	screen = kind
	overlay.visible = true
	if hud:
		hud.visible = false
	if hint:
		hint.visible = false
	_clear_items()
	menu_text.text = ""
	menu_footer.text = _copyright()
	menu_footer.add_theme_font_size_override("font_size", 15)
	_screen_token += 1
	_screen_frame = Engine.get_process_frames()
	menu_box.custom_minimum_size = Vector2(460, 0)
	menu_title.add_theme_font_size_override("font_size", 40)
	var small := get_viewport().get_visible_rect().size.y < 620     # невелике вікно — дрібніший текст
	_small = small
	_apply_cover(kind)
	menu_box.add_theme_constant_override("separation", 6 if small else 12)
	menu_text.add_theme_font_size_override("font_size", 15 if small else 19)
	var game_title := title if title != "" else "Гра"
	match kind:
		"epilepsy":
			state = "menu"
			menu_title.text = "Попередження про епілепсію"
			menu_title.add_theme_font_size_override("font_size", 22 if small else 28)
			menu_footer.text = ""
			menu_box.custom_minimum_size = Vector2(min(760, get_viewport().get_visible_rect().size.x - 80), 0)
			menu_text.text = EPILEPSY_TEXT + "\n\nНатисніть будь-яку клавішу, щоб продовжити"
			menu_back = ""
			_auto_next(12.0, "splash" if bool(info.get("splash", true)) else "menu")
		"splash":
			state = "menu"
			menu_title.add_theme_font_size_override("font_size", 52)
			menu_title.text = game_title
			menu_text.text = "Haviton представляє"
			menu_back = ""
			_auto_next(3.0, "menu")
		"menu":
			state = "menu"
			Engine.set_meta("hv_intro_done", true)
			menu_title.add_theme_font_size_override("font_size", 34 if small else 46)
			menu_title.text = game_title
			menu_top_title.text = game_title
			menu_text.text = "Зібрано в Haviton"
			if menu_top_title.visible:          # на заставці «Зібрано в Haviton» — у самому низу екрана
				menu_text.text = ""
				menu_footer.text = "Зібрано в Haviton" + ("\n" + _copyright() if _copyright() != "" else "")
				menu_footer.add_theme_font_size_override("font_size", 17)
			if levels.size() > 1:
				menu_text.text = "Рівень %d з %d" % [level_index + 1, levels.size()] + \
					(" · " + level_title if level_title != "" else "")
			_add_item("Продовжити" if _has_progress() else "Грати", "play")
			if levels.size() > 1:
				_add_item("Рівні", "levels")
			_add_item("Налаштування", "settings")
			_add_item("Титри", "credits")
			if _has_progress():
				_add_item("Нова гра (з початку)", "new_game")
			_add_item("Вийти", "quit")
			menu_back = ""
		"pause":
			state = "pause"
			menu_title.text = "Пауза"
			menu_text.text = ("Монети: %d / %d" % [coins, coins_total]) if coins_total > 0 else ""
			_add_item("Продовжити", "resume")
			_add_item("Почати рівень знову", "restart_full")
			_add_item("Залишити відгук", "feedback")
			_add_item("Налаштування", "settings")
			_add_item("Головне меню", "to_menu")
			menu_back = "resume"
		"win":
			Engine.remove_meta("hv_cp_%d" % level_index)
			var last := level_index + 1 >= levels.size()
			unlocked = maxi(unlocked, mini(level_index + 2, levels.size()))
			_save_settings()
			if not last:
				menu_title.text = "Рівень %d пройдено!" % (level_index + 1)
			elif levels.size() > 1:
				menu_title.text = "Гру пройдено!"
			else:
				menu_title.text = text if text != "" else "Перемога!"
			menu_text.text = ("Зібрано монет: %d з %d" % [coins, coins_total]) if coins_total > 0 else "Рівень пройдено"
			var outro := _chapter_outro(level_index)
			if outro != "":
				menu_text.text = outro + "\n\n" + menu_text.text
				var ov = _L(levels[level_index], "outro_voice")
				if typeof(ov) == TYPE_STRING and str(ov) != "":
					_say_voice([ov], 0)
			if not last:
				_add_item("Наступний рівень", "next")
			_add_item("Грати знову", "restart_full")
			_add_item("Залишити відгук", "feedback")
			_add_item("Головне меню", "to_menu")
			menu_back = "to_menu"
		"lose":
			menu_title.text = "Поразка"
			menu_text.text = text
			_add_item("Спробувати знову", "restart")
			_add_item("Залишити відгук", "feedback")
			_add_item("Головне меню", "to_menu")
			menu_back = "to_menu"
		"settings":
			if state != "settings":           # перемикання мови перемальовує екран — звідки прийшли, не губимо
				_came_from = state
			state = "settings"
			menu_title.text = "Налаштування"
			menu_text.text = "◀ ▶ або A/D — змінити значення"
			_add_item(_volume_text("sfx"), "sfx", "slider")
			_add_item(_volume_text("music"), "music", "slider")
			_add_item(_volume_text("fullscreen"), "fullscreen", "slider")
			_add_item(_volume_text("quality"), "quality", "slider")
			_add_item("Клавіші керування", "keys")
			_add_item(_volume_text("lang"), "lang", "slider")
			_add_item("Назад", "back_settings")
			menu_back = "back_settings"
		"keys":
			menu_title.text = "Клавіші"
			menu_text.text = "Enter — змінити клавішу, потім натисніть нову (Esc — скасувати)." + \
				("\nУ вкладці «Гра» Haviton клавіші міняються лише у вікні гри." if _hidden else "")
			var grid := GridContainer.new()       # дві колонки — щоб влізло й у мале вікно
			grid.columns = 2
			grid.add_theme_constant_override("h_separation", 8)
			grid.add_theme_constant_override("v_separation", 6)
			menu_box.add_child(grid)
			_extra_nodes.append(grid)
			for pair in BIND_ACTIONS:
				_add_item(_bind_text(str(pair[0])), "bind:" + str(pair[0]), "bind", grid)
			_add_item("Скинути до стандартних", "reset_keys")
			_add_item("Назад", "back_keys")
			menu_back = "back_keys"
		"feedback":
			if state != "feedback":
				_fb_from = state
			state = "feedback"
			menu_title.text = "Ваш відгук"
			menu_text.text = "Стрілки й Enter — оцінка та позначки; коментар — клацніть і пишіть"
			_add_item(_rating_text(), "rating", "slider")
			var row := HFlowContainer.new()        # позначки — в один-два рядки, щоб меню влізло в мале вікно
			row.alignment = FlowContainer.ALIGNMENT_CENTER
			row.add_theme_constant_override("h_separation", 6)
			row.add_theme_constant_override("v_separation", 6)
			menu_box.add_child(row)
			_extra_nodes.append(row)
			for t in FB_TAGS:
				_add_item(_tag_text(t), "tag:" + t, "toggle", row)
			_add_input()
			_add_item("Надіслати", "send_feedback")
			_add_item("Назад", "back_feedback")
			menu_back = "back_feedback"
		"thanks":
			menu_title.text = "Дякуємо!"
			var where := ProjectSettings.globalize_path(FEEDBACK_PATH)
			if connected:
				menu_text.text = "Відгук передано в Haviton — агент врахує його в наступному колі."
			else:
				menu_text.text = "Відгук збережено у файлі:\n" + where + "\nНадішліть цей файл автору гри."
				_add_item("Відкрити папку з відгуками", "open_feedback_dir")
			_add_item("Назад", "back_feedback")
			menu_back = "back_feedback"
		"chapter":
			state = "menu"
			var n := _chapter_of(level_index)
			menu_title.text = "Розділ %d" % n
			menu_title.add_theme_font_size_override("font_size", 40 if small else 52)
			var ct := _chapter_title(n)
			var intro := _chapter_intro(n)
			_slides = _chapter_slides(n)
			menu_box.custom_minimum_size = Vector2(min(760, get_viewport().get_visible_rect().size.x - 80), 0)
			if not _slides.is_empty() and _slide < _slides.size():
				# сценка: кадри історії по одному, як сторінки книжки
				menu_text.text = (ct + "\n\n" if _slide == 0 and ct != "" else "") + str(_slides[_slide]) + \
					"\n\n" + "●".repeat(_slide + 1) + "○".repeat(_slides.size() - _slide - 1)
				_say_voice(_chapter_voices(n), _slide)
				if _slide + 1 < _slides.size():
					_add_item("Далі", "slide_next")
				else:
					_add_item("Почати", "begin")
			else:
				menu_text.text = ct + ("\n\n" + intro if intro != "" else "")
				_add_item("Почати", "begin")
			_add_item("Головне меню", "to_menu")
			menu_back = "to_menu"
		"inventory":
			state = "pause"
			menu_title.text = "Предмети й завдання"
			var inv := _inventory_lines()
			var lines := ["Предмети: " + (", ".join(inv) if not inv.is_empty() else "поки нічого")]
			if not quest_steps.is_empty():
				lines.append("")
				for i in quest_steps.size():
					lines.append(("✓ " if i < quest_step else ("▶ " if i == quest_step else "· ")) + _step_text(quest_steps[i]))
			elif quest != "":
				lines.append("\nЗавдання: " + quest)
			menu_text.text = "\n".join(lines)
			_add_item("Назад до гри", "resume")
			menu_back = "resume"
		"levels":
			menu_title.text = "Рівні"
			menu_text.text = "Пройдіть рівень, щоб відкрити наступний"
			for i in levels.size():
				var lt := str(_L(levels[i], "title"))
				var label := "%d. %s" % [i + 1, lt if lt != "" else "Рівень %d" % (i + 1)]
				if _chapter_count() > 1:
					label = ("Розділ %d · " % _chapter_of(i)) + label
				if i >= unlocked:
					label += "  · закрито"
				_add_item(label, "level_%d" % i)
			_add_item("Назад", "back_levels")
			menu_back = "back_levels"
		"credits":
			menu_box.custom_minimum_size = Vector2(min(760, get_viewport().get_visible_rect().size.x - 80), 0)
			_came_from = state
			state = "credits"
			menu_title.text = "Титри"
			menu_text.text = _credits_text()
			_add_item("Назад", "back_credits")
			menu_back = "back_credits"
	if lang == "en":
		menu_title.text = T(menu_title.text)
		menu_text.text = T(menu_text.text)
		menu_footer.text = T(menu_footer.text)
	_send({"type": "game", "event": "screen", "screen": kind})
	_select(0)                 # після «екрана» — щоб Haviton знав, що це вибір уже нового екрана


func T(text: String) -> String:
	## Переклад інтерфейсу гри англійською: точний збіг → початок рядка → окремі слова. Українською — як є.
	if lang != "en" or text == "":
		return text
	if text.contains("\n"):
		return "\n".join(Array(text.split("\n")).map(func(x): return T(str(x))))
	if EN.has(text):
		return EN[text]
	for k in EN_PREFIX:
		if text.begins_with(k):
			return EN_PREFIX[k] + text.substr(k.length())
	var out := text
	for pair in EN_SUBS:
		out = out.replace(pair[0], pair[1])
	var rx := RegEx.create_from_string("(\\d+) з (\\d+)")
	return rx.sub(out, "$1 of $2", true)


func _L(d: Dictionary, key: String):
	## Текст рівня потрібною мовою: «title_en», «dialog_en»… (дописує Haviton: Гра → Перекласти англійською).
	if lang == "en" and d.has(key + "_en"):
		return d[key + "_en"]
	return d.get(key, "")


func _auto_next(seconds: float, next: String) -> void:
	var token := _screen_token
	get_tree().create_timer(seconds).timeout.connect(func():
		if token == _screen_token:
			_show_screen(next))


func _next_after_intro() -> void:
	if screen == "epilepsy" and bool(info.get("splash", true)):
		_show_screen("splash")
	else:
		_show_screen("menu")


func _input(event: InputEvent) -> void:
	if event is InputEventJoypadMotion:
		# стік: одне «натискання», доки його не відпустили (інакше меню летіло б по пунктах)
		for act in ["hv_forward", "hv_back", "hv_left", "hv_right"]:
			if event.is_action(act):
				var on := absf((event as InputEventJoypadMotion).axis_value) >= 0.5 and event.is_action_pressed(act)
				if on and not _axis_held.get(act, false):
					_taps.append(act)
				_axis_held[act] = on
		return
	if event.is_echo() or not event.is_pressed():
		return
	if _binding != "" and event is InputEventKey:
		var code := (event as InputEventKey).physical_keycode
		if code != KEY_ESCAPE and code != KEY_ENTER:
			_rebind(_binding, code)
			_save_settings()
		var act := _binding
		_binding = ""
		for it in menu_items:
			if it["action"] == "bind:" + act:
				it["button"].text = _bind_text(act)
		_screen_frame = Engine.get_process_frames()
		get_viewport().set_input_as_handled()
		return
	for act in ["hv_forward", "hv_back", "hv_left", "hv_right", "hv_accept", "hv_jump", "hv_pause", "hv_restart",
			"hv_interact", "hv_attack", "hv_inventory", "hv_map"]:
		if event.is_action_pressed(act):
			_taps.append(act)
			if act == "hv_jump":
				_jump_tap = true


func _tap(action: String) -> bool:
	return action in _taps


func _unhandled_input(event: InputEvent) -> void:
	# поворот камери мишею: затиснута права кнопка (у будь-якому виді)
	if event is InputEventMouseMotion and (event.button_mask & MOUSE_BUTTON_MASK_RIGHT) and state == "play":
		cam_yaw -= (event as InputEventMouseMotion).relative.x * 0.006
	# заставку й попередження можна пропустити будь-якою клавішею чи клацанням
	if screen in ["epilepsy", "splash"] and event.is_pressed() and not event.is_echo() \
			and (event is InputEventKey or event is InputEventMouseButton):
		_next_after_intro()
		get_viewport().set_input_as_handled()


func _volume_text(key: String) -> String:
	if key == "lang":
		return "Мова:  ◀ Українська ▶" if lang == "uk" else "Language:  ◀ English ▶"
	if key == "fullscreen":
		return "Повний екран:  ◀ %s ▶" % ("так" if settings["fullscreen"] else "ні")
	if key == "quality":
		return "Якість графіки:  ◀ %s ▶" % QUALITY[int(settings["quality"])]
	var label := "Звуки" if key == "sfx" else "Музика"
	return "%s:  ◀ %d%% ▶" % [label, int(round(settings[key] * 100))]


func _apply_display() -> void:
	# якість: тіні, згладжування, роздільність 3D; повний екран — лише у справжньому вікні гри
	var q := int(settings["quality"])
	if sun:
		sun.shadow_enabled = q >= 1
	var vp := get_viewport()
	vp.msaa_3d = Viewport.MSAA_2X if q == 2 else Viewport.MSAA_DISABLED
	vp.scaling_3d_scale = 0.75 if q == 0 else 1.0
	if _hidden or autotest or DisplayServer.get_name() == "headless":
		return
	var want := DisplayServer.WINDOW_MODE_FULLSCREEN if settings["fullscreen"] else DisplayServer.WINDOW_MODE_WINDOWED
	if DisplayServer.window_get_mode() != want:
		DisplayServer.window_set_mode(want)


func _bind_text(act: String) -> String:
	var label := act
	for pair in BIND_ACTIONS:
		if pair[0] == act:
			label = T(str(pair[1]))
	if _binding == act:
		return label + ":  натисніть нову клавішу…"
	var code := int(key_binds.get(act, 0))
	if code == 0 and not (_defaults.get(act, []) as Array).is_empty():
		code = int(_defaults[act][0])
	return "%s:  %s" % [label, OS.get_keycode_string(code) if code else "—"]


func _rebind(act: String, code: int) -> void:
	if not InputMap.has_action(act):
		return
	InputMap.action_erase_events(act)
	var keys := [code]
	for k in _defaults.get(act, []).slice(1):      # запасні клавіші (стрілки) лишаються
		if int(k) != code:
			keys.append(k)
	for k in keys:
		var ev := InputEventKey.new()
		ev.physical_keycode = int(k)
		InputMap.action_add_event(act, ev)
	if _joy.has(act):                      # геймпад лишається, змінюється лише клавіша
		var evs = _joy[act]
		_joy.erase(act)
		_add_joy(act, evs)
	key_binds[act] = code


func _credits_text() -> String:
	var lines := []
	lines.append(title if title != "" else "Гра")
	if _copyright() != "":
		lines.append(_copyright())
	for key in ["site", "contact"]:
		if str(info.get(key, "")) != "":
			lines.append(str(info[key]))
	lines.append("")
	lines.append("Зроблено в Haviton · рушій Godot Engine (MIT)")
	if FileAccess.file_exists(CREDITS_PATH):
		var data = JSON.parse_string(FileAccess.get_file_as_string(CREDITS_PATH))
		var items = data.get("items", data) if typeof(data) == TYPE_DICTIONARY else data
		if typeof(items) == TYPE_ARRAY and not items.is_empty():
			lines.append("")
			lines.append("Ресурси:")
			for it in items:
				if typeof(it) == TYPE_DICTIONARY:
					lines.append("%s — %s (%s, %s)" % [it.get("name", "?"), it.get("author", "?"),
						it.get("license", "?"), it.get("source", "?")])
	return "\n".join(lines)


func _menu_input() -> void:
	if Engine.get_process_frames() == _screen_frame:
		return
	if fb_input and is_instance_valid(fb_input) and fb_input.has_focus():
		if _tap("hv_pause"):         # Esc — вийти з поля коментаря
			fb_input.release_focus()
		return                       # літери йдуть у коментар, а не в меню
	if _binding != "":               # чекаємо справжню клавішу; Esc — скасувати
		if _tap("hv_pause"):
			var act := _binding
			_binding = ""
			for it in menu_items:
				if it["action"] == "bind:" + act:
					it["button"].text = _bind_text(act)
		return
	if menu_items.is_empty():
		if screen in ["epilepsy", "splash"] and (_tap("hv_accept")
				or _tap("hv_jump") or _tap("hv_pause")):
			_next_after_intro()      # клавіші, що прийшли з Haviton
		return
	if _tap("hv_forward"):
		_select(menu_index - 1)
		play_sound("click")
	elif _tap("hv_back"):
		_select(menu_index + 1)
		play_sound("click")
	elif _tap("hv_left") or _tap("hv_right"):
		var it = menu_items[menu_index]
		if it["kind"] == "slider":
			var step := -0.1 if _tap("hv_left") else 0.1
			_change_volume(it, step)
	elif _tap("hv_accept") or _tap("hv_jump"):
		_activate(menu_index)
	elif _tap("hv_pause") and menu_back != "":
		_do(menu_back)


func _rating_text() -> String:
	return "Оцінка:  ◀ %d з 5 ▶" % int(fb["rating"])


func _tag_text(tag: String) -> String:
	return ("●  " if tag in fb["tags"] else "○  ") + tag


func _add_input() -> void:
	var le := LineEdit.new()
	le.placeholder_text = "Коментар (необов'язково): що сподобалось, що ні"
	le.max_length = 300
	le.text = str(fb.get("text", ""))
	le.add_theme_font_size_override("font_size", 16 if _small else 18)
	le.text_changed.connect(func(t): fb["text"] = t)
	le.focus_entered.connect(func(): _send({"type": "game", "event": "text_input", "on": true}))
	le.focus_exited.connect(func(): _send({"type": "game", "event": "text_input", "on": false}))
	le.text_submitted.connect(func(_t):
		le.release_focus()
		_screen_frame = Engine.get_process_frames())
	menu_box.add_child(le)
	fb_input = le
	menu_items.append({"button": le, "action": "comment", "kind": "input"})


func _send_feedback() -> void:
	var entry := {"id": "%x%x" % [Time.get_ticks_usec(), randi() % 65536], "time": Time.get_datetime_string_from_system(),
		"rating": int(fb["rating"]), "tags": fb["tags"].duplicate(), "text": str(fb.get("text", "")).strip_edges(),
		"level": level_index + 1, "level_title": level_title, "version": str(level_doc.get("version", "")),
		"lap": level_doc.get("lap", 0), "deaths": int(Engine.get_meta("hv_deaths_%d" % level_index, 0)), "game": title}
	var items := []
	if FileAccess.file_exists(FEEDBACK_PATH):
		var old = JSON.parse_string(FileAccess.get_file_as_string(FEEDBACK_PATH))
		if typeof(old) == TYPE_ARRAY:
			items = old
	items.append(entry)
	var f := FileAccess.open(FEEDBACK_PATH, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(items, "  "))
		f.close()
	_send({"type": "game", "event": "feedback", "entry": entry})
	fb = {"rating": 4, "tags": [], "text": ""}
	_show_screen("thanks")


func _change_volume(it: Dictionary, step: float) -> void:
	var key: String = it["action"]
	if key == "lang":
		lang = "en" if lang == "uk" else "uk"
		settings["lang"] = lang
		_save_settings()
		_send({"type": "game", "event": "lang", "lang": lang})
		_show_screen("settings")          # перемалювати меню новою мовою
		_select(menu_items.size() - 2)
		return
	if key == "fullscreen" or key == "quality":
		if key == "fullscreen":
			settings["fullscreen"] = not bool(settings["fullscreen"])
		else:
			settings["quality"] = clampi(int(settings["quality"]) + (1 if step > 0 else -1), 0, 2)
		it["button"].text = _volume_text(key)
		_apply_display()
		_save_settings()
		return
	if key == "rating":
		fb["rating"] = clampi(int(fb["rating"]) + (1 if step > 0 else -1), 1, 5)
		it["button"].text = _rating_text()
		return
	settings[key] = clamp(snappedf(settings[key] + step, 0.1), 0.0, 1.0)
	it["button"].text = _volume_text(key)
	_apply_volume()
	_save_settings()


func _activate(i: int) -> void:
	if i < 0 or i >= menu_items.size():
		return
	_select(i)
	play_sound("click", 1.2)
	var it = menu_items[i]
	if it["kind"] == "toggle":
		var tag := str(it["action"]).substr(4)
		if tag in fb["tags"]:
			fb["tags"].erase(tag)
		else:
			fb["tags"].append(tag)
		it["button"].text = _tag_text(tag)
		return
	if it["kind"] == "input":
		it["button"].grab_focus()
		return
	if it["kind"] == "bind":          # чекаємо нову клавішу для цієї дії
		_binding = str(it["action"]).substr(5)
		it["button"].text = _bind_text(_binding)
		return
	if it["action"] in ["fullscreen", "quality"]:
		if it["action"] == "quality" and int(settings["quality"]) >= 2:
			settings["quality"] = -1
		_change_volume(it, 1.0)
		return
	if it["action"] == "rating":     # клік по оцінці — по колу 1…5
		fb["rating"] = 1 if int(fb["rating"]) >= 5 else int(fb["rating"]) + 1
		it["button"].text = _rating_text()
		return
	if it["kind"] == "slider":      # клік мишею по повзунку — по колу +10 %
		var key: String = it["action"]
		settings[key] = 0.0 if settings[key] >= 0.999 else settings[key]
		_change_volume(it, 0.1)
		return
	_do(it["action"])


func _do(action: String) -> void:
	match action:
		"play", "begin", "resume":
			if action == "play" and _needs_chapter_screen():
				_show_screen("chapter")
				return
			if action == "begin":
				Engine.set_meta("hv_ch_seen_%d" % _chapter_of(level_index), true)
				action = "play"
			state = "play"
			_hide_menu()
			if action == "play":
				_show_level_banner()
			_send({"type": "game", "event": "screen", "screen": "play"})
		"next":
			_go_level(level_index + 1, true)
		"new_game":
			DirAccess.remove_absolute(ProjectSettings.globalize_path(SAVE_PATH))
			save_data = {}
			for i in levels.size():
				Engine.remove_meta("hv_cp_%d" % i)
				Engine.remove_meta("hv_ch_seen_%d" % (i + 1))
			for key in Engine.get_meta_list():          # події та кіно — знову, як уперше
				if str(key).begins_with("hv_ev_") or str(key).begins_with("hv_cine_") or str(key).begins_with("hv_told_"):
					Engine.remove_meta(key)
			_go_level(0, true)
		"slide_next":
			_slide += 1
			_show_screen("chapter")
		"levels":
			_show_screen("levels")
		"back_levels":
			_show_screen("menu")
		"keys":
			_show_screen("keys")
		"back_keys":
			_binding = ""
			_show_screen("settings")
		"reset_keys":
			key_binds.clear()
			_setup_input()
			_save_settings()
			var cfg := ConfigFile.new()
			if cfg.load(SETTINGS_PATH) == OK and cfg.has_section("keys"):
				cfg.erase_section("keys")
				cfg.save(SETTINGS_PATH)
			_show_screen("keys")
		"feedback":
			_show_screen("feedback")
		"send_feedback":
			_send_feedback()
		"back_feedback":
			state = _fb_from
			_show_screen(_fb_from, _last_text)
		"open_feedback_dir":
			OS.shell_open(ProjectSettings.globalize_path("user://"))
		"restart":
			_restart()
		"restart_full":            # з самого початку рівня — контрольну точку забуваємо
			Engine.remove_meta("hv_cp_%d" % level_index)
			_restart()
		"to_menu":
			Engine.set_meta("hv_level", level_index)
			get_tree().reload_current_scene()      # новий запуск рівня починається з меню
		"settings":
			_show_screen("settings")
		"credits":
			_show_screen("credits")
		"back_settings", "back_credits":
			_show_screen("pause" if _came_from == "pause" else "menu")
		"quit":
			get_tree().quit()
		_:
			if action.begins_with("level_"):
				var li := int(action.substr(6))
				if li < unlocked:
					_go_level(li, true)
				else:
					play_sound("hit")


# ------------------------------------------------------------------ автоперевірка рівня
func _bot_input() -> Vector2:
	# Бот іде прямо до найближчої цілі й підстрибує, якщо вперся в перешкоду.
	if goals.is_empty():
		return Vector2.ZERO
	var goal: Node3D = goals[0]
	# спершу предмети, без яких не відчинити браму чи ціль
	var needs := []
	for g in gates:
		if is_instance_valid(g["body"]) and not g["requires"] in inventory:
			needs.append(g["requires"])
	var gneed := str(goal.get_meta("requires", ""))
	if gneed != "" and not gneed in inventory:
		needs.append(gneed)
	for it in items:
		if is_instance_valid(it["node"]) and it["item"] in needs:
			goal = it["node"]
			break
	for e in enemies:                 # ворог поруч — бот б'є (перевіряє бій у кожному автотесті)
		if is_instance_valid(e["node"]) and e["node"].global_position.distance_to(player.global_position) < 1.6:
			_attack()
			break
	var aim := goal.global_position
	if not _world.is_empty() and goal == goals[0]:        # дорогою, як людина: від повороту до повороту, а не навпростець крізь персонажів
		var me := Vector2(player.global_position.x, player.global_position.z)
		var g2 := Vector2(aim.x, aim.z)
		var best := 1e9
		for s in _world["plan"]["paths"]:
			if float(s[2]) < 0.57:
				continue
			for p in [s[0], s[1]]:
				var dm := me.distance_to(p)
				if (p as Vector2).distance_to(g2) < me.distance_to(g2) - 1.2 and dm > 1.0 and dm < best:
					best = dm
					aim = Vector3(p.x, aim.y, p.y)
	var d: Vector3 = Basis(Vector3.UP, -_move_yaw()) * (aim - player.global_position)
	if player.is_on_wall() and (player.is_on_floor() or water_depth > 0):
		player.velocity.y = JUMP
		play_sound("jump")
	return Vector2(d.x, d.z).normalized()


func _autotest_step(delta: float) -> void:
	_test_time += delta
	if player and player.global_position.y < -5:
		_report("герой провалився крізь підлогу")
		_finish_test(false)
		return
	if _test_switching:
		return
	if state == "win":
		_next_test_level()
		return
	if _test_time > _test_limit():
		_test_report.append("рівень %d: бот не дійшов до цілі за 20 с (можливо, шлях складний — перевірте самі)"
			% (level_index + 1))
		_next_test_level()


func _next_test_level() -> void:
	# бот проходить усі рівні підряд в одному запуску
	var last := mini(_test_to, levels.size()) if _test_to > 0 else levels.size()
	if level_index + 1 < last:
		_test_switching = true
		Engine.set_meta("hv_test_report", _test_report)
		Engine.set_meta("hv_test_played", sound_stats["played"])
		Engine.set_meta("hv_level", level_index + 1)
		get_tree().reload_current_scene()
	else:
		_finish_test(true)


func _report(text: String) -> void:
	var where := ("рівень %d: " % (level_index + 1)) if levels.size() > 1 else ""
	_test_report.append("ПОМИЛКА: " + where + text)
	push_error("Haviton: " + text)


func _finish_test(ok: bool) -> void:
	var summary := "рівнів: %d, гравець: %s, цілей: %d, патрульних: %d, монет: %d, живих персонажів: %d" % [
		levels.size(), "є" if player else "немає", goal_count, enemies.size(), coins_total, rigs.size()]
	summary += ", звуки: з файлів %d, синтезовано %d, відтворено %d" % [
		sound_stats["files"], sound_stats["synth"], sound_stats["played"]]
	if ok:
		print("HAVITON_AUTOTEST_OK " + summary + " · " + "; ".join(_test_report))
	else:
		print("HAVITON_AUTOTEST_FAIL " + summary + " · " + "; ".join(_test_report))
	get_tree().quit(0 if ok else 1)


# ------------------------------------------------------------------ зв'язок з Haviton
func _bridge(delta: float) -> void:
	ws.poll()
	var st := ws.get_ready_state()
	if st == WebSocketPeer.STATE_OPEN:
		if not connected:
			connected = true
			_send({"type": "hello", "mode": "game", "godot": Engine.get_version_info().get("string", ""),
				"coins_total": coins_total})
			_send({"type": "game", "event": "screen", "screen": screen if screen != "" else "play"})
		while ws.get_available_packet_count() > 0:
			var pkt := ws.get_packet()
			if ws.was_string_packet():
				var cmd = JSON.parse_string(pkt.get_string_from_utf8())
				if typeof(cmd) == TYPE_DICTIONARY:
					_handle(cmd)
		if streaming:
			_frame_timer += delta
			if _awaiting_ack:
				_ack_wait += delta
				if _ack_wait > 1.5:
					_awaiting_ack = false
			elif _frame_timer >= 1.0 / stream_fps:
				_frame_timer = 0.0
				var img := get_viewport().get_texture().get_image()
				if img and not img.is_empty():
					ws.send(img.save_jpg_to_buffer(0.8), WebSocketPeer.WRITE_MODE_BINARY)
					_awaiting_ack = true
					_ack_wait = 0.0
	elif st == WebSocketPeer.STATE_CLOSED and connected:
		get_tree().quit()


func _send(data: Dictionary) -> void:
	if ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
		ws.send_text(JSON.stringify(data))


func _handle(cmd: Dictionary) -> void:
	match str(cmd.get("cmd", "")):
		"ack":
			_awaiting_ack = false
		"key":
			var action := "hv_" + str(cmd.get("action", ""))
			if InputMap.has_action(action):
				# через чергу подій: «щойно натиснуто» спрацює в наступному кадрі, як зі справжньої клавіатури
				var ev := InputEventAction.new()
				ev.action = action
				ev.pressed = bool(cmd.get("pressed", false))
				Input.parse_input_event(ev)
		"restart":
			_restart()
		"text":             # текст із вкладки «Гра» Haviton у поле коментаря
			if fb_input and is_instance_valid(fb_input) and fb_input.has_focus():
				match str(cmd.get("key", "")):
					"backspace":
						var c := fb_input.caret_column
						if c > 0:
							fb_input.delete_text(c - 1, c)
					"enter", "escape":
						fb_input.release_focus()
						_screen_frame = Engine.get_process_frames()
					_:
						fb_input.insert_text_at_caret(str(cmd.get("text", "")))
						fb["text"] = fb_input.text
		"level":            # Haviton відкриває рівень напряму (вкладка «Гра», перевірка)
			_go_level(int(cmd.get("index", 0)), true)
		"resize":
			var size := Vector2i(clampi(int(cmd.get("w", 1280)), 320, 3840), clampi(int(cmd.get("h", 720)), 240, 2160))
			DisplayServer.window_set_size(size)
		"stream":
			streaming = bool(cmd.get("on", true))
			stream_fps = clamp(float(cmd.get("fps", stream_fps)), 1.0, 30.0)
		"quit":
			get_tree().quit()
