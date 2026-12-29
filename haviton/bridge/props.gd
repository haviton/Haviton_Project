extends RefCounted
## Спільні фігури Haviton для гри (game.gd) і вікна сцени (viewer.gd):
## живі персонажі, тварини, дерева, ялинки, каміння, кущі, пагорби й вода.
## Цей файл створює й оновлює станція Haviton. Не змінюйте його вручну.

const WATER_SHADER := """shader_type spatial;
render_mode blend_mix, cull_disabled;
uniform vec4 tint : source_color = vec4(0.15, 0.45, 0.75, 0.72);
void vertex() {
	VERTEX.y += sin(VERTEX.x * 1.4 + TIME * 1.6) * 0.04 + cos(VERTEX.z * 1.1 + TIME * 1.3) * 0.04;
}
void fragment() {
	float ripple = sin(UV.x * 60.0 + TIME * 2.0) * sin(UV.y * 60.0 - TIME * 1.7) * 0.06;
	ALBEDO = tint.rgb + vec3(ripple);
	ALPHA = tint.a;
	ROUGHNESS = 0.08;
	SPECULAR = 0.9;
}
"""


static func size_of(o: Dictionary) -> Vector3:
	var sz = o.get("size", [1, 1, 1])
	return Vector3(float(sz[0]), float(sz[1]), float(sz[2]))


static func pos_of(o: Dictionary) -> Vector3:
	var p = o.get("position", [0, 0, 0])
	return Vector3(float(p[0]), float(p[1]), float(p[2]))


static func part(mesh: Mesh, color: Color, pos: Vector3) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = 0.8
	mi.material_override = m
	mi.position = pos
	return mi


static func capsule(r: float, h: float) -> CapsuleMesh:
	var c := CapsuleMesh.new()
	c.radius = r
	c.height = maxf(h, r * 2.0)
	return c


static func ball(r: float) -> SphereMesh:
	var sm := SphereMesh.new()
	sm.radius = r
	sm.height = r * 2.0
	return sm


const _SKIN := Color(0.96, 0.80, 0.66)
const _HAIRS := [Color(0.25, 0.16, 0.1), Color(0.5, 0.33, 0.16), Color(0.85, 0.68, 0.3),
				 Color(0.15, 0.12, 0.1), Color(0.7, 0.4, 0.2), Color(0.55, 0.55, 0.58)]
# приємні кольори одягу, якщо персонажу колір не задали (замість білого)
const _OUTFITS := [Color(0.3, 0.45, 0.72), Color(0.65, 0.3, 0.32), Color(0.35, 0.55, 0.38),
				   Color(0.6, 0.45, 0.25), Color(0.5, 0.4, 0.6), Color(0.75, 0.55, 0.3)]


static func _outfit(color: Color) -> Color:
	# блідий/майже білий колір замінюємо на приємний одяг, щоб персонаж не був білою плямою
	if color.a <= 0.0 or (color.r > 0.82 and color.g > 0.82 and color.b > 0.82):
		return _OUTFITS[int(abs(color.h * 97.0 + color.v * 13.0)) % _OUTFITS.size()]
	return color


# ------------------------------------------------------------------ виліплені фігури (kit/figures.bin)
const KIT := "res://haviton/kit/"
const PAL_KEYS := ["skin", "hair", "cloth", "dark", "accent", "boots", "white", "black", "iris", "blush", "main",
	"light", "deep", "nose", "horn", "trim", "hat", "metal", "stitch"]
const FIGURE_SHADER := """shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
uniform vec4 pal[19] : source_color;
uniform float snow = 0.0;
varying vec3 tone;
void vertex() {
	vec3 a = pal[int(UV.x + 0.5)].rgb;
	vec3 b = pal[int(UV.y + 0.5)].rgb;
	float ao = UV2.y;
	tone = mix(a, b, UV2.x) * mix(vec3(0.60, 0.50, 0.54), vec3(1.0), ao);
}
void fragment() {
	float upy = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).y;
	ALBEDO = mix(tone, vec3(0.93, 0.95, 0.99), snow * smoothstep(0.45, 0.62, upy));
	ROUGHNESS = 0.72;
	SPECULAR = 0.28;
	RIM = 0.22;
	RIM_TINT = 0.65;
}
"""

static var _fig := {}                 # назва → {"groups": […], "pivots": {…}}; читаємо файл один раз
static var _fig_ready := false
static var _fig_shader: Shader
static var _glow_shader: Shader
static var snow := 0.0                # зима: сніг на дахах і речах (ставить world.gd)


static func _load_figures() -> void:
	_fig_ready = true
	var f := FileAccess.open(KIT + "figures.bin", FileAccess.READ)
	if f == null:
		push_warning("Haviton: немає файла фігур — будуємо прості")
		return
	var head = JSON.parse_string(f.get_buffer(f.get_32()).get_string_from_utf8())
	if typeof(head) != TYPE_DICTIONARY:
		return
	var raw := f.get_buffer(f.get_length() - f.get_position()).decompress(int(head["size"]), FileAccess.COMPRESSION_DEFLATE)
	for name in head["models"]:
		var md: Dictionary = head["models"][name]
		_fig[name] = {"raw": raw, "groups": md["groups"], "pivots": md["pivots"], "mesh": {}}


static func has_figure(name: String) -> bool:
	if not _fig_ready:
		_load_figures()
	return _fig.has(name)


static func _group_mesh(fig: Dictionary, i: int) -> ArrayMesh:
	if fig["mesh"].has(i):
		return fig["mesh"][i]
	var raw: PackedByteArray = fig["raw"]
	var o: Array = fig["groups"][i]["o"]
	var cut := func(k: int) -> PackedByteArray:
		return raw.slice(int(o[k][0]), int(o[k][0]) + int(o[k][1]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = cut.call(0).to_vector3_array()
	arr[Mesh.ARRAY_NORMAL] = cut.call(1).to_vector3_array()
	arr[Mesh.ARRAY_TEX_UV] = cut.call(2).to_vector2_array()
	arr[Mesh.ARRAY_TEX_UV2] = cut.call(3).to_vector2_array()
	arr[Mesh.ARRAY_INDEX] = cut.call(4).to_int32_array()
	var am := ArrayMesh.new()
	am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	fig["mesh"][i] = am
	return am


static func sculpted(path: String, h: float, floor_y: float, tint: Color = Color(0, 0, 0, 0)) -> Node3D:
	## Річ чи герой, яких виліпив скульптор станції (res://haviton/sculpt/*.bin): h — висота, floor_y — де низ.
	if not _fig.has(path):
		var f := FileAccess.open(path, FileAccess.READ)
		if f == null:
			return null
		var head = JSON.parse_string(f.get_buffer(f.get_32()).get_string_from_utf8())
		if typeof(head) != TYPE_DICTIONARY:
			return null
		var raw := f.get_buffer(f.get_length() - f.get_position()).decompress(int(head["size"]), FileAccess.COMPRESSION_DEFLATE)
		var md: Dictionary = head["models"]["it"]
		var cols := []
		for c in head["pal"]:
			cols.append(Color.from_string(str(c), Color.GRAY))
		_fig[path] = {"raw": raw, "groups": md["groups"], "pivots": md["pivots"], "mesh": {}, "pal": cols, "dim": head["dim"]}
	var fig: Dictionary = _fig[path]
	var pal := {}
	for i in (fig["pal"] as Array).size():
		var c: Color = fig["pal"][i]
		if i == 0 and tint.a > 0.0 and tint.s > 0.15:        # колір, який дав агент чи людина, — головному кольору
			c = c.lerp(tint, 0.6)
		pal[PAL_KEYS[i]] = c
	var n := figure(path, h / maxf(float(fig["dim"][1]), 0.01), pal, [], floor_y)
	if n and snow > 0.0 and not fig["pivots"].has("leg_l"):
		for mi in n.find_children("*", "MeshInstance3D", true, false):
			((mi as MeshInstance3D).material_override as ShaderMaterial).set_shader_parameter("snow", snow)
	if n and not fig["pivots"].has("leg_l"):                 # без ніг: плавно погойдується, а не «йде»
		n.set_meta("still", true)
	return n


static func figure(name: String, h: float, pal: Dictionary, wear: Array, floor_y: float) -> Node3D:
	## Фігура з файла: h — висота (в одиницях моделі 1.0), pal — кольори, wear — що вдягнено (борода, хустка…).
	## Руки й ноги — на шарнірах: ту саму ходу малює гра.
	if not has_figure(name):
		return null
	if _fig_shader == null:
		_fig_shader = Shader.new()
		_fig_shader.code = FIGURE_SHADER
	var cols := PackedColorArray()
	for k in PAL_KEYS:
		cols.append(pal.get(k, Color(0.6, 0.6, 0.6)))
	var mat := ShaderMaterial.new()
	mat.shader = _fig_shader
	mat.set_shader_parameter("pal", cols)
	var fig: Dictionary = _fig[name]
	var rig := Node3D.new()
	rig.name = "Rig"
	rig.set_meta("humanoid", true)
	var bones := {}
	var base := Node3D.new()              # усе тіло на рівні землі; ходу (погойдування) гра додає окремо
	base.name = "Base"
	base.position.y = floor_y
	rig.add_child(base)
	for b in ["torso", "arm_l", "arm_r", "leg_l", "leg_r"]:
		var n := Node3D.new()
		n.name = b.capitalize().replace(" ", "")
		var pv = fig["pivots"].get(b, [0, 0, 0])
		n.position = Vector3(float(pv[0]), float(pv[1]), float(pv[2])) * h
		if b == "torso" or b.begins_with("leg"):
			base.add_child(n)
		else:
			bones["torso"].add_child(n)
		bones[b] = n
		rig.set_meta(b, n)
	var groups: Array = fig["groups"]
	for i in groups.size():
		var g: Dictionary = groups[i]
		if str(g["when"]) != "" and not wear.has(str(g["when"])):
			continue
		var mi := MeshInstance3D.new()
		mi.mesh = _group_mesh(fig, i)
		mi.material_override = mat
		if bool(g.get("glow", false)):
			mi.material_override = _glow_of(cols)
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.scale = Vector3.ONE * h
		mi.visibility_range_end = 95.0        # далі персонажа однаково не видно, а планшету легше
		bones[str(g["bone"])].add_child(mi)
	return rig


static func _glow_of(cols: PackedColorArray) -> ShaderMaterial:
	## Те, що світиться: вікна вночі, вогонь, ліхтар, кристал.
	if _glow_shader == null:
		_glow_shader = Shader.new()
		_glow_shader.code = FIGURE_SHADER.replace("RIM = 0.22;", "EMISSION = tone * 1.6; RIM = 0.0;")
	var m := ShaderMaterial.new()
	m.shader = _glow_shader
	m.set_shader_parameter("pal", cols)
	return m


static func _hex(feat: Dictionary, key: String, dflt: Color) -> Color:
	return Color.from_string(str(feat.get(key, "")), dflt)


static func make_kolobok(d: float, color: Color, floor_y: float) -> Node3D:
	## Колобок: рум'яна хлібна кулька з обличчям. Котиться, коли рухається (див. _animate_rigs → roll).
	var crust := color if color.a > 0.0 and color.s > 0.25 else Color(0.93, 0.66, 0.27)
	var n := figure("kolobok", d, {"main": crust, "deep": Color(0.70, 0.36, 0.10), "white": Color(0.99, 0.98, 0.95),
		"black": Color(0.10, 0.06, 0.05), "iris": Color(0.30, 0.18, 0.08), "blush": Color(0.90, 0.33, 0.24)}, [], floor_y)
	if n:
		n.set_meta("roll", d * 0.48)
	return n


static func is_kolobok(o: Dictionary) -> bool:
	var t := (str(o.get("id", "")) + " " + str(o.get("name", ""))).to_lower()
	return "kolobok" in t or "колоб" in t or "kolobo" in t


static func make_humanoid(h: float, color: Color, skin: Color = _SKIN, hair: Color = Color(0, 0, 0, 0),
		feat: Dictionary = {}) -> Node3D:
	## Людина за рисами з опису: стать, вік, борода, хустка, каптур, бриль, коса, корона; кольори — палітрою.
	var cloth := _outfit(color)
	var fem := str(feat.get("sex", "")) == "f"
	var age := str(feat.get("age", ""))
	var seed_v := int(abs(cloth.h * 53.0 + cloth.v * 31.0 + h * 7.0))
	if feat.has("hair"):
		hair = Color.from_string(str(feat["hair"]), hair)
	if hair.a <= 0.0:
		hair = _HAIRS[seed_v % _HAIRS.size()]
	var kind := ("oldwoman" if fem else "oldman") if age == "old" else (("girl" if fem else "boy") if age == "child"
		else ("woman" if fem else "man"))
	if not has_figure(kind):
		return _simple_humanoid(h, color, skin, hair, feat)
	var wear := []
	var hat := str(feat.get("hat", ""))
	if bool(feat.get("kerchief", false)) and hat == "":
		hat = "kerchief"
	if hat in ["kerchief", "hood", "crown", "straw_hat", "wreath", "tricorne", "helmet", "wizard_hat", "cap", "top_hat", "turban", "space_helmet"]:
		wear.append(hat)
	var outfit := str(feat.get("outfit", "folk"))
	if hat in ["helmet", "space_helmet", "turban"]:
		pass
	elif hat != "kerchief" and hat != "hood":
		if not fem:
			wear.append("hair_bald" if age == "old" and hat == "" else "hair")
		else:
			wear.append("hair_braid" if bool(feat.get("braid", false)) or age == "child" else "hair_long")
	elif hat == "hood":
		wear.append("hair")
	if bool(feat.get("beard", false)):
		wear.append("beard")
	if bool(feat.get("beard", false)) or bool(feat.get("moustache", false)):
		wear.append("moustache")
	if fem and hat != "hood" and outfit in ["folk", "plain"]:
		wear.append("apron")
	if outfit == "wizard":
		wear.append("robe")
	if outfit == "royal" or outfit == "knight" or hat == "crown":
		wear.append("cape")
	# сорочка чоловіка — світле полотно з вишивкою, якщо колір блідий; інакше — колір, який задали
	var linen := Color(0.96, 0.93, 0.85)
	var pale := color.a <= 0.0 or (color.s < 0.25 and color.v > 0.7)
	var accent := Color(0.80, 0.13, 0.14)
	var pal := {"skin": skin, "hair": hair, "cloth": linen if pale and not fem else cloth,
		"dark": Color(0.22, 0.29, 0.46) if pale else cloth.darkened(0.45), "accent": accent, "boots": Color(0.32, 0.18, 0.10),
		"white": linen, "black": Color(0.05, 0.04, 0.05),
		"iris": [Color(0.24, 0.42, 0.62), Color(0.32, 0.22, 0.12), Color(0.28, 0.45, 0.28)][seed_v % 3],
		"blush": Color(0.90, 0.42, 0.36), "horn": Color(0.93, 0.76, 0.34), "trim": Color(0.97, 0.93, 0.82)}
	if fem and pale:
		pal["cloth"] = Color(0.30, 0.38, 0.58)
	if absf(pal["cloth"].h - accent.h) < 0.06 and pal["cloth"].s > 0.5:      # червоне на червоному не видно
		pal["accent"] = Color(0.95, 0.80, 0.40)
	if hat == "hood":
		pal["accent"] = _hex(feat, "hat_color", Color(0.80, 0.10, 0.12))
		if absf(pal["cloth"].h - pal["accent"].h) < 0.08:
			pal["cloth"] = Color(0.28, 0.36, 0.55)
	pal["hat"] = _hex(feat, "hat_color", Color(0.16, 0.14, 0.15))
	pal["metal"] = Color(0.70, 0.73, 0.77)
	if outfit != "folk" and hat != "hood":                # не село — без вишивки: оздоба в тон одягу
		var c: Color = [Color(0.34, 0.44, 0.62), Color(0.62, 0.30, 0.24), Color(0.36, 0.52, 0.36), Color(0.70, 0.55, 0.30), Color(0.48, 0.36, 0.56)][seed_v % 5] if color.a <= 0.0 else color
		if pale and color.a > 0.0:
			c = [Color(0.40, 0.52, 0.66), Color(0.58, 0.44, 0.34), Color(0.44, 0.56, 0.46)][seed_v % 3]
		pal["cloth"] = c
		pal["accent"] = c.darkened(0.28)
		pal["dark"] = Color(0.27, 0.25, 0.27).lerp(c, 0.12)
		match outfit:
			"pirate":
				pal["white"] = Color(0.93, 0.90, 0.82)
				pal["accent"] = Color(0.74, 0.14, 0.14) if not c.h < 0.05 else Color(0.90, 0.72, 0.25)
				pal["boots"] = Color(0.16, 0.12, 0.10)
			"sailor":
				pal["cloth"] = Color(0.93, 0.94, 0.95) if pale or color.a <= 0.0 else c
				pal["accent"] = Color(0.16, 0.30, 0.55)
				pal["dark"] = Color(0.17, 0.25, 0.42)
				pal["hat"] = Color(0.18, 0.28, 0.48)
			"knight":
				pal["cloth"] = Color(0.62, 0.65, 0.69)
				pal["dark"] = Color(0.45, 0.48, 0.53)
				pal["boots"] = Color(0.40, 0.42, 0.46)
				pal["accent"] = c if c.s > 0.3 else Color(0.70, 0.13, 0.16)
			"wizard", "gnome":
				pal["cloth"] = c if c.s > 0.25 else Color(0.26, 0.22, 0.52)
				pal["hat"] = (pal["cloth"] as Color).darkened(0.12) if outfit == "wizard" else Color(0.78, 0.14, 0.14)
				pal["accent"] = Color(0.86, 0.68, 0.25)
			"royal":
				pal["accent"] = Color(0.66, 0.08, 0.14) if absf(c.h - 0.97) > 0.08 and c.h > 0.05 else Color(0.22, 0.24, 0.58)
				pal["white"] = Color(0.97, 0.95, 0.92)
			"space":
				pal["cloth"] = Color(0.92, 0.93, 0.95)
				pal["white"] = Color(0.92, 0.93, 0.95)
				pal["dark"] = Color(0.80, 0.82, 0.86)
				pal["boots"] = Color(0.35, 0.38, 0.44)
				pal["accent"] = c if c.s > 0.3 else Color(0.90, 0.45, 0.14)
			"east":
				pal["dark"] = Color(0.90, 0.86, 0.76)
				pal["accent"] = Color(0.80, 0.55, 0.16)
				pal["boots"] = Color(0.55, 0.32, 0.16)
			"modern", "gentleman":
				pal["dark"] = Color(0.20, 0.26, 0.38) if outfit == "modern" else Color(0.18, 0.17, 0.19)
				pal["boots"] = Color(0.86, 0.86, 0.86) if outfit == "modern" and seed_v % 2 == 0 else Color(0.14, 0.12, 0.12)
				pal["accent"] = c.lightened(0.20) if outfit == "modern" else Color(0.55, 0.16, 0.18)
				pal["white"] = c.lightened(0.45) if fem else Color(0.95, 0.95, 0.95)
	for k in ["skin", "boots", "accent"]:
		if feat.has(k):
			pal[k] = _hex(feat, k, pal[k])
	pal["stitch"] = pal["accent"] if outfit == "folk" else (pal["white"] if fem else pal["cloth"])     # вишивка на грудях — лише в селі
	return figure(kind, h, pal, wear, -h * 0.5)


static func _simple_humanoid(h: float, color: Color, skin: Color, hair: Color, feat: Dictionary) -> Node3D:
	## Запасна проста фігура — якщо файла фігур немає (стара гра без папки kit).
	# охайний низькополігональний персонаж; риси (стать, вік, борода, хустка) роблять його схожим на свого героя
	var sc := h / 1.6
	var cloth := _outfit(color)
	var dark := cloth.darkened(0.35)          # штани/спідниця — темніший відтінок одягу
	var sex := str(feat.get("sex", ""))
	var age := str(feat.get("age", ""))
	var beard := bool(feat.get("beard", false))
	var kerchief := bool(feat.get("kerchief", false))
	if feat.has("hair"):
		hair = Color.from_string(str(feat["hair"]), hair)   # сивий для старих, рудий тощо — з опису
	if hair.a <= 0.0:
		hair = _HAIRS[int(abs(cloth.h * 53.0 + h * 7.0)) % _HAIRS.size()]
	var rig := Node3D.new()
	rig.name = "Rig"
	rig.set_meta("humanoid", true)
	var torso := Node3D.new()
	torso.name = "Torso"
	rig.add_child(torso)
	# тулуб (туніка), трохи звужений догори
	var body := part(capsule(0.2 * sc, 0.5 * sc), cloth, Vector3(0, 0.2 * sc, 0))
	body.scale = Vector3(1.0, 1.0, 0.75)
	torso.add_child(body)
	# низ: чоловіки — штани (короткий конус, без розкльошу), решта — спідниця
	if sex == "m":
		var pants := part(_cone(0.24 * sc, 0.16 * sc), dark, Vector3(0, -0.02 * sc, 0))
		pants.scale = Vector3(1.0, 1.0, 0.82)
		torso.add_child(pants)
	else:
		var skirt := part(_cone(0.3 * sc, 0.34 * sc), dark, Vector3(0, -0.04 * sc, 0))
		skirt.scale = Vector3(1.0, 1.0, 0.8)
		torso.add_child(skirt)
	# пояс
	var belt := part(capsule(0.205 * sc, 0.04 * sc), dark.darkened(0.2), Vector3(0, 0.02 * sc, 0))
	belt.scale = Vector3(1.0, 1.0, 0.76)
	torso.add_child(belt)
	# плечі
	torso.add_child(_shoulders(sc, cloth))
	# шия + голова, трохи яйцеподібна
	torso.add_child(part(capsule(0.05 * sc, 0.08 * sc), skin, Vector3(0, 0.52 * sc, 0)))
	var head := part(ball(0.17 * sc), skin, Vector3(0, 0.63 * sc, 0))
	head.scale = Vector3(0.92, 1.05, 0.95)
	torso.add_child(head)
	# волосся — шапочка зверху й ззаду; хустка (бабі) накриває волосся кольором вбрання
	var cap_col := (cloth.lightened(0.12) if kerchief else hair)
	var hcap := part(ball(0.19 * sc if kerchief else 0.185 * sc), cap_col, Vector3(0, 0.66 * sc, 0.015 * sc))
	hcap.scale = Vector3(1.0, 1.05 if kerchief else 0.95, 1.0)
	torso.add_child(hcap)
	torso.add_child(part(ball(0.13 * sc if kerchief else 0.12 * sc), cap_col, Vector3(0, 0.62 * sc, 0.12 * sc)))  # потилиця/хустка ззаду
	# брови (детальніше обличчя); у старих — білі/сиві
	var brow_col := (Color(0.9, 0.9, 0.9) if age == "old" else hair.darkened(0.1))
	for side in [-1.0, 1.0]:
		var brow := part(ball(0.022 * sc), brow_col, Vector3(side * 0.06 * sc, 0.675 * sc, -0.145 * sc))
		brow.scale = Vector3(1.4, 0.6, 0.8)
		torso.add_child(brow)
	# очі й носик спереду (−Z — обличчя)
	for side in [-1.0, 1.0]:
		torso.add_child(part(ball(0.026 * sc), Color(0.08, 0.08, 0.1),
				Vector3(side * 0.06 * sc, 0.64 * sc, -0.15 * sc)))
	torso.add_child(part(ball(0.02 * sc), skin.darkened(0.12), Vector3(0, 0.6 * sc, -0.17 * sc)))
	# борода (дідові й бородатим): сива у старих
	if beard:
		var beard_col := (Color(0.92, 0.92, 0.92) if age == "old" else hair)
		var bd := part(ball(0.11 * sc), beard_col, Vector3(0, 0.55 * sc, -0.12 * sc))
		bd.scale = Vector3(1.0, 1.2, 0.7)
		torso.add_child(bd)
	for side in [-1.0, 1.0]:
		var arm := Node3D.new()
		arm.position = Vector3(side * 0.26 * sc, 0.4 * sc, 0)
		arm.add_child(part(capsule(0.052 * sc, 0.46 * sc), cloth, Vector3(0, -0.2 * sc, 0)))
		arm.add_child(part(ball(0.058 * sc), skin, Vector3(0, -0.44 * sc, 0)))        # долоня
		torso.add_child(arm)
		rig.set_meta("arm_r" if side > 0 else "arm_l", arm)
		var leg := Node3D.new()
		leg.position = Vector3(side * 0.1 * sc, -0.12 * sc, 0)
		var leg_col := (dark if sex == "m" else skin.darkened(0.05))   # чоловікам — штани, решті — голі ноги
		leg.add_child(part(capsule(0.07 * sc, 0.6 * sc), leg_col, Vector3(0, -0.32 * sc, 0)))
		var foot := part(ball(0.08 * sc), Color(0.3, 0.22, 0.16), Vector3(0, -0.62 * sc, -0.05 * sc))
		foot.scale = Vector3(0.8, 0.55, 1.3)                                          # взуття
		leg.add_child(foot)
		rig.add_child(leg)
		rig.set_meta("leg_r" if side > 0 else "leg_l", leg)
	rig.set_meta("torso", torso)
	return rig


static func _shoulders(sc: float, cloth: Color) -> MeshInstance3D:
	var sh := part(capsule(0.075 * sc, 0.3 * sc), cloth, Vector3(0, 0.44 * sc, 0))
	sh.rotation = Vector3(0, 0, PI * 0.5)
	sh.scale = Vector3(1.0, 1.0, 0.8)
	return sh


# ------------------------------------------------------------------ тварини
# Пропорції: ноги (частка висоти спини), довжина тіла, голова, вуха, хвіст, типовий колір, хода
const ANIMALS := {
	"rabbit": {"leg": 0.32, "len": 1.0, "head": 0.36, "ears": "long", "tail": "puff", "color": Color(0.66, 0.58, 0.5), "gait": "hop"},
	"fox": {"leg": 0.5, "len": 1.5, "head": 0.3, "ears": "pointy", "tail": "bushy", "color": Color(0.88, 0.45, 0.15), "snout": 0.6},
	"wolf": {"leg": 0.55, "len": 1.5, "head": 0.3, "ears": "pointy", "tail": "bushy", "color": Color(0.5, 0.5, 0.52), "snout": 0.6},
	"dog": {"leg": 0.55, "len": 1.4, "head": 0.32, "ears": "floppy", "tail": "thin", "color": Color(0.6, 0.42, 0.25), "snout": 0.45},
	"cat": {"leg": 0.48, "len": 1.3, "head": 0.32, "ears": "pointy", "tail": "long", "color": Color(0.85, 0.55, 0.25)},
	"bear": {"leg": 0.42, "len": 1.4, "head": 0.34, "ears": "round", "tail": "none", "color": Color(0.4, 0.27, 0.16), "snout": 0.35},
	"deer": {"leg": 0.62, "len": 1.4, "head": 0.24, "ears": "antlers", "tail": "puff", "color": Color(0.7, 0.5, 0.3), "neck": 0.5},
	"horse": {"leg": 0.6, "len": 1.6, "head": 0.24, "ears": "pointy", "tail": "long", "color": Color(0.48, 0.3, 0.18), "neck": 0.6, "snout": 0.8},
	"cow": {"leg": 0.48, "len": 1.6, "head": 0.28, "ears": "horns", "tail": "long", "color": Color(0.95, 0.95, 0.93), "spots": true, "snout": 0.4},
	"pig": {"leg": 0.3, "len": 1.3, "head": 0.34, "ears": "pointy", "tail": "curly", "color": Color(0.96, 0.68, 0.7), "snout": 0.3},
	"sheep": {"leg": 0.42, "len": 1.2, "head": 0.28, "ears": "floppy", "tail": "puff", "color": Color(0.95, 0.95, 0.9), "wool": true},
	"mouse": {"leg": 0.25, "len": 1.2, "head": 0.36, "ears": "round", "tail": "long", "color": Color(0.6, 0.6, 0.62)},
	"squirrel": {"leg": 0.35, "len": 1.0, "head": 0.34, "ears": "pointy", "tail": "bushy", "color": Color(0.78, 0.38, 0.15), "gait": "hop"},
	"hedgehog": {"leg": 0.18, "len": 1.1, "head": 0.3, "ears": "none", "tail": "none", "color": Color(0.42, 0.32, 0.22), "spikes": true},
	"goat": {"leg": 0.5, "len": 1.3, "head": 0.26, "ears": "horns", "tail": "puff", "color": Color(0.82, 0.76, 0.68), "snout": 0.4},
	"frog": {"leg": 0.22, "len": 0.9, "head": 0.46, "ears": "eyes_top", "tail": "none", "color": Color(0.3, 0.68, 0.28), "gait": "hop"},
	"bird": {"bird": true, "color": Color(0.3, 0.5, 0.85), "beak": Color(0.95, 0.7, 0.2)},
	"duck": {"bird": true, "color": Color(0.95, 0.95, 0.92), "beak": Color(0.98, 0.6, 0.15)},
	"chicken": {"bird": true, "color": Color(0.97, 0.95, 0.9), "beak": Color(0.95, 0.7, 0.2), "comb": true},
}
const ANIMAL_ALIASES := {
	"hare": "rabbit", "bunny": "rabbit", "заєць": "rabbit", "зайчик": "rabbit", "кролик": "rabbit",
	"лисиця": "fox", "лис": "fox", "вовк": "wolf", "собака": "dog", "пес": "dog", "puppy": "dog", "кіт": "cat",
	"кішка": "cat", "kitten": "cat", "ведмідь": "bear", "олень": "deer", "кінь": "horse", "корова": "cow",
	"свиня": "pig", "вівця": "sheep", "миша": "mouse", "мишка": "mouse", "rat": "mouse", "білка": "squirrel",
	"їжак": "hedgehog", "жаба": "frog", "птах": "bird", "пташка": "bird", "горобець": "bird", "качка": "duck",
	"курка": "chicken", "півень": "chicken", "hen": "chicken", "rooster": "chicken", "goose": "duck", "гуска": "duck",
	"зайка": "rabbit", "заєчик": "rabbit", "зайчиха": "rabbit", "вовчик": "wolf", "ведмедик": "bear", "ведмежа": "bear", "лисичка": "fox",
	"лисенятко": "fox", "котик": "cat", "песик": "dog", "жабка": "frog", "їжачок": "hedgehog", "кабан": "pig", "порося": "pig",
	"коза": "goat", "козеня": "goat", "цап": "goat", "ram": "goat", "boar": "pig",
}


static func animal_kind(kind: String) -> String:
	var k := kind.strip_edges().to_lower()
	if ANIMALS.has(k):
		return k
	return str(ANIMAL_ALIASES.get(k, "rabbit"))


static func _cone(r: float, h: float) -> CylinderMesh:
	var c := CylinderMesh.new()
	c.top_radius = 0.0
	c.bottom_radius = r
	c.height = h
	return c


static func make_animal(kind: String, h: float, color: Color, floor_y: float) -> Node3D:
	## Тварина з простих фігур. h — висота спини, floor_y — де лапи торкаються землі (від центру об'єкта).
	## Ноги — шарніри arm_l/arm_r (передні) і leg_l/leg_r (задні): ту саму ходу малює гра, що й для людей.
	var k := animal_kind(kind)
	var d: Dictionary = ANIMALS[k]
	var col: Color = color if color.a > 0.0 else d["color"]
	if has_figure(k):
		# природний колір завжди головний: AI часто дає блідий чи яскравий «умовний» колір
		var base: Color = d["color"]
		var mainc := base.lerp(color, 0.35) if color.a > 0.0 and color.s > 0.12 else base
		var fig := figure(k, h, {"main": mainc, "light": mainc.lerp(Color(1.0, 0.95, 0.86), {"bear": 0.38, "cow": 0.6}.get(k, 0.78)),
			"deep": mainc.darkened(0.62), "nose": Color(0.93, 0.50, 0.52) if k in ["pig", "rabbit", "mouse", "cat"] else Color(0.09, 0.07, 0.08),
			"horn": d.get("beak", Color(0.86, 0.76, 0.58)), "white": Color(0.99, 0.98, 0.95), "black": Color(0.05, 0.04, 0.05),
			"iris": {"wolf": Color(0.90, 0.66, 0.16), "fox": Color(0.55, 0.32, 0.08), "cat": Color(0.45, 0.68, 0.25),
				"frog": Color(0.2, 0.2, 0.1)}.get(k, Color(0.28, 0.17, 0.10)),
			"blush": Color(0.94, 0.60, 0.58), "accent": Color(0.86, 0.14, 0.12)}, [], floor_y)
		fig.set_meta("animal", k)
		fig.set_meta("gait", str(d.get("gait", "walk")))
		return fig
	var dark := col.darkened(0.35)
	var light := col.lightened(0.45)
	var black := Color(0.06, 0.06, 0.07)
	var rig := Node3D.new()
	rig.name = "Rig"
	rig.set_meta("humanoid", true)
	rig.set_meta("animal", k)
	rig.set_meta("gait", str(d.get("gait", "walk")))
	var torso := Node3D.new()
	torso.name = "Torso"
	rig.add_child(torso)
	rig.set_meta("torso", torso)
	if d.get("bird", false):
		# птах: тулуб, голова, дзьоб, крила-шарніри й тонкі ніжки
		var br := h * 0.32
		var by := floor_y + h * 0.42 + br
		var body := part(ball(br), col, Vector3(0, by, 0))
		body.scale = Vector3(0.9, 0.85, 1.2)
		torso.add_child(body)
		var hr := br * 0.6
		var hy := by + br * 0.95
		torso.add_child(part(ball(hr), col, Vector3(0, hy, -br * 0.75)))
		var beak := part(_cone(hr * 0.35, hr * 0.9), d["beak"], Vector3(0, hy - hr * 0.1, -br * 0.75 - hr * 1.15))
		beak.rotation.x = -PI * 0.5
		torso.add_child(beak)
		for side in [-1.0, 1.0]:
			torso.add_child(part(ball(hr * 0.16), black, Vector3(side * hr * 0.55, hy + hr * 0.2, -br * 0.75 - hr * 0.7)))
			var wing := Node3D.new()
			wing.position = Vector3(side * br * 0.85, by + br * 0.2, 0)
			var w := part(ball(br * 0.55), dark, Vector3(side * br * 0.15, -br * 0.25, 0.05))
			w.scale = Vector3(0.3, 0.8, 1.3)
			wing.add_child(w)
			torso.add_child(wing)
			rig.set_meta("arm_r" if side > 0 else "arm_l", wing)
			var leg := Node3D.new()
			leg.position = Vector3(side * br * 0.35, by - br * 0.7, 0)
			var lh := absf(leg.position.y - floor_y)
			leg.add_child(part(capsule(0.025 + h * 0.02, lh), d["beak"], Vector3(0, -lh * 0.5, 0)))
			rig.add_child(leg)
			rig.set_meta("leg_r" if side > 0 else "leg_l", leg)
		if d.get("comb", false):
			torso.add_child(part(ball(hr * 0.35), Color(0.9, 0.15, 0.15), Vector3(0, hy + hr * 0.95, -br * 0.75)))
		var tail := part(ball(br * 0.4), dark, Vector3(0, by + br * 0.3, br * 1.05))
		tail.scale = Vector3(0.8, 0.5, 1.2)
		torso.add_child(tail)
		return rig
	var leg_h := h * float(d["leg"])
	var r := (h - leg_h) * 0.5
	var bl := r * 2.0 * float(d["len"])
	var by := floor_y + leg_h + r
	# тулуб — капсула вздовж осі z (голова дивиться в бік -z, як у людей)
	var body_m := part(capsule(r, bl), col, Vector3(0, by, 0))
	body_m.rotation.x = PI * 0.5
	torso.add_child(body_m)
	if d.get("wool", false):
		for i in 6:
			var a := float(i) / 6.0 * TAU
			torso.add_child(part(ball(r * 0.55), col.lightened(0.05),
				Vector3(cos(a) * r * 0.55, by + sin(a) * r * 0.5 + r * 0.25, (float(i % 3) - 1.0) * bl * 0.3)))
	if d.get("spots", false):
		for spot in [[0.6, 0.3, -0.2], [-0.7, 0.4, 0.25], [0.2, 0.8, 0.35]]:
			var sp := part(ball(r * 0.35), black, Vector3(float(spot[0]) * r, by + float(spot[1]) * r * 0.6, float(spot[2]) * bl))
			sp.scale = Vector3(1.0, 0.4, 1.0)
			torso.add_child(sp)
	if d.get("spikes", false):
		for i in 10:
			var a2 := float(i) / 10.0 * PI
			var spike := part(_cone(r * 0.18, r * 0.55), dark.darkened(0.3),
				Vector3(cos(a2) * r * 0.9, by + sin(a2) * r * 0.9, (float(i % 3) - 1.0) * bl * 0.25))
			spike.rotation.z = a2 - PI * 0.5
			torso.add_child(spike)
	# голова з мордочкою й очима
	var hr := h * float(d["head"])
	var neck := float(d.get("neck", 0.0)) * h
	var hz := -(bl * 0.5 + hr * 0.55)
	var hy := by + r * 0.55 + neck
	if neck > 0.0:
		var nk := part(capsule(r * 0.45, neck + r), col, Vector3(0, by + r * 0.3 + neck * 0.5, -(bl * 0.5)))
		nk.rotation.x = -0.35
		torso.add_child(nk)
	torso.add_child(part(ball(hr), col, Vector3(0, hy, hz)))
	var sn := float(d.get("snout", 0.0))
	var face_z := hz - hr * 0.9
	if sn > 0.0:
		var snout := part(ball(hr * 0.55), col.lightened(0.1), Vector3(0, hy - hr * 0.25, hz - hr * (0.7 + sn * 0.5)))
		snout.scale = Vector3(0.8, 0.7, 1.0 + sn)
		torso.add_child(snout)
		face_z = hz - hr * (0.75 + sn * 1.05)
	var nose_col := Color(0.95, 0.5, 0.55) if k in ["rabbit", "pig", "mouse"] else black
	torso.add_child(part(ball(hr * 0.13), nose_col, Vector3(0, hy - hr * 0.15, face_z - hr * 0.05)))
	var eye_y := hy + hr * 0.2
	for side in [-1.0, 1.0]:
		if str(d["ears"]) == "eyes_top":
			torso.add_child(part(ball(hr * 0.28), col, Vector3(side * hr * 0.45, hy + hr * 0.75, hz - hr * 0.2)))
			torso.add_child(part(ball(hr * 0.15), black, Vector3(side * hr * 0.45, hy + hr * 0.85, hz - hr * 0.42)))
		else:
			torso.add_child(part(ball(hr * 0.13), black, Vector3(side * hr * 0.42, eye_y, hz - hr * 0.82)))
		match str(d["ears"]):
			"long":
				var ear := part(capsule(hr * 0.2, hr * 1.9), col, Vector3(side * hr * 0.35, hy + hr * 1.55, hz + hr * 0.1))
				ear.rotation.z = -side * 0.18
				torso.add_child(ear)
				var inner := part(capsule(hr * 0.1, hr * 1.5), Color(0.95, 0.72, 0.75), Vector3(side * hr * 0.35, hy + hr * 1.55, hz - hr * 0.07))
				inner.rotation.z = -side * 0.18
				torso.add_child(inner)
			"pointy":
				var pe := part(_cone(hr * 0.32, hr * 0.7), col, Vector3(side * hr * 0.5, hy + hr * 0.95, hz))
				pe.rotation.z = -side * 0.25
				torso.add_child(pe)
			"round":
				var re := part(ball(hr * 0.32), col, Vector3(side * hr * 0.65, hy + hr * 0.75, hz + hr * 0.1))
				re.scale = Vector3(1.0, 1.0, 0.45)
				torso.add_child(re)
			"floppy":
				var fe := part(capsule(hr * 0.22, hr * 0.9), dark, Vector3(side * hr * 0.95, hy - hr * 0.05, hz))
				fe.rotation.z = side * 0.3
				torso.add_child(fe)
			"antlers":
				var ant := Color(0.55, 0.42, 0.28)
				var stem := part(capsule(hr * 0.07, hr * 1.3), ant, Vector3(side * hr * 0.45, hy + hr * 1.2, hz))
				stem.rotation.z = -side * 0.4
				torso.add_child(stem)
				var tine := part(capsule(hr * 0.06, hr * 0.7), ant, Vector3(side * hr * 0.75, hy + hr * 1.55, hz - hr * 0.15))
				tine.rotation.z = -side * 1.0
				torso.add_child(tine)
			"horns":
				var horn := part(_cone(hr * 0.13, hr * 0.55), Color(0.92, 0.88, 0.78), Vector3(side * hr * 0.75, hy + hr * 0.7, hz))
				horn.rotation.z = -side * 0.9
				torso.add_child(horn)
	# хвіст
	var tz := bl * 0.5 + r * 0.6
	match str(d["tail"]):
		"puff":
			torso.add_child(part(ball(r * 0.4), Color(0.97, 0.97, 0.95) if k == "rabbit" else col.lightened(0.2), Vector3(0, by + r * 0.3, tz)))
		"bushy":
			var bt := part(capsule(r * 0.42, r * 2.4), col, Vector3(0, by + r * 0.9, tz + r * 0.5))
			bt.rotation.x = 0.9 if k == "squirrel" else 0.4
			torso.add_child(bt)
			torso.add_child(part(ball(r * 0.4), light, Vector3(0, by + r * 1.7, tz + r * 1.1)))
		"thin", "long":
			var lt := part(capsule(r * 0.1, r * (2.6 if str(d["tail"]) == "long" else 1.4)), dark, Vector3(0, by + r * 0.6, tz + r * 0.3))
			lt.rotation.x = 0.7
			torso.add_child(lt)
		"curly":
			torso.add_child(part(ball(r * 0.18), col.darkened(0.1), Vector3(0, by + r * 0.5, tz - r * 0.2)))
	# лапи: передні — «руки», задні — «ноги»
	var paw_col := dark if k in ["fox", "deer", "horse"] else col.darkened(0.12)
	var leg_r := maxf(r * 0.26, 0.02)
	for front in [true, false]:
		for side in [-1.0, 1.0]:
			var leg := Node3D.new()
			leg.position = Vector3(side * r * 0.55, by - r * 0.5, (-bl * 0.38) if front else (bl * 0.38))
			var lh := absf(leg.position.y - floor_y)
			var thick := leg_r * (1.35 if (k == "rabbit" and not front) else 1.0)
			leg.add_child(part(capsule(thick, lh + thick), paw_col, Vector3(0, -lh * 0.5, 0)))
			rig.add_child(leg)
			var key := ("arm_" if front else "leg_") + ("r" if side > 0 else "l")
			rig.set_meta(key, leg)
	return rig


static func fit_model(n: Node3D, size: Vector3, floor_y: float) -> Node3D:
	## Модель із бібліотеки буває будь-якого масштабу: підганяємо під висоту size.y, ставимо на землю (floor_y)
	## і по центру. Повертає обгортку, в якій лежить модель.
	_drop_stage(n)
	var box := _aabb_of(n, Transform3D.IDENTITY)
	var holder := Node3D.new()
	holder.name = "Fit"
	holder.add_child(n)
	if box.size.y <= 0.0001:
		return holder
	var target := clampf(size.y, 0.1, 60.0)
	var k := target / box.size.y
	if box.size.x * k > maxf(size.x, target) * 3.0:      # дуже широка модель — обмежуємо й за шириною
		k = maxf(size.x, target) * 3.0 / box.size.x
	n.scale = n.scale * k
	var c := box.get_center() * k
	n.position = Vector3(-c.x, floor_y - box.position.y * k, -c.z)
	return holder


static func _meshes(n: Node, out: Array) -> void:
	if n is MeshInstance3D and (n as MeshInstance3D).mesh:
		out.append(n)
	for c in n.get_children():
		_meshes(c, out)


static func _drop_stage(n: Node3D) -> void:
	## Автори часто кладуть під модель «підставку» — пласку площину для показу (біла плита 13×13 м під дівчиною).
	## У грі вона стає білим квадратом і ще й зменшує саму модель. Пласку площину, ширшу за все інше, ховаємо.
	var ms := []
	_meshes(n, ms)
	if ms.size() < 2:
		return
	var boxes := {}
	for m in ms:
		boxes[m] = _to_root(m) * (m as MeshInstance3D).mesh.get_aabb()
	for m in ms:
		var b: AABB = boxes[m]
		var wide := maxf(b.size.x, b.size.z)
		if wide <= 0.0 or b.size.y > wide * 0.02:
			continue
		var rest := AABB()
		var has := false
		for o in ms:
			if o == m:
				continue
			rest = rest.merge(boxes[o]) if has else boxes[o]
			has = true
		if has and wide > maxf(rest.size.x, rest.size.z) * 1.5 and b.position.y <= rest.position.y + rest.size.y * 0.1:
			(m as MeshInstance3D).visible = false
			(m as MeshInstance3D).mesh = null


static func _to_root(n: Node) -> Transform3D:
	var tr := Transform3D.IDENTITY
	while n and n.get_parent():
		if n is Node3D:
			tr = (n as Node3D).transform * tr
		n = n.get_parent()
	return tr


static func _skinned_aabb(mi: MeshInstance3D, t: Transform3D) -> AABB:
	## Модель зі скелетом: вершини малюються через кістки (там буває масштаб 0.01 чи 100), тож рамка
	## самої сітки бреше в десятки разів — рахуємо, де вершини опиняються насправді (у позі спокою).
	if not mi.skin or mi.skeleton.is_empty():
		return AABB()
	var sk := mi.get_node_or_null(mi.skeleton) as Skeleton3D
	if not sk or sk.get_bone_count() == 0:
		return AABB()
	var skin := mi.skin
	var mats := []
	for b in skin.get_bind_count():
		var bone := skin.get_bind_bone(b)
		if bone < 0:
			bone = sk.find_bone(skin.get_bind_name(b))
		mats.append(sk.get_bone_global_rest(bone) * skin.get_bind_pose(b) if bone >= 0 else Transform3D.IDENTITY)
	# вершини живуть у просторі скелета; t — простір батька сітки
	var sk_t := t * _to_root(mi.get_parent()).affine_inverse() * _to_root(sk)
	var out := AABB()
	var has := false
	for si in mi.mesh.get_surface_count():
		var arr := mi.mesh.surface_get_arrays(si)
		var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var bones = arr[Mesh.ARRAY_BONES]
		var weights = arr[Mesh.ARRAY_WEIGHTS]
		if bones == null or weights == null or verts.is_empty():
			continue
		var per := int(bones.size() / verts.size())
		if per <= 0:
			continue
		var step := maxi(1, verts.size() / 3000)
		for vi in range(0, verts.size(), step):
			var best := 0
			var bw := -1.0
			for j in per:
				if weights[vi * per + j] > bw:
					bw = weights[vi * per + j]
					best = int(bones[vi * per + j])
			var m: Transform3D = mats[best] if best < mats.size() else Transform3D.IDENTITY
			var w := sk_t * (m * verts[vi])
			if has:
				out = out.expand(w)
			else:
				out = AABB(w, Vector3.ZERO)
				has = true
	return out


static func _aabb_of(n: Node, t: Transform3D) -> AABB:
	var out := AABB()
	var has := false
	var here := t
	if n is Node3D:
		here = t * (n as Node3D).transform
	if n is MeshInstance3D and (n as MeshInstance3D).mesh:
		var sk_box := _skinned_aabb(n as MeshInstance3D, t)
		out = sk_box if sk_box.size != Vector3.ZERO else here * (n as MeshInstance3D).mesh.get_aabb()
		has = true
	for ch in n.get_children():
		var sub := _aabb_of(ch, here)
		if sub.size != Vector3.ZERO:
			out = sub if not has else out.merge(sub)
			has = true
	return out


static func make_prop(shape: String, o: Dictionary) -> Node3D:
	var size := size_of(o)
	var col := Color.from_string(str(o.get("color", "")), Color(0, 0, 0, 0))
	var root := Node3D.new()
	var bark := Color(0.42, 0.29, 0.18)
	if shape in ["tree", "pine", "bush"] and FileAccess.file_exists(KIT + "leaf.bin"):
		root.free()
		return load("res://haviton/world.gd").make_tree(o)
	match shape:
		"tree":
			var leaf := col if col.a > 0.0 else Color(0.27, 0.55, 0.25)
			var th := size.y * 0.45
			var trunk := CylinderMesh.new()
			trunk.top_radius = size.x * 0.07
			trunk.bottom_radius = size.x * 0.1
			trunk.height = th
			root.add_child(part(trunk, bark, Vector3(0, -size.y * 0.5 + th * 0.5, 0)))
			var cr := minf(size.x * 0.5, size.y * 0.32)
			root.add_child(part(ball(cr), leaf, Vector3(0, size.y * 0.5 - cr, 0)))
			root.add_child(part(ball(cr * 0.7), leaf.lightened(0.08), Vector3(cr * 0.5, size.y * 0.5 - cr * 1.5, cr * 0.3)))
		"pine":
			var needles := col if col.a > 0.0 else Color(0.16, 0.40, 0.24)
			var trunk2 := CylinderMesh.new()
			trunk2.top_radius = size.x * 0.06
			trunk2.bottom_radius = size.x * 0.08
			trunk2.height = size.y * 0.3
			root.add_child(part(trunk2, bark, Vector3(0, -size.y * 0.35, 0)))
			for i in 3:
				var cone := CylinderMesh.new()
				cone.top_radius = 0.0
				cone.bottom_radius = size.x * 0.5 * (1.0 - i * 0.25)
				cone.height = size.y * 0.36
				root.add_child(part(cone, needles, Vector3(0, -size.y * 0.5 + size.y * (0.43 + i * 0.19), 0)))
		"rock":
			var sm := SphereMesh.new()
			sm.radius = 0.5
			sm.height = 1.0
			sm.radial_segments = 7
			sm.rings = 4
			var stone := part(sm, col if col.a > 0.0 else Color(0.5, 0.5, 0.52), Vector3.ZERO)
			stone.scale = size
			root.add_child(stone)
		"bush":
			var green := col if col.a > 0.0 else Color(0.25, 0.5, 0.22)
			for b in [[-0.22, -0.1, 0.0, 0.34], [0.22, -0.05, 0.1, 0.3], [0.0, 0.08, -0.12, 0.32]]:
				var r := float(b[3]) * size.x
				root.add_child(part(ball(r), green, Vector3(float(b[0]) * size.x, float(b[1]) * size.y, float(b[2]) * size.z)))
		"house":
			var wall := col if col.a > 0.0 else Color(0.90, 0.82, 0.66)   # мазана стіна / зруб
			var wh := size.y * 0.62
			var wm := BoxMesh.new()
			wm.size = Vector3(size.x, wh, size.z)
			root.add_child(part(wm, wall, Vector3(0, -size.y * 0.5 + wh * 0.5, 0)))
			var roof := CylinderMesh.new()                 # чотирисхилий дах (піраміда на 4 грані)
			roof.top_radius = 0.0
			roof.bottom_radius = maxf(size.x, size.z) * 0.74
			roof.height = size.y * 0.42
			roof.radial_segments = 4
			var roof_mi := part(roof, Color(0.55, 0.28, 0.2), Vector3(0, -size.y * 0.5 + wh + size.y * 0.21, 0))
			roof_mi.rotation = Vector3(0, PI * 0.25, 0)
			root.add_child(roof_mi)
			var dm := BoxMesh.new()                        # двері (до гравця, −Z)
			dm.size = Vector3(size.x * 0.22, wh * 0.6, 0.08)
			root.add_child(part(dm, Color(0.35, 0.22, 0.14), Vector3(0, -size.y * 0.5 + wh * 0.3, -size.z * 0.5)))
			for sx in [-1.0, 1.0]:                          # вікна
				var win := BoxMesh.new()
				win.size = Vector3(size.x * 0.16, wh * 0.26, 0.06)
				root.add_child(part(win, Color(0.6, 0.78, 0.9),
						Vector3(sx * size.x * 0.28, -size.y * 0.5 + wh * 0.58, -size.z * 0.5)))
			var chim := BoxMesh.new()                      # комин
			chim.size = Vector3(size.x * 0.1, size.y * 0.28, size.z * 0.1)
			root.add_child(part(chim, Color(0.5, 0.3, 0.25),
					Vector3(size.x * 0.25, -size.y * 0.5 + wh + size.y * 0.32, size.z * 0.2)))
		"kolobok":
			root.free()
			return make_kolobok(maxf(size.x, size.y), col, -size.y * 0.5)
		"character":
			root.free()
			var feat: Dictionary = o.get("human", {}) if o.get("human") is Dictionary else {}
			return make_humanoid(clampf(size.y, 0.4, 6.0), col if col.a > 0.0 else Color(0.85, 0.3, 0.3),
				_SKIN, Color(0, 0, 0, 0), feat)
		"animal":
			root.free()
			return make_animal(str(o.get("kind", "rabbit")), clampf(size.y, 0.1, 6.0), col, -size.y * 0.5)
	return root


static func flat_k(p: Vector2, anchors: Array, paths: Array) -> float:
	# 0 — біля об'єктів гри й на шляху до цілі (там рівно), 1 — далеко (повна висота пагорбів)
	var d := 1e9
	for a in anchors:
		d = minf(d, p.distance_to(Vector2(a.x, a.y)))
	for seg in paths:
		var a2: Vector2 = seg[0]
		var b2: Vector2 = seg[1]
		d = minf(d, p.distance_to(Geometry2D.get_closest_point_to_segment(p, a2, b2)))
	var k := clampf((d - 1.6) / 3.0, 0.0, 1.0)
	return k * k * (3.0 - 2.0 * k)


static func make_terrain(o: Dictionary, anchors: Array, paths: Array) -> Node3D:
	var size := size_of(o)
	var w := clampi(int(size.x), 8, 120)
	var d := clampi(int(size.z), 8, 120)
	w -= w % 2
	d -= d % 2
	var c := pos_of(o)
	var amp := clampf(float(o.get("height", 2.5)), 0.0, 10.0)
	var noise := FastNoiseLite.new()
	noise.seed = int(o.get("seed", 7))
	noise.frequency = clampf(float(o.get("roughness", 0.06)), 0.01, 0.3)
	var ground := Color.from_string(str(o.get("color", "")), Color(0.35, 0.54, 0.24))
	var stone := Color(0.50, 0.47, 0.43)
	var heights := PackedFloat32Array()
	heights.resize((w + 1) * (d + 1))
	for j in d + 1:
		for i in w + 1:
			var x := c.x - w * 0.5 + i
			var z := c.z - d * 0.5 + j
			var n := noise.get_noise_2d(x, z) * 0.5 + 0.5
			heights[j * (w + 1) + i] = n * amp * flat_k(Vector2(x, z), anchors, paths)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for j in d + 1:
		for i in w + 1:
			var hgt := heights[j * (w + 1) + i]
			var hl := heights[j * (w + 1) + maxi(i - 1, 0)]
			var hr := heights[j * (w + 1) + mini(i + 1, w)]
			var hu := heights[maxi(j - 1, 0) * (w + 1) + i]
			var hd := heights[mini(j + 1, d) * (w + 1) + i]
			st.set_normal(Vector3(hl - hr, 2.0, hu - hd).normalized())
			st.set_color(ground.lerp(stone, smoothstep(0.55, 0.95, hgt / maxf(amp, 0.01))))
			st.add_vertex(Vector3(-w * 0.5 + i, hgt, -d * 0.5 + j))
	for j in d:
		for i in w:
			var a := j * (w + 1) + i
			var e := a + (w + 1)
			st.add_index(a)
			st.add_index(a + 1)
			st.add_index(e)
			st.add_index(a + 1)
			st.add_index(e + 1)
			st.add_index(e)
	var body := StaticBody3D.new()
	body.name = "Terrain"
	body.position = Vector3(c.x, 0, c.z)
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 1.0
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	mi.material_override = m
	body.add_child(mi)
	var hm := HeightMapShape3D.new()
	hm.map_width = w + 1
	hm.map_depth = d + 1
	hm.map_data = heights
	var col := CollisionShape3D.new()
	col.shape = hm
	body.add_child(col)
	return body


static func water_mesh(o: Dictionary) -> MeshInstance3D:
	var size := size_of(o)
	var pm := PlaneMesh.new()
	pm.size = Vector2(size.x, size.z)
	pm.subdivide_width = clampi(int(size.x), 2, 60)
	pm.subdivide_depth = clampi(int(size.z), 2, 60)
	var mi := MeshInstance3D.new()
	mi.mesh = pm
	var sh := Shader.new()
	sh.code = WATER_SHADER
	var mat := ShaderMaterial.new()
	mat.shader = sh
	var tint := Color.from_string(str(o.get("color", "")), Color(0.18, 0.5, 0.75))
	tint.a = 0.72
	mat.set_shader_parameter("tint", tint)
	mi.material_override = mat
	return mi
