extends RefCounted
## Спільні фігури Haviton для гри (game.gd) і вікна сцени (viewer.gd):
## живі персонажі, дерева, ялинки, каміння, кущі, пагорби й вода.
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


static func make_humanoid(h: float, color: Color) -> Node3D:
	# людиноподібний персонаж з простих фігур: тулуб, голова з очима, руки й ноги на шарнірах
	var sc := h / 1.6
	var rig := Node3D.new()
	rig.name = "Rig"
	rig.set_meta("humanoid", true)
	var torso := Node3D.new()
	torso.name = "Torso"
	rig.add_child(torso)
	var skin := Color(0.96, 0.80, 0.66)
	var dark := color.darkened(0.4)
	torso.add_child(part(capsule(0.19 * sc, 0.58 * sc), color, Vector3(0, 0.15 * sc, 0)))
	torso.add_child(part(ball(0.17 * sc), skin, Vector3(0, 0.6 * sc, 0)))
	for side in [-1.0, 1.0]:
		torso.add_child(part(ball(0.028 * sc), Color(0.08, 0.08, 0.1), Vector3(side * 0.06 * sc, 0.63 * sc, -0.15 * sc)))
		var arm := Node3D.new()
		arm.position = Vector3(side * 0.25 * sc, 0.38 * sc, 0)
		arm.add_child(part(capsule(0.055 * sc, 0.5 * sc), color, Vector3(0, -0.22 * sc, 0)))
		arm.add_child(part(ball(0.06 * sc), skin, Vector3(0, -0.47 * sc, 0)))
		torso.add_child(arm)
		rig.set_meta("arm_r" if side > 0 else "arm_l", arm)
		var leg := Node3D.new()
		leg.position = Vector3(side * 0.1 * sc, -0.1 * sc, 0)
		leg.add_child(part(capsule(0.075 * sc, 0.68 * sc), dark, Vector3(0, -0.34 * sc, 0)))
		rig.add_child(leg)
		rig.set_meta("leg_r" if side > 0 else "leg_l", leg)
	rig.set_meta("torso", torso)
	return rig


static func make_prop(shape: String, o: Dictionary) -> Node3D:
	var size := size_of(o)
	var col := Color.from_string(str(o.get("color", "")), Color(0, 0, 0, 0))
	var root := Node3D.new()
	var bark := Color(0.42, 0.29, 0.18)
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
		"character":
			root.free()
			return make_humanoid(clampf(size.y, 0.4, 6.0), col if col.a > 0.0 else Color(0.85, 0.3, 0.3))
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
