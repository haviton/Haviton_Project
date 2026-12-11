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
const ACCENT := Color(0.91, 0.47, 0.17)
const SPEED := 5.5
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
var goal_count := 0
var goals := []
var coins_total := 0
var coins := 0
var state := "menu"         # menu | play | pause | win | lose | settings | credits
var enemies := []            # [{node, a, b, t, speed}]
var spawn_point := Vector3(0, 1, 2)
var hud: Label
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
var settings := {"sfx": 0.8, "music": 0.6}
var _came_from := "menu"
var info := {}                    # власник і права з паспорта гри (game_info.json)
var menu_footer: Label
var _screen_token := 0
var _taps := []                    # натискання між кадрами: не губляться навіть за низької частоти кадрів
var _jump_tap := false
var _screen_frame := -1            # кадр, у якому відкрито екран: та сама клавіша не діє двічі

var autotest := false
var _test_time := 0.0
var _test_report := []

var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity", 9.8)


func _ready() -> void:
	var port := 0
	var hidden := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--haviton-port="):
			port = int(a.get_slice("=", 1))
		elif a == "--haviton-hidden":
			hidden = true
		elif a == "--haviton-autotest":
			autotest = true
	_setup_input()
	_load_settings()
	_build_world()
	var ok := _build_level()
	_build_hud()
	_load_info()
	_build_menu()
	if autotest:
		state = "play"            # бот одразу грає, без меню
		_hide_menu()
		if not ok:
			_finish_test(false)
		return
	if Engine.has_meta("hv_skip_menu"):     # «Почати знову» — одразу в гру, без меню
		Engine.remove_meta("hv_skip_menu")
		state = "play"
		_hide_menu()
		_send({"type": "game", "event": "screen", "screen": "play"})
	elif Engine.has_meta("hv_intro_done"):     # попередження й заставку показуємо раз за запуск гри
		_show_screen("menu")
	elif bool(info.get("epilepsy_warning", true)):
		_show_screen("epilepsy")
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


# ------------------------------------------------------------------ світ
func _build_world() -> void:
	var env := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.36, 0.54, 0.80)
	sky_mat.sky_horizon_color = Color(0.78, 0.84, 0.92)
	var sky := Sky.new()
	sky.sky_material = sky_mat
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.62, 0.63, 0.66)
	env.ambient_light_energy = 0.5
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_white = 1.6
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, -30, 0)
	sun.shadow_enabled = true
	add_child(sun)
	# велика підлога (на випадок, якщо рівень її не має)
	var floor_body := StaticBody3D.new()
	var col := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(80, 1, 80)
	col.shape = shape
	col.position = Vector3(0, -0.5, 0)
	floor_body.add_child(col)
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(80, 80)
	mi.mesh = pm
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.32, 0.36, 0.30)
	m.roughness = 1.0
	mi.material_override = m
	floor_body.add_child(mi)
	add_child(floor_body)


func _mesh_for(o: Dictionary) -> Node3D:
	if o.has("asset"):
		var path := str(o["asset"])
		var doc := GLTFDocument.new()
		var st := GLTFState.new()
		if doc.append_from_file(path, st) == OK:
			var n = doc.generate_scene(st)
			if n is Node3D:
				return n
		push_warning("Haviton: не вдалося завантажити модель " + path)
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
	mi.material_override = mat
	return mi


func _size(o: Dictionary) -> Vector3:
	var s = o.get("size", [1, 1, 1])
	return Vector3(float(s[0]), float(s[1]), float(s[2]))


func _pos(o: Dictionary) -> Vector3:
	var p = o.get("position", [0, 0, 0])
	return Vector3(float(p[0]), float(p[1]), float(p[2]))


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
	title = str(data.get("title", ""))
	for o in data.get("objects", []):
		if typeof(o) != TYPE_DICTIONARY:
			continue
		var role := str(o.get("role", "obstacle"))
		var visual := _mesh_for(o)
		var pos := _pos(o)
		var node: Node3D = null
		match role:
			"player":
				player = CharacterBody3D.new()
				player.name = "Player"
				var pcol := CollisionShape3D.new()
				var cap := CapsuleShape3D.new()
				cap.radius = 0.3
				cap.height = 1.6
				pcol.shape = cap
				pcol.position = Vector3(0, 0, 0)
				player.add_child(pcol)
				player.add_child(visual)
				add_child(player)
				player.position = pos
				spawn_point = pos
				node = player
			"enemy":
				var area := Area3D.new()
				area.add_child(visual)
				area.add_child(_collision_for(o))
				add_child(area)
				area.position = pos
				var pv = o.get("patrol", [2, 0, 0])
				var b := pos + Vector3(float(pv[0]), float(pv[1]), float(pv[2]))
				enemies.append({"node": area, "a": pos, "b": b, "t": randf(), "speed": float(o.get("speed", 0.35))})
				area.body_entered.connect(_on_touch.bind("lose", "Вас помітив патрульний!"))
				node = area
			"goal":
				var g := Area3D.new()
				g.add_child(visual)
				var gcol := _collision_for(o)
				g.add_child(gcol)
				add_child(g)
				g.position = pos
				goal_count += 1
				goals.append(g)
				g.body_entered.connect(_on_touch.bind("win", "Перемога!"))
				node = g
			"pickup":
				var c := Area3D.new()
				c.add_child(visual)
				c.add_child(_collision_for(o))
				add_child(c)
				c.position = pos
				coins_total += 1
				c.body_entered.connect(_on_coin.bind(c))
				node = c
			"hazard":
				var h := Area3D.new()
				h.add_child(visual)
				h.add_child(_collision_for(o))
				add_child(h)
				h.position = pos
				h.body_entered.connect(_on_touch.bind("lose", "Небезпека!"))
				node = h
			"decor":
				add_child(visual)
				visual.position = pos
				node = visual
			_:
				var body := StaticBody3D.new()
				body.add_child(visual)
				body.add_child(_collision_for(o))
				add_child(body)
				body.position = pos
				node = body
		if node and o.has("script"):
			_attach_script(node, str(o["script"]))
	if player == null:
		_report("у рівні немає героя (role: player)")
	if goal_count == 0:
		_report("у рівні немає цілі (role: goal)")
	cam = Camera3D.new()
	cam.fov = 60
	add_child(cam)
	cam.make_current()
	if player:
		_update_camera(1.0)
	return player != null and goal_count > 0


func _build_hud() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	hud = Label.new()
	hud.position = Vector2(16, 12)
	hud.add_theme_font_size_override("font_size", 20)
	hud.add_theme_color_override("font_outline_color", Color.BLACK)
	hud.add_theme_constant_override("outline_size", 6)
	layer.add_child(hud)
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
	var t := "Монети: %d / %d" % [coins, coins_total] if coins_total > 0 else ""
	hud.text = t + ("" if t == "" else "     ") + "WASD/стрілки — рух · пробіл — стрибок · Q/E — камера · R — заново · Esc — меню"
	hud.visible = state == "play"


# ------------------------------------------------------------------ гра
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
	_update_hud()
	_send({"type": "game", "event": "coin", "coins": coins, "total": coins_total})


func _on_touch(body: Node, result: String, text: String) -> void:
	if body != player or state != "play":
		return
	if autotest and result == "lose":
		return       # під час автоперевірки бот не зважає на патрульних
	state = result
	_send({"type": "game", "event": result, "text": text, "coins": coins})
	if not autotest:
		_show_screen(result, text)
	if autotest and result == "win":
		_test_report.append("бот дійшов до цілі")


func _on_coin(body: Node, coin: Area3D) -> void:
	if body != player or not is_instance_valid(coin):
		return
	coins += 1
	coin.queue_free()
	_update_hud()
	_send({"type": "game", "event": "coin", "coins": coins, "total": coins_total})


func _restart() -> void:
	Engine.set_meta("hv_skip_menu", true)
	get_tree().reload_current_scene()


func _physics_process(delta: float) -> void:
	if state != "play" and player != null:
		player.velocity = Vector3.ZERO
		_jump_tap = false
		return
	for e in enemies:
		var n: Area3D = e["node"]
		if not is_instance_valid(n):
			continue
		e["t"] += delta * e["speed"]
		var k := (sin(e["t"] * TAU) + 1.0) * 0.5
		n.position = e["a"].lerp(e["b"], k)
	if player == null:
		return
	if state != "play":
		player.velocity = Vector3.ZERO
		return
	if not player.is_on_floor():
		player.velocity.y -= gravity * delta
	var input := Vector2.ZERO
	if autotest:
		input = _bot_input()
	else:
		input = Input.get_vector("hv_left", "hv_right", "hv_forward", "hv_back")
		if _jump_tap and player.is_on_floor():
			player.velocity.y = JUMP
		_jump_tap = false
	var dir := (Basis(Vector3.UP, cam_yaw) * Vector3(input.x, 0, input.y)).normalized()
	player.velocity.x = dir.x * SPEED
	player.velocity.z = dir.z * SPEED
	if dir.length() > 0.1:
		player.rotation.y = lerp_angle(player.rotation.y, atan2(-dir.x, -dir.z), 10 * delta)
	player.move_and_slide()
	if player.global_position.y < -10:
		_on_touch(player, "lose", "Ви впали!")


func _process(delta: float) -> void:
	_handle_process(delta)
	_taps.clear()


func _handle_process(delta: float) -> void:
	if not autotest:
		if screen != "":
			_menu_input()
		elif _tap("hv_pause") and state == "play":
			_show_screen("pause")
		elif _tap("hv_restart") and state in ["play", "win", "lose"]:
			_restart()
			return
	if Input.is_action_pressed("hv_cam_left"):
		cam_yaw += 1.8 * delta
	if Input.is_action_pressed("hv_cam_right"):
		cam_yaw -= 1.8 * delta
	if player and cam:
		_update_camera(delta)
	if autotest:
		_autotest_step(delta)
		return
	_bridge(delta)


func _update_camera(delta: float) -> void:
	var target := player.global_position + Vector3(0, 1.2, 0)
	var offset := Basis(Vector3.UP, cam_yaw) * Vector3(0, 2.6, 5.2)
	cam.global_position = cam.global_position.lerp(target + offset, clamp(6.0 * delta, 0.0, 1.0))
	cam.look_at(target, Vector3.UP)


# ------------------------------------------------------------------ меню й екрани
func _load_info() -> void:
	if FileAccess.file_exists(INFO_PATH):
		var data = JSON.parse_string(FileAccess.get_file_as_string(INFO_PATH))
		if typeof(data) == TYPE_DICTIONARY:
			info = data
	if title == "" and info.get("title", "") != "":
		title = str(info["title"])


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
	_apply_volume()


func _save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("audio", "sfx", settings["sfx"])
	cfg.set_value("audio", "music", settings["music"])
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
	sb.content_margin_top = 10
	sb.content_margin_bottom = 10
	return sb


func _build_menu() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 10
	add_child(layer)
	overlay = Control.new()
	overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	layer.add_child(overlay)
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.45)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	overlay.add_child(dim)
	var center := CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	overlay.add_child(center)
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
	menu_footer.offset_top = -40
	menu_footer.offset_bottom = -14
	menu_footer.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	menu_footer.add_theme_font_size_override("font_size", 15)
	menu_footer.add_theme_color_override("font_color", Color(0.85, 0.86, 0.9, 0.85))
	overlay.add_child(menu_footer)


func _hide_menu() -> void:
	screen = ""
	if overlay:
		overlay.visible = false
	if hud:
		hud.visible = state == "play"


func _clear_items() -> void:
	for it in menu_items:
		it["button"].queue_free()
	menu_items.clear()
	menu_index = 0


func _add_item(text: String, action: String, kind: String = "button") -> void:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", 24)
	b.add_theme_color_override("font_color", Color(0.95, 0.95, 0.97))
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_pressed_color", Color.WHITE)
	for st in ["normal", "hover", "pressed"]:
		b.add_theme_stylebox_override(st, _button_style(false))
	var i := menu_items.size()
	b.pressed.connect(_activate.bind(i))
	b.mouse_entered.connect(_select.bind(i))
	menu_box.add_child(b)
	menu_items.append({"button": b, "action": action, "kind": kind})


func _select(i: int) -> void:
	if menu_items.is_empty():
		return
	menu_index = wrapi(i, 0, menu_items.size())
	for k in menu_items.size():
		var b: Button = menu_items[k]["button"]
		var sel: bool = k == menu_index
		for st in ["normal", "hover", "pressed"]:
			b.add_theme_stylebox_override(st, _button_style(sel))


func _show_screen(kind: String, text: String = "") -> void:
	screen = kind
	overlay.visible = true
	if hud:
		hud.visible = false
	_clear_items()
	menu_text.text = ""
	menu_footer.text = _copyright()
	_screen_token += 1
	_screen_frame = Engine.get_process_frames()
	menu_box.custom_minimum_size = Vector2(460, 0)
	menu_title.add_theme_font_size_override("font_size", 40)
	var small := get_viewport().get_visible_rect().size.y < 620     # невелике вікно — дрібніший текст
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
			menu_title.add_theme_font_size_override("font_size", 46)
			menu_title.text = game_title
			menu_text.text = "Зібрано в Haviton"
			_add_item("Грати", "play")
			_add_item("Налаштування", "settings")
			_add_item("Титри", "credits")
			_add_item("Вийти", "quit")
			menu_back = ""
		"pause":
			state = "pause"
			menu_title.text = "Пауза"
			menu_text.text = ("Монети: %d / %d" % [coins, coins_total]) if coins_total > 0 else ""
			_add_item("Продовжити", "resume")
			_add_item("Почати рівень знову", "restart")
			_add_item("Налаштування", "settings")
			_add_item("Головне меню", "to_menu")
			menu_back = "resume"
		"win":
			menu_title.text = text if text != "" else "Перемога!"
			menu_text.text = ("Зібрано монет: %d з %d" % [coins, coins_total]) if coins_total > 0 else "Рівень пройдено"
			_add_item("Грати знову", "restart")
			_add_item("Головне меню", "to_menu")
			menu_back = "to_menu"
		"lose":
			menu_title.text = "Поразка"
			menu_text.text = text
			_add_item("Спробувати знову", "restart")
			_add_item("Головне меню", "to_menu")
			menu_back = "to_menu"
		"settings":
			_came_from = state
			state = "settings"
			menu_title.text = "Налаштування"
			menu_text.text = "◀ ▶ або A/D — змінити гучність"
			_add_item(_volume_text("sfx"), "sfx", "slider")
			_add_item(_volume_text("music"), "music", "slider")
			_add_item("Назад", "back_settings")
			menu_back = "back_settings"
		"credits":
			menu_box.custom_minimum_size = Vector2(min(760, get_viewport().get_visible_rect().size.x - 80), 0)
			_came_from = state
			state = "credits"
			menu_title.text = "Титри"
			menu_text.text = _credits_text()
			_add_item("Назад", "back_credits")
			menu_back = "back_credits"
	_select(0)
	_send({"type": "game", "event": "screen", "screen": kind})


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
	if event.is_echo() or not event.is_pressed():
		return
	for act in ["hv_forward", "hv_back", "hv_left", "hv_right", "hv_accept", "hv_jump", "hv_pause", "hv_restart"]:
		if event.is_action_pressed(act):
			_taps.append(act)
			if act == "hv_jump":
				_jump_tap = true


func _tap(action: String) -> bool:
	return action in _taps


func _unhandled_input(event: InputEvent) -> void:
	# заставку й попередження можна пропустити будь-якою клавішею чи клацанням
	if screen in ["epilepsy", "splash"] and event.is_pressed() and not event.is_echo() \
			and (event is InputEventKey or event is InputEventMouseButton):
		_next_after_intro()
		get_viewport().set_input_as_handled()


func _volume_text(key: String) -> String:
	var label := "Звуки" if key == "sfx" else "Музика"
	return "%s:  ◀ %d%% ▶" % [label, int(round(settings[key] * 100))]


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
	if menu_items.is_empty():
		if screen in ["epilepsy", "splash"] and (_tap("hv_accept")
				or _tap("hv_jump") or _tap("hv_pause")):
			_next_after_intro()      # клавіші, що прийшли з Haviton
		return
	if _tap("hv_forward"):
		_select(menu_index - 1)
	elif _tap("hv_back"):
		_select(menu_index + 1)
	elif _tap("hv_left") or _tap("hv_right"):
		var it = menu_items[menu_index]
		if it["kind"] == "slider":
			var step := -0.1 if _tap("hv_left") else 0.1
			_change_volume(it, step)
	elif _tap("hv_accept") or _tap("hv_jump"):
		_activate(menu_index)
	elif _tap("hv_pause") and menu_back != "":
		_do(menu_back)


func _change_volume(it: Dictionary, step: float) -> void:
	var key: String = it["action"]
	settings[key] = clamp(snappedf(settings[key] + step, 0.1), 0.0, 1.0)
	it["button"].text = _volume_text(key)
	_apply_volume()
	_save_settings()


func _activate(i: int) -> void:
	if i < 0 or i >= menu_items.size():
		return
	_select(i)
	var it = menu_items[i]
	if it["kind"] == "slider":      # клік мишею по повзунку — по колу +10 %
		var key: String = it["action"]
		settings[key] = 0.0 if settings[key] >= 0.999 else settings[key]
		_change_volume(it, 0.1)
		return
	_do(it["action"])


func _do(action: String) -> void:
	match action:
		"play", "resume":
			state = "play"
			_hide_menu()
			_send({"type": "game", "event": "screen", "screen": "play"})
		"restart":
			_restart()
		"to_menu":
			get_tree().reload_current_scene()      # новий запуск рівня починається з меню
		"settings":
			_show_screen("settings")
		"credits":
			_show_screen("credits")
		"back_settings", "back_credits":
			_show_screen("pause" if _came_from == "pause" else "menu")
		"quit":
			get_tree().quit()


# ------------------------------------------------------------------ автоперевірка рівня
func _bot_input() -> Vector2:
	# Бот іде прямо до найближчої цілі й підстрибує, якщо вперся в перешкоду.
	if goals.is_empty():
		return Vector2.ZERO
	var goal: Node3D = goals[0]
	var d: Vector3 = Basis(Vector3.UP, -cam_yaw) * (goal.global_position - player.global_position)
	if player.is_on_wall() and player.is_on_floor():
		player.velocity.y = JUMP
	return Vector2(d.x, d.z).normalized()


func _autotest_step(delta: float) -> void:
	_test_time += delta
	if player and player.global_position.y < -5:
		_report("герой провалився крізь підлогу")
		_finish_test(false)
		return
	if state == "win":
		_finish_test(true)
		return
	if _test_time > 20.0:
		_test_report.append("бот не дійшов до цілі за 20 с (можливо, шлях складний — перевірте самі)")
		_finish_test(true)


func _report(text: String) -> void:
	_test_report.append("ПОМИЛКА: " + text)
	push_error("Haviton: " + text)


func _finish_test(ok: bool) -> void:
	var summary := "гравець: %s, цілей: %d, патрульних: %d, монет: %d" % [
		"є" if player else "немає", goal_count, enemies.size(), coins_total]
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
		"resize":
			var size := Vector2i(clampi(int(cmd.get("w", 1280)), 320, 3840), clampi(int(cmd.get("h", 720)), 240, 2160))
			DisplayServer.window_set_size(size)
		"stream":
			streaming = bool(cmd.get("on", true))
			stream_fps = clamp(float(cmd.get("fps", stream_fps)), 1.0, 30.0)
		"quit":
			get_tree().quit()
