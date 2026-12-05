extends Control

signal zone_selected(zone_id: String)

var zones: Dictionary = {}
var selected_zone_id: String = ""
var draw_links: bool = true

func set_zones(map_zones: Dictionary) -> void:
	zones = map_zones
	queue_redraw()

func set_selected(zone_id: String) -> void:
	selected_zone_id = zone_id
	queue_redraw()

func _draw() -> void:
	if zones.is_empty():
		return

	for zone_id in zones.keys():
		var zone: Dictionary = zones[zone_id]
		var poly := _zone_polygon(zone)
		if poly.size() < 3:
			continue

		var is_selected := str(zone_id) == selected_zone_id
		var fill := Color(0.88, 0.64, 0.24, 0.16)
		if is_selected:
			fill = Color(0.95, 0.78, 0.28, 0.33)
		draw_colored_polygon(poly, fill)

		var border := Color(0.85, 0.76, 0.58, 0.85)
		if is_selected:
			border = Color(1.0, 0.88, 0.52, 1.0)
		draw_polyline(poly + PackedVector2Array([poly[0]]), border, 2.0)

		var center := _zone_center(zone)
		draw_circle(center, 8.0, Color(0.11, 0.08, 0.06, 0.9))
		draw_circle(center, 6.0, Color(0.95, 0.82, 0.37, 0.92))
		_draw_zone_label(center, str(zone_id))

	if draw_links and not selected_zone_id.is_empty() and zones.has(selected_zone_id):
		_draw_selected_links()

func _draw_selected_links() -> void:
	var zone: Dictionary = zones.get(selected_zone_id, {})
	var from_center := _zone_center(zone)
	for link in zone.get("links", []):
		var target_zone := _parse_target_zone_id(str(link))
		if target_zone.is_empty() or not zones.has(target_zone):
			continue
		var target_center := _zone_center(zones[target_zone])
		draw_line(from_center, target_center, Color(0.6, 1.0, 0.9, 0.85), 2.0)

func _draw_zone_label(center: Vector2, text: String) -> void:
	var font := ThemeDB.fallback_font
	if font == null:
		return
	var font_size := 12
	var text_size := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size)
	var pos := center + Vector2(-text_size.x / 2.0, text_size.y / 3.0)
	draw_string(font, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, Color.BLACK)

func _zone_polygon(zone: Dictionary) -> PackedVector2Array:
	var out := PackedVector2Array()
	for point in zone.get("area", []):
		if typeof(point) != TYPE_ARRAY or point.size() < 2:
			continue
		var x := float(point[0]) * size.x / 100.0
		var y := float(point[1]) * size.y / 100.0
		out.append(Vector2(x, y))
	return out

func _zone_center(zone: Dictionary) -> Vector2:
	var centers: Array = zone.get("centers", [])
	if centers.is_empty():
		var poly := _zone_polygon(zone)
		if poly.is_empty():
			return size / 2.0
		var sum := Vector2.ZERO
		for p in poly:
			sum += p
		return sum / float(poly.size())

	if typeof(centers[0]) == TYPE_ARRAY:
		var first: Array = centers[0]
		if first.size() >= 2:
			return Vector2(
				float(first[0]) * size.x / 100.0,
				float(first[1]) * size.y / 100.0
			)
	return size / 2.0

func _parse_target_zone_id(link: String) -> String:
	var parts := link.split("#")
	if parts.size() < 2:
		return ""
	return parts[1]

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT and mb.pressed:
			var hit := _pick_zone(mb.position)
			if not hit.is_empty():
				zone_selected.emit(hit)

func _pick_zone(pos: Vector2) -> String:
	for zone_id in zones.keys():
		var poly := _zone_polygon(zones[zone_id])
		if poly.size() >= 3 and Geometry2D.is_point_in_polygon(pos, poly):
			return str(zone_id)
	return ""
