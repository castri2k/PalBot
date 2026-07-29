"""Loads and indexes the vendored Palworld dataset (see scripts/build_data.py)."""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path
from typing import Optional

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

with open(DATA_DIR / "pals.json", encoding="utf-8") as f:
    _PALS: list[dict] = json.load(f)

with open(DATA_DIR / "breeding_overrides.json", encoding="utf-8") as f:
    _OVERRIDES: list[dict] = json.load(f)

PALS_BY_ID: dict[str, dict] = {p["id"]: p for p in _PALS}

# Pals that can only be produced by a specific override pair, never by the
# combi-rank formula, mirroring the source game/API's exclusion rule.
OVERRIDE_CHILD_IDS: set[str] = {o["child"] for o in _OVERRIDES}

# Unordered pair -> child id, for O(1) override lookup during breeding.
_OVERRIDE_BY_PAIR: dict[frozenset[str], str] = {
    frozenset((o["parent_a"], o["parent_b"])): o["child"] for o in _OVERRIDES
}

# The pool of pals that can result from the ordinary combi-rank formula.
BREEDABLE_POOL: list[dict] = [p for p in _PALS if p["id"] not in OVERRIDE_CHILD_IDS]

ALL_PAL_IDS: list[str] = [p["id"] for p in _PALS]


def all_pals() -> list[dict]:
    return _PALS


def get_pal(pal_id: str) -> Optional[dict]:
    return PALS_BY_ID.get(pal_id)


def override_child_for_pair(pal_a_id: str, pal_b_id: str) -> Optional[str]:
    return _OVERRIDE_BY_PAIR.get(frozenset((pal_a_id, pal_b_id)))


def search_pals(query: str, limit: Optional[int] = None) -> list[dict]:
    """Case-insensitive search by name: exact match, then prefix, then substring."""
    q = query.strip().lower()
    if not q:
        results = list(_PALS)
    else:
        exact, prefix, substring = [], [], []
        for p in _PALS:
            name = p["name"].lower()
            if name == q:
                exact.append(p)
            elif name.startswith(q):
                prefix.append(p)
            elif q in name:
                substring.append(p)
        results = exact + prefix + substring

    return results[:limit] if limit else results


def _all_breeding_pairs() -> dict[str, list[tuple[str, str]]]:
    """Precompute target_id -> list of (parent_a_id, parent_b_id) for every possible pairing.

    Any pal can be a *parent* (including one whose own result is fixed by an
    override); compute_child_id() already checks overrides before falling
    back to the combi-rank formula, so running every pairing through it
    naturally folds override results in without double-counting.
    """
    from palbot.breeding import compute_child_id

    pairs_by_target: dict[str, list[tuple[str, str]]] = {}
    for a_id, b_id in combinations(ALL_PAL_IDS, 2):
        child_id = compute_child_id(a_id, b_id)
        pairs_by_target.setdefault(child_id, []).append((a_id, b_id))
    # Self-breeding (a pal bred with itself) is also valid in-game.
    for a_id in ALL_PAL_IDS:
        child_id = compute_child_id(a_id, a_id)
        pairs_by_target.setdefault(child_id, []).append((a_id, a_id))
    return pairs_by_target


_PAIRS_BY_TARGET: Optional[dict[str, list[tuple[str, str]]]] = None


def pairs_that_produce(target_id: str) -> list[tuple[str, str]]:
    """All parent pairs that produce target_id (formula-based and/or override-based)."""
    global _PAIRS_BY_TARGET
    if _PAIRS_BY_TARGET is None:
        _PAIRS_BY_TARGET = _all_breeding_pairs()

    return _PAIRS_BY_TARGET.get(target_id, [])


def warm_breeding_cache() -> None:
    """Precompute the full pairing table up front so the first /breed lookup isn't slow."""
    pairs_that_produce(ALL_PAL_IDS[0])
