extends Node
## Події за сценарієм: схопити й понести, з'явитися, піти геть, підійти. Раз за рівень.

var game
var extras
var list := []
var busy := false
var talked := ""                  # з ким щойно договорили
var _cam: Camera3D
var _off := Vector3.ZERO


func setup(g, x, lv: Dictionary) -> void:
	game = g
	extras = x
	for e in lv.get("events", []):
		if typeof(e) == TYPE_DICTIONARY and str(e.get("act", "")) in ["grab", "leave", "appear", "approach"]:
			list.append({"who": str(e.get("who", "")), "act": str(e.get("act")), "when": str(e.get("when", "near")), "step": int(e.get("step", 0)),
				"text": str(e.get("text", "")), "i": list.size(), "node": null, "done": false})


func bind() -> void:
	## Коли персонажі вже створені: знайти виконавців, «гостей» поки сховати.
	for e in list:
		for n in game.npcs:
			if str(n["name"]).to_lower() == str(e["who"]).to_lower():
				e["node"] = n["node"]
		if Engine.has_meta(_key(e)):
			e["done"] = true
			if e["act"] == "leave" and e["node"]:
				(e["node"] as Node3D).visible = false
				(e["node"] as Node3D).position.y -= 100.0
		elif e["act"] == "appear" and e["node"] and not game.autotest:
			(e["node"] as Node3D).visible = false


func _key(e: Dictionary) -> String:
	return "hv_ev_%d_%d" % [game.level_index, e["i"]]


func _process(delta: float) -> void:
	if game == null or game.autotest or game.player == null:
		return
	if busy:
		if _cam and is_instance_valid(_cam):
			var hero: Vector3 = game.player.global_position
			var want := hero + _off               # камера йде за героєм, коли його несуть
			if not game.house.is_empty():
				want = extras.House.keep_in(game.house, want, hero)
			_cam.global_position = _cam.global_position.lerp(want, clampf(3.0 * delta, 0.0, 1.0))
			_cam.look_at(hero + Vector3(0, 0.3, 0), Vector3.UP)
		return
	if game.state != "play" or extras.riding:
		return
	for e in list:
		var node: Node3D = e["node"]
		if e["done"] or node == null or not is_instance_valid(node):
			continue
		var near: bool = node.global_position.distance_to(game.player.global_position) < (7.0 if e["act"] == "appear" else 4.0)
		if (e["when"] == "talk" and talked == e["who"]) or (e["when"] != "talk" and near and game.quest_step >= int(e["step"])):
			_play(e)
			return


func _spot(from: Vector3, toward: Vector3, far: float) -> Vector3:
	## Вільне місце за far метрів у бік toward, у хаті — не виходячи за стіни.
	var dir := toward - from
	dir.y = 0.0
	dir = dir.normalized() if dir.length() > 0.1 else Vector3(0, 0, -1)
	for turn in [0.0, 0.7, -0.7, 1.5, -1.5, PI]:
		for d in [far, far * 0.6]:
			var p: Vector3 = from + Basis(Vector3.UP, turn) * dir * d
			var indoor_ok: bool = game.house.is_empty() or (game.house["rect"] as Rect2).grow(-0.8).has_point(Vector2(p.x, p.z))
			if indoor_ok and extras.free_at(p):
				return p
	return from


func _walk(node: Node3D, to: Vector3, speed: float) -> void:
	var d := to - node.global_position
	d.y = 0.0
	if d.length() < 0.1:
		return
	node.rotation.y = atan2(-d.x, -d.z)
	var tw := node.create_tween()
	tw.tween_property(node, "global_position", Vector3(to.x, node.global_position.y, to.z), clampf(d.length() / speed, 0.3, 3.5))
	await tw.finished


func _play(e: Dictionary) -> void:
	busy = true
	e["done"] = true
	Engine.set_meta(_key(e), true)
	talked = ""
	var node: Node3D = e["node"]
	game.state = "event"                       # герой і вороги чекають
	game.player.velocity = Vector3.ZERO
	_cam = Camera3D.new()
	_cam.fov = 60
	game.add_child(_cam)
	_cam.global_transform = game.cam.global_transform
	_cam.make_current()
	var back: Vector3 = game.cam.global_position - game.player.global_position
	back.y = 0.0
	_off = back.normalized() * 3.6 + Vector3(1.4, 1.9, 0)
	game._hint(str(e["text"]), 4.0)
	extras.speak(str(e["text"]))
	var hero: Node3D = game.player
	match e["act"]:
		"appear":
			var y := node.global_position.y
			node.global_position.y = y + 6.0
			node.visible = true
			var tw := node.create_tween()
			tw.tween_property(node, "global_position:y", y, 0.9).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
			await tw.finished
		"approach":
			var near := hero.global_position + (node.global_position - hero.global_position).normalized() * 1.5
			await _walk(node, near, 2.5)
		"grab":
			await _walk(node, hero.global_position, 4.0)
			var to := _spot(node.global_position, _goal(), 7.0)
			var start := node.global_position
			var tw := node.create_tween()
			tw.tween_method(func(k: float):
				node.global_position = start.lerp(to, k) + Vector3(0, sin(PI * k) * 0.6, 0)
				hero.global_position = node.global_position + Vector3(0, 1.3, 0), 0.0, 1.0, 2.8)
			await tw.finished
			node.global_position = to
			hero.global_position = _spot(to, _goal(), 1.4) + Vector3(0, 1.0, 0)
		"leave":
			var away := _spot(node.global_position, node.global_position * 2.0 - hero.global_position, 8.0)
			await _walk(node, away, 3.0)
			node.visible = false
			node.position.y -= 100.0            # і поговорити з порожнім місцем не вийде
	await get_tree().create_timer(1.2).timeout
	if is_instance_valid(_cam):
		_cam.queue_free()
	game.cam.make_current()
	if game.state == "event":
		game.state = "play"
	busy = false


func _goal() -> Vector3:
	for o in game.levels[game.level_index].get("objects", []):
		if str(o.get("role", "")) == "goal":
			return game._pos(o)
	return game.player.global_position + Vector3(0, 0, -8)
