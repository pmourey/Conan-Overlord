extends SceneTree

const ZoneGame = preload("res://scripts/zone_game.gd")

func _initialize() -> void:
	var scenario = JSON.parse_string(FileAccess.get_file_as_string("res://data/scenarios/zone_duel.json"))
	var cases = JSON.parse_string(FileAccess.get_file_as_string("res://data/scenarios/zone_duel_cases.json"))
	if typeof(scenario) != TYPE_DICTIONARY or typeof(cases) != TYPE_ARRAY:
		push_error("Cannot read conformance fixtures")
		quit(1)
		return
	var output := []
	for test in cases:
		var game = ZoneGame.new()
		var test_scenario: Dictionary = scenario.duplicate(true)
		test_scenario.merge(test.get("scenario_override", {}), true)
		if not game.setup(test_scenario):
			push_error(game.error)
			quit(1)
			return
		var steps := []
		for command in test["commands"]:
			var result = game.apply(command)
			steps.append({"result": result, "state": game.snapshot()})
		output.append({"name": test["name"], "steps": steps})
	print("ZONE_CONFORMANCE=" + JSON.stringify(output))
	quit()
