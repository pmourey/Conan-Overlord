"""
Synchronise les données publiques du Conan Companion vers une structure Godot locale.

Exemples:
    python tools/companion_sync.py --lang fr --download-images
    python tools/companion_sync.py --lang fr --only maps heroes tiles
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

import requests

BASE_URL = "https://companion.the-overlord.com/Conan/"
DATASETS = [
    "skills",
    "spells",
    "equipments",
    "expansions",
    "maps",
    "models",
    "tiles",
    "tokens",
    "heroes",
    "rules",
]

OUTPUT_ROOT = Path("godot")
DATA_ROOT = OUTPUT_ROOT / "data" / "companion"
ASSET_ROOT = OUTPUT_ROOT / "assets" / "companion"


def fetch_json(path: str) -> dict:
    url = BASE_URL + path
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.json()


def fetch_binary(path: str) -> bytes:
    url = BASE_URL + path
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return r.content


def write_json(target: Path, payload: dict) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def collect_paths(value, out: set[str]) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if k.lower().endswith("image") or k.lower().endswith("file") or k.lower().endswith("thumbnail") or k.lower() == "board":
                if isinstance(v, str) and v.startswith("data/"):
                    out.add(v)
            collect_paths(v, out)
    elif isinstance(value, list):
        for item in value:
            collect_paths(item, out)


def sync_datasets(datasets: Iterable[str], lang: str) -> dict[str, dict]:
    fetched: dict[str, dict] = {}
    for name in datasets:
        payload = fetch_json(f"data/{name}.json")
        write_json(DATA_ROOT / f"{name}.json", payload)
        fetched[name] = payload

        lang_path = f"data/{name}/lang/{name}.{lang}.json"
        try:
            lang_payload = fetch_json(lang_path)
            write_json(DATA_ROOT / f"{name}/lang/{name}.{lang}.json", lang_payload)
        except requests.HTTPError:
            pass
    return fetched


def sync_assets(fetched: dict[str, dict]) -> tuple[int, int]:
    paths: set[str] = set()
    for payload in fetched.values():
        collect_paths(payload, paths)

    ok = 0
    fail = 0
    for rel_path in sorted(paths):
        target = ASSET_ROOT / rel_path
        if target.exists():
            ok += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            target.write_bytes(fetch_binary(rel_path))
            ok += 1
        except requests.RequestException:
            fail += 1
    return ok, fail


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Sync Conan Companion data for Godot")
    p.add_argument("--lang", default="fr", help="Langue à récupérer (fr, en, it)")
    p.add_argument("--only", nargs="*", default=DATASETS, help="Sous-ensemble de datasets")
    p.add_argument("--download-images", action="store_true", help="Télécharge les images référencées")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    invalid = [d for d in args.only if d not in DATASETS]
    if invalid:
        raise SystemExit(f"Datasets invalides: {invalid}")

    print(f"[sync] datasets: {', '.join(args.only)}")
    fetched = sync_datasets(args.only, args.lang)
    print(f"[sync] JSON écrits dans: {DATA_ROOT}")

    if args.download_images:
        ok, fail = sync_assets(fetched)
        print(f"[sync] images disponibles: {ok} | échecs: {fail}")
        print(f"[sync] assets dans: {ASSET_ROOT}")


if __name__ == "__main__":
    main()
