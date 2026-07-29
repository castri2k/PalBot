"""Regenerate data/pals.json and data/breeding_overrides.json.

Source: the MIT-licensed blaynem/paldex project vendors an extracted,
structured dump of Palworld's game data (pal stats, work suitability,
combi/breeding rank, partner/passive/active skills, item drops, unique
breeding combinations, localized names/descriptions). This script
downloads that dump and normalizes it into the flatter shape PalBot
actually uses, so the bot itself has no runtime dependency on any
external service.

Source: https://github.com/blaynem/paldex (MIT License)

Usage:
    python scripts/build_data.py
    python scripts/build_data.py --pals /path/to/pals.json --breeds /path/to/unique_breeds.json
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/blaynem/paldex/main/data-provider/baked-data/en"
DEFAULT_PALS_URL = f"{BASE_URL}/pals.json"
DEFAULT_BREEDS_URL = f"{BASE_URL}/unique_breeds.json"
DEFAULT_ITEMS_URL = f"{BASE_URL}/item_details.json"

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"

# Raw work_suitability key -> PalBot key (matches in-game category names).
WORK_SUITABILITY_FIELDS = {
    "emit_flame": "kindling",
    "watering": "watering",
    "seeding": "planting",
    "generate_electricity": "generating_electricity",
    "handcraft": "handiwork",
    "collection": "gathering",
    "deforest": "lumbering",
    "mining": "mining",
    "oil_extraction": "oil_extraction",
    "product_medicine": "medicine_production",
    "cool": "cooling",
    "transport": "transporting",
    "monster_farm": "farming",
}

PAL_INDEX_RE = re.compile(r"^(-?\d+)([A-Za-z]*)$")


def load_json(source: str) -> list | dict:
    if source.startswith("http://") or source.startswith("https://"):
        print(f"Downloading {source} ...")
        with urllib.request.urlopen(source) as resp:
            return json.load(resp)
    with open(source, encoding="utf-8") as f:
        return json.load(f)


def is_canonical(p: dict) -> bool:
    """The one real Paldeck-listed, catchable form of a pal (excludes cut
    content, and internal boss/arena variants which reuse the same species
    but aren't a separate pal a player can own)."""
    if not p["is_pal"] or not p["is_available_ingame"]:
        return False
    return not p["pal_index"].startswith("-")


def build(raw_pals: list[dict], raw_breeds: list[dict], item_names: dict[str, str]) -> tuple[list[dict], list[dict]]:
    canonical = [p for p in raw_pals if is_canonical(p)]
    id_set = {p["pal_dev_name"] for p in canonical}

    pals: list[dict] = []
    for p in canonical:
        match = PAL_INDEX_RE.match(p["pal_index"])
        zukan_index, zukan_suffix = int(match.group(1)), match.group(2)

        work_suitability = {
            key: p["work_suitability"][field]
            for field, key in WORK_SUITABILITY_FIELDS.items()
            if p["work_suitability"].get(field, 0)
        }

        active_skills = [
            {
                "name": s["name"],
                "description": s["description"].replace("\r\n", " ").strip(),
                "category": s["category"],
                "element_type": s["element_type"],
                "power": s["power"],
                "cooldown": s["cool_down_time"],
                "level_learned": s["level_learned"],
            }
            for s in p["active_skills"]
        ]
        active_skills.sort(key=lambda s: s["level_learned"])

        item_drops = [
            {
                "item_name": item_names.get(d["item_name"], d["item_name"]),
                "min": d["min_drop"],
                "max": d["max_drop"],
                "drop_rate": d["drop_rate"],
            }
            for d in p["item_drops"]
        ]

        pals.append(
            {
                "id": p["pal_dev_name"],
                "name": p["pal_name"],
                "zukan_index": zukan_index,
                "zukan_suffix": zukan_suffix,
                "types": p["elements"],
                "rarity": p["rarity"],
                "size": p["stats"]["size"],
                "price": p["price"],
                "combi_rank": p["combi_rank"],
                "male_probability": p["male_probability"],
                "is_boss": bool(p["is_boss"]),
                "is_nocturnal": bool(p["nocturnal"]),
                "stats": {
                    "hp": p["stats"]["hp"],
                    "melee_attack": p["stats"]["melee_attack"],
                    "shot_attack": p["stats"]["shot_attack"],
                    "defense": p["stats"]["defense"],
                    "support": p["stats"]["support"],
                },
                "work_suitability": work_suitability,
                "description": p["pal_description"].replace("\r\n", " ").strip(),
                "partner_skill": {
                    "title": p["partner_skill_title"],
                    "description": p["partner_skill_description"].replace("\r\n", " ").strip(),
                },
                "passive_skills": p["passive_skills"],
                "active_skills": active_skills,
                "item_drops": item_drops,
            }
        )

    pals.sort(key=lambda x: (x["zukan_index"], x["zukan_suffix"]))

    overrides: list[dict] = []
    for combo in raw_breeds:
        a, b, child = combo["parent1_dev_name"], combo["parent2_dev_name"], combo["child_dev_name"]
        if a not in id_set or b not in id_set or child not in id_set:
            continue  # cut-content placeholder combos (self-breed entries for unreleased pals)
        overrides.append({"parent_a": a, "parent_b": b, "child": child})

    return pals, overrides


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pals", default=DEFAULT_PALS_URL, help="Path or URL to paldex's pals.json")
    parser.add_argument("--breeds", default=DEFAULT_BREEDS_URL, help="Path or URL to paldex's unique_breeds.json")
    parser.add_argument("--items", default=DEFAULT_ITEMS_URL, help="Path or URL to paldex's item_details.json")
    args = parser.parse_args()

    raw_pals = load_json(args.pals)
    raw_breeds = load_json(args.breeds)
    raw_items: dict[str, dict] = load_json(args.items)
    item_names = {dev_name: details["item_name"] for dev_name, details in raw_items.items()}
    pals, overrides = build(raw_pals, raw_breeds, item_names)

    DATA_DIR.mkdir(exist_ok=True)
    (DATA_DIR / "pals.json").write_text(json.dumps(pals, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "breeding_overrides.json").write_text(
        json.dumps(overrides, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Wrote {len(pals)} pals to data/pals.json")
    print(f"Wrote {len(overrides)} unique breeding combinations to data/breeding_overrides.json")


if __name__ == "__main__":
    main()
