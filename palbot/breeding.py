"""Palworld breeding engine.

Formula (matches the game / PalworldDataTools' PalworldApi reference
implementation): a child's rank is the mean of its parents' Combi Ranks;
the resulting pal is whichever pal in the breedable pool has the Combi
Rank closest to that mean, ties broken by lowest Paldeck (zukan) index.
A fixed set of "unique breeding combinations" override this for specific
parent pairs (e.g. Relaxaurus + Sparkit -> Relaxaurus Lux) and take
priority over the formula.
"""

from __future__ import annotations

from palbot import data


def _tie_break_key(pal: dict) -> tuple[int, str]:
    return (pal["zukan_index"], pal["zukan_suffix"])


def compute_child_id(pal_a_id: str, pal_b_id: str) -> str:
    override = data.override_child_for_pair(pal_a_id, pal_b_id)
    if override:
        return override

    rank_a = data.PALS_BY_ID[pal_a_id]["combi_rank"]
    rank_b = data.PALS_BY_ID[pal_b_id]["combi_rank"]
    mean = (rank_a + rank_b) / 2.0

    best_distance = min(abs(p["combi_rank"] - mean) for p in data.BREEDABLE_POOL)
    closest = [p for p in data.BREEDABLE_POOL if abs(p["combi_rank"] - mean) == best_distance]
    return min(closest, key=_tie_break_key)["id"]


def compute_child(pal_a_id: str, pal_b_id: str) -> dict:
    return data.PALS_BY_ID[compute_child_id(pal_a_id, pal_b_id)]


def find_pairs_for_target(target_id: str) -> list[tuple[dict, dict]]:
    """All parent pairs that produce the given target pal, as (pal_a, pal_b) dicts."""
    pairs = data.pairs_that_produce(target_id)
    return [(data.PALS_BY_ID[a], data.PALS_BY_ID[b]) for a, b in pairs]
