extends Node3D
## Haviton Viewer — живий зв'язок станції Haviton з Godot.
## Цей файл створює й оновлює станція Haviton. Не змінюйте його вручну.
##
## Godot з'єднується з Haviton через WebSocket (лише 127.0.0.1), надсилає кадри сцени
## й повідомлення, а від Haviton приймає команди: додати модель, обертати камеру тощо.

const BRIDGE_VERSION := 2
const Props = preload("res://haviton/props.gd")
const World = preload("res://haviton/world.gd")

var ws := WebSocketPeer.new()
var connected := false
var streaming := true
var stream_fps := 10.0
var _frame_timer := 0.0
var _awaiting_ack := false      # чекаємо, поки Haviton покаже попередній кадр
var _ack_wait := 0.0

var cam: Camera3D
var yaw := -35.0
var pitch := -20.0
var distance := 6.0
var target := Vector3(0, 0.5, 0)
var models := {}   # id -> Node3D
var _env: Environment
var _sky: ProceduralSkyMaterial
var _sun: DirectionalLight3D
var world := {}    # світ довкола рівня (world.gd) — той самий, що у грі: земля, стежки, трава, гаї, хати
var ground: MeshInstance3D
var _awake := 0.0              # секунди, поки сцена малюється постійно (після команд Haviton)
var _sel := ""                 # об'єкт, який людина пересуває мишею
var _sel_plane := 0.0
var _sel_off := Vector3.ZERO
var _sel_mark: MeshInstance3D
const FIXED_ROLES := ["terrain", "ground", "water"]

const GRID_SHADER := """
shader_type spatial;
uniform vec3 base_color = vec3(0.30, 0.31, 0.33);
uniform vec3 line_color = vec3(0.46, 0.47, 0.50);
uniform vec3 axis_x = vec3(0.85, 0.30, 0.32);
uniform vec3 axis_z = vec3(0.30, 0.52, 0.90);
void fragment() {
	vec3 wp = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec2 g = abs(fract(wp.xz - 0.5) - 0.5) / max(fwidth(wp.xz), vec2(0.0001));
	float line = 1.0 - min(min(g.x, g.y), 1.0);
	vec3 col = mix(base_color, line_color, line * 0.6);
	float ax = 1.0 - min(abs(wp.z) / max(fwidth(wp.z) * 1.5, 0.0001), 1.0);
	float az = 1.0 - min(abs(wp.x) / max(fwidth(wp.x) * 1.5, 0.0001), 1.0);
	col = mix(col, axis_x, ax);
	col = mix(col, axis_z, az);
	ALBEDO = col;
	ROUGHNESS = 1.0;
	SPECULAR = 0.05;
}
"""


func _ready() -> void:
	var port := 0
	var hidden := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--haviton-port="):
			port = int(a.get_slice("=", 1))
		elif a == "--haviton-hidden":
			hidden = true
	_build_world()
	# Перегляд сцени не потребує 60+ кадрів: економимо процесор комп'ютера.
	Engine.max_fps = 20 if hidden else 30
	# Малюємо лише коли сцена змінюється (нова модель, поворот камери) — у спокої Godot майже не їсть процесор.
	OS.low_processor_usage_mode = true
	if hidden:
		# Вікно Godot ховається за межами екрана: картинку показує Haviton.
		DisplayServer.window_set_position(Vector2i(-32000, -32000))
	if port > 0:
		ws.outbound_buffer_size = 1 << 23
		ws.inbound_buffer_size = 1 << 20
		var url := "ws://127.0.0.1:%d" % port
		var err := ws.connect_to_url(url)
		print("[Haviton] з'єднання з ", url, " → код ", err)
	else:
		print("[Haviton] запущено без Haviton (немає --haviton-port)")


func _build_world() -> void:
	var env := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.38, 0.55, 0.80)
	sky_mat.sky_horizon_color = Color(0.78, 0.84, 0.92)
	sky_mat.ground_horizon_color = Color(0.62, 0.64, 0.68)
	sky_mat.ground_bottom_color = Color(0.25, 0.26, 0.29)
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
	sun.rotation_degrees = Vector3(-50, -35, 0)
	sun.light_energy = 1.0
	sun.shadow_enabled = true
	add_child(sun)
	if World.ready():                       # те саме світло й небо, що у грі
		World.light(env, sky_mat, sun)
		_env = env
		_sky = sky_mat
		_sun = sun
		sun.directional_shadow_max_distance = 140.0

	ground = MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(60, 60)
	ground.mesh = plane
	var sh := Shader.new()
	sh.code = GRID_SHADER
	var mat := ShaderMaterial.new()
	mat.shader = sh
	ground.material_override = mat
	ground.name = "HavitonGround"
	add_child(ground)

	cam = Camera3D.new()
	cam.fov = 55
	add_child(cam)
	cam.make_current()
	_update_camera()


func _update_camera() -> void:
	var orbit := Basis.from_euler(Vector3(deg_to_rad(pitch), deg_to_rad(yaw), 0))
	cam.global_transform = Transform3D(orbit, target + orbit.z * distance)
	_cutaway()


static func part_of_room(id: String) -> String:
	## Стеля (разом із балками) чи стіна — за назвою об'єкта рівня.
	var w := id.to_lower()
	for k in ["stel", "ceil", "balk", "beam", "roof", "dakh", "pokriv", "стел", "балк"]:
		if w.begins_with(k):
			return "top"
	for k in ["stin", "wall", "стін"]:
		if w.begins_with(k):
			return "wall"
	return ""


func _cutaway() -> void:
	## Приміщення — як ляльковий будиночок: стелю зверху й ближні стіни ховаємо, щоб було видно, що всередині.
	var walls := []
	var box := AABB()
	for id in models:
		if part_of_room(str(id)) == "wall" and is_instance_valid(models[id]):
			var b := _aabb(models[id])
			box = b if walls.is_empty() else box.merge(b)
			walls.append([models[id], b])
	var eye := cam.global_position
	for id in models:
		if part_of_room(str(id)) != "top" or not is_instance_valid(models[id]):
			continue
		var b := _aabb(models[id])
		# висока й над головою: низька балка на підлозі — це річ, а не стеля
		(models[id] as Node3D).visible = not (b.position.y > 1.9 and eye.y > b.position.y)
	if walls.size() < 3:                            # одна-дві стіни нічого не закривають
		for w in walls:
			(w[0] as Node3D).visible = true
		return
	var mid := box.get_center()
	for w in walls:
		var b: AABB = w[1]
		var tall := b.size.y > 1.5
		var out := b.get_center() - mid             # куди «дивиться» стіна: назовні від середини
		var side := Vector3(signf(out.x), 0, 0) if b.size.x < b.size.z else Vector3(0, 0, signf(out.z))
		(w[0] as Node3D).visible = not (tall and side.dot(eye - b.get_center()) > 0.0)


func _process(delta: float) -> void:
	if _awake > 0.0:
		_awake -= delta
		if _awake <= 0.0:
			OS.low_processor_usage_mode = true
	ws.poll()
	var ws_state := ws.get_ready_state()
	if ws_state == WebSocketPeer.STATE_OPEN:
		if not connected:
			connected = true
			_send({"type": "hello", "bridge": BRIDGE_VERSION,
				"godot": Engine.get_version_info().get("string", ""),
				"renderer": str(ProjectSettings.get_setting("rendering/renderer/rendering_method", ""))})
			print("[Haviton] на зв'язку")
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
				if _ack_wait > 1.5:      # підтвердження загубилося — не зависаємо
					_awaiting_ack = false
			elif _frame_timer >= 1.0 / stream_fps:
				_frame_timer = 0.0
				_send_frame()
	elif ws_state == WebSocketPeer.STATE_CLOSED and connected:
		print("[Haviton] зв'язок закрито — Godot завершує роботу")
		get_tree().quit()


func _send(data: Dictionary) -> void:
	if ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
		ws.send_text(JSON.stringify(data))


func _send_frame() -> void:
	if ws.get_current_outbound_buffered_amount() > 400_000:
		return
	var img := get_viewport().get_texture().get_image()
	if img == null or img.is_empty():
		return
	ws.send(img.save_jpg_to_buffer(0.82), WebSocketPeer.WRITE_MODE_BINARY)
	_awaiting_ack = true
	_ack_wait = 0.0


func _handle(cmd: Dictionary) -> void:
	if not str(cmd.get("cmd", "")) in ["ack", "ping", "idle", "stream"]:
		# В ощадному режимі Godot малює кадр лише «коли щось змінилося» і може не помітити нових об'єктів —
		# після кожної команди кілька секунд малюємо постійно, щоб у Haviton прийшла свіжа картинка.
		_awake = 3.0
		OS.low_processor_usage_mode = false
	match str(cmd.get("cmd", "")):
		"ack":
			_awaiting_ack = false
		"ping":
			_send({"type": "pong"})
		"spawn_model":
			_spawn(cmd)
		"world":
			if World.ready():
				if not world.is_empty():
					world["node"].free()
				world = World.build(cmd.get("level", {}), cmd.get("objects", []),
					0 if RenderingServer.get_video_adapter_type() == RenderingDevice.DEVICE_TYPE_INTEGRATED_GPU else 1, null)
				add_child(world["node"])
				World.mood(_env, _sky, _sun, cmd.get("level", {}))
				World.palette(_env, _sky, _sun, cmd.get("level", {}), false)
				ground.visible = false
				pitch = -32.0
			_send({"type": "world"})
		"remove":
			var id := str(cmd.get("id", ""))
			if models.has(id):
				models[id].queue_free()
				models.erase(id)
			_send({"type": "removed", "id": id})
		"clear":
			for n in models.values():
				n.free()
			models.clear()
			if not world.is_empty():
				world["node"].free()
				world = {}
				World.light(_env, _sky, _sun)
			if ground:
				ground.visible = true
			_send({"type": "cleared"})
		"orbit":
			yaw -= float(cmd.get("dx", 0)) * 0.35
			pitch = clamp(pitch - float(cmd.get("dy", 0)) * 0.35, -85.0, -2.0)
			_update_camera()
		"zoom":
			distance = clamp(distance * pow(1.15, -float(cmd.get("steps", 0))), 0.4, 300.0)
			_update_camera()
		"focus":
			_frame_all()
			_send({"type": "focused", "count": models.size()})
		"idle":
			# Поки йде гра, перегляд сцени «спить», щоб два Godot не ділили процесор.
			if bool(cmd.get("on", true)):
				streaming = false
				Engine.max_fps = 2
			else:
				Engine.max_fps = 20
				streaming = true
		"stream":
			streaming = bool(cmd.get("on", true))
			stream_fps = clamp(float(cmd.get("fps", stream_fps)), 1.0, 30.0)
		"info":
			var boxes := {}
			for id in models:
				var b := _aabb(models[id])
				boxes[id] = {"pos": [b.position.x, b.position.y, b.position.z], "size": [b.size.x, b.size.y, b.size.z],
					"meshes": models[id].find_children("*", "MeshInstance3D", true, false).size()}
			var o := cam.global_position
			_send({"type": "info", "camera": [o.x, o.y, o.z], "target": [target.x, target.y, target.z],
				"yaw": yaw, "pitch": pitch, "distance": distance, "models": boxes,
				"viewport": [get_viewport().size.x, get_viewport().size.y],
				"current_camera": get_viewport().get_camera_3d() == cam})
		"spawn_shape":
			_spawn_shape(cmd)
			var sid := str(cmd.get("id", "shape"))
			if models.has(sid):
				models[sid].set_meta("role", str(cmd.get("role", "")))
				models[sid].set_meta("lift", float(cmd.get("lift", 0.0)))
		"pick":
			_pick(float(cmd.get("u", 0.5)), float(cmd.get("v", 0.5)), str(cmd.get("id", "")))
		"drag":
			_drag(float(cmd.get("u", 0.5)), float(cmd.get("v", 0.5)))
		"drop":
			if _sel != "" and models.has(_sel):
				var p: Vector3 = models[_sel].position
				_send({"type": "moved", "id": _sel, "position": [snappedf(p.x, 0.01), snappedf(p.y - float(models[_sel].get_meta("lift", 0.0)), 0.01), snappedf(p.z, 0.01)]})
			_sel = ""
			if _sel_mark:
				_sel_mark.visible = false
		"spawn_box":
			var mi := MeshInstance3D.new()
			var bm := BoxMesh.new()
			bm.size = Vector3(0.8, 0.8, 0.8)
			mi.mesh = bm
			var m := StandardMaterial3D.new()
			m.albedo_color = Color(0.9, 0.2, 0.2)
			mi.material_override = m
			add_child(mi)
			var bp = cmd.get("position", [0, 0.4, 0])
			mi.position = Vector3(float(bp[0]), float(bp[1]), float(bp[2]))
			models[str(cmd.get("id", "box"))] = mi
			_frame_all()
			_send({"type": "spawned", "id": str(cmd.get("id", "box")), "name": "Box", "size": [0.8, 0.8, 0.8]})
		"list":
			var items := []
			for id in models:
				items.append({"id": id, "name": str(models[id].name)})
			_send({"type": "scene", "items": items})
		"quit":
			get_tree().quit()
		_:
			_send({"type": "error", "message": "Невідома команда: %s" % str(cmd.get("cmd", ""))})


func _smooth_mesh(mesh: Mesh) -> ArrayMesh:
	## Згладжене затінення: усереднюємо нормалі у спільних вершинах — low-poly виглядає обтічніше.
	var out := ArrayMesh.new()
	for s in mesh.get_surface_count():
		if mesh.surface_get_primitive_type(s) != Mesh.PRIMITIVE_TRIANGLES:
			return null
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


func _spawn(cmd: Dictionary) -> void:
	var path := str(cmd.get("path", ""))
	var id := str(cmd.get("id", path))
	var doc := GLTFDocument.new()
	var gstate := GLTFState.new()
	var err := doc.append_from_file(path, gstate)
	if err != OK:
		_send({"type": "error", "message": "Не вдалося завантажити модель %s (код %d)" % [path, err]})
		push_error("Haviton: не вдалося завантажити модель " + path)
		return
	var node := doc.generate_scene(gstate)
	if node == null:
		_send({"type": "error", "message": "Модель порожня: %s" % path})
		return
	if bool(cmd.get("smooth", false)) and node is Node3D:    # персонажів показуємо згладженими
		_smooth_tree(node)
	if bool(cmd.get("fit", false)) and node is Node3D:       # той самий розмір і місце на землі, що й у грі
		var fs: Vector3 = Props.size_of(cmd)
		node = Props.fit_model(node, fs, -fs.y * 0.5)
	if models.has(id):
		models[id].queue_free()
	var p = cmd.get("position", [0, 0, 0])
	add_child(node)
	if node is Node3D:
		node.position = Vector3(float(p[0]), float(p[1]), float(p[2]))
	models[id] = node
	var box := _aabb(node)
	_frame_all()
	_send({"type": "spawned", "id": id, "name": str(node.name),
		"size": [snappedf(box.size.x, 0.01), snappedf(box.size.y, 0.01), snappedf(box.size.z, 0.01)]})
	print("[Haviton] модель у сцені: ", id)


func _spawn_special(cmd: Dictionary) -> Node3D:
	# пагорби, вода, дерева, каміння, кущі й персонажі — тими самими фігурами, що й у грі
	var shape := str(cmd.get("shape", "box"))
	if shape in ["hidden", "path"]:              # стежка — на самій землі; деталь — у фігурі хати чи криниці
		return Node3D.new()
	if not world.is_empty() and not bool(cmd.get("afloat", false)) and str(cmd.get("role", "")) in ["decor", "obstacle", "critter"]:
		var gp: Vector3 = Props.pos_of(cmd)
		if gp.y - Props.size_of(cmd).y * 0.5 < 0.4:
			cmd["lift"] = World.height(world["plan"], gp.x, gp.z)
			cmd["position"] = [gp.x, gp.y + float(cmd["lift"]), gp.z]
	if shape in ["house", "fence", "well", "gate", "basket"]:
		var face: Vector3 = Props.pos_of(cmd) + Vector3(0, 0, 1)
		if not world.is_empty():
			var roads: Array = (world["plan"]["paths"] as Array).filter(func(q): return float(q[2]) > 0.56)
			var c: Vector2 = World.closest(Vector2(face.x, face.z - 1.0), roads)
			face = Vector3(c.x, 0, c.y)
		var bld: Node3D = World.make_building(shape, cmd, face)
		bld.position = Props.pos_of(cmd)
		return bld
	if shape == "sculpt":
		var sz: Vector3 = Props.size_of(cmd)
		var sc: Node3D = Props.sculpted(str(cmd.get("file", "")), sz.y, -sz.y * 0.5)
		if sc:
			sc.rotation.y = PI * 0.5 * float(cmd.get("turn", 0))
			sc.position = Props.pos_of(cmd)
			return sc
	if shape in World.FURNITURE and World.ready():
		var fur: Node3D = World.make_furniture(shape, cmd)
		fur.position = Props.pos_of(cmd)
		return fur
	if str(cmd.get("mat", "")) != "" and shape in ["box", "cylinder"] and World.ready():
		var sol: Node3D = World.make_solid(cmd)
		sol.position = Props.pos_of(cmd)
		return sol
	if not world.is_empty() and str(cmd.get("role", "")) == "terrain":
		return Node3D.new()
	match str(cmd.get("role", "")):
		"terrain":
			var a2 := []
			for a in cmd.get("anchors", []):
				a2.append(Vector2(float(a[0]), float(a[1])))
			var p2 := []
			for seg in cmd.get("paths", []):
				p2.append([Vector2(float(seg[0][0]), float(seg[0][1])), Vector2(float(seg[1][0]), float(seg[1][1]))])
			var t := Props.make_terrain(cmd, a2, p2)
			if ground:
				ground.visible = false        # пагорби замість сітки-підлоги
			return t
		"water":
			var wn := Node3D.new()
			wn.add_child(World.water(cmd) if World.ready() else Props.water_mesh(cmd))
			wn.position = Props.pos_of(cmd)
			return wn
	if shape == "animal" and str(cmd.get("role", "")) in ["player", "npc", "enemy", "boss"]:
		var beast := Props.make_animal(str(cmd.get("kind", "rabbit")), clampf(Props.size_of(cmd).y, 0.3, 6.0),
			Color.from_string(str(cmd.get("color", "")), Color(0, 0, 0, 0)), -Props.size_of(cmd).y * 0.5)
		beast.position = Props.pos_of(cmd)
		return beast
	if shape in ["tree", "pine", "rock", "bush", "character", "animal", "kolobok"]:
		var n := Props.make_prop(shape, cmd)
		n.position = Props.pos_of(cmd)
		return n
	if str(cmd.get("role", "")) in ["player", "npc"] and shape in ["capsule", "character", "box"]:
		var hero := Props.make_humanoid(1.6, Color.from_string(str(cmd.get("color", "")), Color(0.94, 0.54, 0.17)))
		hero.position = Props.pos_of(cmd)
		return hero
	return null


func _spawn_shape(cmd: Dictionary) -> void:
	var id := str(cmd.get("id", "shape"))
	var special := _spawn_special(cmd)
	if special != null and not world.is_empty() and str(cmd.get("shape", "")) in ["character", "animal", "kolobok", "sculpt"] and (str(cmd.get("shape", "")) != "sculpt" or str(cmd.get("role", "")) in ["npc", "enemy", "boss", "player"]):
		special.rotation.y = World.look_yaw(world["plan"], Props.pos_of(cmd)) if str(cmd.get("role", "")) != "player" else PI
	if special != null and world.is_empty() and str(cmd.get("shape", "")) in ["character", "animal", "kolobok", "sculpt"]:
		special.rotation.y = PI + deg_to_rad(yaw)          # окремий персонаж — обличчям до глядача
	if special != null:
		special.name = id
		if models.has(id):
			models[id].queue_free()
		add_child(special)
		models[id] = special
		return
	var sz = cmd.get("size", [1, 1, 1])
	var size := Vector3(float(sz[0]), float(sz[1]), float(sz[2]))
	var mesh: PrimitiveMesh
	match str(cmd.get("shape", "box")):
		"sphere":
			var m := SphereMesh.new()
			m.radius = size.x * 0.5
			m.height = size.y
			mesh = m
		"cylinder":
			var m := CylinderMesh.new()
			m.top_radius = size.x * 0.5
			m.bottom_radius = size.x * 0.5
			m.height = size.y
			mesh = m
		"capsule":
			var m := CapsuleMesh.new()
			m.radius = size.x * 0.5
			m.height = max(size.y, size.x)
			mesh = m
		"plane":
			var m := PlaneMesh.new()
			m.size = Vector2(size.x, size.z)
			mesh = m
		_:
			var m := BoxMesh.new()
			m.size = size
			mesh = m
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.name = id
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color.from_string(str(cmd.get("color", "#9aa0aa")), Color(0.6, 0.62, 0.66))
	mat.roughness = 0.85
	mi.material_override = mat
	var p = cmd.get("position", [0, 0, 0])
	if models.has(id):
		models[id].queue_free()
	add_child(mi)
	mi.position = Vector3(float(p[0]), float(p[1]), float(p[2]))
	models[id] = mi


func _ray(u: float, v: float) -> Array:
	var vp := get_viewport().get_visible_rect().size
	var px := Vector2(u * vp.x, v * vp.y)
	return [cam.project_ray_origin(px), cam.project_ray_normal(px)]


func _pick(u: float, v: float, want: String = "") -> void:
	## Людина клацнула в «Сцені» в режимі пересування: шукаємо найближчий об'єкт під курсором (крім землі й води).
	## Не влучили точно — беремо об'єкт, чий центр на екрані найближчий до кліку (до 60 пікселів).
	var r := _ray(u, v)
	var best := ""
	var best_d := INF
	var best_box := AABB()
	if want != "" and models.has(want):
		best = want
		best_box = _aabb(models[want])
	for id in models:
		if best != "" and want != "":
			break
		var n: Node3D = models[id]
		if str(n.get_meta("role", "")) in FIXED_ROLES or part_of_room(str(id)) != "":
			continue                                  # стелю й стіни випадково не зсунути — лише вибравши у списку
		var b := _aabb(n)
		if b.size == Vector3.ZERO:
			continue
		var hit = b.intersects_ray(r[0], r[1])
		if hit != null:
			var d: float = (r[0] as Vector3).distance_to(hit)
			if d < best_d:
				best_d = d
				best = str(id)
				best_box = b
	if best == "":
		var vp := get_viewport().get_visible_rect().size
		var click := Vector2(u * vp.x, v * vp.y)
		var near := 60.0
		for id in models:
			var n: Node3D = models[id]
			if str(n.get_meta("role", "")) in FIXED_ROLES or part_of_room(str(id)) != "":
				continue
			var b := _aabb(n)
			if b.size == Vector3.ZERO or cam.is_position_behind(b.get_center()):
				continue
			var d := cam.unproject_position(b.get_center()).distance_to(click)
			if d < near:
				near = d
				best = str(id)
				best_box = b
	_sel = best
	if best == "":
		_send({"type": "picked", "id": ""})
		return
	_sel_plane = best_box.position.y
	var hp = Plane(Vector3.UP, _sel_plane).intersects_ray(r[0], r[1])
	_sel_off = models[best].position - (hp if hp != null else models[best].position)
	_sel_off.y = 0.0
	if _sel_mark == null:                # помаранчева рамка навколо вибраного
		_sel_mark = MeshInstance3D.new()
		var bm := BoxMesh.new()
		_sel_mark.mesh = bm
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.91, 0.47, 0.17, 0.25)
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_sel_mark.material_override = m
		add_child(_sel_mark)
	(_sel_mark.mesh as BoxMesh).size = best_box.size + Vector3(0.1, 0.1, 0.1)
	_sel_mark.global_position = best_box.get_center()
	_sel_mark.visible = true
	_send({"type": "picked", "id": best})


func _drag(u: float, v: float) -> void:
	if _sel == "" or not models.has(_sel):
		return
	var r := _ray(u, v)
	var hp = Plane(Vector3.UP, _sel_plane).intersects_ray(r[0], r[1])
	if hp == null:
		return
	var n: Node3D = models[_sel]
	var before := n.position
	n.position = Vector3(hp.x + _sel_off.x, n.position.y, hp.z + _sel_off.z)
	if _sel_mark:
		_sel_mark.global_position += n.position - before


func _aabb(n: Node) -> AABB:
	var box := AABB()
	var first := true
	var items: Array = n.find_children("*", "VisualInstance3D", true, false)
	if n is VisualInstance3D:
		items.append(n)
	for c in items:
		var b: AABB = c.global_transform * c.get_aabb()
		if first:
			box = b
			first = false
		else:
			box = box.merge(b)
	return box


func _frame_all() -> void:
	## Камера охоплює все, що стоїть у рівні; великі пагорби й воду — лише якщо крім них нічого немає.
	var box := AABB()
	var first := true
	var gameplay := models.values().filter(func(n): return not str(n.get_meta("role", "")) in FIXED_ROLES)
	for n in (gameplay if not gameplay.is_empty() else models.values()):
		var b := _aabb(n)
		if b.size == Vector3.ZERO:
			continue
		if first:
			box = b
			first = false
		else:
			box = box.merge(b)
	if first:
		return
	target = box.get_center()
	distance = max(box.size.length() * (1.3 if world.is_empty() else 0.82), 1.2)
	_update_camera()
