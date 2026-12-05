extends RefCounted
class_name CompanionRepository

const DATA_ROOT := "res://data/companion"
const ASSET_ROOT := "res://assets/companion"
const REMOTE_BASE := "https://companion.the-overlord.com/Conan/"

func load_json_file(relative_path: String) -> Dictionary:
	var abs_path: String = "%s/%s" % [DATA_ROOT, relative_path]
	if not FileAccess.file_exists(abs_path):
		return {}
	var file: FileAccess = FileAccess.open(abs_path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) == TYPE_DICTIONARY:
		return parsed
	return {}

func load_list(relative_path: String) -> Array:
	var data: Dictionary = load_json_file(relative_path)
	if data.has("list") and typeof(data["list"]) == TYPE_ARRAY:
		return data["list"]
	return []

func build_local_asset_path(companion_relative_path: String) -> String:
	if companion_relative_path.is_empty():
		return ""
	return "%s/%s" % [ASSET_ROOT, companion_relative_path]

func has_local_asset(companion_relative_path: String) -> bool:
	var local_path: String = build_local_asset_path(companion_relative_path)
	return ResourceLoader.exists(local_path)

func load_texture(companion_relative_path: String) -> Texture2D:
	if companion_relative_path.is_empty():
		return null
	var local_path: String = build_local_asset_path(companion_relative_path)
	if not ResourceLoader.exists(local_path):
		return null
	var res: Resource = load(local_path)
	if res is Texture2D:
		return res
	return null

func get_remote_asset_url(companion_relative_path: String) -> String:
	if companion_relative_path.is_empty():
		return ""
	return REMOTE_BASE + companion_relative_path

func best_name(item: Dictionary, fr_labels: Dictionary = {}) -> String:
	if fr_labels.has(item.get("id", "")):
		return str(fr_labels[item.get("id", "")])
	if item.has("name"):
		return str(item["name"])
	if item.has("id"):
		return str(item["id"])
	return "unknown"
