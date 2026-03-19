"""
tools/arcade_asset_manager.py
Gestionnaire d'assets pour Arcade 3.x.
Charge des arcade.Texture depuis les PNG générés (Pillow) ou extraits de PDFs.
"""
from __future__ import annotations
from pathlib import Path
from typing import Optional
import arcade

from .pdf_extractor import (
    EXTRACTED_DIR, load_manifest, generate_placeholder_sprites, check_dependencies
)

TILE_SIZE = 48


class ArcadeAssetManager:
    """
    Cache de arcade.Texture indexées par clé string.
    `init()` doit être appelé APRÈS la création de la fenêtre Arcade
    (contexte OpenGL requis pour arcade.load_texture).
    """

    def __init__(self, extracted_dir: str | Path = EXTRACTED_DIR):
        self._dir = Path(extracted_dir)
        self._cache: dict[str, Optional[arcade.Texture]] = {}
        self._manifest: dict[str, str] = {}

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------
    def init(self):
        self._manifest = load_manifest()
        if not self._manifest or not self._dir.exists() or not any(self._dir.iterdir()):
            print("[Assets] Génération des placeholders Pillow…")
            deps = check_dependencies()
            if "Pillow" not in str(deps):
                self._manifest = generate_placeholder_sprites(self._dir)
                print(f"[Assets] {len(self._manifest)} sprites générés.")
        else:
            print(f"[Assets] {len(self._manifest)} sprites depuis {self._dir}")

    # ------------------------------------------------------------------
    # Accès
    # ------------------------------------------------------------------
    def get(self, key: str) -> Optional[arcade.Texture]:
        if key not in self._cache:
            self._cache[key] = self._load(key)
        return self._cache[key]

    def _load(self, key: str) -> Optional[arcade.Texture]:
        path_str = self._manifest.get(key)
        if not path_str:
            for ext in (".png", ".jpg"):
                c = self._dir / f"{key}{ext}"
                if c.exists():
                    path_str = str(c)
                    break
        if path_str and Path(path_str).exists():
            try:
                return arcade.load_texture(path_str)
            except Exception as e:
                print(f"[Assets] Impossible de charger '{key}': {e}")
        return None

    # ------------------------------------------------------------------
    # Dessin avec fallback
    # ------------------------------------------------------------------
    def draw(self, key: str, center_x: float, center_y: float, size: int = TILE_SIZE):
        """
        Dessine la texture centrée en (center_x, center_y).
        Si absent, dessine un carré coloré étiqueté.
        """
        tex = self.get(key)
        if tex:
            arcade.draw_texture_rect(
                tex,
                arcade.XYWH(center_x, center_y, size, size),
            )
        else:
            self._fallback(key, center_x, center_y, size)

    def _fallback(self, key: str, cx: float, cy: float, size: int):
        palette = {
            "tile_":   (80, 70, 55, 220), "hero_":  (200, 160, 60, 230),
            "enemy_":  (180, 50, 50, 230), "gem_":   (80, 180, 100, 230),
            "die_":    (160, 120, 60, 230), "marker_":(100, 160, 200, 230),
        }
        color: tuple = (90, 80, 65, 210)
        for prefix, c in palette.items():
            if key.startswith(prefix):
                color = c
                break
        arcade.draw_rect_filled(arcade.XYWH(cx, cy, size - 2, size - 2), color)
        arcade.draw_text(
            key.split("_")[-1][:5], cx, cy, (220, 210, 190),
            font_size=max(7, size // 9),
            anchor_x="center", anchor_y="center",
        )


# Singleton partagé
_mgr: Optional[ArcadeAssetManager] = None


def get_arcade_assets(extracted_dir: str | Path = EXTRACTED_DIR) -> ArcadeAssetManager:
    global _mgr
    if _mgr is None:
        _mgr = ArcadeAssetManager(extracted_dir)
    return _mgr
