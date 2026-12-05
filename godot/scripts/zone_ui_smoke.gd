extends SceneTree

func _initialize() -> void:
	call_deferred("_exercise")

func _exercise() -> void:
	var duel = load("res://scenes/ZoneDuel.tscn").instantiate()
	root.add_child(duel)
	if duel.game.actors.is_empty():
		push_error("Duel failed to load: %s" % duel.notice.text)
		quit(1)
		return
	duel._move("5")
	duel._move("7")
	duel._move("9")
	duel._end_turn()
	duel._attack()
	if duel.game.actors["conan"]["hp"] != 2 or duel.game.actors["conan"]["zone"] != "9":
		push_error("Duel UI failed to apply moves and attack")
		quit(1)
		return
	duel._restart()
	if duel.game.actors["conan"]["hp"] != 3 or duel.game.phase != "heroes":
		push_error("Duel UI failed to restart")
		quit(1)
		return
	duel._move("5")
	duel._move("7")
	duel._move("9")
	duel._end_turn()
	duel._end_turn()
	duel._move("13")
	duel._pickup()
	if duel.game.objective["carrier"] != "conan":
		push_error("Duel UI failed to pick up the objective")
		quit(1)
		return
	duel._move("9")
	duel._end_turn()
	duel._end_turn()
	duel._move("7")
	duel._move("5")
	duel._move("1")
	if duel.game.winner != "heroes":
		push_error("Duel UI failed to finish the objective")
		quit(1)
		return
	print("ZONE_UI_OK")
	quit()
