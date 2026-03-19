"""
engine/board.py
Plateau de jeu de Conan by Monolith — grille de cases carrées.

Structure du plateau :
  - Grille de cases (col, row) — les tuiles sont des zones rectangulaires
    définies dans chaque scénario
  - Chaque case a un type de terrain, des propriétés de mouvement
    et peut contenir un token (personnage, objet, marqueur)
  - Les murs entre cases bloquent le mouvement et la ligne de vue (LdV)
  - Les portes sont des murs franchissables
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class TerrainType(Enum):
    FLOOR    = "floor"      # sol normal
    WALL     = "wall"       # mur — infranchissable
    WATER    = "water"      # eau — coût x2 mouvement
    STAIRS   = "stairs"     # escalier — accès étage
    DOOR     = "door"       # porte — bloque LdV si fermée
    ALTAR    = "altar"      # autel — interaction disponible
    TREASURE = "treasure"   # trésor — interaction disponible
    TRAP     = "trap"       # piège — activation possible


class EdgeType(Enum):
    OPEN  = "open"    # passage libre
    WALL  = "wall"    # mur plein
    DOOR  = "door"    # porte (ouvrable)
    CLIFF = "cliff"   # falaise (chute si franchie)


# Coût de mouvement en gems selon le terrain
MOVEMENT_COST: dict[TerrainType, int] = {
    TerrainType.FLOOR:    1,
    TerrainType.WATER:    2,
    TerrainType.STAIRS:   1,
    TerrainType.DOOR:     1,  # +1 pour l'ouvrir si fermée
    TerrainType.ALTAR:    1,
    TerrainType.TREASURE: 1,
    TerrainType.TRAP:     1,
    TerrainType.WALL:     99,  # impossible
}

# Sprites associés
TERRAIN_SPRITES: dict[TerrainType, str] = {
    TerrainType.FLOOR:    "tile_floor",
    TerrainType.WALL:     "tile_wall",
    TerrainType.WATER:    "tile_water",
    TerrainType.STAIRS:   "tile_stairs",
    TerrainType.DOOR:     "tile_door",
    TerrainType.ALTAR:    "tile_altar",
    TerrainType.TREASURE: "tile_treasure",
    TerrainType.TRAP:     "tile_trap",
}


@dataclass
class Cell:
    col: int
    row: int
    terrain: TerrainType = TerrainType.FLOOR

    # Murs sur chaque bord (N, E, S, W)
    north: EdgeType = EdgeType.OPEN
    east:  EdgeType = EdgeType.OPEN
    south: EdgeType = EdgeType.OPEN
    west:  EdgeType = EdgeType.OPEN

    # Contenu
    occupant_id: Optional[str] = None    # id du personnage sur la case
    object_id:   Optional[str] = None    # objet au sol
    is_active_trap: bool = False
    door_open: bool = True               # False = porte fermée (bloque LdV)
    is_revealed: bool = True             # False = case inconnue (fog of war)

    @property
    def pos(self) -> tuple[int, int]:
        return (self.col, self.row)

    @property
    def is_passable(self) -> bool:
        return self.terrain not in (TerrainType.WALL,)

    @property
    def is_occupied(self) -> bool:
        return self.occupant_id is not None

    def movement_cost(self) -> int:
        base = MOVEMENT_COST.get(self.terrain, 1)
        if self.terrain == TerrainType.DOOR and not self.door_open:
            return base + 1
        return base

    def sprite_key(self) -> str:
        if self.terrain == TerrainType.DOOR:
            return "tile_door" if not self.door_open else "tile_floor"
        return TERRAIN_SPRITES.get(self.terrain, "tile_floor")


@dataclass
class Board:
    """
    Plateau de jeu — grille de cases.
    Les limites du plateau sont définies par le scénario.
    """
    cols: int
    rows: int
    cells: dict[tuple[int, int], Cell] = field(default_factory=dict)

    def __post_init__(self):
        if not self.cells:
            self._init_empty()

    def _init_empty(self):
        for r in range(self.rows):
            for c in range(self.cols):
                self.cells[(c, r)] = Cell(col=c, row=r, terrain=TerrainType.WALL)

    def get(self, col: int, row: int) -> Optional[Cell]:
        return self.cells.get((col, row))

    def set_terrain(self, col: int, row: int, terrain: TerrainType):
        cell = self.cells.get((col, row))
        if cell:
            cell.terrain = terrain

    def set_edge(self, col: int, row: int, direction: str, edge: EdgeType):
        """direction ∈ {'north','east','south','west'}"""
        cell = self.cells.get((col, row))
        if cell:
            setattr(cell, direction, edge)
            # Synchroniser le bord opposé de la case adjacente
            adj_map = {"north": (0, -1, "south"), "south": (0, 1, "north"),
                       "east":  (1,  0, "west"),  "west": (-1, 0, "east")}
            dc, dr, opp = adj_map[direction]
            adj = self.cells.get((col + dc, row + dr))
            if adj:
                setattr(adj, opp, edge)

    def can_move(self, frm: tuple[int, int], to: tuple[int, int]) -> bool:
        """Vérifie qu'un déplacement d'une case est possible (orthogonal uniquement)."""
        fc, fr = frm
        tc, tr = to
        if abs(fc - tc) + abs(fr - tr) != 1:
            return False
        src = self.cells.get(frm)
        dst = self.cells.get(to)
        if not src or not dst:
            return False
        if not dst.is_passable:
            return False
        # Vérification du mur entre src et dst
        if tc == fc + 1:  # mouvement est
            if src.east in (EdgeType.WALL,) or dst.west in (EdgeType.WALL,):
                return False
            if src.east == EdgeType.DOOR:
                door_cell = dst if dst.terrain == TerrainType.DOOR else src
                if not door_cell.door_open:
                    pass  # bloque LdV mais pas mouvement (coût +1)
        elif tc == fc - 1:
            if src.west in (EdgeType.WALL,) or dst.east in (EdgeType.WALL,):
                return False
        elif tr == fr - 1:
            if src.north in (EdgeType.WALL,) or dst.south in (EdgeType.WALL,):
                return False
        elif tr == fr + 1:
            if src.south in (EdgeType.WALL,) or dst.north in (EdgeType.WALL,):
                return False
        return True

    def movement_cost_between(self, frm: tuple[int, int], to: tuple[int, int]) -> int:
        dst = self.cells.get(to)
        return dst.movement_cost() if dst else 99

    def get_neighbors(self, pos: tuple[int, int]) -> list[tuple[int, int]]:
        """Cases adjacentes accessibles (orthogonales)."""
        c, r = pos
        candidates = [(c+1, r), (c-1, r), (c, r-1), (c, r+1)]
        return [p for p in candidates if self.can_move(pos, p)]

    def find_path(self, start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
        """
        BFS — retourne le chemin le plus court (en nombre de cases).
        Retourne [] si pas de chemin.
        """
        if start == end:
            return [start]
        from collections import deque
        queue = deque([(start, [start])])
        visited = {start}
        while queue:
            pos, path = queue.popleft()
            for npos in self.get_neighbors(pos):
                if npos == end:
                    return path + [npos]
                if npos not in visited:
                    visited.add(npos)
                    queue.append((npos, path + [npos]))
        return []

    def path_cost(self, path: list[tuple[int, int]]) -> int:
        """Coût total en gems d'un chemin (somme des coûts de chaque case parcourue)."""
        return sum(self.movement_cost_between(path[i], path[i+1])
                   for i in range(len(path) - 1))

    def has_line_of_sight(self, from_pos: tuple[int, int], to_pos: tuple[int, int]) -> bool:
        """
        Algorithme de LdV (Line of Sight) par tracé de rayon discret.
        Les murs pleins et les portes fermées bloquent la LdV.
        """
        if from_pos == to_pos:
            return True

        fc, fr = from_pos
        tc, tr = to_pos
        dx, dy  = tc - fc, tr - fr
        steps   = max(abs(dx), abs(dy))
        if steps == 0:
            return True

        blocked = False
        for i in range(1, steps):
            c = round(fc + dx * i / steps)
            r = round(fr + dy * i / steps)
            cell = self.cells.get((c, r))
            if not cell:
                blocked = True
                break
            if cell.terrain == TerrainType.WALL:
                blocked = True
                break
            if cell.terrain == TerrainType.DOOR and not cell.door_open:
                blocked = True
                break

        return not blocked

    def distance(self, a: tuple[int, int], b: tuple[int, int]) -> int:
        """Distance de Manhattan."""
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def set_occupant(self, pos: tuple[int, int], unit_id: Optional[str]):
        cell = self.cells.get(pos)
        if cell:
            cell.occupant_id = unit_id

    def find_unit(self, unit_id: str) -> Optional[tuple[int, int]]:
        for pos, cell in self.cells.items():
            if cell.occupant_id == unit_id:
                return pos
        return None

    def get_units_in_range(self, center: tuple[int, int], max_dist: int,
                           los_required: bool = False) -> list[tuple[int, int]]:
        """Retourne les cases occupées à portée."""
        result = []
        for pos, cell in self.cells.items():
            if cell.is_occupied and pos != center:
                d = self.distance(center, pos)
                if d <= max_dist:
                    if not los_required or self.has_line_of_sight(center, pos):
                        result.append(pos)
        return result
