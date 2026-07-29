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


def find_pairs_for_target(target_id: str) -> list[tuple[dict, dict]]:
    """All parent pairs that produce the given target pal, as (pal_a, pal_b) dicts."""
    pairs = data.pairs_that_produce(target_id)
    return [(data.PALS_BY_ID[a], data.PALS_BY_ID[b]) for a, b in pairs]
