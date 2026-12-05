extends Control

const CompanionRepository := preload("res://scripts/companion_repository.gd")
const BoardOverlay := preload("res://scripts/board_overlay.gd")

@onready var map_list: ItemList = $Root/Tabs/Boards/MapList
@onready var hero_list: ItemList = $Root/Tabs/Heroes/HeroList
@onready var tile_list: ItemList = $Root/Tabs/Tiles/TileList
@onready var equipment_list: ItemList = $Root/Tabs/Equipments/EquipmentList
@onready var spell_list: ItemList = $Root/Tabs/Spells/SpellList

@onready var board_texture: TextureRect = $Root/Tabs/Boards/BoardPanel/BoardCanvas/BoardTexture
@onready var board_backdrop_texture: TextureRect = (
	$Root/Tabs/Boards/BoardPanel/BoardCanvas/BackdropTexture
)
@onready var los_texture: TextureRect = $Root/Tabs/Boards/BoardPanel/BoardCanvas/LosTexture
@onready var map_info: RichTextLabel = $Root/Tabs/Boards/BoardPanel/MapInfo

@onready var hero_image: TextureRect = $Root/Tabs/Heroes/HeroPanel/HeroImage
@onready var hero_info: RichTextLabel = $Root/Tabs/Heroes/HeroPanel/HeroInfo

@onready var tile_image: TextureRect = $Root/Tabs/Tiles/TilePanel/TileImage
@onready var tile_info: RichTextLabel = $Root/Tabs/Tiles/TilePanel/TileInfo

@onready var equipment_image: TextureRect = $Root/Tabs/Equipments/EquipmentPanel/EquipmentImage
@onready var equipment_info: RichTextLabel = $Root/Tabs/Equipments/EquipmentPanel/EquipmentInfo

@onready var spell_image: TextureRect = $Root/Tabs/Spells/SpellPanel/SpellImage
@onready var spell_info: RichTextLabel = $Root/Tabs/Spells/SpellPanel/SpellInfo

@onready var los_toggle: CheckButton = $Root/TopBar/LosToggle
@onready var status_label: Label = $Root/TopBar/StatusLabel

@onready var match_map_select: OptionButton = (
	$Root/Tabs/Partie/MatchLeft/MatchToolbar/MatchMapSelect
)
@onready var match_links_toggle: CheckButton = (
	$Root/Tabs/Partie/MatchLeft/MatchToolbar/MatchLinksToggle
)
@onready var match_board_texture: TextureRect = (
	$Root/Tabs/Partie/MatchLeft/MatchBoardCanvas/MatchBoardTexture
)
@onready var match_backdrop_texture: TextureRect = (
	$Root/Tabs/Partie/MatchLeft/MatchBoardCanvas/MatchBackdropTexture
)
@onready var match_los_texture: TextureRect = (
	$Root/Tabs/Partie/MatchLeft/MatchBoardCanvas/MatchLosTexture
)
@onready var match_board_overlay: BoardOverlay = (
	$Root/Tabs/Partie/MatchLeft/MatchBoardCanvas/MatchBoardOverlay
)
@onready var match_token_layer: Control = (
	$Root/Tabs/Partie/MatchLeft/MatchBoardCanvas/MatchTokenLayer
)
@onready var match_zone_info: RichTextLabel = $Root/Tabs/Partie/MatchLeft/MatchZoneInfo

@onready var hero_cards_box: VBoxContainer = (
	$Root/Tabs/Partie/MatchRight/HeroCardsScroll/HeroCardsBox
)
@onready var overlord_cards_box: VBoxContainer = (
	$Root/Tabs/Partie/MatchRight/OverlordCardsScroll/OverlordCardsBox
)
@onready var match_hud: RichTextLabel = $Root/Tabs/Partie/MatchRight/MatchHud
@onready var match_notes: RichTextLabel = $Root/Tabs/Partie/MatchRight/MatchNotes

@onready var btn_move: Button = $Root/Tabs/Partie/MatchRight/MatchControls/BtnMove
@onready var btn_melee: Button = $Root/Tabs/Partie/MatchRight/MatchControls/BtnMelee
@onready var btn_ranged: Button = $Root/Tabs/Partie/MatchRight/MatchControls/BtnRanged
@onready var btn_rest: Button = $Root/Tabs/Partie/MatchRight/MatchControls/BtnRest
@onready var btn_pickup: Button = $Root/Tabs/Partie/MatchRight/MatchControls/BtnPickup
@onready var btn_hero_turn: Button = $Root/Tabs/Partie/MatchRight/MatchControls/BtnHeroTurn
@onready var btn_overlord_turn: Button = $Root/Tabs/Partie/MatchRight/MatchControls/BtnOverlordTurn

var repo := CompanionRepository.new()

var maps: Array = []
var heroes: Array = []
var tiles: Array = []
var equipments: Array = []
var spells: Array = []
var tokens: Array = []

var map_labels_fr: Dictionary = {}
var hero_labels_fr: Dictionary = {}
var tile_labels_fr: Dictionary = {}
var equipment_labels_fr: Dictionary = {}
var spell_labels_fr: Dictionary = {}

var selected_zone_id: String = ""
var current_map_item: Dictionary = {}
var scenario_data: Dictionary = {}
var scenario_objects: Array = []
var actor_states: Dictionary = {}
var selected_actor_id: String = ""
var phase: String = "heroes"
var action_mode: String = "move"
var turn_number: int = 1
var hero_gems: int = 10
var overlord_gems: int = 5
var match_log_lines: Array = []

func _ready() -> void:
	_load_reference_data()
	_bind_lists()
	$Root/Tabs.set_tab_hidden($Root/Tabs.get_tab_idx_from_control($Root/Tabs/Partie), true)
	var duel_button := Button.new()
	duel_button.text = "Retour au duel"
	duel_button.pressed.connect(func(): get_tree().change_scene_to_file("res://scenes/ZoneDuel.tscn"))
	$Root/TopBar.add_child(duel_button)
	status_label.text = "Datasets companion charges. Cartes composites via UI."

func _load_reference_data() -> void:
	maps = repo.load_list("maps.json")
	heroes = repo.load_list("heroes.json")
	tiles = repo.load_list("tiles.json")
	equipments = repo.load_list("equipments.json")
	spells = repo.load_list("spells.json")
	tokens = repo.load_list("tokens.json")

	map_labels_fr = _extract_labels(repo.load_json_file("maps/lang/maps.fr.json"), "name")
	hero_labels_fr = _extract_labels(repo.load_json_file("heroes/lang/heroes.fr.json"), "name")
	tile_labels_fr = _extract_labels(repo.load_json_file("tiles/lang/tiles.fr.json"), "name")
	equipment_labels_fr = _extract_labels(
		repo.load_json_file("equipments/lang/equipments.fr.json"),
		"name"
	)
	spell_labels_fr = _extract_labels(repo.load_json_file("spells/lang/spells.fr.json"), "name")

	_fill_list(map_list, maps, map_labels_fr)
	_fill_list(hero_list, heroes, hero_labels_fr)
	_fill_list(tile_list, tiles, tile_labels_fr)
	_fill_list(equipment_list, equipments, equipment_labels_fr)
	_fill_list(spell_list, spells, spell_labels_fr)

	_select_first_if_any(map_list)
	_select_first_if_any(hero_list)
	_select_first_if_any(tile_list)
	_select_first_if_any(equipment_list)
	_select_first_if_any(spell_list)

func _extract_labels(lang_data: Dictionary, key_name: String) -> Dictionary:
	var out := {}
	if not lang_data.has("list"):
		return out
	for item in lang_data["list"]:
		if typeof(item) == TYPE_DICTIONARY and item.has("id") and item.has(key_name):
			out[item["id"]] = item[key_name]
	return out

func _fill_list(target: ItemList, source: Array, labels: Dictionary) -> void:
	target.clear()
	for item in source:
		if typeof(item) != TYPE_DICTIONARY:
			continue
		var item_id := str(item.get("id", "unknown"))
		var name := str(labels.get(item_id, item_id))
		target.add_item(name)

func _select_first_if_any(target: ItemList) -> void:
	if target.item_count > 0:
		target.select(0)

func _bind_lists() -> void:
	map_list.item_selected.connect(_on_map_selected)
	hero_list.item_selected.connect(_on_hero_selected)
	tile_list.item_selected.connect(_on_tile_selected)
	equipment_list.item_selected.connect(_on_equipment_selected)
	spell_list.item_selected.connect(_on_spell_selected)
	los_toggle.toggled.connect(_on_los_toggle)

	btn_move.pressed.connect(func(): _set_action_mode("move"))
	btn_melee.pressed.connect(func(): _set_action_mode("melee"))
	btn_ranged.pressed.connect(func(): _set_action_mode("ranged"))
	btn_rest.pressed.connect(_on_rest_pressed)
	btn_pickup.pressed.connect(_on_pickup_pressed)
	btn_hero_turn.pressed.connect(_on_end_heroes_phase)
	btn_overlord_turn.pressed.connect(_on_end_overlord_phase)

func _on_map_selected(index: int) -> void:
	if index < 0 or index >= maps.size():
		return
	var item: Dictionary = maps[index]
	var description: Dictionary = item.get("description", {})
	var board_path := str(description.get("board", ""))
	var backdrop_path := _best_map_backdrop_path(description)
	var los_path := str(description.get("losFile", ""))

	board_backdrop_texture.texture = repo.load_texture(backdrop_path)
	board_texture.texture = repo.load_texture(board_path)
	board_texture.visible = true
	los_texture.texture = repo.load_texture(los_path)
	los_texture.visible = los_toggle.button_pressed

	var board_state := "OK" if board_texture.texture != null else "manquant"
	var backdrop_state := "OK" if board_backdrop_texture.texture != null else "manquant"
	var los_state := "OK" if los_texture.texture != null else "manquant"
	var map_id := str(item.get("id", "unknown"))
	var map_name := str(map_labels_fr.get(map_id, map_id))
	var size: Array = item.get("size", [])
	var origins: Array = description.get("origins", [])

	map_info.text = (
		"[b]%s[/b]\nID: %s\nTaille: %s\nOrigines: %s\n"
		+ "Decor (board.webp): %s\nBoard layer: %s\nLOS: %s\n\n"
		+ "URL decor: %s\nURL board: %s\nURL LOS: %s"
	) % [
		map_name,
		map_id,
		str(size),
		str(origins),
		backdrop_state,
		board_state,
		los_state,
		repo.get_remote_asset_url(backdrop_path),
		repo.get_remote_asset_url(board_path),
		repo.get_remote_asset_url(los_path)
	]

func _on_hero_selected(index: int) -> void:
	if index < 0 or index >= heroes.size():
		return
	var item: Dictionary = heroes[index]
	_show_card_like(item, hero_labels_fr, hero_image, hero_info, "Hero")

func _on_tile_selected(index: int) -> void:
	if index < 0 or index >= tiles.size():
		return
	var item: Dictionary = tiles[index]
	_show_card_like(item, tile_labels_fr, tile_image, tile_info, "Tile")

func _on_equipment_selected(index: int) -> void:
	if index < 0 or index >= equipments.size():
		return
	var item: Dictionary = equipments[index]
	_show_card_like(item, equipment_labels_fr, equipment_image, equipment_info, "Equipment")

func _on_spell_selected(index: int) -> void:
	if index < 0 or index >= spells.size():
		return
	var item: Dictionary = spells[index]
	_show_card_like(item, spell_labels_fr, spell_image, spell_info, "Spell")

func _show_card_like(
	item: Dictionary,
	labels: Dictionary,
	tex_target: TextureRect,
	info_target: RichTextLabel,
	kind: String
) -> void:
	var item_id := str(item.get("id", "unknown"))
	var item_name := str(labels.get(item_id, item_id))
	var image_path := _best_image_path(item)
	tex_target.texture = repo.load_texture(image_path)

	var status := "OK" if tex_target.texture != null else "manquant"
	info_target.text = (
		"[b]%s[/b]\nType: %s\nID: %s\nOrigines: %s\n"
		+ "Image: %s\nURL: %s\n\nDonnees:\n%s"
	) % [
		item_name,
		kind,
		item_id,
		str(item.get("origins", [])),
		status,
		repo.get_remote_asset_url(image_path),
		JSON.stringify(item, "  ")
	]

func _best_image_path(item: Dictionary) -> String:
	var image_path := str(item.get("imageHD", item.get("image", "")))
	if image_path.is_empty() and item.has("thumb"):
		image_path = str(item.get("thumb", ""))
	if image_path.is_empty() and item.has("faceA"):
		var face: Dictionary = item["faceA"]
		image_path = str(face.get("image", ""))
	return image_path

func _on_los_toggle(enabled: bool) -> void:
	los_texture.visible = enabled
	match_los_texture.visible = enabled

func _setup_match_tab() -> void:
	match_map_select.clear()
	for i in range(maps.size()):
		var map_item: Dictionary = maps[i]
		var map_id := str(map_item.get("id", "unknown"))
		var map_name := str(map_labels_fr.get(map_id, map_id))
		match_map_select.add_item(map_name, i)

	match_map_select.item_selected.connect(_on_match_map_selected)
	match_links_toggle.toggled.connect(_on_match_links_toggled)
	match_board_overlay.zone_selected.connect(_on_match_zone_selected)
	match_los_texture.visible = los_toggle.button_pressed

	if match_map_select.item_count > 0:
		match_map_select.select(0)
		_on_match_map_selected(0)

	_load_local_scenario()
	_set_action_mode("move")
	_refresh_match_hud()

func _on_match_map_selected(index: int) -> void:
	if index < 0 or index >= maps.size():
		return

	var map_item: Dictionary = maps[index]
	current_map_item = map_item
	var description: Dictionary = map_item.get("description", {})
	var board_path := str(description.get("board", ""))
	var backdrop_path := _best_map_backdrop_path(description)
	var los_path := str(description.get("losFile", ""))

	match_backdrop_texture.texture = repo.load_texture(backdrop_path)
	match_board_texture.texture = repo.load_texture(board_path)
	match_board_texture.visible = true
	match_los_texture.texture = repo.load_texture(los_path)
	match_los_texture.visible = los_toggle.button_pressed

	var zones: Dictionary = map_item.get("zones", {})
	selected_zone_id = _first_zone_id(zones)
	match_board_overlay.draw_links = match_links_toggle.button_pressed
	match_board_overlay.set_zones(zones)
	match_board_overlay.set_selected(selected_zone_id)

	_rebuild_match_cards()
	if not scenario_data.is_empty():
		_spawn_scenario_on_current_map()
	else:
		_rebuild_tokens(map_item)
	_update_zone_info(map_item, selected_zone_id)
	_refresh_match_hud()

func _best_map_backdrop_path(description: Dictionary) -> String:
	var board_path := str(description.get("board", ""))
	if not board_path.is_empty():
		return board_path
	return str(description.get("thumbnail", ""))

func _on_match_links_toggled(enabled: bool) -> void:
	match_board_overlay.draw_links = enabled
	match_board_overlay.queue_redraw()

func _on_match_zone_selected(zone_id: String) -> void:
	selected_zone_id = zone_id
	match_board_overlay.set_selected(zone_id)
	var idx := match_map_select.get_selected_id()
	if idx >= 0 and idx < maps.size():
		_update_zone_info(maps[idx], zone_id)

	if not scenario_data.is_empty():
		_apply_action_on_zone(zone_id)

func _first_zone_id(zones: Dictionary) -> String:
	var keys := zones.keys()
	if keys.is_empty():
		return ""
	keys.sort_custom(func(a, b): return int(a) < int(b))
	return str(keys[0])

func _update_zone_info(map_item: Dictionary, zone_id: String) -> void:
	var zones: Dictionary = map_item.get("zones", {})
	if zone_id.is_empty() or not zones.has(zone_id):
		match_zone_info.text = "Aucune zone selectionnee."
		return

	var z: Dictionary = zones[zone_id]
	var links: Array = z.get("links", [])
	var level: int = int(z.get("level", 0))
	var centers: Array = z.get("centers", [])
	var points: Array = z.get("area", [])
	var adjacency := _adjacent_levels(zones, links)

	var rules_data: Array = map_item.get("description", {}).get("rules", [])
	var rules_summary := _summarize_rules(rules_data)

	match_zone_info.text = (
		"[b]Zone %s[/b]\n"
		+ "Niveau: %d\n"
		+ "Sommets polygone: %d\n"
		+ "Centre(s): %s\n"
		+ "Liens: %d\n"
		+ "Niveaux adjacents: %s\n\n"
		+ "[b]Blocages/obstacles (map.description.rules)[/b]\n%s\n\n"
		+ "[b]Note moteur[/b]\n"
		+ "Bonus elevation, blocages inter-zones et LOS directionnelle"
		+ " doivent etre completes par regles/scenario."
	) % [
		zone_id,
		level,
		points.size(),
		str(centers),
		links.size(),
		str(adjacency),
		rules_summary
	]

func _adjacent_levels(zones: Dictionary, links: Array) -> Array:
	var out: Array = []
	for link in links:
		var target := _parse_target_zone_id(str(link))
		if target.is_empty() or not zones.has(target):
			continue
		out.append({"zone": target, "level": int(zones[target].get("level", 0))})
	return out

func _parse_target_zone_id(link: String) -> String:
	var parts := link.split("#")
	if parts.size() < 2:
		return ""
	return parts[1]

func _summarize_rules(rules_data: Array) -> String:
	if rules_data.is_empty():
		return "Aucune regle geometrique explicite dans ce plateau."
	var lines: Array = []
	for i in range(rules_data.size()):
		var rule: Dictionary = rules_data[i]
		var coords: Array = rule.get("coordinates", [])
		lines.append("- Rule %d: %d point(s)" % [i + 1, coords.size()])
	return "\n".join(lines)

func _load_local_scenario() -> void:
	var full_path := ProjectSettings.globalize_path("res://../scenarios/ymiras_rescue.json")
	if not FileAccess.file_exists(full_path):
		_append_log("Scenario local ymiras_rescue.json introuvable.")
		return

	var file := FileAccess.open(full_path, FileAccess.READ)
	if file == null:
		_append_log("Impossible d'ouvrir le scenario ymiras_rescue.json.")
		return

	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		_append_log("Scenario ymiras_rescue.json invalide.")
		return

	scenario_data = parsed
	hero_gems = 10
	overlord_gems = int(scenario_data.get("overlord", {}).get("overlord_gems_per_turn", 5))
	phase = "heroes"
	turn_number = 1
	selected_actor_id = ""
	match_log_lines.clear()
	_append_log("Scenario charge: %s" % str(scenario_data.get("name", "Ymira")))
	if not current_map_item.is_empty():
		_spawn_scenario_on_current_map()

func _spawn_scenario_on_current_map() -> void:
	if current_map_item.is_empty() or scenario_data.is_empty():
		return
	actor_states.clear()
	scenario_objects.clear()

	var zones: Dictionary = current_map_item.get("zones", {})
	var board: Dictionary = scenario_data.get("board", {})
	var cols: int = int(board.get("cols", 16))
	var rows: int = int(board.get("rows", 14))

	var hero_start: Dictionary = scenario_data.get("hero_start", {})
	for hero_id in scenario_data.get("heroes", []):
		var hid := str(hero_id)
		var pos = hero_start.get(hid, null)
		var zone := _zone_from_grid_pos(pos, zones, cols, rows)
		_register_actor(hid, "heroes", zone)

	for enemy in scenario_data.get("enemy_spawns", []):
		if typeof(enemy) != TYPE_DICTIONARY:
			continue
		var enemy_id := "enemy_%d" % actor_states.size()
		var pos = enemy.get("pos", null)
		var zone := _zone_from_grid_pos(pos, zones, cols, rows)
		_register_actor(enemy_id, "overlord", zone)

	for npc in scenario_data.get("npc_placements", []):
		if typeof(npc) != TYPE_DICTIONARY:
			continue
		var npc_id := str(npc.get("id", "npc"))
		var zone := _zone_from_grid_pos(npc.get("pos", null), zones, cols, rows)
		_register_actor(npc_id, "heroes", zone)

	for obj in scenario_data.get("objects", []):
		if typeof(obj) != TYPE_DICTIONARY:
			continue
		var oz := _zone_from_grid_pos(obj.get("pos", null), zones, cols, rows)
		scenario_objects.append({
			"id": str(obj.get("id", "object")),
			"zone": oz,
			"picked": false
		})

	selected_actor_id = _first_actor_for_team(phase)
	_append_log("Acteurs scenario places sur la carte: %d" % actor_states.size())
	_rebuild_tokens(current_map_item)
	_refresh_match_hud()

func _zone_from_grid_pos(pos: Variant, zones: Dictionary, cols: int, rows: int) -> String:
	if typeof(pos) != TYPE_ARRAY:
		return _first_zone_id(zones)
	var arr: Array = pos
	if arr.size() < 2:
		return _first_zone_id(zones)
	var x := (float(arr[0]) + 0.5) * 100.0 / float(cols)
	var y := (float(arr[1]) + 0.5) * 100.0 / float(rows)
	return _nearest_zone_by_percent(Vector2(x, y), zones)

func _nearest_zone_by_percent(point: Vector2, zones: Dictionary) -> String:
	var best_zone := _first_zone_id(zones)
	var best_dist := 1000000.0
	for zone_id in zones.keys():
		var zone: Dictionary = zones[zone_id]
		var centers: Array = zone.get("centers", [])
		if centers.is_empty():
			continue
		var c: Array = centers[0]
		if c.size() < 2:
			continue
		var p := Vector2(float(c[0]), float(c[1]))
		var d := p.distance_to(point)
		if d < best_dist:
			best_dist = d
			best_zone = str(zone_id)
	return best_zone

func _register_actor(actor_id: String, team: String, zone: String) -> void:
	actor_states[actor_id] = {
		"id": actor_id,
		"team": team,
		"zone": zone,
		"alive": true,
		"state": "ready",
		"carrying": []
	}

func _set_action_mode(mode: String) -> void:
	action_mode = mode
	_append_log("Mode action: %s" % mode)
	_refresh_match_hud()

func _on_rest_pressed() -> void:
	if selected_actor_id.is_empty():
		return
	if phase == "heroes":
		hero_gems += 2
	else:
		overlord_gems += 1
	actor_states[selected_actor_id]["state"] = "rest"
	_append_log("%s se repose." % selected_actor_id)
	_refresh_match_hud()

func _on_pickup_pressed() -> void:
	if selected_actor_id.is_empty():
		return
	var actor: Dictionary = actor_states.get(selected_actor_id, {})
	if actor.is_empty():
		return
	var zone := str(actor.get("zone", ""))
	var picked := _pickup_object_in_zone(zone)
	if picked.is_empty():
		_append_log("Aucun objet a ramasser en zone %s." % zone)
	else:
		var carry: Array = actor.get("carrying", [])
		carry.append(picked)
		actor["carrying"] = carry
		actor_states[selected_actor_id] = actor
		_append_log("%s ramasse %s." % [selected_actor_id, picked])
	_rebuild_tokens(current_map_item)
	_refresh_match_hud()

func _on_end_heroes_phase() -> void:
	if phase != "heroes":
		return
	phase = "overlord"
	selected_actor_id = _first_actor_for_team("overlord")
	_append_log("Phase Overlord.")
	_refresh_match_hud()

func _on_end_overlord_phase() -> void:
	if phase != "overlord":
		return
	phase = "heroes"
	turn_number += 1
	hero_gems += 5
	overlord_gems += int(scenario_data.get("overlord", {}).get("overlord_gems_per_turn", 5))
	selected_actor_id = _first_actor_for_team("heroes")
	_append_log("Tour %d: Phase Heros." % turn_number)
	_refresh_match_hud()

func _first_actor_for_team(team: String) -> String:
	for actor_id in actor_states.keys():
		var actor: Dictionary = actor_states[actor_id]
		if str(actor.get("team", "")) == team and bool(actor.get("alive", true)):
			return str(actor_id)
	return ""

func _apply_action_on_zone(zone_id: String) -> void:
	var ally := _find_actor_in_zone_for_team(zone_id, phase)
	if not ally.is_empty():
		selected_actor_id = ally
		_append_log("Acteur actif: %s" % selected_actor_id)
		_refresh_match_hud()
		_rebuild_tokens(current_map_item)
		return

	if selected_actor_id.is_empty() or not actor_states.has(selected_actor_id):
		selected_actor_id = _first_actor_for_team(phase)
		if selected_actor_id.is_empty():
			return

	var actor: Dictionary = actor_states[selected_actor_id]
	var from_zone := str(actor.get("zone", ""))
	if from_zone == zone_id:
		return

	match action_mode:
		"move":
			if _can_move_between(from_zone, zone_id):
				actor["zone"] = zone_id
				actor_states[selected_actor_id] = actor
				_append_log("%s se deplace vers zone %s." % [selected_actor_id, zone_id])
			else:
				_append_log("Deplacement invalide de %s vers %s." % [from_zone, zone_id])
		"melee":
			var target := _find_enemy_in_zone(zone_id)
			if target.is_empty():
				_append_log("Aucune cible melee en zone %s." % zone_id)
			elif not _can_move_between(from_zone, zone_id):
				_append_log("Melee invalide: cible non adjacente.")
			else:
				actor_states[target]["alive"] = false
				_append_log("%s elimine %s en melee." % [selected_actor_id, target])
		"ranged":
			var target_r := _find_enemy_in_zone(zone_id)
			if target_r.is_empty():
				_append_log("Aucune cible ranged en zone %s." % zone_id)
			elif not _has_los_between(from_zone, zone_id):
				_append_log("Tir invalide: LOS absente entre %s et %s." % [from_zone, zone_id])
			else:
				actor_states[target_r]["alive"] = false
				_append_log("%s elimine %s a distance." % [selected_actor_id, target_r])

	_rebuild_tokens(current_map_item)
	_refresh_match_hud()

func _can_move_between(from_zone: String, to_zone: String) -> bool:
	if current_map_item.is_empty():
		return false
	var zones: Dictionary = current_map_item.get("zones", {})
	if not zones.has(from_zone):
		return false
	for link in zones[from_zone].get("links", []):
		if _parse_target_zone_id(str(link)) == to_zone:
			return true
	return false

func _has_los_between(from_zone: String, to_zone: String) -> bool:
	if from_zone == to_zone:
		return true
	if _can_move_between(from_zone, to_zone):
		return true
	if current_map_item.is_empty():
		return false
	var zones: Dictionary = current_map_item.get("zones", {})
	if not zones.has(from_zone):
		return false
	for mid_link in zones[from_zone].get("links", []):
		var mid := _parse_target_zone_id(str(mid_link))
		if mid.is_empty() or not zones.has(mid):
			continue
		for to_link in zones[mid].get("links", []):
			if _parse_target_zone_id(str(to_link)) == to_zone:
				return true
	return false

func _find_actor_in_zone_for_team(zone_id: String, team: String) -> String:
	for actor_id in actor_states.keys():
		var actor: Dictionary = actor_states[actor_id]
		if not bool(actor.get("alive", true)):
			continue
		if str(actor.get("team", "")) != team:
			continue
		if str(actor.get("zone", "")) == zone_id:
			return str(actor_id)
	return ""

func _find_enemy_in_zone(zone_id: String) -> String:
	var enemy_team := "overlord" if phase == "heroes" else "heroes"
	return _find_actor_in_zone_for_team(zone_id, enemy_team)

func _pickup_object_in_zone(zone_id: String) -> String:
	for i in range(scenario_objects.size()):
		var obj: Dictionary = scenario_objects[i]
		if bool(obj.get("picked", false)):
			continue
		if str(obj.get("zone", "")) == zone_id:
			obj["picked"] = true
			scenario_objects[i] = obj
			return str(obj.get("id", "object"))
	return ""

func _append_log(line: String) -> void:
	match_log_lines.append("- %s" % line)
	if match_log_lines.size() > 40:
		match_log_lines = match_log_lines.slice(match_log_lines.size() - 40, match_log_lines.size())
	match_notes.text = "\n".join(match_log_lines)

func _refresh_match_hud() -> void:
	var actor: Dictionary = actor_states.get(selected_actor_id, {})
	var actor_zone := str(actor.get("zone", "-")) if not actor.is_empty() else "-"
	var actor_state := str(actor.get("state", "-")) if not actor.is_empty() else "-"
	match_hud.text = (
		"[b]Tour[/b]: %d\n"
		+ "[b]Phase[/b]: %s\n"
		+ "[b]Acteur actif[/b]: %s\n"
		+ "[b]Zone[/b]: %s\n"
		+ "[b]Etat[/b]: %s\n"
		+ "[b]Gemmes Heros[/b]: %d\n"
		+ "[b]Gemmes Overlord[/b]: %d\n"
		+ "[b]Action[/b]: %s"
	) % [
		turn_number,
		phase,
		selected_actor_id,
		actor_zone,
		actor_state,
		hero_gems,
		overlord_gems,
		action_mode
	]

func _rebuild_match_cards() -> void:
	_clear_children(hero_cards_box)
	_clear_children(overlord_cards_box)

	var hero_ids := ["conan", "shevatas", "hadrathus"]
	for hero_id in hero_ids:
		var hero := _find_by_id(heroes, hero_id)
		if hero.is_empty():
			continue
		hero_cards_box.add_child(_build_hero_card(hero))

	var river_tiles := _first_overlord_tiles(7)
	for tile in river_tiles:
		overlord_cards_box.add_child(_build_overlord_tile_card(tile))

	if match_log_lines.is_empty():
		_append_log("Actions: move, melee, ranged, rest, pickup.")

func _first_overlord_tiles(max_count: int) -> Array:
	var out: Array = []
	for tile in tiles:
		if typeof(tile) != TYPE_DICTIONARY:
			continue
		var tid := str(tile.get("id", ""))
		if tid == "event":
			continue
		out.append(tile)
		if out.size() >= max_count:
			break
	return out

func _build_hero_card(hero: Dictionary) -> Control:
	var title := str(hero_labels_fr.get(hero.get("id", ""), hero.get("id", "Hero")))
	var image_path := _best_image_path(hero)
	var texture := repo.load_texture(image_path)

	var lines := [
		"Gemmes: %s" % str(hero.get("gems", "?")),
		"Mouvement base: %s" % str(hero.get("movement", {}).get("base", "?")),
		"Melee: %s" % str(hero.get("melee", {}).get("dice", "?")),
		"Distance: %s" % str(hero.get("ranged", {}).get("dice", "?")),
		"Defense: %s" % str(hero.get("defense", {}).get("dice", "?"))
	]
	return _build_card_panel(
		title,
		"Carte composee (prototype)",
		texture,
		lines,
		Color(0.2, 0.12, 0.08, 0.95)
	)

func _build_overlord_tile_card(tile: Dictionary) -> Control:
	var title := str(tile_labels_fr.get(tile.get("id", ""), tile.get("id", "Tile")))
	var image_path := _best_image_path(tile)
	var texture := repo.load_texture(image_path)
	var lines := [
		"Mvt: %s" % str(tile.get("movement", "?")),
		"Defense: %s" % str(tile.get("defense", "?")),
		"Des: %s" % str(tile.get("dices", {})),
		"Skills: %s" % str(tile.get("skills", {}))
	]
	return _build_card_panel(title, "Tuile Overlord", texture, lines, Color(0.24, 0.07, 0.07, 0.95))

func _build_card_panel(
	title: String,
	subtitle: String,
	texture: Texture2D,
	lines: Array,
	bg: Color
) -> Control:
	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(420, 186)

	var style := StyleBoxFlat.new()
	style.bg_color = bg
	style.border_width_left = 1
	style.border_width_top = 1
	style.border_width_right = 1
	style.border_width_bottom = 1
	style.border_color = Color(0.95, 0.78, 0.35, 0.8)
	style.corner_radius_top_left = 6
	style.corner_radius_top_right = 6
	style.corner_radius_bottom_left = 6
	style.corner_radius_bottom_right = 6
	panel.add_theme_stylebox_override("panel", style)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	panel.add_child(row)

	var img := TextureRect.new()
	img.custom_minimum_size = Vector2(125, 170)
	img.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	img.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	img.texture = texture
	row.add_child(img)

	var text_col := VBoxContainer.new()
	text_col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	text_col.add_theme_constant_override("separation", 3)
	row.add_child(text_col)

	var t := Label.new()
	t.text = title
	t.add_theme_color_override("font_color", Color(0.98, 0.89, 0.66))
	text_col.add_child(t)

	var st := Label.new()
	st.text = subtitle
	st.add_theme_color_override("font_color", Color(0.85, 0.82, 0.73))
	text_col.add_child(st)

	for line in lines:
		var l := Label.new()
		l.text = str(line)
		l.add_theme_color_override("font_color", Color(0.92, 0.92, 0.92))
		text_col.add_child(l)

	return panel

func _clear_children(node: Node) -> void:
	for child in node.get_children():
		child.queue_free()

func _find_by_id(source: Array, item_id: String) -> Dictionary:
	for item in source:
		if typeof(item) == TYPE_DICTIONARY and str(item.get("id", "")) == item_id:
			return item
	return {}

func _rebuild_tokens(map_item: Dictionary) -> void:
	_clear_children(match_token_layer)

	var zones: Dictionary = map_item.get("zones", {})
	if zones.is_empty():
		return

	if actor_states.is_empty():
		return

	for actor_id in actor_states.keys():
		var actor: Dictionary = actor_states[actor_id]
		if not bool(actor.get("alive", true)):
			continue
		var zone_id := str(actor.get("zone", ""))
		if zone_id.is_empty() or not zones.has(zone_id):
			continue
		var zone: Dictionary = zones[zone_id]
		var team := str(actor.get("team", "heroes"))
		var color := Color(0.25, 0.82, 0.42) if team == "heroes" else Color(0.95, 0.34, 0.3)
		if actor_id == selected_actor_id:
			color = Color(0.98, 0.86, 0.34)
		var token := _build_map_token(actor_id.left(1).to_upper(), null, color)
		token.position = _zone_center_px(zone) - token.size / 2.0
		match_token_layer.add_child(token)

	for obj in scenario_objects:
		if typeof(obj) != TYPE_DICTIONARY:
			continue
		if bool(obj.get("picked", false)):
			continue
		var object_zone := str(obj.get("zone", ""))
		if object_zone.is_empty() or not zones.has(object_zone):
			continue
		var oz: Dictionary = zones[object_zone]
		var obj_token := _build_map_token("O", null, Color(0.4, 0.74, 1.0))
		obj_token.position = _zone_center_px(oz) - obj_token.size / 2.0 + Vector2(18, -16)
		match_token_layer.add_child(obj_token)

func _build_map_token(short_label: String, tex: Texture2D, ring_color: Color) -> Control:
	var root := Control.new()
	root.custom_minimum_size = Vector2(44, 44)
	root.size = Vector2(44, 44)

	var bg := ColorRect.new()
	bg.color = Color(0.1, 0.08, 0.06, 0.85)
	bg.size = Vector2(44, 44)
	root.add_child(bg)

	var img := TextureRect.new()
	img.position = Vector2(3, 3)
	img.size = Vector2(38, 38)
	img.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	img.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	img.texture = tex
	root.add_child(img)

	var border := ColorRect.new()
	border.color = ring_color
	border.position = Vector2(0, 0)
	border.size = Vector2(44, 2)
	root.add_child(border)

	var l := Label.new()
	l.text = short_label
	l.position = Vector2(15, 11)
	l.add_theme_color_override("font_color", Color.WHITE)
	root.add_child(l)

	return root

func _zone_center_px(zone: Dictionary) -> Vector2:
	var centers: Array = zone.get("centers", [])
	if centers.is_empty():
		return _match_board_canvas_size() / 2.0
	if typeof(centers[0]) == TYPE_ARRAY:
		var first: Array = centers[0]
		if first.size() >= 2:
			return Vector2(
				float(first[0]) * _match_board_canvas_size().x / 100.0,
				float(first[1]) * _match_board_canvas_size().y / 100.0
			)
	return _match_board_canvas_size() / 2.0

func _match_board_canvas_size() -> Vector2:
	return ($Root/Tabs/Partie/MatchLeft/MatchBoardCanvas as Control).size
