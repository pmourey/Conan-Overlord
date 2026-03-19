"""
ui/renderer.py
Interface Arcade 3.x pour Conan The Overlord.
Interface complète : plateau amélioré, fiche héros détaillée, journal avec retour
à la ligne, barre d'actions séparée du statut, marqueurs d'objectifs et de sortie.
"""
from __future__ import annotations
import arcade
from dataclasses import dataclass, field
from typing import Optional, Callable
from collections import deque

from engine.game import GameState, Phase, GameResult, HeroActionType
from engine.board import TerrainType
from engine.hero import GemType
from engine.overlord import EnemyStatus
from tools.arcade_asset_manager import get_arcade_assets

# -----------------------------------------------------------------------
# Constantes de layout — dimensionnées pour 1280×800
# -----------------------------------------------------------------------
SCREEN_W, SCREEN_H = 1280, 800
TILE_PX = 44            # taille d'une case (réduit pour laisser de la place aux panneaux)

LEFT_PANEL_W  = 260
RIGHT_PANEL_W = 255
RIGHT_PANEL_X = SCREEN_W - RIGHT_PANEL_W   # 1025
BOTTOM_BAR_H  = 110
TOP_BAR_H     = 55

BOARD_X     = LEFT_PANEL_W + 4   # 264
BOARD_Y_TOP = TOP_BAR_H + 3      # 58 px depuis le haut de la fenêtre

# -----------------------------------------------------------------------
# Palette de couleurs (R, G, B, A)
# -----------------------------------------------------------------------
BG               = (18,  14,  10, 255)
PANEL_BG         = (28,  22,  16, 255)
PANEL_BG_DARK    = (20,  16,  11, 255)
BORDER           = (70,  58,  42, 255)
BORDER_BRIGHT    = (90,  75,  52, 255)
TEXT             = (230, 218, 195, 255)
TEXT_DIM         = (130, 115,  90, 255)
TEXT_DARK        = ( 60,  50,  38, 255)
HIGHLIGHT        = (240, 200,  60, 255)
HIGHLIGHT_DARK   = (160, 130,  30, 255)
HERO_COL         = ( 50, 190, 130, 255)
ENEMY_COL        = (220,  50,  50, 255)
WALL_BORDER_COL  = ( 45,  38,  28, 255)
EXIT_COL         = ( 60, 220,  80, 255)
YMIRA_COL        = (255, 180, 220, 255)

TERRAIN_COLORS = {
    TerrainType.FLOOR:    ( 90,  80,  62, 255),
    TerrainType.WALL:     ( 30,  26,  20, 255),
    TerrainType.WATER:    ( 35,  65, 110, 255),
    TerrainType.STAIRS:   (100,  88,  66, 255),
    TerrainType.DOOR:     (115,  78,  42, 255),
    TerrainType.ALTAR:    ( 85,  38,  58, 255),
    TerrainType.TREASURE: (155, 128,  38, 255),
    TerrainType.TRAP:     (125,  48,  38, 255),
}

TERRAIN_DETAIL = {   # lignes internes de texture
    TerrainType.FLOOR:    ( 75,  67,  52, 80),
    TerrainType.WATER:    ( 55,  95, 145, 80),
    TerrainType.TRAP:     (160,  55,  45, 90),
    TerrainType.TREASURE: (180, 148,  55, 90),
}

GEM_COLORS = {
    GemType.MOVEMENT: ( 60, 190, 100, 255),
    GemType.MELEE:    (210,  70,  70, 255),
    GemType.RANGED:   ( 70, 130, 210, 255),
}

GEM_LABELS = {
    GemType.MOVEMENT: "M",
    GemType.MELEE:    "⚔",
    GemType.RANGED:   "←",
}

# -----------------------------------------------------------------------
# Helpers de coordonnées (Arcade Y-up)
# -----------------------------------------------------------------------
def cell_center(col: int, row: int) -> tuple[float, float]:
    """Coordonnées Arcade (Y-up) du centre d'une case."""
    cx = BOARD_X + col * TILE_PX + TILE_PX / 2
    cy = SCREEN_H - BOARD_Y_TOP - row * TILE_PX - TILE_PX / 2
    return cx, cy


def arcade_to_cell(ax: float, ay: float) -> Optional[tuple[int, int]]:
    """Convertit un clic Arcade → (col, row) ou None si hors plateau."""
    sx = ax - BOARD_X
    sy = SCREEN_H - BOARD_Y_TOP - ay
    if sx < 0 or sy < 0:
        return None
    col = int(sx // TILE_PX)
    row = int(sy // TILE_PX)
    return (col, row)


# -----------------------------------------------------------------------
# Bouton UI
# -----------------------------------------------------------------------
@dataclass
class UiButton:
    x: float
    y: float
    w: float
    h: float
    label: str
    callback: Optional[Callable] = None
    enabled: bool = True
    color: tuple = (65, 52, 38, 255)
    hovered: bool = field(default=False, compare=False)

    def draw(self):
        if not self.enabled:
            c = (40, 35, 28, 255)
        elif self.hovered:
            c = (min(255, self.color[0] + 25), min(255, self.color[1] + 25),
                 min(255, self.color[2] + 25), self.color[3])
        else:
            c = self.color
        arcade.draw_rect_filled(arcade.XYWH(self.x, self.y, self.w, self.h), c)
        arcade.draw_rect_outline(arcade.XYWH(self.x, self.y, self.w, self.h),
                                 BORDER_BRIGHT if self.hovered else BORDER, 1)
        tc = TEXT if self.enabled else TEXT_DIM
        arcade.draw_text(self.label, self.x, self.y, tc,
                         font_size=11, anchor_x="center", anchor_y="center")

    def on_motion(self, mx: float, my: float):
        self.hovered = (abs(mx - self.x) <= self.w / 2 and abs(my - self.y) <= self.h / 2)

    def on_click(self, mx: float, my: float) -> bool:
        if self.enabled and self.hovered and self.callback:
            self.callback()
            return True
        return False


# -----------------------------------------------------------------------
# Fenêtre principale du jeu
# -----------------------------------------------------------------------
class ConanWindow(arcade.Window):
    """Fenêtre Arcade 3.x — Conan The Overlord."""

    def __init__(self, game: GameState):
        super().__init__(SCREEN_W, SCREEN_H, f"Conan — {game.scenario.name}")
        self.game   = game
        self.assets = get_arcade_assets()

        self.buttons: list[UiButton] = []
        self.selected_cell: Optional[tuple[int, int]] = None
        self.selected_hero_id: Optional[str] = None
        self.reachable_cells:  set[tuple[int, int]] = set()
        self.attackable_cells: set[tuple[int, int]] = set()
        self.mode: str = "idle"
        self.messages: list[str] = []
        self.pending_ai_turn: bool = False
        self._tick: float = 0.0   # animation timer

        # Pré-calcul: exit pos et objectif markers
        self._exit_pos: Optional[tuple[int, int]] = None
        self._target_cells: list[tuple[int, int]] = []
        self._cache_map_markers()

    def _cache_map_markers(self):
        """Extrait exit_pos et target_pos depuis les objectifs du scénario."""
        for obj_def in self.game.scenario.objectives:
            if obj_def.get("type") == "escort":
                self._exit_pos = tuple(obj_def["exit_pos"])
            elif obj_def.get("type") == "reach_cell":
                self._target_cells.append(tuple(obj_def["target_pos"]))

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------
    def setup(self):
        self.assets.init()
        self._rebuild_buttons()

    # ------------------------------------------------------------------
    # Boucle principale
    # ------------------------------------------------------------------
    def on_update(self, delta_time: float):
        self._tick = (self._tick + delta_time) % 4.0
        if self.pending_ai_turn:
            self.pending_ai_turn = False
            msgs = self.game.run_overlord_turn()
            self.messages.extend(msgs)
            self._collect_pending()
            self._rebuild_buttons()
        self._collect_pending()

    def on_draw(self):
        self.clear(BG[:3])
        self._draw_board()
        self._draw_top_bar()
        self._draw_left_panel()
        self._draw_right_panel()
        self._draw_bottom_bar()
        if self.game.result != GameResult.IN_PROGRESS:
            self._draw_end_overlay()

    # ------------------------------------------------------------------
    # Entrées
    # ------------------------------------------------------------------
    def on_mouse_motion(self, x: float, y: float, dx: float, dy: float):
        for btn in self.buttons:
            btn.on_motion(x, y)

    def on_mouse_press(self, x: float, y: float, button: int, modifiers: int):
        if button == arcade.MOUSE_BUTTON_RIGHT:
            self.mode = "idle"
            self.reachable_cells.clear()
            self.attackable_cells.clear()
            self.selected_cell = None
            return
        if button == arcade.MOUSE_BUTTON_LEFT:
            for btn in self.buttons:
                if btn.on_click(x, y):
                    return
            self._handle_board_click(x, y)

    def on_key_press(self, key: int, modifiers: int):
        if key == arcade.key.ESCAPE:
            arcade.exit()

    # ------------------------------------------------------------------
    # Logique de jeu
    # ------------------------------------------------------------------
    def _handle_board_click(self, ax: float, ay: float):
        cell_pos = arcade_to_cell(ax, ay)
        if not cell_pos:
            return
        col, row = cell_pos
        if not (0 <= col < self.game.board.cols and 0 <= row < self.game.board.rows):
            return

        game = self.game
        hero = game.heroes.get(self.selected_hero_id) if self.selected_hero_id else None

        if self.mode == "move" and hero and cell_pos in self.reachable_cells:
            path = game.board.find_path(hero.position, cell_pos)
            self.messages.append(game.action_move(self.selected_hero_id, path))
            self.mode = "idle"
            self.reachable_cells.clear()
            self._rebuild_buttons()

        elif self.mode == "attack" and hero and cell_pos in self.attackable_cells:
            self.messages.append(game.action_attack_melee(self.selected_hero_id, cell_pos))
            self.mode = "idle"
            self.attackable_cells.clear()
            self._rebuild_buttons()

        elif self.mode == "shoot" and hero and cell_pos in self.attackable_cells:
            self.messages.append(game.action_shoot(self.selected_hero_id, cell_pos))
            self.mode = "idle"
            self.attackable_cells.clear()
            self._rebuild_buttons()

        else:
            self.selected_cell = cell_pos
            cell = game.board.get(col, row)
            if cell and cell.occupant_id and cell.occupant_id in game.heroes:
                self.selected_hero_id = cell.occupant_id
            self._rebuild_buttons()

    def _collect_pending(self):
        while self.game.pending_messages:
            self.messages.append(self.game.pending_messages.pop(0))
        if len(self.messages) > 80:
            self.messages = self.messages[-80:]

    # ------------------------------------------------------------------
    # Boutons d'action
    # ------------------------------------------------------------------
    def _rebuild_buttons(self):
        self.buttons.clear()
        game = self.game
        hero = game.heroes.get(self.selected_hero_id) if self.selected_hero_id else None
        by   = BOTTOM_BAR_H - 25.0   # zone haute de la barre
        bw, bh = 88.0, 28.0

        if game.result != GameResult.IN_PROGRESS:
            return

        if game.phase == Phase.HERO_ACTIVATION:
            if hero and hero.is_active:
                actions = game.get_hero_actions(self.selected_hero_id)
                x = float(BOARD_X)
                for at, label, cb in [
                    (HeroActionType.MOVE,   "Déplacer",  self._start_move_mode),
                    (HeroActionType.ATTACK, "Mêlée ⚔",  self._start_attack_mode),
                    (HeroActionType.SHOOT,  "Tir ←",    self._start_shoot_mode),
                    (HeroActionType.PICKUP, "Ramasser",  self._do_pickup),
                ]:
                    if at in actions:
                        self.buttons.append(UiButton(x, by, bw, bh, label, cb))
                        x += bw + 6
                self.buttons.append(UiButton(x, by, bw, bh, "Repos M",
                                             lambda: self._do_rest("movement")))
                x += bw + 6
                self.buttons.append(UiButton(x, by, bw, bh, "Repos ⚔",
                                             lambda: self._do_rest("melee")))
                x += bw + 6
                self.buttons.append(UiButton(x, by, bw, bh, "Fin tour",
                                             self._end_hero_turn,
                                             color=(100, 70, 30, 255)))

        elif game.phase == Phase.OVERLORD_TURN:
            self.buttons.append(UiButton(float(BOARD_X + 65), by, 130.0, bh,
                                         "Tour Overlord", self._run_overlord,
                                         color=(160, 40, 40, 255)))

    def _start_move_mode(self):
        hero = self.game.heroes.get(self.selected_hero_id)
        if not hero:
            return
        self.mode = "move"
        self.reachable_cells.clear()
        gems_available = hero.movement_row.current
        q = deque([(hero.position, 0)])
        visited = {hero.position: 0}
        while q:
            pos, cost = q.popleft()
            if cost >= gems_available:
                continue
            for npos in self.game.board.get_neighbors(pos):
                step_cost = self.game.board.movement_cost_between(pos, npos)
                new_cost  = cost + step_cost
                if new_cost <= gems_available and npos not in visited:
                    visited[npos] = new_cost
                    cell = self.game.board.get(*npos)
                    if cell and not cell.is_occupied:
                        self.reachable_cells.add(npos)
                    q.append((npos, new_cost))

    def _start_attack_mode(self):
        hero = self.game.heroes.get(self.selected_hero_id)
        if not hero:
            return
        self.mode = "attack"
        self.attackable_cells = {
            pos for pos in self.game.board.get_units_in_range(hero.position, 1)
            if self.game.board.get(*pos) and self.game.board.get(*pos).occupant_id
               and self.game.board.get(*pos).occupant_id in self.game.overlord.enemies
        }

    def _start_shoot_mode(self):
        hero = self.game.heroes.get(self.selected_hero_id)
        if not hero or hero.total_attack_range <= 1:
            return
        self.mode = "shoot"
        self.attackable_cells = {
            pos for pos in self.game.board.get_units_in_range(
                hero.position, hero.total_attack_range, los_required=True)
            if self.game.board.get(*pos) and self.game.board.get(*pos).occupant_id
               and self.game.board.get(*pos).occupant_id in self.game.overlord.enemies
        }

    def _do_rest(self, gem_type_str: str):
        if self.selected_hero_id:
            self.messages.append(self.game.action_rest(self.selected_hero_id, gem_type_str))
            self._rebuild_buttons()

    def _do_pickup(self):
        if self.selected_hero_id:
            self.messages.append(self.game.action_pickup(self.selected_hero_id))
            self._rebuild_buttons()

    def _end_hero_turn(self):
        self.game.start_next_hero_activation()
        self.selected_hero_id = None
        self.mode = "idle"
        self.reachable_cells.clear()
        self.attackable_cells.clear()
        self._collect_pending()
        self._rebuild_buttons()
        if self.game.phase == Phase.OVERLORD_TURN:
            self.messages.append("[Overlord] Cliquez 'Tour Overlord' pour lancer son tour.")

    def _run_overlord(self):
        self.pending_ai_turn = True

    # ------------------------------------------------------------------
    # Dessin — plateau
    # ------------------------------------------------------------------
    def _draw_board(self):
        board  = self.game.board
        half   = TILE_PX / 2
        pulse  = 0.5 + 0.5 * abs((self._tick % 2.0) - 1.0)  # 0..1 oscillant

        # --- Tuiles de base ---
        for (col, row), cell in board.cells.items():
            cx, cy = cell_center(col, row)

            if cell.terrain == TerrainType.WALL:
                arcade.draw_rect_filled(
                    arcade.XYWH(cx, cy, TILE_PX, TILE_PX), (26, 22, 16, 255))
                # Léger relief sur les murs
                arcade.draw_rect_outline(
                    arcade.XYWH(cx, cy, TILE_PX - 2, TILE_PX - 2),
                    (35, 30, 22, 255), 1)
                continue

            # Sol / terrain
            base_col = TERRAIN_COLORS.get(cell.terrain, (80, 70, 60, 255))
            arcade.draw_rect_filled(
                arcade.XYWH(cx, cy, TILE_PX, TILE_PX), base_col)

            # Texture intérieure (pierres / joints)
            detail_col = TERRAIN_DETAIL.get(cell.terrain)
            if detail_col:
                # Grille de joints (lignes subtiles)
                step = TILE_PX // 2
                for offset in (-step // 2, step // 2):
                    arcade.draw_line(cx + offset, cy - half, cx + offset, cy + half,
                                     detail_col, 1)
                    arcade.draw_line(cx - half, cy + offset, cx + half, cy + offset,
                                     detail_col, 1)

            # Porte : dessin d'un battant
            if cell.terrain == TerrainType.DOOR:
                door_col = (140, 95, 48, 255) if cell.door_open else (100, 68, 35, 255)
                arcade.draw_rect_filled(
                    arcade.XYWH(cx, cy, TILE_PX - 10, TILE_PX - 4), door_col)
                arcade.draw_rect_outline(
                    arcade.XYWH(cx, cy, TILE_PX - 10, TILE_PX - 4),
                    (80, 55, 28, 255), 2)
                if not cell.door_open:
                    arcade.draw_line(cx - 4, cy - half + 4, cx - 4, cy + half - 4,
                                     (60, 44, 22, 255), 2)
                    arcade.draw_line(cx + 4, cy - half + 4, cx + 4, cy + half - 4,
                                     (60, 44, 22, 255), 2)

            # Eau : double layer
            if cell.terrain == TerrainType.WATER:
                wave_alpha = int(40 + 30 * pulse)
                arcade.draw_rect_filled(
                    arcade.XYWH(cx, cy, TILE_PX - 4, TILE_PX - 4),
                    (50, 90, 148, wave_alpha))

            # Sortie : marqueur pulsé vert
            pos = (col, row)
            if self._exit_pos and pos == self._exit_pos:
                ex_alpha = int(100 + 80 * pulse)
                arcade.draw_rect_filled(
                    arcade.XYWH(cx, cy, TILE_PX, TILE_PX), (40, 200, 70, ex_alpha))
                arcade.draw_rect_outline(
                    arcade.XYWH(cx, cy, TILE_PX - 2, TILE_PX - 2),
                    EXIT_COL, 2)
                arcade.draw_text("↑", cx, cy + 4, EXIT_COL, font_size=13, bold=True,
                                 anchor_x="center", anchor_y="center")
                arcade.draw_text("EXIT", cx, cy - 8, EXIT_COL, font_size=7,
                                 anchor_x="center", anchor_y="center")

            # Cellule cible objectif (losange doré)
            if pos in self._target_cells:
                stat_done = any(
                    o.completed for o in self.game.objectives
                    if any(ob["id"] == o.id and ob.get("type") == "reach_cell"
                           and tuple(ob.get("target_pos", [])) == pos
                           for ob in self.game.scenario.objectives)
                )
                if not stat_done:
                    obj_alpha = int(80 + 60 * pulse)
                    arcade.draw_rect_filled(
                        arcade.XYWH(cx, cy, TILE_PX, TILE_PX), (230, 190, 40, obj_alpha))
                    arcade.draw_rect_outline(
                        arcade.XYWH(cx, cy, TILE_PX - 2, TILE_PX - 2),
                        HIGHLIGHT, 2)
                    arcade.draw_text("!", cx, cy, HIGHLIGHT, font_size=14, bold=True,
                                     anchor_x="center", anchor_y="center")

            # Objet au sol
            if cell.object_id:
                arcade.draw_circle_filled(cx + half - 7, cy - half + 7, 5,
                                          (200, 160, 40, 255))
                arcade.draw_circle_outline(cx + half - 7, cy - half + 7, 5,
                                           (255, 210, 60, 200), 1)

            # Overlay : cases atteignables / attaquables / sélectionnée
            if pos in self.reachable_cells:
                arcade.draw_rect_filled(
                    arcade.XYWH(cx, cy, TILE_PX, TILE_PX), (50, 200, 90, 70))
                arcade.draw_rect_outline(
                    arcade.XYWH(cx, cy, TILE_PX - 1, TILE_PX - 1),
                    (80, 230, 110, 180), 1)
            elif pos in self.attackable_cells:
                arcade.draw_rect_filled(
                    arcade.XYWH(cx, cy, TILE_PX, TILE_PX), (200, 45, 45, 70))
                arcade.draw_rect_outline(
                    arcade.XYWH(cx, cy, TILE_PX - 1, TILE_PX - 1),
                    (230, 70, 70, 200), 1)
            elif pos == self.selected_cell:
                arcade.draw_rect_outline(
                    arcade.XYWH(cx, cy, TILE_PX - 1, TILE_PX - 1), HIGHLIGHT, 2)

        # --- Bordures de salles (procédural) ---
        for (col, row), cell in board.cells.items():
            if cell.terrain == TerrainType.WALL:
                continue
            cx, cy = cell_center(col, row)
            half = TILE_PX / 2
            for dc, dr, x1, y1, x2, y2 in [
                ( 0, -1, cx - half, cy + half, cx + half, cy + half),  # nord
                ( 0, +1, cx - half, cy - half, cx + half, cy - half),  # sud
                (-1,  0, cx - half, cy - half, cx - half, cy + half),  # ouest
                (+1,  0, cx + half, cy - half, cx + half, cy + half),  # est
            ]:
                neighbour = board.get(col + dc, row + dr)
                if neighbour is None or neighbour.terrain == TerrainType.WALL:
                    arcade.draw_line(x1, y1, x2, y2, WALL_BORDER_COL, 3)

        # --- PNJ Ymira ---
        if self.game.npc_position:
            nc, nr = self.game.npc_position
            ncx, ncy = cell_center(nc, nr)
            # Ligne d'escorte vers héros adjacent
            for hero in self.game.heroes.values():
                if hero.is_alive and self.game.board.distance(hero.position, self.game.npc_position) <= 1:
                    hcx, hcy = cell_center(*hero.position)
                    for i in range(1, 7):
                        t = i / 7
                        arcade.draw_circle_filled(
                            hcx + (ncx - hcx) * t, hcy + (ncy - hcy) * t,
                            2, (255, 200, 230, 160))
            # Cercle Ymira
            arcade.draw_circle_filled(ncx, ncy, TILE_PX // 2 - 3, YMIRA_COL)
            arcade.draw_circle_outline(ncx, ncy, TILE_PX // 2 - 3, (255, 255, 255, 200), 2)
            arcade.draw_text("Y", ncx, ncy, TEXT_DARK, font_size=13, bold=True,
                             anchor_x="center", anchor_y="center")

        # --- Ennemis ---
        for enemy in self.game.overlord.enemies.values():
            if not enemy.is_alive:
                continue
            ec, er = enemy.position
            ecx, ecy = cell_center(ec, er)
            tex = self.assets.get(enemy.template.sprite_key)
            if tex:
                arcade.draw_texture_rect(tex, arcade.XYWH(ecx, ecy, TILE_PX - 4, TILE_PX - 4))
            else:
                arcade.draw_circle_filled(ecx, ecy, TILE_PX // 2 - 5, (180, 50, 50, 230))
                arcade.draw_circle_outline(ecx, ecy, TILE_PX // 2 - 5, (220, 80, 80, 255), 2)
                arcade.draw_text(enemy.name[:2], ecx, ecy + 3, (255, 220, 200, 255),
                                 font_size=8, anchor_x="center", anchor_y="center")
            # Barre HP
            self._draw_hp_bar(ecx, ecy, TILE_PX - 6, enemy.hp, enemy.template.max_hp,
                              (200, 60, 60, 255))
            if enemy.status == EnemyStatus.STUNNED:
                arcade.draw_text("~", ecx - TILE_PX // 2 + 2, ecy + TILE_PX // 2 - 12,
                                 (200, 200, 255, 255), font_size=10)

        # --- Héros ---
        for hid, hero in self.game.heroes.items():
            if not hero.is_alive:
                continue
            hc, hr = hero.position
            hcx, hcy = cell_center(hc, hr)
            tex = self.assets.get(hero.sprite_key)
            if tex:
                arcade.draw_texture_rect(tex, arcade.XYWH(hcx, hcy, TILE_PX - 4, TILE_PX - 4))
            else:
                arcade.draw_circle_filled(hcx, hcy, TILE_PX // 2 - 5, (50, 190, 130, 230))
                arcade.draw_circle_outline(hcx, hcy, TILE_PX // 2 - 5,
                                           HIGHLIGHT if hid == self.selected_hero_id
                                           else (80, 220, 160, 255), 2)
                arcade.draw_text(hero.name[:2], hcx, hcy + 3, (255, 255, 200, 255),
                                 font_size=8, anchor_x="center", anchor_y="center")
            self._draw_hp_bar(hcx, hcy, TILE_PX - 6, hero.hp, hero.max_hp, HERO_COL)
            if hid == self.selected_hero_id:
                arcade.draw_rect_outline(
                    arcade.XYWH(hcx, hcy, TILE_PX - 1, TILE_PX - 1), HIGHLIGHT, 2)

    def _draw_hp_bar(self, cx: float, cy: float, bar_w: int,
                     hp: int, max_hp: int, color: tuple):
        bar_y = cy - TILE_PX // 2 + 3
        arcade.draw_rect_filled(arcade.XYWH(cx, bar_y, bar_w, 4), (30, 25, 20, 255))
        filled_w = max(0, int(bar_w * hp / max_hp)) if max_hp > 0 else 0
        if filled_w > 0:
            arcade.draw_rect_filled(
                arcade.LRBT(cx - bar_w / 2, cx - bar_w / 2 + filled_w,
                            bar_y - 2, bar_y + 2), color)

    # ------------------------------------------------------------------
    # Dessin — barre supérieure
    # ------------------------------------------------------------------
    def _draw_top_bar(self):
        bar_cy = SCREEN_H - TOP_BAR_H / 2
        arcade.draw_rect_filled(
            arcade.XYWH(SCREEN_W / 2, bar_cy, SCREEN_W, TOP_BAR_H), PANEL_BG)
        arcade.draw_line(0, SCREEN_H - TOP_BAR_H,
                         SCREEN_W, SCREEN_H - TOP_BAR_H, BORDER, 1)

        arcade.draw_text(f"CONAN — {self.game.scenario.name.upper()}",
                         LEFT_PANEL_W + 12, SCREEN_H - TOP_BAR_H + 27,
                         HIGHLIGHT, font_size=16, bold=True)

        phase_col = {
            Phase.HERO_ACTIVATION: ( 50, 180, 100, 255),
            Phase.OVERLORD_TURN:   (220,  60,  60, 255),
            Phase.SCORING:         (240, 180,  40, 255),
            Phase.END:             ( 60,  60, 220, 255),
        }.get(self.game.phase, TEXT)

        phase_name = {
            Phase.HERO_ACTIVATION: "PHASE HÉROS",
            Phase.OVERLORD_TURN:   "TOUR OVERLORD",
            Phase.SCORING:         "DÉCOMPTE",
            Phase.END:             "TERMINÉ",
        }.get(self.game.phase, "")

        turn_limit = self.game.scenario.turn_limit or "∞"
        arcade.draw_text(
            f"Tour {self.game.turn}/{turn_limit}  ▸  {phase_name}",
            LEFT_PANEL_W + 12, SCREEN_H - TOP_BAR_H + 9,
            phase_col, font_size=12)

        objs_done  = sum(1 for o in self.game.objectives if o.completed)
        objs_total = len(self.game.objectives)
        arcade.draw_text(f"Obj : {objs_done}/{objs_total}",
                         RIGHT_PANEL_X - 120, SCREEN_H - TOP_BAR_H + 18,
                         TEXT_DIM, font_size=11)

    # ------------------------------------------------------------------
    # Dessin — panneau gauche (fiche héros détaillée)
    # ------------------------------------------------------------------
    def _draw_left_panel(self):
        panel_h  = SCREEN_H - TOP_BAR_H - BOTTOM_BAR_H
        panel_cy = BOTTOM_BAR_H + panel_h / 2
        arcade.draw_rect_filled(
            arcade.XYWH(LEFT_PANEL_W / 2, panel_cy, LEFT_PANEL_W, panel_h), PANEL_BG)
        arcade.draw_line(LEFT_PANEL_W, BOTTOM_BAR_H,
                         LEFT_PANEL_W, SCREEN_H - TOP_BAR_H, BORDER, 1)
        arcade.draw_line(LEFT_PANEL_W + 3, BOTTOM_BAR_H,
                         LEFT_PANEL_W + 3, SCREEN_H - TOP_BAR_H, BORDER_BRIGHT, 1)

        y = SCREEN_H - TOP_BAR_H - 8
        arcade.draw_text("HÉROS", 8, y - 12, HIGHLIGHT, font_size=12, bold=True)
        y -= 24

        CARD_H = 168
        for hid, hero in self.game.heroes.items():
            is_sel = hid == self.selected_hero_id
            is_act = (hid == self.game.active_hero_id
                      and self.game.phase == Phase.HERO_ACTIVATION)
            card_cy = y - CARD_H / 2
            card_w  = LEFT_PANEL_W - 8

            bg = (42, 34, 24, 255) if is_sel else (30, 24, 16, 255)
            arcade.draw_rect_filled(arcade.XYWH(LEFT_PANEL_W / 2, card_cy, card_w, CARD_H), bg)
            bdr = HIGHLIGHT if is_act else (HERO_COL if is_sel else BORDER)
            arcade.draw_rect_outline(arcade.XYWH(LEFT_PANEL_W / 2, card_cy, card_w, CARD_H),
                                     bdr, 2 if (is_sel or is_act) else 1)

            # ------ Sprite + nom + status badge ------
            tex = self.assets.get(hero.sprite_key)
            if tex:
                arcade.draw_texture_rect(tex, arcade.XYWH(30, y - 30, 36, 36))
            else:
                arcade.draw_circle_filled(30, y - 30, 16, HERO_COL)
                arcade.draw_circle_outline(30, y - 30, 16, HERO_COL, 2)
                arcade.draw_text(hero.name[0], 30, y - 30, TEXT_DARK,
                                 font_size=11, bold=True, anchor_x="center", anchor_y="center")

            name_col = HIGHLIGHT if is_act else (HERO_COL if hero.is_alive else ENEMY_COL)
            arcade.draw_text(hero.name[:16], 54, y - 20, name_col, font_size=12, bold=True,
                             anchor_y="center")

            # Badge statut
            if not hero.is_alive:
                badge_c, badge_t = (160, 40, 40, 255), "MORT"
            elif is_act:
                badge_c, badge_t = (40, 160, 70, 255), "ACTIF"
            else:
                badge_c, badge_t = (80, 80, 90, 255), "ATTENTE"
            bx = LEFT_PANEL_W - 44
            arcade.draw_rect_filled(arcade.XYWH(bx, y - 20, 56, 14), badge_c)
            arcade.draw_text(badge_t, bx, y - 20, TEXT, font_size=8, bold=True,
                             anchor_x="center", anchor_y="center")

            # ------ Barre HP (sous le sprite) ------
            hy = y - 57
            hp_pct = hero.hp / hero.max_hp if hero.max_hp > 0 else 0
            bar_full_w = card_w - 54
            arcade.draw_text("♥", 8, hy - 4, (200, 60, 60, 255), font_size=10)
            arcade.draw_text(f"{hero.hp}/{hero.max_hp}", 20, hy - 4, TEXT, font_size=9)
            arcade.draw_rect_filled(
                arcade.XYWH(50 + bar_full_w / 2, hy, bar_full_w, 8), (40, 30, 25, 255))
            arcade.draw_rect_filled(
                arcade.LRBT(50, 50 + int(bar_full_w * hp_pct), hy - 4, hy + 4),
                (180, 55, 55, 255))
            arcade.draw_rect_outline(
                arcade.XYWH(50 + bar_full_w / 2, hy, bar_full_w, 8), BORDER, 1)

            # ------ Barre Endurance ------
            ey = y - 70
            end_pct = hero.endurance / hero.max_endurance if hero.max_endurance > 0 else 0
            arcade.draw_text("E", 8, ey - 4, (60, 180, 80, 255), font_size=10)
            arcade.draw_text(f"{hero.endurance}/{hero.max_endurance}",
                             20, ey - 4, TEXT, font_size=9)
            arcade.draw_rect_filled(
                arcade.XYWH(50 + bar_full_w / 2, ey, bar_full_w, 8), (40, 30, 25, 255))
            arcade.draw_rect_filled(
                arcade.LRBT(50, 50 + int(bar_full_w * end_pct), ey - 4, ey + 4),
                (50, 170, 75, 255))
            arcade.draw_rect_outline(
                arcade.XYWH(50 + bar_full_w / 2, ey, bar_full_w, 8), BORDER, 1)

            # ------ Légende + Rangées de gems ------
            arcade.draw_text("M=Mouvement   ⚔=Mêlée   ←=Tir",
                             10, y - 86, TEXT_DIM, font_size=7)
            gem_y = y - 97
            for gtype, gcolor in GEM_COLORS.items():
                row_data = hero.get_row(gtype)
                gx = 10
                arcade.draw_text(GEM_LABELS[gtype], gx, gem_y - 5, gcolor, font_size=9)
                gx += 14
                arcade.draw_text(f"{row_data.current}/{row_data.max_gems}",
                                 gx, gem_y - 5, TEXT_DIM, font_size=9)
                gx += 22
                for i in range(row_data.max_gems):
                    filled = i < row_data.current
                    c = gcolor if filled else (45, 40, 33, 255)
                    arcade.draw_circle_filled(gx + i * 12, gem_y, 4, c)
                    if filled:
                        arcade.draw_circle_outline(gx + i * 12, gem_y, 4,
                                                   (255, 255, 255, 60), 1)
                gem_y -= 15

            # ------ Équipements ------
            equip_y = y - 144
            equip_items = [f"{e.name[:14]}" for e in hero.equipment.values() if e]
            if equip_items:
                arcade.draw_text("Équip:", 8, equip_y - 4, TEXT_DIM, font_size=9, bold=True)
                for j, eq in enumerate(equip_items[:2]):
                    arcade.draw_text(eq, 62 + j * 98, equip_y - 4, TEXT, font_size=9)

            # ------ Compétences ------
            skills_y = y - 157
            skill_names = [s.name[:20] for s in hero.skills[:2]] if hasattr(hero, "skills") else []
            if skill_names:
                arcade.draw_text("Compét:", 8, skills_y - 4, TEXT_DIM, font_size=9, bold=True)
                arcade.draw_text(", ".join(skill_names), 64, skills_y - 4, TEXT, font_size=9)

            y -= CARD_H + 6

        # ------ Séparateur + infos Overlord ------
        arcade.draw_line(6, y, LEFT_PANEL_W - 6, y, BORDER, 1)
        y -= 14
        arcade.draw_text("OVERLORD", 8, y, ENEMY_COL, font_size=10, bold=True)
        y -= 15
        ov_alive = len(self.game.overlord.alive_enemies())
        arcade.draw_text(f"Ennemis actifs : {ov_alive}", 8, y, TEXT, font_size=10)
        y -= 13
        ov_gems  = self.game.overlord.available_gems
        arcade.draw_text("Gems : ", 8, y, TEXT_DIM, font_size=10)
        for i in range(min(ov_gems, 12)):
            arcade.draw_circle_filled(48 + i * 10, y + 5, 3, (200, 70, 70, 255))
        if ov_gems > 12:
            arcade.draw_text(f"+{ov_gems - 12}", 48 + 12 * 10, y, TEXT_DIM, font_size=9)
        y -= 13
        kills_col = ENEMY_COL if self.game.overlord.kill_count > 0 else TEXT_DIM
        arcade.draw_text(f"Héros tués : {self.game.overlord.kill_count}",
                         8, y, kills_col, font_size=10)

    # ------------------------------------------------------------------
    # Dessin — panneau droit (journal + objectifs)
    # ------------------------------------------------------------------
    def _draw_right_panel(self):
        panel_h  = SCREEN_H - TOP_BAR_H - BOTTOM_BAR_H
        panel_cy = BOTTOM_BAR_H + panel_h / 2
        arcade.draw_rect_filled(
            arcade.XYWH(RIGHT_PANEL_X + RIGHT_PANEL_W / 2, panel_cy,
                        RIGHT_PANEL_W, panel_h), PANEL_BG)
        arcade.draw_line(RIGHT_PANEL_X, BOTTOM_BAR_H,
                         RIGHT_PANEL_X, SCREEN_H - TOP_BAR_H, BORDER, 1)
        arcade.draw_line(RIGHT_PANEL_X - 3, BOTTOM_BAR_H,
                         RIGHT_PANEL_X - 3, SCREEN_H - TOP_BAR_H, BORDER_BRIGHT, 1)

        y = SCREEN_H - TOP_BAR_H - 8
        arcade.draw_text("OBJECTIFS", RIGHT_PANEL_X + 8, y - 12,
                         HIGHLIGHT, font_size=12, bold=True)
        y -= 26

        for obj_def in self.game.scenario.objectives:
            stat = next((o for o in self.game.objectives if o.id == obj_def["id"]), None)
            done = stat and stat.completed
            col  = EXIT_COL if done else (TEXT_DIM if not obj_def.get("required") else TEXT)
            icon = "✓" if done else ("▶" if obj_def.get("required") else "○")
            desc = obj_def["description"][:30]
            arcade.draw_text(f"{icon} {desc}", RIGHT_PANEL_X + 8, y - 4, col, font_size=10)
            y -= 15

        arcade.draw_line(RIGHT_PANEL_X + 5, y, RIGHT_PANEL_X + RIGHT_PANEL_W - 5, y,
                         BORDER, 1)
        y -= 6
        arcade.draw_text("JOURNAL", RIGHT_PANEL_X + 8, y - 12,
                         HIGHLIGHT, font_size=11, bold=True)
        y -= 22

        max_line_y = BOTTOM_BAR_H + 6
        for msg in reversed(self.messages):
            if y < max_line_y:
                break
            # Couleur selon contenu
            if "***" in msg or "VICTOIRE" in msg.upper() or "TRIOMPHE" in msg.upper():
                color = ENEMY_COL if "TRIOMPHE" in msg.upper() else HIGHLIGHT
            elif "[OBJECTIF]" in msg:
                color = EXIT_COL
            elif "[Overlord]" in msg or "Overlord" in msg:
                color = (220, 80, 80, 255)
            elif "[Événement]" in msg:
                color = (220, 160, 80, 255)
            else:
                color = TEXT_DIM

            for line in reversed(self._wrap_text(msg, 34)):
                if y < max_line_y:
                    break
                arcade.draw_text(line, RIGHT_PANEL_X + 8, y - 4, color, font_size=10)
                y -= 13

    # ------------------------------------------------------------------
    # Dessin — barre inférieure (2 zones)
    # ------------------------------------------------------------------
    def _draw_bottom_bar(self):
        arcade.draw_rect_filled(
            arcade.XYWH(SCREEN_W / 2, BOTTOM_BAR_H / 2, SCREEN_W, BOTTOM_BAR_H), PANEL_BG)
        arcade.draw_line(0, BOTTOM_BAR_H, SCREEN_W, BOTTOM_BAR_H, BORDER, 1)

        # Séparateur entre zone boutons (haute) et zone statut (basse)
        sep_y = BOTTOM_BAR_H - 40
        arcade.draw_line(LEFT_PANEL_W, sep_y, RIGHT_PANEL_X, sep_y, BORDER, 1)

        # Zone statut (basse) ----------------------------------------
        mode_labels = {
            "idle":   "Cliquez sur un héros pour le sélectionner",
            "move":   "MODE DÉPLACEMENT — cliquez une case verte",
            "attack": "ATTAQUE MÊLÉE — cliquez une cible rouge",
            "shoot":  "MODE TIR — cliquez une cible rouge",
        }
        ml_col = (80, 220, 120, 255) if self.mode == "move" else (
                  (220, 80, 80, 255) if self.mode in ("attack", "shoot") else TEXT_DIM)
        arcade.draw_text(mode_labels.get(self.mode, ""),
                         LEFT_PANEL_W + 10, sep_y - 14, ml_col, font_size=10)

        hero = self.game.heroes.get(self.selected_hero_id) if self.selected_hero_id else None
        if hero:
            arcade.draw_text(hero.full_status(),
                             LEFT_PANEL_W + 10, sep_y - 28, TEXT, font_size=10)

        # Indicateur tour Overlord
        if self.game.phase == Phase.OVERLORD_TURN:
            arcade.draw_text("L'Overlord se prépare…",
                             RIGHT_PANEL_X - 200, sep_y - 14,
                             (220, 80, 80, 255), font_size=10)

        # Zone boutons (haute) ----------------------------------------
        for btn in self.buttons:
            btn.draw()

    # ------------------------------------------------------------------
    # Écran de fin
    # ------------------------------------------------------------------
    def _draw_end_overlay(self):
        arcade.draw_rect_filled(
            arcade.XYWH(SCREEN_W / 2, SCREEN_H / 2, SCREEN_W, SCREEN_H), (0, 0, 0, 180))
        cx, cy = SCREEN_W / 2, SCREEN_H / 2
        result = self.game.result
        col    = HERO_COL if result == GameResult.HEROES_WIN else ENEMY_COL
        arcade.draw_text(result.value, cx, cy + 44, col,
                         font_size=40, bold=True,
                         anchor_x="center", anchor_y="center")
        arcade.draw_text(f"Scénario : {self.game.scenario.name}",
                         cx, cy, HIGHLIGHT, font_size=20, bold=True,
                         anchor_x="center", anchor_y="center")
        arcade.draw_text(f"Tours joués : {self.game.turn} / {self.game.scenario.turn_limit or '∞'}",
                         cx, cy - 32, TEXT, font_size=14,
                         anchor_x="center", anchor_y="center")
        arcade.draw_text("Appuyez sur Échap pour quitter",
                         cx, cy - 58, TEXT_DIM, font_size=12,
                         anchor_x="center", anchor_y="center")

    # ------------------------------------------------------------------
    # Utilitaires
    # ------------------------------------------------------------------
    @staticmethod
    def _wrap_text(text: str, max_chars: int = 34) -> list[str]:
        """Retourne une liste de lignes de longueur ≤ max_chars."""
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = (current + " " + word).strip()
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word[:max_chars]
        if current:
            lines.append(current)
        return lines if lines else [""]
