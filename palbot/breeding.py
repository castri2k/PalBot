"""Palworld breeding engine (1.0 mechanics).

Formula: a child's target rank is floor((parentA_rank + parentB_rank + 1) / 2);
the resulting pal is whichever pal in the breedable pool has the Combi Rank
closest to that target, ties broken toward the HIGHER Combi Rank (verified
in-game example: Turtacle 2410 + Aegidron 30 -> target 1220, tied between
Quivern 1210 and Nitemary 1230, real result is Nitemary). Some pre-1.0
guides claim ties instead go to the lower Paldeck index -- that appears to
be outdated, but isn't independently re-verified here either, so treat
exact ties as the least certain part of this engine.

A fixed set of "special breeding combinations" override this for specific
parent pairs (e.g. Relaxaurus + Sparkit -> Relaxaurus Lux, or a pal that's
only obtainable by pairing two of itself) and take priority over the
formula. Source: data/breeding_overrides.json (see scripts/build_data.py).
"""

from __future__ import annotations

from palbot import data


def _tie_break_key(pal: dict) -> int:
    return pal["combi_rank"]


def compute_child_id(pal_a_id: str, pal_b_id: str) -> str:
    override = data.override_child_for_pair(pal_a_id, pal_b_id)
    if override:
        return override

    rank_a = data.PALS_BY_ID[pal_a_id]["combi_rank"]
    rank_b = data.PALS_BY_ID[pal_b_id]["combi_rank"]
    target = (rank_a + rank_b + 1) // 2

    best_distance = min(abs(p["combi_rank"] - target) for p in data.BREEDABLE_POOL)
    closest = [p for p in data.BREEDABLE_POOL if abs(p["combi_rank"] - target) == best_distance]
    return max(closest, key=_tie_break_key)["id"]


def compute_child(pal_a_id: str, pal_b_id: str) -> dict:
    return data.PALS_BY_ID[compute_child_id(pal_a_id, pal_b_id)]


def _parent_cost(pal: dict) -> int:
    """Rough "how much work is it to get one of these" score. Lower is easier."""
    cost = data.RARITY_ORDER.get(pal["rarity"], 2) * 10
    if not pal["regions"] and not pal["get_via"]:
        # Can't be caught anywhere in the world, so it has to be bred or hatched
        # first -- a whole extra step before this pair is even usable.
        cost += 15
    return cost


def pair_difficulty_key(pair: tuple[dict, dict]) -> tuple:
    """Sort key ranking parent pairs from easiest to hardest to actually assemble."""
    pal_a, pal_b = pair
    cost = _parent_cost(pal_a) + _parent_cost(pal_b)
    if pal_a["id"] == pal_b["id"]:
        # Only one species to track down, and any two of them will do.
        cost -= 5
    # Higher combi rank means more common/lower-tier, so prefer it as a tiebreak.
    return (cost, -(pal_a["combi_rank"] + pal_b["combi_rank"]), pal_a["name"], pal_b["name"])


def find_pairs_for_target(target_id: str) -> list[tuple[dict, dict]]:
    """All parent pairs that produce the given target pal, easiest parents first.

    Long lists are the norm here (some pals have >1000 valid pairs), so the
    ordering matters more than the completeness -- page 1 should be the page
    you actually want.
    """
    pairs = data.pairs_that_produce(target_id)
    resolved = [(data.PALS_BY_ID[a], data.PALS_BY_ID[b]) for a, b in pairs]
    return sorted(resolved, key=pair_difficulty_key)
