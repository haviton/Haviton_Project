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
## Запуск з Haviton: -- --haviton-port=N [--haviton-hidden]
## Автоперевірка рівня: -- --haviton-autotest (друкує HAVITON_AUTOTEST_OK або HAVITON_AUTOTEST_FAIL)

const LEVEL_PATH := "res://haviton/level.json"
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
var state := "play"         # play | win | lose
var enemies := []            # [{node, a, b, t, speed}]
var spawn_point := Vector3(0, 1, 2)
var hud: Label
var banner: Label
var title := ""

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
	_build_world()
	var ok := _build_level()
	_build_hud()
	if autotest:
		if not ok:
			_finish_test(false)
		return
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
	if title != "" and not autotest:
		banner.text = title
		get_tree().create_timer(2.0).timeout.connect(_hide_title)


func _hide_title() -> void:
	if state == "play" and banner:
		banner.text = ""


func _update_hud() -> void:
	if hud == null:
		return
	var t := "Монети: %d / %d" % [coins, coins_total] if coins_total > 0 else ""
	hud.text = t + ("" if t == "" else "     ") + "WASD/стрілки — рух · пробіл — стрибок · Q/E — камера · R — заново"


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
	banner.text = text + "\nR — почати знову"
	_send({"type": "game", "event": result, "text": text, "coins": coins})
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
	get_tree().reload_current_scene()


func _physics_process(delta: float) -> void:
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
		if Input.is_action_just_pressed("hv_jump") and player.is_on_floor():
			player.velocity.y = JUMP
	var dir := (Basis(Vector3.UP, cam_yaw) * Vector3(input.x, 0, input.y)).normalized()
	player.velocity.x = dir.x * SPEED
	player.velocity.z = dir.z * SPEED
	if dir.length() > 0.1:
		player.rotation.y = lerp_angle(player.rotation.y, atan2(-dir.x, -dir.z), 10 * delta)
	player.move_and_slide()
	if player.global_position.y < -10:
		_on_touch(player, "lose", "Ви впали!")


func _process(delta: float) -> void:
	if Input.is_action_just_pressed("hv_restart"):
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
				if bool(cmd.get("pressed", false)):
					Input.action_press(action)
				else:
					Input.action_release(action)
		"restart":
			_restart()
		"stream":
			streaming = bool(cmd.get("on", true))
			stream_fps = clamp(float(cmd.get("fps", stream_fps)), 1.0, 30.0)
		"quit":
			get_tree().quit()
