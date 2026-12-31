extends RefCounted
## Моделі для поїздок — власна форма, а не коробки й кулі: ластівка та листок латаття з квіткою.

const BLUE := Color(0.07, 0.1, 0.26)
const WHITE := Color(0.95, 0.92, 0.85)
const RUST := Color(0.66, 0.22, 0.1)


static func _finish(parent: Node3D, st: SurfaceTool, at := Vector3.ZERO) -> MeshInstance3D:
	st.generate_normals()
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.roughness = 0.6
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = m
	mi.position = at
	parent.add_child(mi)
	return mi


static func _tri(st: SurfaceTool, a: Vector3, ca: Color, b: Vector3, cb: Color, c: Vector3, cc: Color) -> void:
	for v in [[a, ca], [b, cb], [c, cc]]:
		st.set_color(v[1])
		st.add_vertex(v[0])


static func _begin() -> SurfaceTool:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(0)
	return st


static func _plate(st: SurfaceTool, pts: Array, thick: float, top: Color, under: Color) -> void:
	## Плоска деталь за контуром (крило, хвіст): верх, низ і край.
	var flat := PackedVector2Array()
	for p in pts:
		flat.append(Vector2(p.x, p.z))
	var ids := Geometry2D.triangulate_polygon(flat)
	var up := Vector3(0, thick * 0.5, 0)
	for i in range(0, ids.size(), 3):
		_tri(st, pts[ids[i]] + up, top, pts[ids[i + 1]] + up, top, pts[ids[i + 2]] + up, top)
		_tri(st, pts[ids[i + 2]] - up, under, pts[ids[i + 1]] - up, under, pts[ids[i]] - up, under)
	for i in pts.size():
		var a: Vector3 = pts[i]
		var b: Vector3 = pts[(i + 1) % pts.size()]
		_tri(st, a + up, top, b + up, top, b - up, top)
		_tri(st, a + up, top, b - up, top, a - up, top)


static func swallow(root: Node3D) -> void:
	# тулуб із головою й дзьобом — одна обтічна поверхня: [z, півширина, піввисота, центр по y]
	var rings := [[-1.32, 0.01, 0.01, 0.66], [-1.16, 0.05, 0.045, 0.66], [-1.1, 0.13, 0.12, 0.68], [-0.92, 0.22, 0.21, 0.72],
		[-0.72, 0.2, 0.19, 0.66], [-0.46, 0.31, 0.27, 0.54], [-0.1, 0.36, 0.3, 0.48], [0.3, 0.29, 0.23, 0.5],
		[0.66, 0.16, 0.12, 0.54], [0.9, 0.07, 0.05, 0.56]]
	const N := 18
	var color := func(z: float, a: float) -> Color:
		if z < -1.12:
			return Color(0.12, 0.1, 0.1)                                # дзьоб
		if sin(a) > -0.15:
			return BLUE
		return RUST if z < -0.6 else WHITE                              # руде горло, світле черевце
	var point := func(r: Array, a: float) -> Vector3:
		return Vector3(cos(a) * r[1], r[3] + sin(a) * r[2], r[0])
	var st := _begin()
	for i in rings.size() - 1:
		for j in N:
			var a0 := TAU * j / N
			var a1 := TAU * (j + 1) / N
			var p: Array = rings[i]
			var q: Array = rings[i + 1]
			_tri(st, point.call(p, a0), color.call(p[0], a0), point.call(q, a0), color.call(q[0], a0), point.call(q, a1), color.call(q[0], a1))
			_tri(st, point.call(p, a0), color.call(p[0], a0), point.call(q, a1), color.call(q[0], a1), point.call(p, a1), color.call(p[0], a1))
	_finish(root, st)
	for s in [-1.0, 1.0]:
		var eye := _begin()                                             # очі з відблиском
		for part in [[0.045, Color.BLACK, Vector3.ZERO], [0.015, Color.WHITE, Vector3(s * 0.04, 0.02, -0.015)]]:
			for j in 8:
				var a := TAU * j / 8
				var b := TAU * (j + 1) / 8
				var o: Vector3 = part[2]
				_tri(eye, o, part[1], o + Vector3(0, sin(a), cos(a)) * part[0], part[1], o + Vector3(0, sin(b), cos(b)) * part[0], part[1])
		_finish(root, eye, Vector3(s * 0.2, 0.77, -0.94))
		# крило серпом; вузол крила махає
		var wing := Node3D.new()
		wing.name = "WingL" if s < 0 else "WingR"
		wing.position = Vector3(s * 0.26, 0.58, -0.1)
		root.add_child(wing)
		var front := [Vector3(0, 0, -0.34), Vector3(0.45, 0, -0.47), Vector3(1.0, 0, -0.34), Vector3(1.5, 0, 0.02), Vector3(1.95, 0, 0.62)]
		var back := [Vector3(1.42, 0, 0.36), Vector3(1.05, 0, 0.2), Vector3(0.86, 0, 0.34), Vector3(0.6, 0, 0.24), Vector3(0.4, 0, 0.42), Vector3(0, 0, 0.3)]
		var pts := []
		for p in front + back:
			pts.append(Vector3(p.x * s, p.y, p.z))
		var w := _begin()
		_plate(w, pts, 0.05, BLUE, Color(0.2, 0.2, 0.28))
		_finish(wing, w)
	var tail := _begin()                                                # хвіст вилочкою
	_plate(tail, [Vector3(-0.14, 0.56, 0.7), Vector3(0.14, 0.56, 0.7), Vector3(0.34, 0.56, 1.2), Vector3(0.52, 0.56, 1.9),
		Vector3(0.2, 0.56, 1.42), Vector3(0, 0.56, 1.14), Vector3(-0.2, 0.56, 1.42), Vector3(-0.52, 0.56, 1.9), Vector3(-0.34, 0.56, 1.2)],
		0.04, BLUE, Color(0.2, 0.2, 0.28))
	_finish(root, tail)


static func lily(root: Node3D) -> void:
	# листок: хвилястий край із вирізом, загнутий бортик, жилки
	const N := 48
	var dark := Color(0.12, 0.38, 0.14)
	var green := Color(0.26, 0.58, 0.2)
	var vein := Color(0.55, 0.76, 0.34)
	var rim := func(a: float, k: float, y: float) -> Vector3:
		var r := 0.95 * (1.0 + 0.035 * sin(a * 9.0)) * k
		return Vector3(cos(a) * r, y, sin(a) * r)
	var st := _begin()
	var mid := Vector3(0, 0.1, 0)
	for j in N:
		var a0 := 0.22 + (TAU - 0.44) * j / N
		var a1 := 0.22 + (TAU - 0.44) * (j + 1) / N
		_tri(st, mid, vein, rim.call(a1, 0.86, 0.13), green, rim.call(a0, 0.86, 0.13), green)
		for q in [[0.86, 0.13, green, 1.0, 0.22, dark], [1.0, 0.22, dark, 0.93, 0.03, dark]]:
			_tri(st, rim.call(a0, q[0], q[1]), q[2], rim.call(a1, q[0], q[1]), q[2], rim.call(a1, q[3], q[4]), q[5])
			_tri(st, rim.call(a0, q[0], q[1]), q[2], rim.call(a1, q[3], q[4]), q[5], rim.call(a0, q[3], q[4]), q[5])
	for i in 9:
		var a := 0.5 + (TAU - 1.0) * i / 8.0
		var side := Vector3(-sin(a), 0, cos(a)) * 0.022
		_tri(st, mid + side + Vector3(0, 0.012, 0), vein, rim.call(a, 0.84, 0.14), vein, mid - side + Vector3(0, 0.012, 0), vein)
	_finish(root, st)
	var f := _begin()                                                   # квітка з пелюстками
	for ring in [[11, 0.36, 0.1, Color(0.98, 0.66, 0.78)], [8, 0.27, 0.2, Color(1.0, 0.84, 0.9)], [6, 0.17, 0.27, Color(1.0, 0.95, 0.96)]]:
		for i in ring[0]:
			var a: float = TAU * i / ring[0] + ring[1]
			var dir: Vector3 = Vector3(cos(a), 0, sin(a))
			var side: Vector3 = Vector3(-dir.z, 0, dir.x) * float(ring[1]) * 0.3
			var tip: Vector3 = dir * float(ring[1]) + Vector3(0, ring[2], 0)
			var belly: Vector3 = dir * float(ring[1]) * 0.55 + Vector3(0, float(ring[2]) * 0.35, 0)
			_tri(f, Vector3.ZERO, ring[3], belly + side, ring[3], tip, Color.WHITE)
			_tri(f, Vector3.ZERO, ring[3], tip, Color.WHITE, belly - side, ring[3])
	for i in 14:
		var a := TAU * i / 14.0
		_tri(f, Vector3(0, 0.03, 0), Color(0.95, 0.65, 0.1), Vector3(cos(a) * 0.035, 0.2, sin(a) * 0.035), Color(1, 0.86, 0.2),
			Vector3(cos(a + 0.3) * 0.085, 0.14, sin(a + 0.3) * 0.085), Color(1, 0.86, 0.2))
	_finish(root, f, Vector3(0.52, 0.16, 0.42))


static func pumpkin(root: Node3D, size: Vector3) -> void:
	# ребристий гарбуз із хвостиком; центр — у центрі об'єкта
	const N := 40
	const R := 10
	var orange := Color(0.93, 0.47, 0.06)
	var deep := Color(0.66, 0.28, 0.03)
	var point := func(i: int, j: int) -> Vector3:
		var v := PI * i / R - PI * 0.5
		var a := TAU * j / N
		var rib := 1.0 - 0.14 * pow(1.0 - absf(sin(a * 5.0)), 2.0)
		return Vector3(cos(v) * cos(a) * size.x * 0.5 * rib, sin(v) * size.y * 0.4 * rib - size.y * 0.1, cos(v) * sin(a) * size.z * 0.5 * rib)
	var color := func(j: int) -> Color:
		return deep.lerp(orange, clampf(absf(sin(TAU * j / N * 5.0)) * 2.0, 0.0, 1.0))
	var st := _begin()
	for i in R:
		for j in N:
			_tri(st, point.call(i, j), color.call(j), point.call(i + 1, j), color.call(j + 1 - 1), point.call(i + 1, j + 1), color.call(j + 1))
			_tri(st, point.call(i, j), color.call(j), point.call(i + 1, j + 1), color.call(j + 1), point.call(i, j + 1), color.call(j + 1))
	_finish(root, st)
	var stem := _begin()
	var top := size.y * 0.27
	for j in 8:
		var a := TAU * j / 8.0
		var b := TAU * (j + 1) / 8.0
		var p := Vector3(cos(a), 0, sin(a)) * size.x * 0.07
		var q := Vector3(cos(b), 0, sin(b)) * size.x * 0.07
		var up := Vector3(size.x * 0.06, size.y * 0.2, 0)
		var green := Color(0.25, 0.42, 0.1)
		_tri(stem, p + Vector3(0, top, 0), green, p * 0.6 + up + Vector3(0, top, 0), green, q * 0.6 + up + Vector3(0, top, 0), green)
		_tri(stem, p + Vector3(0, top, 0), green, q * 0.6 + up + Vector3(0, top, 0), green, q + Vector3(0, top, 0), green)
	_finish(root, stem)
