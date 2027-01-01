extends Node
## Кіно перед рівнем, польоти й плавання, обхід перешкод, речі з фізикою та звуки в просторі.

const House = preload("res://haviton/house.gd")
const Models = preload("res://haviton/ride_models.gd")
const Director = preload("res://haviton/director.gd")
const Events = preload("res://haviton/events.gd")
const SHOT := 4.0                 # секунд на один кадр
const CELL := 0.5                 # клітинка сітки обходу

var game
var riding := false
var cinema := false
var shots := []                   # [{text, who}]
var rides := []
var bodies := []                  # речі з фізикою
var _cam: Camera3D
var _layer: CanvasLayer
var _caption: Label
var _hud := []
var _t := 0.0
var _i := 0
var _grid: AStarGrid2D
var _sounds := []                 # [{player, wait}]
var events                        # події за сценарієм (events.gd)


func setup(g, lv: Dictionary) -> void:
	game = g
	process_priority = 900
	events = Events.new()
	add_child(events)
	events.setup(g, self, lv)
	var src = lv.get("shots", [])
	if typeof(src) != TYPE_ARRAY or (src as Array).is_empty():     # стара гра: кадри з кроків завдання
		src = []
		for st in lv.get("quest_steps", []):
			if typeof(st) == TYPE_DICTIONARY and str(st.get("talk", "")) != "":
				src.append({"text": str(st.get("text", "")), "who": str(st.get("talk", ""))})
	for s in src:
		if typeof(s) == TYPE_DICTIONARY and str(s.get("text", "")) != "" and shots.size() < 5:
			shots.append(s)


# ------------------------------------------------------------------ кіно
func _wanted() -> bool:
	if shots.is_empty() or game.autotest or game.state != "play" or game.screen != "" or game.player == null:
		return false
	if OS.get_environment("HAVITON_NO_CINEMA") != "":     # перевірка меню натискає клавіші сама
		return false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--haviton-shot="):
			return false
	return not Engine.has_meta("hv_cine_%d" % game.level_index)


func _start_cinema() -> void:
	Engine.set_meta("hv_cine_%d" % game.level_index, true)
	cinema = true
	game.state = "cinema"
	_i = 0
	_t = 0.0
	_cam = Camera3D.new()
	_cam.fov = 55
	game.add_child(_cam)
	_cam.make_current()
	_hud = game.get_children().filter(func(c): return c is CanvasLayer and c.visible)
	for c in _hud:                                  # на час кіно написи гри ховаються
		c.visible = false
	_layer = CanvasLayer.new()
	_layer.layer = 20
	game.add_child(_layer)
	for top in [true, false]:                      # чорні смуги, як у кіно
		var bar := ColorRect.new()
		bar.color = Color.BLACK
		bar.set_anchors_preset(Control.PRESET_TOP_WIDE if top else Control.PRESET_BOTTOM_WIDE)
		if top:
			bar.offset_bottom = 60
		else:
			bar.offset_top = -110
		_layer.add_child(bar)
	_caption = Label.new()
	_caption.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	_caption.offset_top = -104
	_caption.offset_left = 40
	_caption.offset_right = -40
	_caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_caption.add_theme_font_size_override("font_size", 24)
	_layer.add_child(_caption)
	_show_shot()


func _actor(who: String) -> Node3D:
	var key := who.strip_edges().to_lower()
	for n in game.npcs:
		var name := str(n["name"]).strip_edges().to_lower()
		if key != "" and (name in key or key in name) and is_instance_valid(n["node"]):
			return n["node"]
	return game.player


# ------------------------------------------------------------------ голос
func speak(line: String, who: String = "") -> void:
	## Озвучення голосом самої системи (Windows/macOS). Нема потрібної мови — тиша, текст на екрані лишається.
	if game.autotest or line.strip_edges() in ["", "…"]:
		return
	if not ProjectSettings.get_setting_with_override("audio/general/text_to_speech") or not DisplayServer.has_feature(DisplayServer.FEATURE_TEXT_TO_SPEECH):
		return
	var lang := "uk" if RegEx.create_from_string("[а-яіїєґА-ЯІЇЄҐ]").search(line) else "en"
	var voices := DisplayServer.tts_get_voices_for_language(lang)
	if voices.is_empty():
		return
	var name := who.to_lower()
	var pitch := 1.0
	if "жаб" in name or "кріт" in name or "крот" in name or "ведм" in name or "вовк" in name:
		pitch = 0.75
	elif "миш" in name or "дюймов" in name or "пташ" in name or "ластів" in name or "дитин" in name:
		pitch = 1.35
	elif who != "":
		pitch = 0.9 + float(absi(who.hash()) % 5) * 0.08     # у кожного персонажа свій відтінок
	var bus := AudioServer.get_bus_index("SFX")
	var level := 1.0 if bus < 0 else (0.0 if AudioServer.is_bus_mute(bus) else db_to_linear(AudioServer.get_bus_volume_db(bus)))
	DisplayServer.tts_stop()
	DisplayServer.tts_speak(line, voices[0], int(clampf(level, 0.0, 1.0) * 100.0), pitch)


func hush() -> void:
	if ProjectSettings.get_setting_with_override("audio/general/text_to_speech") and DisplayServer.has_feature(DisplayServer.FEATURE_TEXT_TO_SPEECH):
		DisplayServer.tts_stop()


func _show_shot() -> void:
	var shot_who := str(shots[_i].get("who", ""))
	speak(str(shots[_i]["text"]))
	var actor := _actor(shot_who)
	if actor != game.player:
		Director.gesture(actor, str(shots[_i]["text"]))
	_caption.text = game.T(str(shots[_i]["text"])) + "\n" + game.T("Пробіл чи дотик — далі")


func _next_shot() -> void:
	_i += 1
	_t = 0.0
	if _i >= shots.size():
		stop_cinema()
	else:
		_show_shot()


func _end_cinema() -> void:
	cinema = false
	hush()
	for c in _hud:
		c.visible = true
	_layer.queue_free()
	_cam.queue_free()
	game.cam.make_current()


func stop_cinema() -> void:
	if not cinema:
		return
	_end_cinema()
	game.state = "play"
	game._show_level_banner()


func _move_cinema(delta: float) -> void:
	_t += delta
	var who := _actor(str(shots[_i].get("who", "")))
	var target := who.global_position + Vector3(0, 0.5, 0)
	var k := smoothstep(0.0, 1.0, _t / SHOT)
	var angle := (0.7 if _i % 2 == 0 else -0.7) * (1.0 - k) + PI * float(_i % 2) * 0.15
	var dist := lerpf(5.5, 2.8, k)
	var pos := target + Basis(Vector3.UP, who.global_rotation.y + angle) * Vector3(0, lerpf(2.4, 1.0, k), -dist)
	if not game.house.is_empty() and House.inside(game.house, target):
		pos = House.keep_in(game.house, pos, target)
		House.update(game.house, pos)
	_cam.global_position = pos
	_cam.look_at(target, Vector3.UP)
	if _t >= SHOT:
		_next_shot()


func _input(event: InputEvent) -> void:
	if cinema and event.is_pressed() and not event.is_echo() \
			and (event is InputEventKey or event is InputEventMouseButton or event is InputEventScreenTouch or event is InputEventJoypadButton):
		if event is InputEventKey and (event as InputEventKey).keycode == KEY_ESCAPE:
			_i = shots.size()
		_next_shot()
		get_viewport().set_input_as_handled()


# ------------------------------------------------------------------ польоти й плавання
func _piece(parent: Node3D, mesh: Mesh, color: Color, pos: Vector3, size := Vector3.ONE, rot := Vector3.ZERO) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	mi.material_override = m
	mi.position = pos
	mi.scale = size
	mi.rotation = rot
	parent.add_child(mi)


func make_ride(o: Dictionary, pos: Vector3) -> Node3D:
	var bird := str(o.get("ride", "leaf")) == "bird"
	var area := Area3D.new()
	var look := Node3D.new()
	area.add_child(look)
	if bird:
		Models.swallow(look)
	else:
		Models.lily(look)
	var cs := CollisionShape3D.new()
	var sh := CylinderShape3D.new()
	sh.radius = 0.9
	sh.height = 1.6
	cs.shape = sh
	cs.position = Vector3(0, 0.8, 0)
	area.add_child(cs)
	game.add_child(area)
	area.position = Vector3(pos.x, 0.0, pos.z)
	var to = o.get("to", [pos.x, 0, pos.z - 8])
	var r := {"node": area, "look": look, "bird": bird, "from": area.position,
		"to": Vector3(float(to[0]), 0.0, float(to[2])), "t": 0.0, "done": false}
	rides.append(r)
	if not game.autotest:
		area.body_entered.connect(func(body):
			if body == game.player and game.state == "play" and not riding and not r["done"]:
				_board(r))
	return area


var _ride := {}


func _board(r: Dictionary) -> void:
	_ride = r
	riding = true
	game.play_sound("jump", 0.8)
	game._hint("Летимо!" if r["bird"] else "Пливемо!", 2.0)


func _move_ride(delta: float) -> void:
	var from: Vector3 = _ride["from"]
	var to: Vector3 = _ride["to"]
	var dur := clampf(from.distance_to(to) / 3.0, 3.0, 9.0)
	_ride["t"] = minf(float(_ride["t"]) + delta / dur, 1.0)
	var k := smoothstep(0.0, 1.0, float(_ride["t"]))
	var p := from.lerp(to, k)
	if _ride["bird"]:
		p.y = sin(PI * k) * 6.0
		for n in ["WingL", "WingR"]:
			var w: Node3D = (_ride["look"] as Node3D).get_node(n)
			w.rotation.z = sin(Time.get_ticks_msec() * 0.012) * 0.6 * (1.0 if n == "WingL" else -1.0)
	else:
		p.y = 0.05 + sin(Time.get_ticks_msec() * 0.004) * 0.04
	var dir := to - from
	var yaw := atan2(-dir.x, -dir.z)
	(_ride["node"] as Node3D).global_position = p
	(_ride["node"] as Node3D).rotation.y = yaw
	game.player.global_position = p + Vector3(0, 1.5 if _ride["bird"] else 1.0, 0)
	game.player.rotation.y = yaw
	game.player.velocity = Vector3.ZERO
	game.cam_yaw = lerp_angle(game.cam_yaw, yaw, 3.0 * delta)
	if float(_ride["t"]) >= 1.0:
		riding = false
		_ride["done"] = true
		var side := Basis(Vector3.UP, yaw) * Vector3(1.6, 0, 0)        # зійти на берег поруч
		game.player.global_position = to + side + Vector3(0, 1.0, 0)


# ------------------------------------------------------------------ обхід перешкод
func build_grid(objects: Array) -> void:
	var area := Rect2()
	var first := true
	for o in objects:
		var p := Vector2(float(o.get("position", [0, 0, 0])[0]), float(o.get("position", [0, 0, 0])[2]))
		area = Rect2(p, Vector2.ZERO) if first else area.expand(p)
		first = false
	area = area.grow(5.0)
	area = area.intersection(Rect2(-120, -200, 240, 400))
	_grid = AStarGrid2D.new()
	_grid.region = Rect2i(Vector2i((area.position / CELL).floor()), Vector2i((area.size / CELL).ceil()) + Vector2i.ONE)
	_grid.cell_size = Vector2(CELL, CELL)
	_grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	_grid.update()
	for o in objects:
		var role := str(o.get("role", "obstacle"))
		var s: Vector3 = game._size(o)
		if not (role == "obstacle" or (role == "decor" and s.y > 0.8 and maxf(s.x, s.z) <= 4.0)):
			continue
		if s.y <= 0.4 or maxf(s.x, s.z) > 14.0 or str(o.get("requires", "")) != "" or movable(o):
			continue
		var p: Vector3 = game._pos(o)
		_block(Rect2(p.x - s.x * 0.5, p.z - s.z * 0.5, s.x, s.z).grow(0.3))


func free_at(p: Vector3) -> bool:
	var c := Vector2i((Vector2(p.x, p.z) / CELL).round())
	return _grid == null or not _grid.is_in_boundsv(c) or not _grid.is_point_solid(c)


func _block(r: Rect2) -> void:
	var a := Vector2i((r.position / CELL).round())
	var b := Vector2i((r.end / CELL).round())
	for x in range(a.x, b.x + 1):
		for y in range(a.y, b.y + 1):
			if _grid.is_in_boundsv(Vector2i(x, y)):
				_grid.set_point_solid(Vector2i(x, y))


func steer(who: Dictionary, from: Vector3, to: Vector3) -> Vector3:
	## Напрям до цілі в обхід стін і меблів.
	var direct := to - from
	direct.y = 0.0
	direct = direct.normalized()
	if _grid == null:
		return direct
	var now := Engine.get_physics_frames() * 1000 / Engine.physics_ticks_per_second + 1000      # час гри: на повільному планшеті — той самий
	if now - int(who.get("path_at", 0)) > 300:
		var a := Vector2i((Vector2(from.x, from.z) / CELL).round())
		var b := Vector2i((Vector2(to.x, to.z) / CELL).round())
		who["path_at"] = now
		who["path"] = _grid.get_id_path(a, b, true) if _grid.is_in_boundsv(a) and _grid.is_in_boundsv(b) else []
	var path = who.get("path", [])
	for c in path:
		var d := Vector3(c.x * CELL - from.x, 0, c.y * CELL - from.z)
		if d.length() > CELL * 0.8:
			return d.normalized() if path.size() > 2 else direct
	return direct


# ------------------------------------------------------------------ речі з фізикою
const MOVABLE := ["горщ", "глеч", "horsh", "hlech", "glech", "яблу", "yabl", "м'яч", "miach", "myach", "камін", "kamin",
	"боч", "bochk", "ящик", "yashch", "відр", "vidr", "гарбуз", "garbuz", "harbuz"]
const BREAKS := ["горщ", "глеч", "horsh", "hlech", "glech"]


func _named(o: Dictionary, words: Array) -> bool:
	var t := (str(o.get("id", "")) + " " + str(o.get("name", ""))).to_lower()
	return words.any(func(w): return w in t)


func movable(o: Dictionary) -> bool:
	var s: Vector3 = game._size(o)
	return str(o.get("role", "obstacle")) in ["obstacle", "decor"] and _named(o, MOVABLE) \
		and maxf(s.x, maxf(s.y, s.z)) <= 1.0 and not o.has("script") and str(o.get("requires", "")) == ""


func make_thing(o: Dictionary, pos: Vector3) -> RigidBody3D:
	var body := RigidBody3D.new()
	body.mass = 1.5
	var plain: bool = str(o.get("shape", "box")) in ["box", "cylinder", "sphere"] and not o.has("asset")
	if plain and _named(o, BREAKS):                  # горщик — горщиком, а не трубою
		body.add_child(game._mesh_for(o.merged({"shape": "jug"}, true)))
	elif plain and _named(o, ["гарбуз", "harbuz", "garbuz"]):
		var look := Node3D.new()
		Models.pumpkin(look, game._size(o))
		body.add_child(look)
	else:
		body.add_child(game._mesh_for(o))
	body.add_child(game._collision_for(o))
	body.set_meta("breaks", _named(o, BREAKS))
	game.add_child(body)
	body.position = pos + Vector3(0, 0.02, 0)
	bodies.append(body)
	return body


func push() -> void:
	## Герой штовхає все, у що вперся.
	var p: CharacterBody3D = game.player
	for i in p.get_slide_collision_count():
		var hit := p.get_slide_collision(i)
		var b = hit.get_collider()
		if b is RigidBody3D:
			var n := -hit.get_normal()
			n.y = 0.0
			b.apply_central_impulse(n.normalized() * 0.8)


func strike(fwd: Vector3) -> void:
	## Удар героя: горщики б'ються на черепки, решта відлітає.
	for b in bodies.duplicate():
		if not is_instance_valid(b):
			continue
		var d: Vector3 = b.global_position - game.player.global_position
		d.y = 0.0
		if d.length() > 1.8 or (d.length() > 0.7 and fwd.dot(d.normalized()) < 0.25):
			continue
		if b.get_meta("breaks"):
			bodies.erase(b)
			_shards(b.global_position)
			b.queue_free()
			game.play_sound("hit", 1.8)
		else:
			b.apply_central_impulse(fwd * 5.0 + Vector3.UP * 3.0)


func _shards(at: Vector3) -> void:
	for i in 7:
		var s := RigidBody3D.new()
		s.collision_layer = 0                   # черепки не заважають ходити
		s.mass = 0.2
		var size := Vector3(0.14, 0.05, 0.11)
		var box := BoxMesh.new()
		box.size = size
		_piece(s, box, Color(0.66, 0.33, 0.18), Vector3.ZERO)
		var cs := CollisionShape3D.new()
		var sh := BoxShape3D.new()
		sh.size = size
		cs.shape = sh
		s.add_child(cs)
		game.add_child(s)
		s.global_position = at + Vector3(randf_range(-0.2, 0.2), randf_range(0.1, 0.4), randf_range(-0.2, 0.2))
		s.apply_central_impulse(Vector3(randf_range(-0.4, 0.4), randf_range(0.3, 0.8), randf_range(-0.4, 0.4)))
		get_tree().create_timer(4.0).timeout.connect(s.queue_free)


# ------------------------------------------------------------------ звуки в просторі
const VOICES := {"frog": ["жаб", "frog", "zhab"], "mouse": ["миш", "mouse", "mysh"], "bird": ["ластів", "пташ", "горобе", "swallow", "bird", "lastiv"],
	"bug": ["жук", "хрущ", "бджол", "beetle", "zhuk"], "cat": ["кіт", "кішк", "cat", "kit_", "kishk"], "dog": ["пес", "собак", "dog", "sobak"]}


func voice_for(node: Node3D, o: Dictionary) -> void:
	var t := " " + (str(o.get("id", "")) + " " + str(o.get("name", "")) + " " + str(o.get("animal", ""))).to_lower()
	for kind in VOICES:
		for w in VOICES[kind]:
			if (" " + w) in t or ("_" + w) in t:
				var p := AudioStreamPlayer3D.new()
				p.stream = _voice_stream(kind)
				p.bus = "SFX"
				p.max_distance = 16.0
				p.unit_size = 3.0
				node.add_child(p)
				_sounds.append({"player": p, "wait": randf_range(1.0, 4.0)})
				return


func _voice_stream(kind: String) -> AudioStreamWAV:
	var rate := 22050
	var buf := PackedFloat32Array()
	buf.resize(int(rate * 0.8))
	match kind:
		"frog":
			for at in [0.0, 0.3]:
				buf = game._tone(buf, rate, at, 0.2, 180.0, 130.0, 0.5, 1)
		"mouse":
			for at in [0.0, 0.14, 0.3]:
				buf = game._tone(buf, rate, at, 0.08, 2400.0, 3100.0, 0.3, 0)
		"bird":
			for at in [0.0, 0.16, 0.42]:
				buf = game._tone(buf, rate, at, 0.12, 2600.0, 4200.0, 0.3, 0)
		"bug":
			buf = game._tone(buf, rate, 0.0, 0.7, 150.0, 165.0, 0.3, 3, 0.1, 0.4)
		"cat":
			buf = game._tone(buf, rate, 0.0, 0.6, 700.0, 450.0, 0.35, 2, 0.08, 1.0)
		"dog":
			for at in [0.0, 0.28]:
				buf = game._tone(buf, rate, at, 0.16, 420.0, 230.0, 0.5, 3)
	return game._wav(buf, rate)


# ------------------------------------------------------------------ кожен кадр
func _physics_process(delta: float) -> void:
	if riding and game.state == "play" and game.player:
		_move_ride(delta)


func _process(delta: float) -> void:
	if cinema:
		if game.state != "cinema":                # відкрили меню чи заставку — кіно закінчено
			_end_cinema()
		elif game._tap("hv_accept") or game._tap("hv_jump"):   # клавіші з Haviton
			_next_shot()
		else:
			_move_cinema(delta)
		return
	if game == null:
		return
	if _wanted():
		_start_cinema()
		return
	if game.state != "play":
		return
	for s in _sounds:
		s["wait"] = float(s["wait"]) - delta
		if float(s["wait"]) <= 0.0 and is_instance_valid(s["player"]):
			(s["player"] as AudioStreamPlayer3D).play()
			s["wait"] = randf_range(2.5, 6.0)
