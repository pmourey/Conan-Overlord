extends RefCounted

var scenario: Dictionary
var actors: Dictionary = {}
var objective: Dictionary = {}
var phase: String = "heroes"
var turn: int = 1
var actions: int = 0
var winner: String = ""
var error: String = ""

func setup(data: Dictionary) -> bool:
	var zones: Array = data.get("zones", [])
	var routes: Array = data.get("routes", [])
	var units: Array = data.get("actors", [])
	var budget = data.get("actions_per_turn", 0)
	if (typeof(budget) != TYPE_INT and typeof(budget) != TYPE_FLOAT) or int(budget) != budget or budget < 1 or zones.is_empty():
		error = "Invalid zone scenario"
		return false
	var seen := {}
	for zone in zones:
		if typeof(zone) != TYPE_STRING or zone.is_empty() or seen.has(zone):
			error = "Invalid zone scenario"
			return false
		seen[zone] = true
	for route in routes:
		if typeof(route) != TYPE_ARRAY or route.size() != 2 or not seen.has(route[0]) or not seen.has(route[1]) or route[0] == route[1]:
			error = "Invalid route"
			return false
	var teams := {}
	var new_actors := {}
	for unit in units:
		if typeof(unit) != TYPE_DICTIONARY:
			error = "Invalid actor"
			return false
		var id = unit.get("id")
		var team = unit.get("team")
		var hp = unit.get("hp")
		if typeof(id) != TYPE_STRING or id.is_empty() or new_actors.has(id) or not seen.has(unit.get("zone")) or (typeof(hp) != TYPE_INT and typeof(hp) != TYPE_FLOAT) or int(hp) != hp or hp < 1:
			error = "Invalid actor"
			return false
		new_actors[id] = unit.duplicate(true)
		teams[team] = true
	if units.size() != 2 or not teams.has("heroes") or not teams.has("overlord"):
		error = "Expected one actor per team"
		return false
	var objective_data = data.get("objective")
	if objective_data != null:
		if typeof(objective_data) != TYPE_DICTIONARY:
			error = "Invalid objective"
			return false
		var objective_id = objective_data.get("id")
		if typeof(objective_id) != TYPE_STRING or objective_id.is_empty() or not seen.has(objective_data.get("zone")) or not seen.has(objective_data.get("exit_zone")):
			error = "Invalid objective"
			return false
	scenario = data.duplicate(true)
	actors = new_actors
	objective = objective_data.duplicate(true) if objective_data != null else {}
	if not objective.is_empty():
		objective["carrier"] = ""
	phase = "heroes"
	turn = 1
	actions = int(budget)
	winner = ""
	error = ""
	return true

func snapshot() -> Dictionary:
	return {"phase": phase, "turn": turn, "actions": actions, "winner": winner, "actors": actors.duplicate(true), "objective": objective.duplicate(true)}

func apply(command: Dictionary) -> String:
	if not winner.is_empty():
		return "game_over"
	var kind = command.get("type")
	if kind == "end_turn":
		if phase == "heroes":
			phase = "overlord"
		else:
			phase = "heroes"
			turn += 1
		actions = int(scenario["actions_per_turn"])
		return "ok"
	if kind != "move" and kind != "attack" and kind != "pickup":
		return "unknown_action"
	var actor: Dictionary = actors.get(command.get("actor"), {})
	if actor.is_empty() or actor["team"] != phase or actor["hp"] <= 0:
		return "invalid_actor"
	if actions <= 0:
		return "no_actions"
	if kind == "move":
		var destination = command.get("zone")
		var valid := false
		for route in scenario["routes"]:
			if (route[0] == actor["zone"] and route[1] == destination) or (route[1] == actor["zone"] and route[0] == destination):
				valid = true
				break
		if not valid:
			return "invalid_move"
		actor["zone"] = destination
		if not objective.is_empty() and objective["carrier"] == actor["id"] and destination == objective["exit_zone"]:
			winner = actor["team"]
	elif kind == "attack":
		var target: Dictionary = actors.get(command.get("target"), {})
		if target.is_empty() or target["team"] == actor["team"] or target["hp"] <= 0 or target["zone"] != actor["zone"]:
			return "invalid_target"
		target["hp"] -= 1
		if target["hp"] == 0:
			winner = actor["team"]
	else:
		if objective.is_empty() or actor["team"] != "heroes" or not objective["carrier"].is_empty() or actor["zone"] != objective["zone"]:
			return "no_object"
		objective["carrier"] = actor["id"]
		if actor["zone"] == objective["exit_zone"]:
			winner = actor["team"]
	actions -= 1
	return "ok"
