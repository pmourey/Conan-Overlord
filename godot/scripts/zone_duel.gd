extends Control

const ZoneGame = preload("res://scripts/zone_game.gd")
const DuelBoard = preload("res://scripts/zone_duel_board.gd")
const Repository = preload("res://scripts/companion_repository.gd")

var game = ZoneGame.new()
var scenario: Dictionary
var board: Dictionary
var canvas: Control
var status: Label
var notice: Label
var game_buttons: Array[Button] = []

func _ready() -> void:
	var row := HBoxContainer.new()
	row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(row)
	canvas = DuelBoard.new()
	canvas.custom_minimum_size = Vector2(700, 500)
	canvas.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	canvas.size_flags_vertical = Control.SIZE_EXPAND_FILL
	row.add_child(canvas)
	var panel := VBoxContainer.new()
	panel.custom_minimum_size = Vector2(360, 0)
	row.add_child(panel)
	var title := Label.new()
	title.text = "DUEL DE DEMONSTRATION"
	panel.add_child(title)
	status = Label.new()
	panel.add_child(status)
	notice = Label.new()
	notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	panel.add_child(notice)
	game_buttons.append(_add_button(panel, "Attaquer dans la meme zone", _attack))
	game_buttons.append(_add_button(panel, "Ramasser l'objet", _pickup))
	game_buttons.append(_add_button(panel, "Terminer le tour", _end_turn))
	game_buttons.append(_add_button(panel, "Recommencer", _restart))
	_add_button(panel, "Ouvrir le navigateur Companion", _open_viewer)
	var help := Label.new()
	help.text = "Cliquer sur une zone pour se deplacer.\nRoutes fictives : 1 - 5 - 7 - 9 - 13 et 9 - 19.\n1 action par deplacement, attaque ou ramassage.\nDeux joueurs en local."
	help.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	panel.add_child(help)
	canvas.zone_clicked.connect(_move)
	for button in game_buttons:
		button.disabled = true
	if not _load_data():
		return
	for button in game_buttons:
		button.disabled = false
	_restart()

func _add_button(panel: Control, text: String, callback: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.pressed.connect(callback)
	panel.add_child(button)
	return button

func _load_data() -> bool:
	var parsed = JSON.parse_string(FileAccess.get_file_as_string("res://data/scenarios/zone_duel.json"))
	if typeof(parsed) != TYPE_DICTIONARY:
		notice.text = "Scenario de demonstration absent ou invalide."
		return false
	scenario = parsed
	var repo = Repository.new()
	for item in repo.load_list("maps.json"):
		if item.get("id") == scenario.get("map_id"):
			board = item
			break
	if board.is_empty():
		notice.text = "Plateau Companion introuvable. Lancez la synchronisation."
		return false
	for zone in scenario.get("zones", []):
		if not board.get("zones", {}).has(zone):
			notice.text = "Zone absente du plateau : %s" % zone
			return false
	var texture: Texture2D = repo.load_texture(board.get("description", {}).get("board", ""))
	if texture == null:
		notice.text = "Image du plateau absente. Lancez la synchronisation."
		return false
	canvas.board = board
	canvas.scenario = scenario
	canvas.texture = texture
	canvas.game = game
	return true

func _restart() -> void:
	if scenario.is_empty():
		return
	if not game.setup(scenario):
		notice.text = game.error
		return
	notice.text = "Cliquez sur une zone pour vous deplacer."
	_refresh()

func _active_id(team: String) -> String:
	for actor in game.actors.values():
		if actor["team"] == team:
			return actor["id"]
	return ""

func _move(zone: String) -> void:
	_submit({"type": "move", "actor": _active_id(game.phase), "zone": zone})

func _attack() -> void:
	var opponent := "overlord" if game.phase == "heroes" else "heroes"
	_submit({"type": "attack", "actor": _active_id(game.phase), "target": _active_id(opponent)})

func _pickup() -> void:
	_submit({"type": "pickup", "actor": _active_id(game.phase)})

func _end_turn() -> void:
	_submit({"type": "end_turn"})

func _open_viewer() -> void:
	get_tree().change_scene_to_file("res://scenes/Main.tscn")

func _submit(command: Dictionary) -> void:
	var result: String = game.apply(command)
	var messages := {
		"ok": "Action effectuee",
		"invalid_move": "Deplacement impossible sur cette route",
		"invalid_target": "Aucun ennemi dans votre zone",
		"no_actions": "Plus d'actions : finissez votre tour",
		"game_over": "Partie terminee : recommencez",
		"invalid_actor": "Ce personnage ne peut pas agir",
		"no_object": "Aucun objet a ramasser ici",
		"unknown_action": "Action inconnue"
	}
	notice.text = messages.get(result, result)
	_refresh()

func _refresh() -> void:
	var text := "Tour : %d\nCamp : %s\nActions : %d\n\n" % [game.turn, game.phase, game.actions]
	for actor in game.actors.values():
		text += "%s : %d PV, zone %s\n" % [actor["name"], actor["hp"], actor["zone"]]
	if not game.objective.is_empty():
		var object_status: String = "porte" if not game.objective["carrier"].is_empty() else "zone " + str(game.objective["zone"])
		text += "Objet : %s ; sortie : %s\n" % [object_status, game.objective["exit_zone"]]
	text += "\nVainqueur : %s\n" % (game.winner if not game.winner.is_empty() else "-")
	status.text = text
	canvas.queue_redraw()
