"""
tools/pdf_extractor.py
Télécharge et extrait les ressources graphiques communautaires (fan-made)
depuis the-overlord.com en fichiers PNG utilisables comme sprites Pygame.

Usage CLI :
    python -m tools.pdf_extractor --list
    python -m tools.pdf_extractor --download all
    python -m tools.pdf_extractor --download tokens
    python -m tools.pdf_extractor --extract assets/raw/fichier.pdf --out assets/extracted/
"""

import os
import sys
import argparse
import hashlib
import json
import time
from pathlib import Path

# Imports optionnels — on lève une erreur claire si manquants
try:
    import fitz                     # pymupdf
except ImportError:
    fitz = None

try:
    import requests
except ImportError:
    requests = None

try:
    from PIL import Image
except ImportError:
    Image = None


# -----------------------------------------------------------------------
# Catalogue des ressources communautaires librement partagées
# Sources : the-overlord.com/index.php?/files/category/4-ressources/
# Ces fichiers sont des créations de fans, partagées librement pour usage
# personnel — NON des assets officiels Monolith Board Games.
# -----------------------------------------------------------------------
COMMUNITY_RESOURCES = {
    # --- Jetons et pions (PNG directs) ---
    "tokens_hp": {
        "name": "Pions Points de Vie",
        "author": "Arthadan",
        "url": "https://the-overlord.com/index.php?/files/file/180-pion-points-de-vie/",
        "format": "png",
        "category": "tokens",
        "description": "Jetons de suivi des points de vie, format PNG",
    },
    # --- Polices officielles du jeu ---
    "fonts_conan": {
        "name": "Polices Conan (Crom, Minion Grotesk)",
        "author": "SentMa",
        "url": "https://the-overlord.com/index.php?/files/file/120-polices-decriture-conan/",
        "format": "zip",
        "category": "fonts",
        "description": "Polices typographiques utilisées dans le jeu officiel",
    },
    # --- Tuiles de plateau ---
    "tiles_nord": {
        "name": "Tuiles Nord",
        "author": "Communauté",
        "url": "https://the-overlord.com/index.php?/files/category/4-ressources/",
        "format": "pdf",
        "category": "tiles",
        "description": "Tuiles thème nordique 300 dpi",
    },
    "tiles_cite_maudite": {
        "name": "Tuiles Cité Maudite",
        "author": "Communauté",
        "url": "https://the-overlord.com/index.php?/files/category/4-ressources/",
        "format": "pdf",
        "category": "tiles",
        "description": "Tuiles de la Cité Maudite 300 dpi",
    },
    # --- Cartes de héros ---
    "hero_zenobia": {
        "name": "Fiche Héros Zenobia (Corinthia)",
        "author": "Communauté",
        "url": "https://the-overlord.com/index.php?/files/category/4-ressources/",
        "format": "pdf",
        "category": "heroes",
        "description": "Fiche de héros Zenobia version Corinthia",
    },
    # --- Aids / Aides de jeu ---
    "dice_stats": {
        "name": "Statistiques des dés",
        "author": "Communauté",
        "url": "https://the-overlord.com/index.php?/files/category/4-ressources/",
        "format": "pdf",
        "category": "aids",
        "description": "Pourcentages de réussite des lancers de dés",
    },
}

CATEGORIES = ["tokens", "fonts", "tiles", "heroes", "aids", "all"]

# Répertoires de sortie
ASSETS_ROOT   = Path("assets")
RAW_DIR       = ASSETS_ROOT / "raw"
EXTRACTED_DIR = ASSETS_ROOT / "extracted"
MANIFEST_FILE = ASSETS_ROOT / "manifest.json"

# Résolution d'extraction (300 dpi = qualité impression)
EXTRACT_DPI = 150   # 150 pour sprites normaux, 300 pour haute qualité


# -----------------------------------------------------------------------
# Extraction PDF → PNG
# -----------------------------------------------------------------------

def check_dependencies() -> list[str]:
    """Retourne la liste des dépendances manquantes."""
    missing = []
    if fitz is None:
        missing.append("pymupdf (pip install pymupdf)")
    if requests is None:
        missing.append("requests (pip install requests)")
    if Image is None:
        missing.append("Pillow (pip install Pillow)")
    return missing


def extract_pdf_to_png(
    pdf_path: str | Path,
    output_dir: str | Path,
    dpi: int = EXTRACT_DPI,
    prefix: str = "",
) -> list[Path]:
    """
    Extrait toutes les pages d'un PDF en fichiers PNG.
    Retourne la liste des fichiers créés.
    """
    if fitz is None:
        raise ImportError("pymupdf requis : pip install pymupdf")

    pdf_path   = Path(pdf_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    doc = fitz.open(str(pdf_path))
    created: list[Path] = []
    mat = fitz.Matrix(dpi / 72, dpi / 72)   # facteur de zoom

    stem = prefix or pdf_path.stem
    for page_num, page in enumerate(doc):
        pix      = page.get_pixmap(matrix=mat, alpha=False)
        out_path = output_dir / f"{stem}_page{page_num:02d}.png"
        pix.save(str(out_path))
        created.append(out_path)
        print(f"  Extrait : {out_path.name} ({pix.width}×{pix.height}px)")

    doc.close()
    return created


def crop_sprite_grid(
    image_path: str | Path,
    output_dir: str | Path,
    cols: int,
    rows: int,
    prefix: str = "sprite",
    padding: int = 4,
) -> list[Path]:
    """
    Découpe une image en grille de sprites régulière.
    Utile pour les planches de jetons.
    """
    if Image is None:
        raise ImportError("Pillow requis : pip install Pillow")

    img = Image.open(str(image_path))
    img_w, img_h = img.size
    cell_w = (img_w - padding * (cols + 1)) // cols
    cell_h = (img_h - padding * (rows + 1)) // rows

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    for row in range(rows):
        for col in range(cols):
            x = padding + col * (cell_w + padding)
            y = padding + row * (cell_h + padding)
            sprite    = img.crop((x, y, x + cell_w, y + cell_h))
            out_path  = output_dir / f"{prefix}_r{row:02d}_c{col:02d}.png"
            sprite.save(str(out_path))
            created.append(out_path)

    print(f"  {len(created)} sprites extraits de {Path(image_path).name}")
    return created


# -----------------------------------------------------------------------
# Génération de sprites vectoriels (fallback sans PDF)
# -----------------------------------------------------------------------

def generate_placeholder_sprites(output_dir: str | Path = EXTRACTED_DIR):
    """
    Génère des assets PNG basiques (formes géométriques colorées) comme
    placeholders quand les PDFs ne sont pas disponibles.
    Utilise uniquement Pillow — aucun téléchargement requis.
    """
    if Image is None:
        print("Pillow requis pour générer les placeholders.")
        return

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    from PIL import ImageDraw, ImageFont

    def make_tile(color: tuple, label: str, size: int = 64) -> Image.Image:
        """Tuile avec grille de joints de pierres."""
        img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, size - 1, size - 1], fill=color)
        # Lignes de joints (nuance plus sombre)
        jc = (max(0, color[0] - 20), max(0, color[1] - 20), max(0, color[2] - 20), 100)
        step = size // 4
        for i in range(1, 4):
            draw.line([(i * step, 0), (i * step, size)], fill=jc, width=1)
            draw.line([(0, i * step), (size, i * step)], fill=jc, width=1)
        # Bordure extérieure
        draw.rectangle([1, 1, size - 2, size - 2], outline=(50, 40, 30, 220), width=2)
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 12)
        except Exception:
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((size - tw) // 2, (size - th) // 2), label, fill=(240, 230, 210, 230), font=font)
        return img

    def make_circle(color: tuple, label: str, size: int = 40) -> Image.Image:
        """Cercle simple coloré avec label."""
        img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse([2, 2, size - 3, size - 3], fill=color, outline=(50, 40, 30), width=2)
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 10)
        except Exception:
            font = ImageFont.load_default()
        if label:
            bbox = draw.textbbox((0, 0), label, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text(((size - tw) // 2, (size - th) // 2), label, fill=(240, 230, 210), font=font)
        return img

    def make_hero(color: tuple, label: str, size: int = 50) -> Image.Image:
        """Double anneau héros : anneau extérieur sombre, cercle intérieur coloré, grande initiale."""
        img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        dark = (max(0, color[0] - 40), max(0, color[1] - 40), max(0, color[2] - 40), 255)
        draw.ellipse([1, 1, size - 2, size - 2], fill=dark, outline=(50, 40, 30), width=2)
        pad = size // 6
        draw.ellipse([pad, pad, size - pad, size - pad], fill=color + (255,),
                     outline=(255, 255, 255, 80), width=1)
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size // 2)
        except Exception:
            font = ImageFont.load_default()
        initial = label[0].upper() if label else "?"
        bbox = draw.textbbox((0, 0), initial, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((size - tw) // 2, (size - th) // 2 - 1), initial,
                  fill=(240, 230, 180, 255), font=font)
        return img

    def make_enemy(color: tuple, label: str, size: int = 50) -> Image.Image:
        """Losange/diamant ennemi : forme agressive avec label tronqué."""
        img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        cx, cy, r = size // 2, size // 2, size // 2 - 3
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        draw.polygon(pts, fill=color + (255,), outline=(200, 60, 60, 220))
        # Contour intérieur léger
        ri = r - 3
        inner = [(cx, cy - ri), (cx + ri, cy), (cx, cy + ri), (cx - ri, cy)]
        draw.polygon(inner, outline=(255, 180, 180, 60))
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 10)
        except Exception:
            font = ImageFont.load_default()
        short = label[:3]
        bbox  = draw.textbbox((0, 0), short, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((size - tw) // 2, (size - th) // 2), short,
                  fill=(255, 220, 200, 255), font=font)
        return img

    # Tuiles de terrain
    tiles = {
        "tile_floor":    ((100, 90, 70),   "Sol"),
        "tile_wall":     ((50,  44, 38),   "Mur"),
        "tile_door":     ((130, 90, 40),   "Porte"),
        "tile_water":    ((50,  80, 130),  "Eau"),
        "tile_stairs":   ((80,  70, 55),   "Escl."),
        "tile_treasure": ((180, 160, 40),  "Trés."),
        "tile_altar":    ((110, 40, 40),   "Autel"),
        "tile_trap":     ((160, 60, 40),   "Piège"),
    }
    for name, (color, label) in tiles.items():
        img = make_tile(color, label)
        img.save(str(output_dir / f"{name}.png"))

    # Personnages (héros)
    heroes = {
        "hero_conan":     ((210, 160, 60),  "Conan"),
        "hero_ymira":     ((200, 140, 180), "Ymira"),
        "hero_hadrathus": ((100, 160, 200), "Hadra."),
        "hero_shevatas":  ((80,  160, 100), "Shev."),
    }
    for name, (color, label) in heroes.items():
        img = make_hero(color, label, size=50)
        img.save(str(output_dir / f"{name}.png"))

    # Ennemis
    enemies = {
        "enemy_guard":       ((180, 60,  60),  "Garde"),
        "enemy_archer":      ((160, 80,  40),  "Archer"),
        "enemy_soldier":     ((140, 50,  50),  "Soldat"),
        "enemy_brute":       ((120, 40,  40),  "Brute"),
        "enemy_sorcerer":    ((100, 60, 180),  "Sorci."),
        "enemy_boss":        ((180, 30,  30),  "Boss"),
    }
    for name, (color, label) in enemies.items():
        img = make_enemy(color, label, size=50)
        img.save(str(output_dir / f"{name}.png"))

    # Jetons d'action / gems (avec symboles distinctifs)
    gem_symbols = {
        "gem_movement": ((80,  200, 100), "M"),
        "gem_melee":    ((220,  80,  80), "⚔"),
        "gem_ranged":   ((80,  140, 220), "←"),
        "gem_armor":    ((200, 180,  60), "+"),
        "gem_spell":    ((180,  80, 220), "✦"),
        "gem_used":     ((60,   55,  50), "○"),
    }
    for name, (color, sym) in gem_symbols.items():
        img = make_circle(color, sym, size=24)
        img.save(str(output_dir / f"{name}.png"))

    # Dés
    dice_faces = {
        # Dés d'attaque (orange)
        "die_attack_blank":   ((200, 120, 40), "—"),
        "die_attack_hit":     ((200,  80, 40), "⚔"),
        "die_attack_fury":    ((220,  40, 40), "⚔⚔"),
        "die_attack_push":    ((180, 120, 40), "↑"),
        "die_attack_shield":  ((180, 160, 40), "🛡"),
        # Dés de défense (noir)
        "die_def_blank":      ((60,   55, 50), "—"),
        "die_def_shield":     ((70,   70, 80), "🛡"),
        "die_def_armor":      ((80,   90, 80), "🛡🛡"),
        # Dés renforcés (jaune)
        "die_yellow_hit":     ((240, 200, 40), "⚔"),
        "die_yellow_fury":    ((255, 160, 20), "⚔⚔"),
    }
    for name, (color, label) in dice_faces.items():
        img = make_tile(color, label, size=48)
        img.save(str(output_dir / f"{name}.png"))

    # Marqueurs d'état
    markers = {
        "marker_activation": ((240, 200, 80), "Act."),
        "marker_stunned":    ((120, 120, 160), "Ébloui"),
        "marker_objective":  ((240, 180, 40), "Obj."),
        "marker_conan":      ((200, 160, 60), "★"),
    }
    for name, (color, label) in markers.items():
        img = make_circle(color, label, size=32)
        img.save(str(output_dir / f"{name}.png"))

    # UI éléments
    ui_elements = {
        "bg_hero_board":  ((30, 25, 20), ""),
        "bg_overlord":    ((20, 15, 12), ""),
        "icon_heart":     ((200, 50, 50), "♥"),
        "icon_endurance": ((50, 180, 100), "E"),
        "icon_move":      ((80, 200, 100), "M"),
        "icon_melee":     ((220, 80, 80), "⚔"),
        "icon_ranged":    ((80, 140, 220), "🏹"),
        "icon_armor":     ((200, 180, 60), "🛡"),
    }
    for name, (color, label) in ui_elements.items():
        size = 48 if "bg_" not in name else 24
        if "bg_" in name:
            img = Image.new("RGBA", (200, 100), color + (200,))
        else:
            img = make_circle(color, label, size=32)
        img.save(str(output_dir / f"{name}.png"))

    total = len(tiles) + len(heroes) + len(enemies) + len(gem_symbols) + len(dice_faces) + len(markers) + len(ui_elements)
    print(f"[OK] {total} sprites placeholders générés dans {output_dir}/")

    # Écriture du manifest
    manifest = {name: str(output_dir / f"{name}.png") for name in
                list(tiles) + list(heroes) + list(enemies) +
                list(gem_symbols) + list(dice_faces) + list(markers) + list(ui_elements)}
    _save_manifest(manifest)
    return manifest


def _save_manifest(manifest: dict):
    ASSETS_ROOT.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_FILE, "w") as f:
        json.dump(manifest, f, indent=2)


def load_manifest() -> dict:
    if MANIFEST_FILE.exists():
        with open(MANIFEST_FILE) as f:
            return json.load(f)
    return {}


# -----------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Conan Overlord — Gestionnaire d'assets")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("list", help="Lister les ressources disponibles")
    sub.add_parser("check", help="Vérifier les dépendances")

    gen = sub.add_parser("generate", help="Générer les sprites placeholders (sans téléchargement)")
    gen.add_argument("--out", default=str(EXTRACTED_DIR), help="Répertoire de sortie")

    ext = sub.add_parser("extract", help="Extraire un PDF en PNG")
    ext.add_argument("pdf", help="Chemin vers le fichier PDF")
    ext.add_argument("--out", default=str(EXTRACTED_DIR), help="Répertoire de sortie")
    ext.add_argument("--dpi", type=int, default=EXTRACT_DPI)
    ext.add_argument("--prefix", default="")

    crop = sub.add_parser("crop", help="Découper une planche de sprites")
    crop.add_argument("image", help="Image source")
    crop.add_argument("--cols", type=int, required=True)
    crop.add_argument("--rows", type=int, required=True)
    crop.add_argument("--out", default=str(EXTRACTED_DIR))
    crop.add_argument("--prefix", default="sprite")

    args = parser.parse_args()

    if args.cmd == "list":
        print("\nRessources communautaires disponibles (fan-made, the-overlord.com):\n")
        for key, res in COMMUNITY_RESOURCES.items():
            print(f"  [{res['category']:8s}] {key}")
            print(f"             {res['name']} — par {res['author']}")
            print(f"             {res['description']}")
            print()

    elif args.cmd == "check":
        missing = check_dependencies()
        if missing:
            print("Dépendances manquantes :")
            for m in missing:
                print(f"  pip install {m.split('(')[0].strip()}")
        else:
            print("Toutes les dépendances sont présentes.")

    elif args.cmd == "generate":
        print(f"Génération des sprites placeholders dans {args.out}...")
        generate_placeholder_sprites(args.out)

    elif args.cmd == "extract":
        missing = check_dependencies()
        if missing:
            print("Dépendances manquantes:", ", ".join(missing))
            sys.exit(1)
        created = extract_pdf_to_png(args.pdf, args.out, args.dpi, args.prefix)
        print(f"{len(created)} fichiers créés.")

    elif args.cmd == "crop":
        missing = check_dependencies()
        if "Pillow" in str(missing):
            print("Pillow requis.")
            sys.exit(1)
        created = crop_sprite_grid(args.image, args.out, args.cols, args.rows, args.prefix)
        print(f"{len(created)} sprites créés.")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
