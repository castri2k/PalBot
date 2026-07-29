"""Regenerate data/pals.json and data/breeding_overrides.json.

Source: beliarance/palworld-kb (https://github.com/beliarance/palworld-kb),
a community knowledge base scraped from paldb.cc and palworld.wiki.gg and
kept up to date for the Palworld **1.0** release (July 10, 2026). No
LICENSE file is published for that repo; this script only vendors the
underlying game facts (stats, ranks, drop/skill tables) for a
non-commercial fan tool, the same norm most Palworld companion apps and
wikis operate under. See README.md's Data source section for details.

Usage:
    python scripts/build_data.py
    python scripts/build_data.py --index /path/to/index.json --breeding /path/to/breeding.json --skills /path/to/active_skills.json
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/beliarance/palworld-kb/main/data"
DEFAULT_INDEX_URL = f"{BASE_URL}/index.json"
DEFAULT_BREEDING_URL = f"{BASE_URL}/breeding.json"
DEFAULT_SKILLS_URL = f"{BASE_URL}/active_skills.json"

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"

NUMBER_RE = re.compile(r"^(\d+)([A-Za-z]*)$")

WORK_LABELS = {
    "Handiwork": "handiwork",
    "Watering": "watering",
    "Planting": "planting",
    "Generating_Electricity": "generating_electricity",
    "Gathering": "gathering",
    "Lumbering": "lumbering",
    "Mining": "mining",
    "Kindling": "kindling",
    "Medicine": "medicine_production",
    "Cooling": "cooling",
    "Transporting": "transporting",
    "Farming": "farming",
}


def load_json(source: str) -> dict:
    if source.startswith("http://") or source.startswith("https://"):
        print(f"Downloading {source} ...")
        with urllib.request.urlopen(source) as resp:
            return json.load(resp)
    with open(source, encoding="utf-8") as f:
        return json.load(f)


def build(index: dict, breeding: dict, skills_data: dict) -> tuple[list[dict], list[dict]]:
    skill_catalog = {s["name"]: s for s in skills_data["skills"]}
    learnsets = skills_data["learnsets"]

    canonical = {name: p for name, p in index["pals"].items() if NUMBER_RE.match(p["number"])}

    pals: list[dict] = []
    for name, p in canonical.items():
        match = NUMBER_RE.match(p["number"])
        zukan_index, zukan_suffix = int(match.group(1)), match.group(2)

        work_suitability = {
            WORK_LABELS.get(key, key.lower()): level for key, level in (p.get("work") or {}).items()
        }

        active_skills = [
            {
                "name": entry["skill"],
                "level_learned": entry["level"],
                **{
                    k: skill_catalog[entry["skill"]][k]
                    for k in ("element", "power", "cooldown_seconds", "description")
                    if entry["skill"] in skill_catalog
                },
            }
            for entry in learnsets.get(name, [])
        ]
        active_skills.sort(key=lambda s: s["level_learned"])

        pals.append(
            {
                "id": name,
                "name": name,
                "zukan_index": zukan_index,
                "zukan_suffix": zukan_suffix,
                "types": p["elements"],
                "rarity": p["rarity"],
                "size": p["size"],
                "combi_rank": p["combi_rank"],
                "nocturnal": bool(p["nocturnal"]),
                "stats": {"hp": p["hp"], "attack": p["atk"], "defense": p["def"]},
                "work_suitability": work_suitability,
                "partner_skill": {"title": p["partner_skill"], "description": p["partner_effect"]},
                "active_skills": active_skills,
                "drops": p.get("drops") or [],
                "ranch_produce": p.get("ranch_produce") or [],
                "regions": p.get("regions") or [],
                "alpha": p.get("alpha") or [],
                "eggs": p.get("eggs") or [],
                "get_via": p.get("get_via") or [],
            }
        )

    pals.sort(key=lambda x: (x["zukan_index"], x["zukan_suffix"]))

    id_set = {p["id"] for p in pals}
    overrides: list[dict] = []
    for combo in breeding["special_combos"]:
        a, b, child = combo["parent_a"], combo["parent_b"], combo["child"]
        if a not in id_set or b not in id_set or child not in id_set:
            continue
        overrides.append({"parent_a": a, "parent_b": b, "child": child})

    return pals, overrides


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", default=DEFAULT_INDEX_URL, help="Path or URL to palworld-kb's index.json")
    parser.add_argument("--breeding", default=DEFAULT_BREEDING_URL, help="Path or URL to palworld-kb's breeding.json")
    parser.add_argument("--skills", default=DEFAULT_SKILLS_URL, help="Path or URL to palworld-kb's active_skills.json")
    args = parser.parse_args()

    index = load_json(args.index)
    breeding = load_json(args.breeding)
    skills_data = load_json(args.skills)

    pals, overrides = build(index, breeding, skills_data)

    DATA_DIR.mkdir(exist_ok=True)
    (DATA_DIR / "pals.json").write_text(json.dumps(pals, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "breeding_overrides.json").write_text(
        json.dumps(overrides, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Wrote {len(pals)} pals to data/pals.json")
    print(f"Wrote {len(overrides)} special breeding combinations to data/breeding_overrides.json")


if __name__ == "__main__":
    main()
