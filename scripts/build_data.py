"""Regenerate data/pals.json and data/breeding_overrides.json.

Source: the MIT-licensed PalworldDataTools/PalworldApi project vendors an
extracted, structured dump of Palworld's game data (pal stats, breeding
ranks, unique breeding combinations, localized names/descriptions). This
script downloads that dump and normalizes it into the smaller, flatter
shape PalBot actually uses, so the bot itself has no runtime dependency on
any external service.

Source: https://github.com/PalworldDataTools/PalworldApi (MIT License,
Copyright (c) 2024 Ismail Bennani)

Usage:
    python scripts/build_data.py
    python scripts/build_data.py --input /path/to/steam-XXXXX.json
"""

from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

DEFAULT_SOURCE_URL = (
    "https://raw.githubusercontent.com/PalworldDataTools/PalworldApi/main/"
    "PalworldApi/Resources/PalworldData/steam-13390747.json"
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"

# Raw field name -> PalBot work suitability key (matches in-game category names).
WORK_SUITABILITY_FIELDS = {
    "EmitFlame": "kindling",
    "Watering": "watering",
    "Seeding": "planting",
    "GenerateElectricity": "generating_electricity",
    "Handcraft": "handiwork",
    "Collection": "gathering",
    "Deforest": "lumbering",
    "Mining": "mining",
    "OilExtraction": "oil_extraction",
    "ProduceMedicine": "medicine_production",
    "Cool": "cooling",
    "Transport": "transporting",
    "MonsterFarm": "farming",
}


def load_source(input_path: str | None) -> dict:
    if input_path:
        with open(input_path, encoding="utf-8") as f:
            return json.load(f)

    print(f"Downloading source data from {DEFAULT_SOURCE_URL} ...")
    with urllib.request.urlopen(DEFAULT_SOURCE_URL) as resp:
        return json.load(resp)


def build(raw: dict) -> tuple[list[dict], list[dict], list[str]]:
    names = raw["LocalizationFiles"]["en"]["Namespaces"]["DT_PalNameText"]["Fields"]
    short_desc = raw["LocalizationFiles"]["en"]["Namespaces"]["DT_PalShortDescriptionText"]["Fields"]
    long_desc = raw["LocalizationFiles"]["en"]["Namespaces"]["DT_PalLongDescriptionText"]["Fields"]

    def display_name(tribe_id: str) -> str | None:
        return names.get(f"PAL_NAME_{tribe_id}")

    pals: list[dict] = []
    warnings: list[str] = []

    for tribe in raw["Tribes"]:
        tribe_id = tribe["Name"]
        # A tribe can contain multiple internal variants (e.g. a "GYM_" arena
        # form and a "BOSS_"/alpha form) alongside the normal catchable form.
        # The catchable form is the only one with a real Paldeck entry.
        candidates = [p for p in tribe["Pals"] if p["ZukanIndex"] >= 0]
        if len(candidates) != 1:
            continue  # unused/cut-content tribes (no real Paldeck entry)

        p = candidates[0]
        name = display_name(tribe_id)
        if not name:
            warnings.append(f"no display name for tribe '{tribe_id}', skipping")
            continue

        types = [p["ElementType1"]]
        if p["ElementType2"] != "None":
            types.append(p["ElementType2"])

        work_suitability = {
            key: p[field] for field, key in WORK_SUITABILITY_FIELDS.items() if p.get(field, 0)
        }

        pals.append(
            {
                "id": tribe_id,
                "name": name,
                "zukan_index": p["ZukanIndex"],
                "zukan_suffix": p["ZukanIndexSuffix"],
                "types": types,
                "rarity": p["Rarity"],
                "size": p["Size"],
                "price": p["Price"],
                "combi_rank": p["CombiRank"],
                "male_probability": p["MaleProbability"],
                "is_boss": bool(p["IsBoss"]),
                "is_tower_boss": bool(p["IsTowerBoss"]),
                "is_nocturnal": bool(p["IsNocturnal"]),
                "stats": {
                    "melee_attack": p["MeleeAttack"],
                    "shot_attack": p["ShotAttack"],
                    "defense": p["Defense"],
                    "support": p["Support"],
                },
                "work_suitability": work_suitability,
                "short_description": short_desc.get(f"PAL_SHORT_DESC_{tribe_id}", ""),
                "long_description": long_desc.get(f"PAL_LONG_DESC_{tribe_id}", ""),
            }
        )

    pals.sort(key=lambda x: (x["zukan_index"], x["zukan_suffix"]))

    id_set = {p["id"] for p in pals}
    overrides: list[dict] = []
    for combo in raw["UniqueBreedingCombinations"]:
        a, b, child = combo["ParentTribeA"], combo["ParentTribeB"], combo["ChildCharacterId"]
        if a not in id_set or b not in id_set or child not in id_set:
            warnings.append(f"skipping unique combo {a}+{b}={child}: missing pal id(s)")
            continue
        overrides.append({"parent_a": a, "parent_b": b, "child": child})

    return pals, overrides, warnings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", help="Path to a local steam-XXXXX.json source file")
    args = parser.parse_args()

    raw = load_source(args.input)
    pals, overrides, warnings = build(raw)

    DATA_DIR.mkdir(exist_ok=True)
    (DATA_DIR / "pals.json").write_text(json.dumps(pals, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "breeding_overrides.json").write_text(
        json.dumps(overrides, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Wrote {len(pals)} pals to data/pals.json")
    print(f"Wrote {len(overrides)} unique breeding combinations to data/breeding_overrides.json")
    if warnings:
        print(f"\n{len(warnings)} warning(s):")
        for w in warnings:
            print(f"  - {w}")


if __name__ == "__main__":
    main()
