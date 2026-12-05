extends Control

signal zone_clicked(zone_id: String)

var board: Dictionary = {}
var scenario: Dictionary = {}
var game: RefCounted
var texture: Texture2D

func _ready() -> void:
	resized.connect(queue_redraw)

func _draw() -> void:
	if texture == null or game == null:
		return
	draw_texture_rect(texture, Rect2(Vector2.ZERO, size), false)
	for id in scenario["zones"]:
		var zone: Dictionary = board["zones"][id]
		var points := _polygon(zone)
		if points.size() >= 3:
			draw_colored_polygon(points, Color(0.9, 0.7, 0.15, 0.25))
			draw_polyline(points + PackedVector2Array([points[0]]), Color(1.0, 0.84, 0.47), 2.0)
		var center := _center(zone)
		draw_string(ThemeDB.fallback_font, center, str(id), HORIZONTAL_ALIGNMENT_CENTER, -1, 16, Color.WHITE)
	for actor in game.actors.values():
		if actor["hp"] <= 0:
			continue
		var center := _center(board["zones"][actor["zone"]])
		var hero: bool = actor["team"] == "heroes"
		center.x += -16 if hero else 16
		draw_circle(center, 15, Color(0.3, 0.7, 0.35) if hero else Color(0.85, 0.3, 0.25))
		draw_string(ThemeDB.fallback_font, center + Vector2(-5, 5), str(actor["id"]).left(1).to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color.WHITE)
	if not game.objective.is_empty() and game.objective["carrier"].is_empty():
		var center := _center(board["zones"][game.objective["zone"]]) + Vector2(0, -28)
		draw_circle(center, 10, Color(0.92, 0.75, 0.18))

func _polygon(zone: Dictionary) -> PackedVector2Array:
	var points := PackedVector2Array()
	for point in zone.get("area", []):
		points.append(Vector2(float(point[0]) * size.x / 100.0, float(point[1]) * size.y / 100.0))
	return points

func _center(zone: Dictionary) -> Vector2:
	var point: Array = zone["centers"][0]
	return Vector2(float(point[0]) * size.x / 100.0, float(point[1]) * size.y / 100.0)

func _gui_input(event: InputEvent) -> void:
	if game == null:
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
		for id in scenario["zones"]:
			var points := _polygon(board["zones"][id])
			if points.size() >= 3 and Geometry2D.is_point_in_polygon(event.position, points):
				zone_clicked.emit(id)
				return
