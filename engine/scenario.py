"""
engine/scenario.py
Chargement et initialisation des scénarios depuis des fichiers JSON.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Optional

from .board import Board, Cell, TerrainType, EdgeType
from .hero import Hero, create_hero
from .overlord import OverlordBoard, build_overlord_for_scenario, EnemyType


class Scenario:
    """Données complètes d'un scénario chargé depuis JSON."""

    def __init__(self, data: dict):
        self.id:          str  = data["id"]
        self.name:        str  = data["name"]
        self.description: str  = data.get("description", "")
        self.difficulty:  str  = data.get("difficulty", "normal")
        self.flavor:      str  = data.get("flavor", "")

        # Configuration
        self.board_cols:    int = data["board"]["cols"]
        self.board_rows:    int = data["board"]["rows"]
        self.board_data:    dict = data["board"]

        # Héros disponibles
        self.hero_ids: list[str] = data.get("heroes", ["conan"])

        # Objectifs
        self.objectives:    list[dict] = data.get("objectives", [])
        self.win_condition: str = data.get("win_condition", "reach_exit")
        self.lose_condition:str = data.get("lose_condition", "all_heroes_dead")
        self.turn_limit:    int = data.get("turn_limit", 0)  # 0 = illimité

        # Overlord
        self.overlord_data: dict = data.get("overlord", {})

        # Placements initiaux
        self.hero_start:    dict[str, list[int]] = data.get("hero_start", {})
        self.enemy_spawns:  list[dict]           = data.get("enemy_spawns", [])
        self.object_placements: list[dict]       = data.get("objects", [])

        # Assets
        self.tile_theme:    str = data.get("tile_theme", "dungeon")
        self.music:         str = data.get("music", "")

    def build_board(self) -> Board:
        """Construit le Board depuis les données JSON."""
        bd = self.board_data
        board = Board(cols=self.board_cols, rows=self.board_rows)

        # Terrain de base
        terrain_map: dict[str, TerrainType] = {
            "F": TerrainType.FLOOR,
            "W": TerrainType.WALL,
            "D": TerrainType.DOOR,
            "T": TerrainType.WATER,
            "S": TerrainType.STAIRS,
            "A": TerrainType.ALTAR,
            "R": TerrainType.TREASURE,
            "P": TerrainType.TRAP,
        }

        grid: list[str] = bd.get("grid", [])
        for r, row_str in enumerate(grid):
            for c, char in enumerate(row_str):
                terrain = terrain_map.get(char.upper(), TerrainType.WALL)
                board.set_terrain(c, r, terrain)

        # Murs supplémentaires (entre cases adjacentes)
        for wall_def in bd.get("walls", []):
            col, row, direction = wall_def["col"], wall_def["row"], wall_def["dir"]
            board.set_edge(col, row, direction, EdgeType.WALL)

        # Portes
        for door_def in bd.get("doors", []):
            col, row = door_def["col"], door_def["row"]
            direction = door_def.get("dir", "east")
            open_state = door_def.get("open", False)
            board.set_edge(col, row, direction, EdgeType.DOOR)
            cell = board.get(col, row)
            if cell:
                cell.door_open = open_state

        return board

    def get_hero_start(self, hero_id: str) -> Optional[tuple[int, int]]:
        pos = self.hero_start.get(hero_id)
        return tuple(pos) if pos else None


def load_scenario(path: str | Path) -> Scenario:
    """Charge un scénario depuis un fichier JSON."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return Scenario(data)


def init_game_from_scenario(
    scenario: Scenario,
    chosen_heroes: Optional[list[str]] = None,
    hero_mode: str = "solo",  # "solo" ou "coop"
):
    """
    Initialise tous les composants du jeu depuis un scénario.
    Retourne (board, heroes, overlord_board).
    """
    from .overlord import EnemyType

    board = scenario.build_board()

    # Héros
    hero_ids = chosen_heroes or scenario.hero_ids
    heroes: dict[str, Hero] = {}
    for hid in hero_ids:
        h = create_hero(hid)
        start = scenario.get_hero_start(hid)
        if start:
            h.position = start
            board.set_occupant(start, hid)
        heroes[hid] = h

    # Overlord
    overlord = build_overlord_for_scenario(scenario.overlord_data)

    # Spawn des ennemis initiaux
    for spawn in scenario.enemy_spawns:
        etype = EnemyType[spawn["type"].upper()]
        pos   = tuple(spawn["pos"])
        path  = [tuple(p) for p in spawn.get("patrol", [])]
        enemy = overlord.spawn_enemy(etype, pos, patrol_path=path)
        board.set_occupant(pos, enemy.id)

    # Objets au sol
    for obj in scenario.object_placements:
        pos  = tuple(obj["pos"])
        cell = board.get(*pos)
        if cell:
            cell.object_id = obj["id"]

    return board, heroes, overlord
