extends RefCounted
## Справжня хата навколо дії в приміщенні: стіни на повну висоту з вікнами й дверима, стеля з балками,
## солом'яний дах. Те, що опиняється між камерою й героєм (вид згори чи збоку), ховається.

const H := 3.0          # висота стін
const T := 0.24         # товщина
const WINDOW := 1.1
const DOOR := 1.2
const NEEDED := ["goal", "npc", "item", "pickup", "checkpoint", "enemy", "boss"]


static func _mat(color: Color, glow := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = 0.95
	if glow > 0.0:
		m.emission_enabled = true
		m.emission = color
		m.emission_energy_multiplier = glow
	return m


static func _box(parent: Node3D, size: Vector3, pos: Vector3, mat: Material, solid := false) -> void:
	var bm := BoxMesh.new()
	bm.size = size
	var mi := MeshInstance3D.new()
	mi.mesh = bm
	mi.material_override = mat
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF   # інакше всередині темно
	parent.add_child(mi)
	if solid:
		var body := StaticBody3D.new()
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = size
		cs.shape = bs
		body.add_child(cs)
		body.position = pos
		parent.add_child(body)


static func rect_of(area) -> Rect2:
	if typeof(area) != TYPE_ARRAY or area.size() != 4:
		return Rect2()
	return Rect2(float(area[0]), float(area[1]), float(area[2]) - float(area[0]), float(area[3]) - float(area[1]))


static func is_ceiling(o: Dictionary) -> bool:
	## Стеля чи балки під нею, які поставив агент.
	var id := str(o.get("id", "")).to_lower()
	var p = o.get("position", [0, 0, 0])
	return float(p[1]) > 2.3 and (id.begins_with("stel") or id.begins_with("ceil") or id.begins_with("стел") or id.begins_with("balk") or id.begins_with("балк"))


static func is_wall(o: Dictionary) -> bool:
	var id := str(o.get("id", "")).to_lower()
	return id.begins_with("stina") or id.begins_with("stiny") or id.begins_with("wall") or id.begins_with("стін")


# вигляд приміщення: стіни, дерево чи оправа, скло, стеля, дах (солом'яний двосхилий чи плаский), ламп
const STYLES := {
	"house": [Color(0.93, 0.9, 0.82), Color(0.42, 0.27, 0.15), Color(0.62, 0.8, 0.95), Color(0.8, 0.68, 0.48), Color(0.72, 0.56, 0.24), true, Color(1.0, 0.86, 0.65)],
	"castle": [Color(0.56, 0.54, 0.51), Color(0.30, 0.25, 0.21), Color(0.95, 0.78, 0.48), Color(0.45, 0.42, 0.40), Color(0.36, 0.38, 0.43), false, Color(1.0, 0.76, 0.48)],
	"ship": [Color(0.52, 0.34, 0.20), Color(0.34, 0.21, 0.12), Color(0.55, 0.78, 0.90), Color(0.47, 0.31, 0.18), Color(0.55, 0.40, 0.25), false, Color(1.0, 0.80, 0.52)],
	"modern": [Color(0.86, 0.87, 0.84), Color(0.55, 0.42, 0.30), Color(0.66, 0.84, 0.98), Color(0.95, 0.95, 0.94), Color(0.50, 0.52, 0.55), false, Color(1.0, 0.96, 0.90)],
	"space": [Color(0.66, 0.71, 0.77), Color(0.34, 0.40, 0.48), Color(0.35, 0.75, 1.0), Color(0.78, 0.82, 0.87), Color(0.50, 0.55, 0.62), false, Color(0.85, 0.94, 1.0)],
	"arena": [Color(0.34, 0.34, 0.36), Color(0.20, 0.21, 0.24), Color(0.95, 0.45, 0.20), Color(0.20, 0.20, 0.22), Color(0.28, 0.29, 0.31), false, Color(1.0, 0.88, 0.70)]}


static func style_of(lv: Dictionary) -> String:
	## Яке приміщення: названо в рівні (places.room_kind), у давніших ігор — за світом.
	var k := str(lv.get("room_kind", ""))
	if k == "":
		var look = lv.get("look", {})
		k = str({"castle": "castle", "cave": "cave", "space": "space", "underwater": "space", "city": "modern"}.get(str(look.get("world", "")) if typeof(look) == TYPE_DICTIONARY else "", "house"))
	return k


static func build(r: Rect2, objects: Array, start: Vector3, style := "house") -> Dictionary:
	## {} — хати нема (дія надворі або надто тісно).
	if style == "cave":                             # печера має свої скелі, хата в ній зайва
		return {}
	var st: Array = STYLES.get(style, STYLES["house"])
	if r.size.x < 3.0 or r.size.y < 3.0 or not r.grow(0.1).has_point(Vector2(start.x, start.z)):
		return {}
	var root := Node3D.new()
	root.name = "House"
	var c := r.get_center()
	# сторони: 0 — дальня (-Z), 1 — ближня (+Z), 2 — ліва, 3 — права
	var sides := [
		{"mid": Vector3(c.x, 0, r.position.y + T * 0.5), "len": r.size.x, "along": Vector3(1, 0, 0), "in": Vector3(0, 0, 1)},
		{"mid": Vector3(c.x, 0, r.end.y - T * 0.5), "len": r.size.x, "along": Vector3(1, 0, 0), "in": Vector3(0, 0, -1)},
		{"mid": Vector3(r.position.x + T * 0.5, 0, c.y), "len": r.size.y, "along": Vector3(0, 0, 1), "in": Vector3(1, 0, 0)},
		{"mid": Vector3(r.end.x - T * 0.5, 0, c.y), "len": r.size.y, "along": Vector3(0, 0, 1), "in": Vector3(-1, 0, 0)}]
	var open := {}                              # сторона → двері відчинені (за ними ціль чи персонаж)
	var door_side := 0
	for o in objects:
		var p = o.get("position", [0, 0, 0])
		if str(o.get("role", "")) in NEEDED:
			var pt := Vector2(float(p[0]), float(p[2]))
			var out := [r.position.y - pt.y, pt.y - r.end.y, r.position.x - pt.x, pt.x - r.end.x]
			var worst := 0
			for i in 4:
				if out[i] > out[worst]:
					worst = i
			if out[worst] > 0.0:
				open[worst] = true
			if str(o.get("role", "")) == "goal":
				var best := 0
				for i in 4:
					if out[i] > out[best]:
						best = i
				door_side = best
	var plaster := _mat(st[0])
	var wood := _mat(st[1])
	var glass := _mat(st[2], 0.55)
	var walls := []
	for i in 4:
		var sd: Dictionary = sides[i]
		var wall := Node3D.new()
		root.add_child(wall)
		_wall(wall, sd, open.has(i), i == door_side or open.has(i), plaster, wood, glass, style != "arena")
		walls.append({"node": wall, "mid": sd["mid"], "in": sd["in"]})
	var ceil := Node3D.new()
	root.add_child(ceil)
	_box(ceil, Vector3(r.size.x, 0.1, r.size.y), Vector3(c.x, H + 0.05, c.y), _mat(st[3], 0.12))
	var n := maxi(2, int(r.size.y / 1.8))
	for i in n:
		_box(ceil, Vector3(r.size.x, 0.16, 0.18), Vector3(c.x, H - 0.08, r.position.y + (i + 0.5) * r.size.y / n), wood)
	var roof := Node3D.new()
	root.add_child(roof)
	var thatch := _mat(st[4])
	var rise := clampf(r.size.x * 0.3, 1.0, 3.0)
	var half := r.size.x * 0.5 + 0.4
	if not st[5]:                                   # замок, каюта, школа — плаский дах
		_box(roof, Vector3(r.size.x + 0.5, 0.25, r.size.y + 0.5), Vector3(c.x, H + 0.25, c.y), thatch)
	for sgn in ([-1.0, 1.0] if st[5] else []):
		var slab := Node3D.new()
		slab.position = Vector3(c.x + sgn * half * 0.5, H + 0.1 + rise * 0.5, c.y)
		slab.rotation.z = -sgn * atan2(rise, half)
		roof.add_child(slab)
		_box(slab, Vector3(Vector2(half, rise).length(), 0.18, r.size.y + 0.8), Vector3.ZERO, thatch)
	var lamp := OmniLight3D.new()
	lamp.position = Vector3(c.x, H - 0.5, c.y)
	lamp.light_color = st[6]
	lamp.light_energy = 0.9
	lamp.omni_range = maxf(r.size.x, r.size.y) * 0.9 + 2.0
	root.add_child(lamp)
	return {"node": root, "rect": r, "walls": walls, "ceil": ceil, "roof": roof}


static func _wall(wall: Node3D, sd: Dictionary, open: bool, door: bool, plaster: Material, wood: Material, glass: Material, windows := true) -> void:
	var length: float = sd["len"]
	var along: Vector3 = sd["along"]
	var mid: Vector3 = sd["mid"]
	var flat := func(w: float, h: float, t: float) -> Vector3:
		return Vector3(w, h, t) if along.x > 0.5 else Vector3(t, h, w)
	var holes := []                              # [центр, ширина, двері?]
	if door:
		holes.append([0.0, DOOR, true])
	var x := -length * 0.5 + 1.3
	while windows and x <= length * 0.5 - 1.3:      # підпільна арена — без вікон
		if not door or absf(x) > (DOOR + WINDOW) * 0.5 + 0.3:
			holes.append([x, WINDOW, false])
		x += 2.4
	holes.sort_custom(func(a, b): return a[0] < b[0])
	var at := -length * 0.5
	for h in holes:
		var left: float = h[0] - h[1] * 0.5
		if left - at > 0.01:
			_box(wall, flat.call(left - at, H, T), mid + along * ((at + left) * 0.5) + Vector3(0, H * 0.5, 0), plaster, true)
		var p: Vector3 = mid + along * float(h[0])
		if h[2]:
			_box(wall, flat.call(DOOR, H - 2.15, T), p + Vector3(0, (H + 2.15) * 0.5, 0), plaster)
			for s in [-1.0, 1.0]:
				_box(wall, flat.call(0.1, 2.15, T + 0.06), p + along * (s * DOOR * 0.5) + Vector3(0, 1.075, 0), wood)
			_box(wall, flat.call(DOOR + 0.1, 0.1, T + 0.06), p + Vector3(0, 2.15, 0), wood)
			if not open:
				_box(wall, flat.call(DOOR - 0.08, 2.1, 0.12), p + Vector3(0, 1.05, 0), wood, true)
				_box(wall, flat.call(0.08, 0.08, 0.2), p + along * 0.38 + Vector3(0, 1.05, 0), _mat(Color(0.15, 0.13, 0.12)))
		else:
			_box(wall, flat.call(WINDOW, 1.0, T), p + Vector3(0, 0.5, 0), plaster, true)
			_box(wall, flat.call(WINDOW, H - 2.1, T), p + Vector3(0, (H + 2.1) * 0.5, 0), plaster, true)
			_box(wall, flat.call(WINDOW, 1.1, 0.04), p + Vector3(0, 1.55, 0), glass, true)
			for y in [1.0, 1.55, 2.1]:
				_box(wall, flat.call(WINDOW + 0.1, 0.07, T + 0.06), p + Vector3(0, y, 0), wood)
			for s in [-0.5, 0.0, 0.5]:
				_box(wall, flat.call(0.07, 1.1, T + 0.06), p + along * (s * WINDOW) + Vector3(0, 1.55, 0), wood)
		at = h[0] + h[1] * 0.5
	if length * 0.5 - at > 0.01:
		_box(wall, flat.call(length * 0.5 - at, H, T), mid + along * ((at + length * 0.5) * 0.5) + Vector3(0, H * 0.5, 0), plaster, true)


static func inside(house: Dictionary, p: Vector3) -> bool:
	return (house["rect"] as Rect2).has_point(Vector2(p.x, p.z))


static func keep_in(house: Dictionary, want: Vector3, hero: Vector3) -> Vector3:
	## Камера за спиною лишається в хаті: не виходить за стіни й не лізе в стелю.
	var r: Rect2 = (house["rect"] as Rect2).grow(-(T + 0.2))
	var out := Vector3(clampf(want.x, r.position.x, r.end.x), minf(want.y, H - 0.3), clampf(want.z, r.position.y, r.end.y))
	if Vector2(out.x - hero.x, out.z - hero.z).length() < 0.35:      # герой упритул до стіни — трохи вбік
		var to := r.get_center() - Vector2(hero.x, hero.z)
		var d := to.normalized() * 0.6 if to.length() > 0.1 else Vector2(0, 0.6)
		out.x = hero.x + d.x
		out.z = hero.z + d.y
	return out


static func update(house: Dictionary, cam: Vector3) -> void:
	## Стіна видна, лише коли камера з її внутрішнього боку; стеля — коли камера нижче неї.
	var within := inside(house, cam) and cam.y < H
	for w in house["walls"]:
		(w["node"] as Node3D).visible = within or (cam - (w["mid"] as Vector3)).dot(w["in"]) > 0.0
	(house["ceil"] as Node3D).visible = cam.y < H
	(house["roof"] as Node3D).visible = cam.y < H and not within
