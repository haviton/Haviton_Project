extends Node
## Переносить збудований рівень у спільний файл форм (world.json + world.bytes), який читає Unity.
## Станція Haviton кладе цей файл у гру лише на час перенесення:
## godot --path <гра> res://haviton/export_unity.tscn -- --haviton-level=N --haviton-weak=0 --haviton-out=<тека>
var blob := StreamPeerBuffer.new()
var meshes := []
var mesh_ids := {}
var mats := []
var mat_ids := {}
var nodes := []
var insts := []
var cols := []
var tex := {}
var W
var P
var OUT := ""
var lights := []
var parts := []
var blind := false                    # Godot без відеокарти не віддає місця дерев і трави

func put(a: PackedByteArray) -> Array:
	var at := blob.get_position()
	blob.put_data(a)
	return [at, a.size()]

func lin(c: Color) -> Color: return c.srgb_to_linear()
func v(x: Color) -> Array: return [x.r, x.g, x.b, x.a]

func save_tex(t: Texture2D) -> String:
	if t == null: return ""
	var k := t.get_instance_id()
	if tex.has(k): return tex[k]
	for n in ["noise", "leaf", "needle", "clouds", "stars"]:
		if W._tex.has(n) and W._tex[n] == t:
			tex[k] = n
			return n
	var im := t.get_image()
	if im == null: return ""
	if im.is_compressed(): im.decompress()
	var nm := "tex_%d" % tex.size()
	if im.get_width() > 2048: im.resize(2048, 2048 * im.get_height() / im.get_width())
	im.save_png(OUT + nm + ".png")
	tex[k] = nm
	return nm

func mat_of(m: Material) -> int:
	if m == null:
		m = StandardMaterial3D.new()
	var id := m.get_instance_id()
	if mat_ids.has(id): return mat_ids[id]
	var d := {}
	if m is ShaderMaterial:
		var code: String = m.shader.code
		var g := func(k, def): 
			var x = m.get_shader_parameter(k)
			return def if x == null else x
		if code == W.GROUND_SHADER:
			d = {"kind": "ground", "a": v(g.call("grass_a", Color.WHITE)), "b": v(g.call("grass_b", Color.WHITE)), "dirt": v(g.call("dirt", Color(0.66, 0.52, 0.36))), "wood": [0.27, 0.23, 0.11, 1.0]}
			for k in ["rocky", "moss", "peaks", "wet", "detail_on", "fields", "path_n", "zone_n", "yard_n", "stony", "winter"]:
				d[k] = float(g.call(k, 0.0))
			for k in ["paved", "shore"]:
				d[k] = float(g.call(k, 0.0))
			d["tex"] = save_tex(m.get_shader_parameter("detail_tex"))
			for k in ["paths", "zones", "yards"]:
				var l := []
				for q in g.call(k, []): l.append_array([q.x, q.y, q.z, q.w])
				d[k] = l
			d["widths"] = Array(g.call("widths", []))
			for k in ["zone_a", "zone_b"]:
				var l := []
				for q in g.call(k, []): l.append_array(v(q))
				d[k] = l
			var pl: Vector4 = g.call("play", Vector4.ZERO)
			d["play"] = [pl.x, pl.y, pl.z, pl.w]
		elif code == W.GRASS_SHADER:
			d = {"kind": "grass", "a": v(g.call("grass_a", Color.WHITE)), "b": v(g.call("grass_b", Color.WHITE)), "gale": float(g.call("gale", 1.0))}
		elif code == W.LEAF_SHADER:
			d = {"kind": "leaf", "a": v(g.call("tint", Color(0.30, 0.46, 0.13))), "sway": float(g.call("sway", 0.05)), "gale": float(g.call("gale", 1.0)), "snow": float(g.call("snow", 0.0)), "tex": save_tex(m.get_shader_parameter("tex"))}
		elif code == W.STUFF_SHADER:
			var gr: Vector2 = g.call("grain", Vector2.ONE)
			d = {"kind": "stuff", "a": v(g.call("col", Color.WHITE)), "b": v(g.call("col2", Color.WHITE)), "grain": [gr.x, gr.y], "amount": float(g.call("amount", 0.5)), "snow": float(g.call("snow", 0.0))}
		elif code == P.FIGURE_SHADER: d = {"kind": "figure", "snow": float(g.call("snow", 0.0))}
		elif "pal[" in code: d = {"kind": "glow"}
		elif "uniform vec4 tint" in code:                     # вода: озеро, море, річка
			var hs: Vector2 = g.call("half_size", Vector2.ZERO)
			var cm: Vector4 = g.call("calm", Vector4.ZERO)
			d = {"kind": "water", "a": v(g.call("tint", Color(0.18, 0.5, 0.75))), "half": [hs.x, hs.y], "wave": float(g.call("wave", 0.0)), "span": float(g.call("span", 9.0)), "calm": [cm.x, cm.y, cm.z, cm.w]}
		else:
			print("HAVITON_EXPORT_NOTE невідомий матеріал: ", code.substr(0, 90).replace("\n", " "))
			d = {"kind": "plain", "a": [0.6, 0.6, 0.6, 1.0]}
	elif m is BaseMaterial3D:
		d = {"kind": "plain", "a": v(m.albedo_color), "rough": m.roughness, "metal": m.metallic, "tex": save_tex(m.albedo_texture), "vcol": 1.0 if m.vertex_color_use_as_albedo else 0.0,
			"tri": 1.0 if m.uv1_triplanar else 0.0, "trw": 1.0 if m.uv1_world_triplanar else 0.0, "uvs": [m.uv1_scale.x, m.uv1_scale.y, m.uv1_scale.z], "alpha": 1.0 if m.transparency != 0 or m.albedo_color.a < 0.99 else 0.0,
			"glow": v(m.emission * m.emission_energy_multiplier) if m.emission_enabled else [0, 0, 0, 1], "two": 1.0 if m.cull_mode == 2 else 0.0, "unlit": 1.0 if m.shading_mode == 0 else 0.0, "bill": float(m.billboard_mode)}
	else: d = {"kind": "plain", "a": [0.6, 0.6, 0.6, 1.0]}
	d["name"] = "%s_%d" % [d["kind"], mats.size()]
	# однакові матеріали — один
	var key := JSON.stringify(d).replace(d["name"], "")
	if mat_ids.has(key):
		mat_ids[id] = mat_ids[key]
		return mat_ids[key]
	mats.append(d)
	mat_ids[id] = mats.size() - 1
	mat_ids[key] = mats.size() - 1
	return mats.size() - 1

func mesh_of(mesh: Mesh, pal) -> int:
	var key := str(mesh.get_instance_id()) + ("" if pal == null else str(hash(pal)))
	if mesh_ids.has(key): return mesh_ids[key]
	var subs := []
	for s in mesh.get_surface_count():
		var a := mesh.surface_get_arrays(s)
		var vs: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		if vs.is_empty(): continue
		var d := {"n": vs.size(), "v": put(vs.to_byte_array())}
		if a[Mesh.ARRAY_NORMAL] != null: d["nn"] = put((a[Mesh.ARRAY_NORMAL] as PackedVector3Array).to_byte_array())
		if a[Mesh.ARRAY_TEX_UV] != null: d["u"] = put((a[Mesh.ARRAY_TEX_UV] as PackedVector2Array).to_byte_array())
		var c = a[Mesh.ARRAY_COLOR]
		if pal != null:
			var uv: PackedVector2Array = a[Mesh.ARRAY_TEX_UV]
			var uv2: PackedVector2Array = a[Mesh.ARRAY_TEX_UV2]
			c = PackedColorArray()
			for i in vs.size():
				var x := lin(pal[int(uv[i].x + 0.5)]).lerp(lin(pal[int(uv[i].y + 0.5)]), uv2[i].x)
				var ao := uv2[i].y
				x = Color(x.r * lerpf(0.60, 1, ao), x.g * lerpf(0.50, 1, ao), x.b * lerpf(0.54, 1, ao))
				c.append(x.linear_to_srgb())
		if c != null and not c.is_empty(): d["c"] = put((c as PackedColorArray).to_byte_array())
		var ix = a[Mesh.ARRAY_INDEX]
		if ix != null and not ix.is_empty(): d["i"] = put((ix as PackedInt32Array).to_byte_array())
		d["mat"] = s
		subs.append(d)
	meshes.append({"subs": subs})
	mesh_ids[key] = meshes.size() - 1
	return meshes.size() - 1

func xf(t: Transform3D) -> Array:
	return [t.basis.x.x, t.basis.x.y, t.basis.x.z, t.basis.y.x, t.basis.y.y, t.basis.y.z, t.basis.z.x, t.basis.z.y, t.basis.z.z, t.origin.x, t.origin.y, t.origin.z]

func mats_of(mi, mesh: Mesh) -> Array:
	var r := []
	for s in mesh.get_surface_count():
		var m = mi.material_override
		if m == null and mi is MeshInstance3D: m = mi.get_surface_override_material(s)
		if m == null: m = mesh.surface_get_material(s)
		r.append(mat_of(m))
	return r

func walk(n: Node, parent: int, gm) -> void:
	if n is CanvasLayer or n is Control or n is Camera3D or n is Label3D or n is WorldEnvironment or n is AudioStreamPlayer3D or n is Timer: return
	if n is Node3D and not n.visible: return
	if n is OmniLight3D:
		lights.append({"pos": [n.global_position.x, n.global_position.y, n.global_position.z], "c": v(n.light_color), "e": n.light_energy, "r": n.omni_range})
		return
	if n is Light3D: return
	if n is CPUParticles3D:
		if n.emitting:
			var ex: Vector3 = n.emission_box_extents if n.emission_shape == CPUParticles3D.EMISSION_SHAPE_BOX else Vector3.ONE * maxf(n.emission_sphere_radius, 0.2)
			var sz := 0.05
			if n.mesh: sz = maxf(n.mesh.get_aabb().size.length() * 0.6, 0.01)
			parts.append({"n": n.amount, "life": n.lifetime, "box": [ex.x, ex.y, ex.z], "g": [n.gravity.x, n.gravity.y, n.gravity.z], "dir": [n.direction.x, n.direction.y, n.direction.z], "v0": n.initial_velocity_min, "v1": n.initial_velocity_max,
				"size": sz * n.scale_amount_max, "c": v(n.color), "at": [n.global_position.x - gm.player.global_position.x, n.global_position.y - gm.player.global_position.y, n.global_position.z - gm.player.global_position.z], "tall": 1.0 if n.gravity.y < -5.0 else 0.0})
		return
	var me := parent
	if n is Node3D:
		if n is MultiMeshInstance3D:
			var mm: MultiMesh = n.multimesh
			var ms := PackedFloat32Array()
			var cs := PackedFloat32Array()
			if mm.instance_count > 0 and mm.get_instance_transform(0).basis.determinant() == 0.0: blind = true
			for i in mm.instance_count:
				var t: Transform3D = n.global_transform * mm.get_instance_transform(i)
				ms.append_array(PackedFloat32Array(xf(t)))
				var c := mm.get_instance_custom_data(i) if mm.use_custom_data else mm.get_instance_color(i)
				cs.append_array(PackedFloat32Array([c.r, c.g, c.b, c.a]))
			insts.append({"mesh": mesh_of(mm.mesh, null), "mats": mats_of(n, mm.mesh), "n": mm.instance_count, "m": put(ms.to_byte_array()), "c": put(cs.to_byte_array()),
				"far": n.visibility_range_end, "shadow": n.cast_shadow != 0, "custom": mm.use_custom_data})
			return
		if n is MeshInstance3D and n.mesh and n.skin and n.get_node_or_null(n.skeleton) is Skeleton3D:
			var sk: Skeleton3D = n.get_node(n.skeleton)       # модель зі скелетом: знімаємо її теперішню позу
			var base: Transform3D = (n.get_parent() as Node3D).global_transform if n.get_parent() is Node3D else Transform3D.IDENTITY
			var baked = n.bake_mesh_from_current_skeleton_pose()
			if baked and baked.get_surface_count() > 0:
				nodes.append({"p": parent, "name": String(n.name).replace("@", "_"), "m": xf(base.affine_inverse() * sk.global_transform), "mesh": mesh_of(baked, null), "mats": mats_of(n, n.mesh), "shadow": n.cast_shadow != 0})
				return
		if n is CollisionShape3D:
			var b := n.get_parent()
			if b is Area3D or n.disabled or not (b is CollisionObject3D) or not (b.collision_layer & 1) or b == gm.player: return
			if (n as Node3D).global_transform.basis.determinant() == 0.0: return
			var s = n.shape
			var d := {"m": xf(n.global_transform), "node": parent}
			if s is BoxShape3D: d.merge({"k": "box", "s": [s.size.x, s.size.y, s.size.z]})
			elif s is CylinderShape3D or s is CapsuleShape3D: d.merge({"k": "cap", "s": [s.radius, s.height, 0]})
			elif s is SphereShape3D: d.merge({"k": "ball", "s": [s.radius, 0, 0]})
			elif s is HeightMapShape3D: return
			elif s is ConcavePolygonShape3D:
				var fs: PackedVector3Array = s.get_faces()
				d.merge({"k": "mesh", "s": [0, 0, 0], "f": put(fs.to_byte_array())})
			elif s is ConvexPolygonShape3D:
				var bb := AABB(s.points[0], Vector3.ZERO) if s.points.size() else AABB()
				for q in s.points: bb = bb.expand(q)
				d["m"] = xf(n.global_transform * Transform3D(Basis.IDENTITY, bb.get_center()))
				d.merge({"k": "box", "s": [bb.size.x, bb.size.y, bb.size.z]})
			else: return
			cols.append(d)
			return
		var e := {"p": parent, "name": String(n.name).replace("@", "_"), "m": xf(n.transform)}
		if n == gm.player: e["role"] = "player"
		for c in gm.critters:
			if c["node"] == n: e.merge({"role": "critter", "radius": float(c.get("radius", 2.0)), "speed": float(c.get("speed", 1.0))})
		for r in gm.rigs:
			if r["body"] == n: e["rig"] = str(r["kind"])
		if n.has_meta("roll"): e["roll"] = float(n.get_meta("roll"))
		if n is MeshInstance3D and n.mesh:
			var pal = null
			var m = n.material_override
			if m is ShaderMaterial and "pal[" in m.shader.code: pal = m.get_shader_parameter("pal")
			e["mesh"] = mesh_of(n.mesh, pal)
			e["mats"] = mats_of(n, n.mesh)
			e["shadow"] = n.cast_shadow != 0
		nodes.append(e)
		me = nodes.size() - 1
	for c in n.get_children(): walk(c, me, gm)

func _ready():
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--haviton-out="): OUT = a.trim_prefix("--haviton-out=").trim_suffix("/") + "/"
	if OUT == "":
		get_tree().quit(2)
		return
	DirAccess.make_dir_recursive_absolute(OUT)
	W = load("res://haviton/world.gd")
	P = load("res://haviton/props.gd")
	var gm = load("res://haviton/game.tscn").instantiate()
	add_child(gm)
	for i in 5: await get_tree().process_frame
	if not is_instance_valid(gm.player):
		print("HAVITON_EXPORT_FAIL у рівні немає героя")
		get_tree().quit(3)
		return
	if not write(gm):
		get_tree().quit(4)
		return
	get_tree().quit()


func write(gm) -> bool:
	if gm.player_vis: gm.player_vis.visible = true
	var room := {}
	if not gm.house.is_empty():                            # хата: у файл ідуть усі стіни, стеля й дах
		for w in gm.house["walls"]: w["node"].visible = true
		gm.house["ceil"].visible = true
		gm.house["roof"].visible = true
		var hr: Rect2 = gm.house["rect"]
		room = {"x0": hr.position.x, "z0": hr.position.y, "x1": hr.end.x, "z1": hr.end.y, "h": 3.0}
	walk(gm, -1, gm)
	if blind:
		print("HAVITON_EXPORT_FAIL Godot запустився без відеокарти — ліс і траву не перенести")
		return false
	var env: Environment
	var sun: DirectionalLight3D
	for c in gm.get_children():
		if c is WorldEnvironment: env = c.environment
		if c is DirectionalLight3D: sun = c
	var sky = env.sky.sky_material if env.sky else null
	var s := {"sun_m": xf(sun.global_transform), "sun_c": v(sun.light_color), "sun_e": sun.light_energy if sun.visible else 0.0, "amb": v(env.ambient_light_color), "amb_e": env.ambient_light_energy,
		"amb_sky": env.ambient_light_source == Environment.AMBIENT_SOURCE_SKY, "fog": v(env.fog_light_color), "fog_d": env.fog_density if env.fog_enabled else 0.0, "fog_sky": env.fog_sky_affect if env.fog_enabled else 0.0,
		"sat": env.adjustment_saturation, "con": env.adjustment_contrast, "bri": env.adjustment_brightness, "glow": env.glow_intensity, "ssao": env.ssao_enabled}
	if sky is ProceduralSkyMaterial:
		s.merge({"top": v(sky.sky_top_color), "hor": v(sky.sky_horizon_color), "low": v(sky.ground_bottom_color), "curve": sky.sky_curve, "cover": v(sky.sky_cover_modulate), "tex": save_tex(sky.sky_cover)})
	elif sky is PanoramaSkyMaterial and sky.panorama:
		var im: Image = sky.panorama.get_image()
		if im.is_compressed(): im.decompress()
		if im.get_width() > 2048: im.resize(2048, 1024)
		if im.has_method("save_panorama"):                       # без Godot
			im.save_panorama(OUT + "panorama.png")
		else:
			for y in im.get_height():
				for x in im.get_width(): im.set_pixel(x, y, im.get_pixel(x, y).linear_to_srgb().clamp())
			im.convert(Image.FORMAT_RGB8)
			im.save_png(OUT + "panorama.png")
		s["pano"] = "panorama"
	var cs: CollisionShape3D
	for c in gm.player.get_children():
		if c is CollisionShape3D: cs = c
	var hero := {"pos": [gm.player.global_position.x, gm.player.global_position.y, gm.player.global_position.z], "r": cs.shape.radius, "h": cs.shape.height, "cy": cs.position.y, "yaw": gm.cam_yaw, "fov": gm.cam.fov, "speed": gm.SPEED, "jump": gm.JUMP, "grav": float(ProjectSettings.get_setting("physics/3d/default_gravity")), "mode": gm.cam_mode, "small": gm.player_vis != null and gm.player_vis.has_meta("roll")}
	var f := FileAccess.open(OUT + "world.json", FileAccess.WRITE)
	f.store_string(JSON.stringify({"v": 1, "meshes": meshes, "mats": mats, "nodes": nodes, "insts": insts, "cols": cols, "lights": lights, "parts": parts, "room": room, "sky": s, "hero": hero}))
	f.close()
	f = FileAccess.open(OUT + "world.bytes", FileAccess.WRITE)
	f.store_buffer(blob.data_array)
	f.close()
	print("HAVITON_EXPORT_OK meshes=%d mats=%d nodes=%d insts=%d cols=%d" % [meshes.size(), mats.size(), nodes.size(), insts.size(), cols.size()])
	return true
