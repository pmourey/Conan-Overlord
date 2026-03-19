"""
main.py — Conan The Overlord
Point d'entrée : sélection des héros/difficulté et lancement du jeu.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import arcade
from engine.game import GameState, GameResult
from ui.renderer import ConanWindow, SCREEN_W, SCREEN_H

SCENARIOS_DIR = Path("scenarios")

HEROES_INFO = [
    ("conan",     "Conan",     (220, 160,  50, 255),  "14 PV | Mêlée expert"),
    ("shevatas",  "Shevatas",  ( 80, 200, 120, 255), "10 PV | Rapide, tir"),
    ("hadrathus", "Hadrathus", (100, 160, 220, 255), " 9 PV | Guérisseur"),
]

DIFFICULTIES = [
    ("easy",   "Facile",    "60% gems Overlord"),
    ("normal", "Normal",    "80% gems, optimal"),
    ("hard",   "Difficile", "100% gems, tactique"),
]


class SelectionWindow(arcade.Window):
    """Écran de sélection des héros et de la difficulté (Arcade)."""

    def __init__(self):
        super().__init__(SCREEN_W, SCREEN_H, "Conan — Sélection")
        self.chosen_heroes: list[str] = ["conan"]
        self.chosen_diff:   str = "normal"
        self.confirmed:     bool = False
        self._mx: float = 0.0
        self._my: float = 0.0

        CARD_W, CARD_H = 220, 200
        GAP = 30
        total_w      = len(HEROES_INFO) * (CARD_W + GAP) - GAP
        hero_start_x = (SCREEN_W - total_w) // 2
        hero_base_y  = SCREEN_H - 340   # Arcade Y-up

        self._hero_rects: list[tuple] = []
        for i in range(len(HEROES_INFO)):
            cx = hero_start_x + i * (CARD_W + GAP) + CARD_W // 2
            cy = hero_base_y + CARD_H // 2
            self._hero_rects.append((cx, cy, CARD_W, CARD_H))

        DIFF_W, DIFF_H = 200, 50
        diff_base_y  = hero_base_y - CARD_H - 50 + DIFF_H // 2
        diff_start_x = (SCREEN_W - len(DIFFICULTIES) * (DIFF_W + GAP) + GAP) // 2
        self._diff_rects: list[tuple] = []
        for i in range(len(DIFFICULTIES)):
            cx = diff_start_x + i * (DIFF_W + GAP) + DIFF_W // 2
            self._diff_rects.append((cx, diff_base_y, DIFF_W, DIFF_H))

        launch_y = diff_base_y - DIFF_H - 30
        self._launch_rect = (SCREEN_W // 2, launch_y, 200, 45)

    # ------------------------------------------------------------------
    def on_draw(self):
        self.clear((18, 14, 10))

        # En-tête
        arcade.draw_rect_filled(
            arcade.XYWH(SCREEN_W / 2, SCREEN_H - 50, SCREEN_W, 100),
            (28, 22, 16, 255))
        arcade.draw_text("CONAN — THE OVERLORD",
                         SCREEN_W / 2, SCREEN_H - 35,
                         (240, 200, 60, 255), font_size=28, bold=True,
                         anchor_x="center", anchor_y="center")
        arcade.draw_text("Scénario : La Délivrance d'Ymira",
                         SCREEN_W / 2, SCREEN_H - 65,
                         (130, 115, 90, 255), font_size=14,
                         anchor_x="center", anchor_y="center")

        # Titre héros
        hero_label_y = self._hero_rects[0][1] + self._hero_rects[0][3] / 2 + 25
        arcade.draw_text("Choisissez vos Héros (1 ou 2)",
                         SCREEN_W / 2, hero_label_y,
                         (230, 218, 195, 255), font_size=16, bold=True,
                         anchor_x="center")

        # Cartes héros
        for i, (hid, hname, hcolor, hdesc) in enumerate(HEROES_INFO):
            cx, cy, cw, ch = self._hero_rects[i]
            is_sel = hid in self.chosen_heroes
            is_hov = self._in_rect(self._mx, self._my, cx, cy, cw, ch)

            bg = (50, 40, 30, 255) if is_hov else (32, 26, 18, 255)
            arcade.draw_rect_filled(arcade.XYWH(cx, cy, cw, ch), bg)
            border_col = (240, 200, 60, 255) if is_sel else (hcolor if is_hov else (70, 58, 42, 255))
            arcade.draw_rect_outline(arcade.XYWH(cx, cy, cw, ch), border_col,
                                     3 if is_sel else (2 if is_hov else 1))

            portrait_y = cy + ch / 2 - 55
            arcade.draw_circle_filled(cx, portrait_y, 40, hcolor)
            arcade.draw_text(hname[0], cx, portrait_y, (20, 15, 10, 255),
                             font_size=22, bold=True,
                             anchor_x="center", anchor_y="center")
            arcade.draw_text(hname, cx, portrait_y - 48, hcolor, font_size=15, bold=True,
                             anchor_x="center", anchor_y="center")
            for j, line in enumerate(hdesc.split("|")):
                arcade.draw_text(line.strip(), cx, cy - 20 - j * 16,
                                 (130, 115, 90, 255), font_size=11,
                                 anchor_x="center", anchor_y="center")
            if is_sel:
                arcade.draw_text("✓ Sélectionné", cx, cy - ch / 2 + 14,
                                 (240, 200, 60, 255), font_size=12,
                                 anchor_x="center", anchor_y="center")

        # Titre difficulté
        diff_label_y = self._diff_rects[0][1] + self._diff_rects[0][3] / 2 + 22
        arcade.draw_text("Difficulté",
                         SCREEN_W / 2, diff_label_y,
                         (230, 218, 195, 255), font_size=16, bold=True,
                         anchor_x="center")

        # Cartes difficulté
        for i, (did, dname, ddesc) in enumerate(DIFFICULTIES):
            cx, cy, cw, ch = self._diff_rects[i]
            is_sel = did == self.chosen_diff
            is_hov = self._in_rect(self._mx, self._my, cx, cy, cw, ch)
            dc = ((160, 40, 40, 255) if did == "hard"
                  else ((60, 160, 80, 255) if did == "easy"
                        else (80, 120, 180, 255)))
            bg = (45, 36, 26, 255) if is_sel else (30, 24, 18, 255)
            arcade.draw_rect_filled(arcade.XYWH(cx, cy, cw, ch), bg)
            arcade.draw_rect_outline(arcade.XYWH(cx, cy, cw, ch),
                                     dc if (is_sel or is_hov) else (70, 58, 42, 255),
                                     2 if is_sel else 1)
            arcade.draw_text(dname, cx, cy + 8, dc, font_size=13, bold=True,
                             anchor_x="center", anchor_y="center")
            arcade.draw_text(ddesc[:22], cx, cy - 10,
                             (130, 115, 90, 255), font_size=10,
                             anchor_x="center", anchor_y="center")

        # Bouton Lancer
        lcx, lcy, lw, lh = self._launch_rect
        can_start = bool(self.chosen_heroes)
        lc = (80, 130, 60, 255) if can_start else (40, 40, 35, 255)
        arcade.draw_rect_filled(arcade.XYWH(lcx, lcy, lw, lh), lc)
        arcade.draw_rect_outline(arcade.XYWH(lcx, lcy, lw, lh), (70, 58, 42, 255), 1)
        arcade.draw_text("LANCER LA PARTIE", lcx, lcy,
                         (230, 218, 195, 255) if can_start else (130, 115, 90, 255),
                         font_size=15, bold=True,
                         anchor_x="center", anchor_y="center")

        arcade.draw_text(
            "Clic gauche = sélectionner  |  Clic droit = désélectionner  |  Échap = quitter",
            SCREEN_W / 2, 12, (130, 115, 90, 255), font_size=10, anchor_x="center")

    # ------------------------------------------------------------------
    def on_mouse_motion(self, x: float, y: float, dx: float, dy: float):
        self._mx, self._my = x, y

    def on_mouse_press(self, x: float, y: float, button: int, modifiers: int):
        if button == arcade.MOUSE_BUTTON_LEFT:
            for i, (hid, *_) in enumerate(HEROES_INFO):
                cx, cy, cw, ch = self._hero_rects[i]
                if self._in_rect(x, y, cx, cy, cw, ch):
                    if hid in self.chosen_heroes:
                        self.chosen_heroes.remove(hid)
                    elif len(self.chosen_heroes) < 2:
                        self.chosen_heroes.append(hid)
                    return
            for i, (did, *_) in enumerate(DIFFICULTIES):
                cx, cy, cw, ch = self._diff_rects[i]
                if self._in_rect(x, y, cx, cy, cw, ch):
                    self.chosen_diff = did
                    return
            lcx, lcy, lw, lh = self._launch_rect
            if self._in_rect(x, y, lcx, lcy, lw, lh) and self.chosen_heroes:
                self.confirmed = True
                self.close()

        elif button == arcade.MOUSE_BUTTON_RIGHT:
            for i, (hid, *_) in enumerate(HEROES_INFO):
                cx, cy, cw, ch = self._hero_rects[i]
                if self._in_rect(x, y, cx, cy, cw, ch):
                    if hid in self.chosen_heroes:
                        self.chosen_heroes.remove(hid)
                    return

    def on_key_press(self, key: int, modifiers: int):
        if key == arcade.key.ESCAPE:
            arcade.exit()

    @staticmethod
    def _in_rect(mx: float, my: float,
                 cx: float, cy: float, cw: float, ch: float) -> bool:
        return abs(mx - cx) <= cw / 2 and abs(my - cy) <= ch / 2


# -----------------------------------------------------------------------
# Point d'entrée
# -----------------------------------------------------------------------
def main():
    print("=== Conan The Overlord — Mode Solo/Coopératif ===")
    print("Génération des sprites...")

    from tools.pdf_extractor import generate_placeholder_sprites, check_dependencies
    deps = check_dependencies()
    if "Pillow" in str(deps):
        print("  Pillow manquant — installation recommandée : pip install Pillow")
    else:
        generate_placeholder_sprites()

    # Écran de sélection
    sel_win = SelectionWindow()
    arcade.run()

    if not sel_win.confirmed:
        sys.exit(0)

    chosen_heroes = sel_win.chosen_heroes
    difficulty    = sel_win.chosen_diff
    print(f"Héros : {chosen_heroes}  |  Difficulté : {difficulty}")

    # Chargement du scénario
    scenario_path = SCENARIOS_DIR / "ymiras_rescue.json"
    if not scenario_path.exists():
        print(f"Erreur : scénario introuvable en {scenario_path}")
        sys.exit(1)

    game = GameState.from_scenario_file(
        path=str(scenario_path),
        hero_ids=chosen_heroes,
        difficulty=difficulty,
        hero_mode="solo" if len(chosen_heroes) == 1 else "coop",
    )

    # Lancement du jeu
    window = ConanWindow(game)
    window.setup()
    arcade.run()

    print(f"\nRésultat : {game.result.value}")
    print(f"Tours joués : {game.turn}")


if __name__ == "__main__":
    main()
