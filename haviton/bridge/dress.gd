extends RefCounted
## Оздоблення рівня, яке гра малює сама: трава, квіти й камінці навколо (MultiMesh — тисячі штук без
## гальмування), обрій із дерев і пагорбів, щоб за тином не було порожньої площини, і підлога хати
## лише всередині стін.

const Props = preload("res://haviton/props.gd")

const DENSITY := [0.8, 1.1, 1.4]          # якість графіки 0/1/2 — скільки розсипу (трава — дешевий MultiMesh, тож і на планшеті густо)


static func floor_patch(area: Array, mat: Material) -> MeshInstance3D:
	## Підлога хати: тонка плита в межах стін (трохи вище за землю, щоб не мерехтіло).
	var x0 := float(area[0])
	var z0 := float(area[1])
	var x1 := float(area[2])
	var z1 := float(area[3])
	var pm := PlaneMesh.new()
	pm.size = Vector2(maxf(0.5, x1 - x0), maxf(0.5, z1 - z0))
	var mi := MeshInstance3D.new()
	mi.name = "FloorPatch"
	mi.mesh = pm
	mi.material_override = mat
	mi.position = Vector3((x0 + x1) * 0.5, 0.012, (z0 + z1) * 0.5)
	return mi


static func _palette(kind: String) -> Dictionary:
	match kind:
		"winter":
			return {"grass": Color(0.86, 0.9, 0.95), "flowers": [], "tree": "pine", "leaf": Color(0.82, 0.88, 0.9),
					"hill": Color(0.9, 0.93, 0.97), "grass_n": 0.25}
		"forest":
			return {"grass": Color(0.24, 0.46, 0.2), "flowers": [Color(0.95, 0.95, 0.9), Color(0.6, 0.5, 0.9)],
					"tree": "mix", "leaf": Color(0.2, 0.45, 0.22), "hill": Color(0.22, 0.38, 0.2), "grass_n": 1.0}
		"castle":
			return {"grass": Color(0.33, 0.52, 0.25), "flowers": [Color(0.95, 0.85, 0.3)], "tree": "pine",
					"leaf": Color(0.18, 0.4, 0.24), "hill": Color(0.34, 0.46, 0.3), "grass_n": 0.6}
		"home":
			return {"grass": Color(0.4, 0.58, 0.28), "flowers": [Color(0.97, 0.85, 0.3), Color(0.9, 0.4, 0.4)],
					"tree": "tree", "leaf": Color(0.3, 0.52, 0.26), "hill": Color(0.4, 0.55, 0.3), "grass_n": 0.5}
		"path":
			return {"grass": Color(0.34, 0.54, 0.24), "flowers": [Color(0.98, 0.95, 0.9), Color(0.9, 0.8, 0.3)],
					"tree": "mix", "leaf": Color(0.24, 0.46, 0.22), "hill": Color(0.3, 0.46, 0.26), "grass_n": 0.8}
		"clearing":
			return {"grass": Color(0.4, 0.64, 0.28), "flowers": [Color(0.98, 0.98, 0.95), Color(0.98, 0.82, 0.2),
					Color(0.9, 0.3, 0.4), Color(0.55, 0.5, 0.95), Color(0.95, 0.6, 0.8)],
					"tree": "tree", "leaf": Color(0.32, 0.58, 0.26), "hill": Color(0.4, 0.6, 0.3), "grass_n": 1.0}
		"water":
			return {"grass": Color(0.3, 0.52, 0.34), "flowers": [Color(0.8, 0.85, 0.95), Color(0.95, 0.95, 0.8)],
					"tree": "pine", "leaf": Color(0.22, 0.44, 0.3), "hill": Color(0.3, 0.46, 0.34), "grass_n": 0.7}
		_:
			return {"grass": Color(0.36, 0.6, 0.26), "flowers": [Color(0.98, 0.98, 0.95), Color(0.98, 0.85, 0.2),
					Color(0.85, 0.25, 0.3), Color(0.45, 0.55, 0.95)], "tree": "tree", "leaf": Color(0.3, 0.56, 0.25),
					"hill": Color(0.38, 0.58, 0.3), "grass_n": 1.0}


static func _tuft() -> ArrayMesh:
	## Пучок трави: три перехрещені травинки, знизу темніші (виглядає об'ємно без тіней).
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 3:
		var a := PI * float(i) / 3.0
		var d := Vector3(cos(a), 0, sin(a)) * 0.09
		var lean := Vector3(sin(a * 2.0), 0, cos(a * 3.0)) * 0.05
		# нормаль угору: травинка освітлена як земля під нею (а не чорна з тіньового боку)
		st.set_normal(Vector3.UP)
		st.set_color(Color(0.7, 0.72, 0.62))
		st.add_vertex(-d)
		st.set_normal(Vector3.UP)
		st.set_color(Color(0.7, 0.72, 0.62))
		st.add_vertex(d)
		st.set_normal(Vector3.UP)
		st.set_color(Color(1.25, 1.25, 1.1))
		st.add_vertex(Vector3(0, 0.32, 0) + lean)
	return st.commit()


static func _mm(mesh: Mesh, count: int, colors: bool) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = colors
	mm.mesh = mesh
	mm.instance_count = count
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mmi


static func _free(p: Vector2, blocked: Array) -> bool:
	for r in blocked:
		if (r as Rect2).has_point(p):
			return false
	return true


static func scatter(kind: String, bounds: Rect2, blocked: Array, quality: int, seed: int) -> Node3D:
	## Трава, квіти й камінці на землі навколо гри; не під стінами, меблями й не в хаті.
	var root := Node3D.new()
	root.name = "Scatter"
	var pal := _palette(kind)
	var rng := RandomNumberGenerator.new()
	rng.seed = seed
	var area := bounds.grow(6.0)
	var dens: float = DENSITY[clampi(quality, 0, 2)]
	var n_grass := int(clampf(area.get_area() * 2.4 * dens * float(pal["grass_n"]), 0, 16000))
	var grass_pts := []
	var tries := 0
	while grass_pts.size() < n_grass and tries < n_grass * 3:
		tries += 1
		var p := Vector2(rng.randf_range(area.position.x, area.end.x), rng.randf_range(area.position.y, area.end.y))
		if _free(p, blocked):
			grass_pts.append(p)
	if not grass_pts.is_empty():
		var mat := StandardMaterial3D.new()
		mat.vertex_color_use_as_albedo = true
		# без освітлення: тонка травинка з обох боків однакова (інакше зворотний бік — чорний)
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = (pal["grass"] as Color).lightened(0.12)
		mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		var tuft := _tuft()
		tuft.surface_set_material(0, mat)
		var g := _mm(tuft, grass_pts.size(), true)
		g.name = "Grass"
		for i in grass_pts.size():
			var p: Vector2 = grass_pts[i]
			var s := rng.randf_range(0.6, 1.5)
			var b := Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s * rng.randf_range(0.8, 1.4), s))
			g.multimesh.set_instance_transform(i, Transform3D(b, Vector3(p.x, 0, p.y)))
			var v := rng.randf_range(0.8, 1.15)
			g.multimesh.set_instance_color(i, Color(v, v * rng.randf_range(0.95, 1.08), v))
		root.add_child(g)
	var flowers: Array = pal["flowers"]
	if not flowers.is_empty():
		var n_fl := int(n_grass * 0.13)
		var fm := SphereMesh.new()
		fm.radius = 0.05
		fm.height = 0.07
		fm.radial_segments = 6
		fm.rings = 3
		var fmat := StandardMaterial3D.new()
		fmat.vertex_color_use_as_albedo = true
		fmat.roughness = 0.7
		fm.material = fmat
		var f := _mm(fm, n_fl, true)
		f.name = "Flowers"
		var k := 0
		var t2 := 0
		while k < n_fl and t2 < n_fl * 4:
			t2 += 1
			var p := Vector2(rng.randf_range(area.position.x, area.end.x), rng.randf_range(area.position.y, area.end.y))
			if not _free(p, blocked):
				continue
			f.multimesh.set_instance_transform(k, Transform3D(Basis(), Vector3(p.x, rng.randf_range(0.14, 0.3), p.y)))
			f.multimesh.set_instance_color(k, flowers[rng.randi() % flowers.size()])
			k += 1
		f.multimesh.visible_instance_count = k
		root.add_child(f)
	var n_st := int(clampf(area.get_area() * 0.04 * dens, 0, 300))
	if n_st > 0:
		var sm := SphereMesh.new()
		sm.radius = 0.5
		sm.height = 1.0
		sm.radial_segments = 6
		sm.rings = 3
		var smat := StandardMaterial3D.new()
		smat.vertex_color_use_as_albedo = true
		smat.roughness = 0.95
		sm.material = smat
		var stn := _mm(sm, n_st, true)
		stn.name = "Pebbles"
		var j := 0
		var t3 := 0
		while j < n_st and t3 < n_st * 4:
			t3 += 1
			var p := Vector2(rng.randf_range(area.position.x, area.end.x), rng.randf_range(area.position.y, area.end.y))
			if not _free(p, blocked):
				continue
			var r := rng.randf_range(0.05, 0.22)
			var bs := Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(r * 1.3, r * 0.6, r))
			stn.multimesh.set_instance_transform(j, Transform3D(bs, Vector3(p.x, r * 0.15, p.y)))
			var gcol := rng.randf_range(0.42, 0.62)
			stn.multimesh.set_instance_color(j, Color(gcol, gcol * 0.98, gcol * 0.94))
			j += 1
		stn.multimesh.visible_instance_count = j
		root.add_child(stn)
	# кущі — невисокі листяні купки між травою (середній ярус, щоб світ не був пласким)
	var n_bush := int(clampf(area.get_area() * 0.03 * dens * float(pal["grass_n"]), 0, 240))
	if n_bush > 0:
		var bm := SphereMesh.new()
		bm.radius = 0.5
		bm.height = 0.8
		bm.radial_segments = 7
		bm.rings = 4
		var bmat := StandardMaterial3D.new()
		bmat.vertex_color_use_as_albedo = true
		bmat.roughness = 0.9
		bm.material = bmat
		var leaf: Color = pal["leaf"]
		var bn := _mm(bm, n_bush, true)
		bn.name = "Bushes"
		var bj := 0
		var tb := 0
		while bj < n_bush and tb < n_bush * 5:
			tb += 1
			var p := Vector2(rng.randf_range(area.position.x, area.end.x), rng.randf_range(area.position.y, area.end.y))
			if not _free(p, blocked):
				continue
			var r := rng.randf_range(0.35, 0.8)
			var bs := Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(r * 1.4, r, r * 1.3))
			bn.multimesh.set_instance_transform(bj, Transform3D(bs, Vector3(p.x, r * 0.5, p.y)))
			var sh := rng.randf_range(0.82, 1.12)
			bn.multimesh.set_instance_color(bj, Color(leaf.r * sh, leaf.g * sh, leaf.b * sh))
			bj += 1
		bn.multimesh.visible_instance_count = bj
		root.add_child(bn)
	return root


static func horizon(kind: String, bounds: Rect2, quality: int, seed: int) -> Node3D:
	## Обрій: кільце дерев і пологих пагорбів за межами гри — світ не обривається порожнечею.
	var root := Node3D.new()
	root.name = "Horizon"
	var pal := _palette(kind)
	var rng := RandomNumberGenerator.new()
	rng.seed = seed + 7
	var c := bounds.get_center()
	# кільце масштабується під рівень будь-якого розміру — раніше на великих рівнях обрій не будувався зовсім
	var r0 := maxf(bounds.size.x, bounds.size.y) * 0.5 + 8.0
	var circ := TAU * r0
	# два кільця дерев: ближче — вищі й світліші, далі — нижчі й темніші (глибина)
	for ring in 2:
		var dark := -0.14 if ring == 1 else 0.02
		var base_r := r0 + float(ring) * 11.0
		var n := int(clampf(circ / (2.6 if ring == 0 else 3.4), 10, 120))
		n = int(n * [0.5, 0.8, 1.0][clampi(quality, 0, 2)])
		for i in n:
			var a := TAU * float(i) / float(maxi(n, 1)) + rng.randf_range(-0.1, 0.1)
			var r := rng.randf_range(base_r, base_r + 8.0)
			var h := rng.randf_range(3.5, 7.0) * (0.8 if ring == 1 else 1.0)
			var shape := str(pal["tree"])
			if shape == "mix":
				shape = "pine" if rng.randf() < 0.5 else "tree"
			var t := Props.make_prop(shape, {"size": [h * 0.6, h, h * 0.6], "color": "#" + (pal["leaf"] as Color)
					.lightened(dark + rng.randf_range(-0.1, 0.1)).to_html(false)})
			t.position = Vector3(c.x + cos(a) * r, h * 0.5, c.y + sin(a) * r)
			t.rotation.y = rng.randf() * TAU
			root.add_child(t)
	var hm := StandardMaterial3D.new()
	hm.albedo_color = pal["hill"]
	hm.roughness = 1.0
	var n_hill := 10
	var hr := r0 + 26.0
	for i in n_hill:
		var a := TAU * float(i) / float(n_hill) + rng.randf() * 0.4
		var sm := SphereMesh.new()
		sm.radius = 1.0
		sm.height = 2.0
		sm.radial_segments = 16
		sm.rings = 8
		var hill := MeshInstance3D.new()
		hill.mesh = sm
		hill.material_override = hm
		var w := rng.randf_range(10.0, 18.0)
		hill.scale = Vector3(w, rng.randf_range(3.0, 6.0), w * rng.randf_range(0.6, 1.0))
		hill.position = Vector3(c.x + cos(a) * hr, -0.6, c.y + sin(a) * hr)
		hill.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(hill)
	return root


static func _hut(center: Vector2, rng: RandomNumberGenerator) -> Node3D:
	## Проста хата збоку від шляху: стіни + двосхилий дах (щоб «дім» читався одразу).
	var h := Node3D.new()
	h.name = "Hut"
	var wall := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(4.0, 3.0, 4.0)
	wall.mesh = bm
	var wm := StandardMaterial3D.new()
	wm.albedo_color = Color(0.74, 0.58, 0.42)
	wm.roughness = 1.0
	wall.material_override = wm
	wall.position = Vector3(0, 1.5, 0)
	h.add_child(wall)
	var roof := MeshInstance3D.new()
	var rmb := BoxMesh.new()
	rmb.size = Vector3(5.2, 1.4, 5.2)
	roof.mesh = rmb
	var rm := StandardMaterial3D.new()
	rm.albedo_color = Color(0.5, 0.26, 0.2)
	rm.roughness = 1.0
	roof.material_override = rm
	roof.position = Vector3(0, 3.5, 0)
	roof.rotation.y = PI / 4.0
	h.add_child(roof)
	h.position = Vector3(center.x + 7.5, 0, center.y)
	return h


static func zone_trees(env: String, center: Vector2, radius: float, blocked: Array,
		quality: int, seed: int) -> Node3D:
	## Дерева ВСЕРЕДИНІ зони за її середовищем: ліс — густо, стежка — рідше обабіч,
	## галявина/вода — відкрито, хата — будинок збоку. Центральну смугу лишаємо чистою (прохід).
	var root := Node3D.new()
	root.name = "Zone_" + env
	var rng := RandomNumberGenerator.new()
	rng.seed = seed
	var pal := _palette(env)
	var n := 0
	match env:
		"forest":
			n = int([8, 14, 22][clampi(quality, 0, 2)])
		"path":
			n = int([3, 5, 8][clampi(quality, 0, 2)])
		"water":
			n = int([2, 3, 5][clampi(quality, 0, 2)])
		_:
			n = 0
	var corridor := 3.2
	var placed := 0
	var tries := 0
	while placed < n and tries < n * 8:
		tries += 1
		var px := center.x + rng.randf_range(-radius, radius)
		var pz := center.y + rng.randf_range(-radius, radius)
		if absf(px - center.x) < corridor:
			continue
		if Vector2(px, pz).distance_to(center) > radius:
			continue
		var skip := false
		for b in blocked:
			if (b as Rect2).has_point(Vector2(px, pz)):
				skip = true
				break
		if skip:
			continue
		var hh := rng.randf_range(3.0, 6.0)
		var shape := str(pal["tree"])
		if shape == "mix":
			shape = "pine" if rng.randf() < 0.5 else "tree"
		var t := Props.make_prop(shape, {"size": [hh * 0.55, hh, hh * 0.55],
				"color": "#" + (pal["leaf"] as Color).lightened(rng.randf_range(-0.12, 0.08)).to_html(false)})
		t.position = Vector3(px, hh * 0.5, pz)
		t.rotation.y = rng.randf() * TAU
		root.add_child(t)
		placed += 1
	if env == "home":
		root.add_child(_hut(center, rng))
	return root
