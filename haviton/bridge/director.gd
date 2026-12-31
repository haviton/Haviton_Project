extends RefCounted
## «Режисер»: читає, що відбувається в сценах рівня, і сам вмикає можливості Godot —
## пору доби, дощ чи сніг, настрій музики, живність у повітрі, жести персонажів.
## Те, що вже задано в рівні, не чіпає.

const RULES := {
	"night": ["ніч", "вночі", "місяць", "місячн", "зорі", "зірк", "темряв", "night"],
	"evening": ["вечір", "увечер", "присмерк", "захід сонця", "сутін", "evening", "sunset"],
	"rain": ["дощ", "злив", "гроза", "мокр", "rain"],
	"snow": ["сніг", "зима", "зимов", "мороз", "хуртовин", "заметіл", "крижан", "snow", "winter"],
	"autumn": ["осін", "жовте листя", "листопад", "autumn"],
	"flowers": ["квіт", "луг", "весн", "літо", "сонячн", "пелюст", "flower"],
	"tense": ["краде", "викрад", "тіка", "втік", "погон", "боїт", "страх", "наляк", "небезпе", "напада", "хапа", "несе геть"],
	"happy": ["раді", "весел", "танц", "весіл", "свят", "сміє", "щасл"],
	"calm": ["плач", "сумує", "сумн", "самотн", "замерз", "хвор", "спить", "засина"],
}


static func text_of(lv: Dictionary) -> String:
	var parts := [str(lv.get("title", ""))]
	for key in ["shots", "quest_steps"]:
		for s in lv.get(key, []):
			if typeof(s) == TYPE_DICTIONARY:
				parts.append(str(s.get("text", "")))
	return " " + " ".join(parts).to_lower()


static func has(text: String, kind: String) -> bool:
	for w in RULES[kind]:
		var at := text.find(w)
		while at >= 0:                              # лише з початку слова: «ніч» є і в «річниця»
			if at == 0 or text[at - 1] in " \n\t.,!?:;«»\"'(—-":
				return true
			at = text.find(w, at + 1)
	return false


static func plan(lv: Dictionary) -> Dictionary:
	var t := text_of(lv)
	var indoors := typeof(lv.get("room", lv.get("floor_area", null))) == TYPE_ARRAY
	var out := {}
	if float(lv.get("day_cycle", 0)) <= 0.0 and str(lv.get("sky", "day")) in ["", "day"] and not lv.get("sky_set", false):
		for k in ["night", "evening"]:
			if has(t, k):
				out["sky"] = k
				break
	if not indoors and str(lv.get("weather", "")) in ["", "none"]:    # у хаті дощ не йде
		for k in ["snow", "rain"]:
			if has(t, k):
				out["weather"] = k
				break
	if not str(lv.get("music", "")).begins_with("res://"):
		for k in ["tense", "happy", "calm"]:
			if has(t, k):
				out["music"] = k
				break
	if not indoors:
		var sky := str(out.get("sky", lv.get("sky", "day")))
		if has(t, "snow"):
			pass
		elif sky == "night" or sky == "evening":
			out["air"] = "fireflies"
		elif has(t, "autumn"):
			out["air"] = "leaves"
		else:
			out["air"] = "petals"
	return out


static func air(kind: String) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.local_coords = false
	p.amount = 40 if kind == "fireflies" else 70
	p.lifetime = 7.0
	p.preprocess = 7.0
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(12, 2.5, 12)
	p.direction = Vector3(1, 0, 0)
	p.spread = 180.0
	p.initial_velocity_min = 0.15
	p.initial_velocity_max = 0.6
	p.gravity = Vector3(0, 0, 0) if kind == "fireflies" else Vector3(0.25, -0.22, 0.1)
	var q := QuadMesh.new()
	q.size = Vector2(0.06, 0.06) if kind == "fireflies" else Vector2(0.1, 0.07)
	var m := StandardMaterial3D.new()
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.albedo_color = {"fireflies": Color(1.0, 0.92, 0.35), "leaves": Color(0.85, 0.52, 0.12), "petals": Color(1.0, 0.88, 0.92)}[kind]
	q.material = m
	p.mesh = q
	return p


static func mood_of(line: String) -> String:
	var t := " " + line.to_lower()
	for k in ["tense", "happy", "calm"]:
		if has(t, k):
			return k
	return "talk"


static func gesture(node: Node3D, line: String) -> void:
	## Персонаж «грає» репліку: радіє — підстрибує, боїться — тремтить, сумує — схиляється, інакше киває.
	if node == null or node.get_child_count() == 0:
		return
	var body: Node3D = null
	for c in node.get_children():
		if c is Node3D and not (c is Label3D) and not (c is CollisionShape3D):
			body = c
			break
	if body == null:
		return
	if body.has_meta("hv_tween"):
		(body.get_meta("hv_tween") as Tween).kill()
		body.transform = body.get_meta("hv_rest")
	body.set_meta("hv_rest", body.transform)
	var p := body.position
	var r := body.rotation
	var tw := body.create_tween()
	body.set_meta("hv_tween", tw)
	match mood_of(line):
		"happy":
			for i in 2:
				tw.tween_property(body, "position:y", p.y + 0.35, 0.18)
				tw.tween_property(body, "position:y", p.y, 0.18)
		"tense":
			for i in 5:
				tw.tween_property(body, "position:x", p.x + (0.05 if i % 2 == 0 else -0.05), 0.06)
			tw.tween_property(body, "position:x", p.x, 0.06)
		"calm":
			tw.tween_property(body, "rotation:x", r.x - 0.22, 0.5)
			tw.tween_interval(0.6)
			tw.tween_property(body, "rotation:x", r.x, 0.5)
		_:
			for i in 2:
				tw.tween_property(body, "rotation:x", r.x - 0.1, 0.16)
				tw.tween_property(body, "rotation:x", r.x, 0.16)
