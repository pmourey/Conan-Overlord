"""Arcade interface for the shared, simplified Companion zone duel."""
from __future__ import annotations

import json
from pathlib import Path

import arcade

from engine.zone_game import ZoneGame


ROOT = Path(__file__).resolve().parent
GODOT = ROOT / "godot"
SCENARIO_PATH = GODOT / "data/scenarios/zone_duel.json"
MAPS_PATH = GODOT / "data/companion/maps.json"
BOARD_X, BOARD_Y, BOARD_W, BOARD_H = 20, 45, 870, 730

MESSAGES = {
    "ok": "Action effectuee",
    "invalid_move": "Deplacement impossible sur cette route",
    "invalid_target": "Aucun ennemi dans votre zone",
    "no_actions": "Plus d'actions : finissez votre tour",
    "game_over": "Partie terminee : R pour recommencer",
    "invalid_actor": "Ce personnage ne peut pas agir",
    "no_object": "Aucun objet a ramasser ici",
    "unknown_action": "Action inconnue",
}


def load_data():
    scenario = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    maps = json.loads(MAPS_PATH.read_text(encoding="utf-8"))["list"]
    board = next((item for item in maps if item["id"] == scenario["map_id"]), None)
    if board is None:
        raise ValueError(f"Plateau Companion introuvable : {scenario['map_id']}")
    missing = set(scenario["zones"]) - set(board["zones"])
    if missing:
        raise ValueError(f"Zones absentes du plateau : {sorted(missing)}")
    image = GODOT / "assets/companion" / board["description"]["board"]
    if not image.is_file():
        raise FileNotFoundError(f"Image du plateau introuvable : {image}")
    return scenario, board, image


def polygon(zone):
    return [(BOARD_X + x * BOARD_W / 100, BOARD_Y + (100 - y) * BOARD_H / 100)
            for x, y in zone["area"]]


def inside(point, vertices):
    x, y = point
    result = False
    for i, (x1, y1) in enumerate(vertices):
        x2, y2 = vertices[(i + 1) % len(vertices)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            result = not result
    return result


class ZoneWindow(arcade.Window):
    def __init__(self):
        super().__init__(1400, 820, "Conan - Duel de demonstration (Arcade)")
        self.scenario, self.board, image = load_data()
        self.texture = arcade.load_texture(image)
        self.game = ZoneGame(self.scenario)
        self.message = "Cliquez une zone pour vous deplacer."

    def on_draw(self):
        self.clear((22, 19, 17))
        arcade.draw_texture_rect(self.texture, arcade.XYWH(
            BOARD_X + BOARD_W / 2, BOARD_Y + BOARD_H / 2, BOARD_W, BOARD_H))
        for zone_id in self.scenario["zones"]:
            zone = self.board["zones"][zone_id]
            points = polygon(zone)
            if len(points) >= 3:
                arcade.draw_polygon_filled(points, (230, 180, 40, 65))
                arcade.draw_polygon_outline(points, (255, 215, 120), 2)
            x, y = zone["centers"][0]
            arcade.draw_text(zone_id, BOARD_X + x * BOARD_W / 100,
                             BOARD_Y + (100 - y) * BOARD_H / 100,
                             (255, 255, 255), 15, anchor_x="center")
        for actor in self.game.actors.values():
            if actor["hp"] <= 0:
                continue
            x, y = self.board["zones"][actor["zone"]]["centers"][0]
            x = BOARD_X + x * BOARD_W / 100
            y = BOARD_Y + (100 - y) * BOARD_H / 100
            x += -16 if actor["team"] == "heroes" else 16
            color = (75, 180, 90) if actor["team"] == "heroes" else (220, 75, 65)
            arcade.draw_circle_filled(x, y, 15, color)
            arcade.draw_text(actor["id"][0].upper(), x, y, (255, 255, 255), 13,
                             anchor_x="center", anchor_y="center")
        objective = self.game.objective
        if objective and not objective["carrier"]:
            x, y = self.board["zones"][objective["zone"]]["centers"][0]
            x = BOARD_X + x * BOARD_W / 100
            y = BOARD_Y + (100 - y) * BOARD_H / 100 + 28
            arcade.draw_circle_filled(x, y, 10, (235, 190, 45))
        x = 915
        lines = [
            "DUEL DE DEMONSTRATION",
            f"Tour : {self.game.turn}",
            f"Camp : {self.game.phase}",
            f"Actions : {self.game.actions}",
            "",
        ]
        lines += [f"{a['name']} : {a['hp']} PV, zone {a['zone']}"
                  for a in self.game.actors.values()]
        if objective:
            object_status = "porte" if objective["carrier"] else f"zone {objective['zone']}"
            lines += [f"Objet : {object_status} ; sortie : {objective['exit_zone']}"]
        lines += [
            "", f"Vainqueur : {self.game.winner or '-'}",
            "", "Clic : deplacement vers une zone",
            "A : attaque dans la meme zone",
            "O : ramasser l'objet",
            "E : terminer le tour", "R : recommencer",
            "", "Routes du scenario :",
            "1 - 5 - 7 - 9 - 13", "                \\ - 19",
            "", self.message,
        ]
        for index, line in enumerate(lines):
            arcade.draw_text(line, x, 770 - index * 30, (235, 225, 200), 14)

    def actor_ids(self):
        active = next(actor["id"] for actor in self.game.actors.values()
                      if actor["team"] == self.game.phase)
        enemy = next(actor["id"] for actor in self.game.actors.values()
                     if actor["team"] != self.game.phase)
        return active, enemy

    def submit(self, command):
        result = self.game.apply(command)
        self.message = MESSAGES[result]

    def on_mouse_press(self, x, y, button, modifiers):
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        for zone_id in self.scenario["zones"]:
            if inside((x, y), polygon(self.board["zones"][zone_id])):
                actor, _ = self.actor_ids()
                self.submit({"type": "move", "actor": actor, "zone": zone_id})
                return

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.R:
            self.game = ZoneGame(self.scenario)
            self.message = "Partie recommencee"
        elif symbol == arcade.key.E:
            self.submit({"type": "end_turn"})
        elif symbol == arcade.key.A:
            actor, enemy = self.actor_ids()
            self.submit({"type": "attack", "actor": actor, "target": enemy})
        elif symbol == arcade.key.O:
            actor, _ = self.actor_ids()
            self.submit({"type": "pickup", "actor": actor})


if __name__ == "__main__":
    ZoneWindow()
    arcade.run()
