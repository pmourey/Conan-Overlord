"""
tools/asset_manager.py
Chargement, cache et accès centralisé aux sprites Pygame.
Génère automatiquement les placeholders si les assets PDF ne sont pas extraits.
"""
from __future__ import annotations
import pygame
from pathlib import Path
from typing import Optional

from .pdf_extractor import (
    EXTRACTED_DIR, load_manifest, generate_placeholder_sprites, check_dependencies
)

# Taille standard d'une case de plateau en pixels
TILE_SIZE = 64


class AssetManager:
    """
    Singleton-like gestionnaire de sprites.
    Usage :
        assets = AssetManager()
        assets.init()                         # après pygame.init()
        tile = assets.get("tile_floor")       # pygame.Surface
        scaled = assets.get("hero_conan", 50) # redimensionné à 50×50
    """

    def __init__(self, extracted_dir: str | Path = EXTRACTED_DIR):
        self._dir    = Path(extracted_dir)
        self._cache: dict[str, dict[int, pygame.Surface]] = {}
        self._manifest: dict[str, str] = {}
        self._ready  = False

    def init(self):
        """À appeler après pygame.init(). Charge le manifest ou génère les placeholders."""
        self._manifest = load_manifest()

        # Si aucun asset disponible, générer les placeholders
        if not self._manifest or not self._dir.exists() or not any(self._dir.iterdir()):
            print("[Assets] Aucun asset extrait trouvé — génération des placeholders...")
            deps = check_dependencies()
            if "Pillow" in str(deps):
                print("[Assets] Pillow manquant, assets texturels désactivés.")
            else:
                self._manifest = generate_placeholder_sprites(self._dir)
                print(f"[Assets] {len(self._manifest)} sprites disponibles.")
        else:
            print(f"[Assets] {len(self._manifest)} sprites chargés depuis {self._dir}")

        self._ready = True

    def get(self, key: str, size: Optional[int] = None) -> pygame.Surface:
        """
        Retourne la surface Pygame pour la clé donnée.
        Si size est fourni, redimensionne à size×size.
        Si la clé est introuvable, retourne un carré de remplacement coloré.
        """
        target_size = size or TILE_SIZE
        if key not in self._cache:
            self._cache[key] = {}

        if target_size not in self._cache[key]:
            surf = self._load(key)
            if surf and (surf.get_width() != target_size or surf.get_height() != target_size):
                surf = pygame.transform.smoothscale(surf, (target_size, target_size))
            self._cache[key][target_size] = surf or self._fallback(key, target_size)

        return self._cache[key][target_size]

    def get_rect_sprite(self, key: str, w: int, h: int) -> pygame.Surface:
        """Retourne un sprite redimensionné à w×h (non carré)."""
        cache_key = f"{w}x{h}"
        if key not in self._cache:
            self._cache[key] = {}
        if cache_key not in self._cache[key]:
            surf = self._load(key)
            if surf:
                surf = pygame.transform.smoothscale(surf, (w, h))
            self._cache[key][cache_key] = surf or self._fallback(key, w, h)
        return self._cache[key][cache_key]

    def _load(self, key: str) -> Optional[pygame.Surface]:
        """Charge depuis le fichier. Retourne None si introuvable."""
        path_str = self._manifest.get(key)
        if not path_str:
            # Essai direct dans le répertoire
            candidates = [
                self._dir / f"{key}.png",
                self._dir / f"{key}.jpg",
            ]
            for c in candidates:
                if c.exists():
                    path_str = str(c)
                    break

        if path_str and Path(path_str).exists():
            try:
                surf = pygame.image.load(path_str).convert_alpha()
                return surf
            except pygame.error as e:
                print(f"[Assets] Erreur chargement {key}: {e}")
        return None

    def _fallback(self, key: str, w: int, h: Optional[int] = None) -> pygame.Surface:
        """Surface de remplacement colorée avec le nom de la clé."""
        h = h or w
        surf = pygame.Surface((w, h), pygame.SRCALPHA)

        # Couleur selon la catégorie déduite du nom
        color_map = {
            "tile_":   (80,  70, 55,  200),
            "hero_":   (200, 160, 60, 220),
            "enemy_":  (180, 50,  50, 220),
            "gem_":    (80,  180, 100, 220),
            "die_":    (160, 120, 60, 220),
            "marker_": (100, 160, 200, 220),
            "icon_":   (150, 130, 100, 200),
            "bg_":     (30,  25,  20, 180),
        }
        color = (100, 90, 80, 200)
        for prefix, c in color_map.items():
            if key.startswith(prefix):
                color = c
                break

        surf.fill(color)
        try:
            font = pygame.font.SysFont("Arial", max(8, min(11, w // 6)))
            label = key.replace("_", " ")[-8:]
            txt   = font.render(label, True, (230, 220, 200))
            surf.blit(txt, ((w - txt.get_width()) // 2, (h - txt.get_height()) // 2))
        except Exception:
            pass
        return surf

    def preload(self, keys: list[str], size: int = TILE_SIZE):
        """Précharge une liste de clés en cache."""
        for key in keys:
            self.get(key, size)
        print(f"[Assets] {len(keys)} sprites préchargés (taille {size}px)")


# Instance globale partagée
_manager: Optional[AssetManager] = None


def get_asset_manager(extracted_dir: str | Path = EXTRACTED_DIR) -> AssetManager:
    global _manager
    if _manager is None:
        _manager = AssetManager(extracted_dir)
    return _manager
