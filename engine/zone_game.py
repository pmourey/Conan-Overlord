"""Small, deterministic zone-duel rules shared with the Godot prototype."""
from __future__ import annotations

from copy import deepcopy
from typing import Any


class ZoneGame:
    def __init__(self, scenario: dict[str, Any]):
        zones = scenario["zones"]
        routes = scenario["routes"]
        actors = scenario["actors"]
        budget = scenario["actions_per_turn"]
        if (not isinstance(budget, int) or isinstance(budget, bool) or budget < 1
                or not zones or len(set(zones)) != len(zones)
                or any(not isinstance(zone, str) or not zone for zone in zones)):
            raise ValueError("Invalid zone scenario")
        for route in routes:
            if len(route) != 2 or route[0] not in zones or route[1] not in zones or route[0] == route[1]:
                raise ValueError("Invalid route")
        if (len(actors) != 2 or {actor["team"] for actor in actors} != {"heroes", "overlord"}
                or len({actor["id"] for actor in actors}) != 2):
            raise ValueError("Expected one actor per team")
        for actor in actors:
            if (not isinstance(actor["id"], str) or not actor["id"]
                    or actor["zone"] not in zones or not isinstance(actor["hp"], int)
                    or isinstance(actor["hp"], bool) or actor["hp"] < 1):
                raise ValueError("Invalid actor")
        objective = scenario.get("objective")
        if objective is not None and (
            not isinstance(objective, dict)
            or not isinstance(objective.get("id"), str) or not objective["id"]
            or objective.get("zone") not in zones or objective.get("exit_zone") not in zones
        ):
            raise ValueError("Invalid objective")
        self.scenario = deepcopy(scenario)
        self.actors = {actor["id"]: deepcopy(actor) for actor in actors}
        self.objective = deepcopy(objective) if objective is not None else {}
        if self.objective:
            self.objective["carrier"] = ""
        self.phase = "heroes"
        self.turn = 1
        self.actions = budget
        self.winner = ""

    def snapshot(self) -> dict[str, Any]:
        return {
            "phase": self.phase, "turn": self.turn, "actions": self.actions,
            "winner": self.winner, "actors": deepcopy(self.actors),
            "objective": deepcopy(self.objective),
        }

    def apply(self, command: dict[str, Any]) -> str:
        if self.winner:
            return "game_over"
        kind = command.get("type")
        if kind == "end_turn":
            if self.phase == "heroes":
                self.phase = "overlord"
            else:
                self.phase = "heroes"
                self.turn += 1
            self.actions = self.scenario["actions_per_turn"]
            return "ok"
        if kind not in ("move", "attack", "pickup"):
            return "unknown_action"
        actor = self.actors.get(command.get("actor"))
        if not actor or actor["team"] != self.phase or actor["hp"] <= 0:
            return "invalid_actor"
        if self.actions <= 0:
            return "no_actions"
        if kind == "move":
            destination = command.get("zone")
            if not any(
                (route[0] == actor["zone"] and route[1] == destination)
                or (route[1] == actor["zone"] and route[0] == destination)
                for route in self.scenario["routes"]
            ):
                return "invalid_move"
            actor["zone"] = destination
            if (self.objective and self.objective["carrier"] == actor["id"]
                    and destination == self.objective["exit_zone"]):
                self.winner = actor["team"]
        elif kind == "attack":
            target = self.actors.get(command.get("target"))
            if (not target or target["team"] == actor["team"] or target["hp"] <= 0
                    or target["zone"] != actor["zone"]):
                return "invalid_target"
            target["hp"] -= 1
            if target["hp"] == 0:
                self.winner = actor["team"]
        else:
            if (not self.objective or actor["team"] != "heroes"
                    or self.objective["carrier"]
                    or actor["zone"] != self.objective["zone"]):
                return "no_object"
            self.objective["carrier"] = actor["id"]
            if actor["zone"] == self.objective["exit_zone"]:
                self.winner = actor["team"]
        self.actions -= 1
        return "ok"
