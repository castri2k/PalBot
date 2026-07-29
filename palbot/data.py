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

# Ascending scarcity. Used to rank breeding pairs by how hard the parents are to
# come by, and to sort egg hatch lists best-first.
RARITY_ORDER: dict[str, int] = {"Common": 0, "Rare": 1, "Epic": 2, "Legendary": 3}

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

# Every work suitability key that at least one pal actually has, ordered by how
# many pals have it. Drives the /work command's choice list, so it stays correct
# if a game update adds or drops a work type.
WORK_KEYS: list[str] = sorted(
    {key for p in _PALS for key in p["work_suitability"]},
    key=lambda key: -sum(1 for p in _PALS if key in p["work_suitability"]),
)

# Derived rather than hardcoded: 1.0 pushed the ceiling past the familiar Lv4/5
# (Anubis mines at Lv6), and a future update could move it again.
MAX_WORK_LEVEL: int = max(level for p in _PALS for level in p["work_suitability"].values())

# Egg type -> pals that hatch from it, best (rarest) first.
_PALS_BY_EGG: dict[str, list[dict]] = {}
for _pal in _PALS:
    for _egg in _pal["eggs"]:
        _PALS_BY_EGG.setdefault(_egg, []).append(_pal)

EGG_TYPES: list[str] = sorted(_PALS_BY_EGG)

# Item -> pals that drop it, for /drops reverse lookup.
_PALS_BY_DROP: dict[str, list[dict]] = {}
for _pal in _PALS:
    for _item in _pal["drops"]:
        _PALS_BY_DROP.setdefault(_item, []).append(_pal)

DROP_ITEMS: list[str] = sorted(_PALS_BY_DROP)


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


def pals_with_work(work_key: str, min_level: int = 1) -> list[dict]:
    """Pals that can do the given job at min_level or better, highest level first."""
    matches = [p for p in _PALS if p["work_suitability"].get(work_key, 0) >= min_level]
    return sorted(matches, key=lambda p: (-p["work_suitability"][work_key], p["name"]))


def pals_from_egg(egg_type: str) -> list[dict]:
    """Pals that hatch from the given egg type, rarest first."""
    matches = _PALS_BY_EGG.get(egg_type, [])
    return sorted(matches, key=lambda p: (-RARITY_ORDER.get(p["rarity"], 0), p["name"]))


def _search_strings(options: list[str], query: str, limit: Optional[int]) -> list[str]:
    """Case-insensitive search over a string list, prefix matches ranked above substring."""
    q = query.strip().lower()
    if not q:
        results = list(options)
    else:
        prefix = [o for o in options if o.lower().startswith(q)]
        substring = [o for o in options if q in o.lower() and not o.lower().startswith(q)]
        results = prefix + substring

    return results[:limit] if limit else results


def search_eggs(query: str, limit: Optional[int] = None) -> list[str]:
    return _search_strings(EGG_TYPES, query, limit)


def search_drops(query: str, limit: Optional[int] = None) -> list[str]:
    return _search_strings(DROP_ITEMS, query, limit)


def pals_that_drop(item: str) -> list[dict]:
    """Pals that drop the given item, easiest to farm (commonest) first.

    Opposite sort direction from eggs on purpose: an egg list answers "what's
    the best thing I could hatch", a drop list answers "what should I go kill
    for this item" -- and there the common pal is the useful answer.
    """
    matches = _PALS_BY_DROP.get(item, [])
    return sorted(matches, key=lambda p: (RARITY_ORDER.get(p["rarity"], 0), p["name"]))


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
_PAIRS_BY_PARENT: Optional[dict[str, list[tuple[str, str]]]] = None


def pairs_by_target() -> dict[str, list[tuple[str, str]]]:
    """The whole child_id -> parent pairs table, built on first use."""
    global _PAIRS_BY_TARGET
    if _PAIRS_BY_TARGET is None:
        _PAIRS_BY_TARGET = _all_breeding_pairs()
    return _PAIRS_BY_TARGET


def pairs_that_produce(target_id: str) -> list[tuple[str, str]]:
    """All parent pairs that produce target_id (formula-based and/or override-based)."""
    return pairs_by_target().get(target_id, [])


def pairs_by_parent() -> dict[str, list[tuple[str, str]]]:
    """parent_id -> [(partner_id, child_id), ...], the same table viewed from the
    parents' side. Breeding-path search expands outward from pals you own, so it
    needs "what can this pal make" rather than "what makes this pal".
    """
    global _PAIRS_BY_PARENT
    if _PAIRS_BY_PARENT is None:
        index: dict[str, list[tuple[str, str]]] = {pal_id: [] for pal_id in ALL_PAL_IDS}
        for child_id, pairs in pairs_by_target().items():
            for a_id, b_id in pairs:
                index[a_id].append((b_id, child_id))
                if a_id != b_id:
                    index[b_id].append((a_id, child_id))
        _PAIRS_BY_PARENT = index
    return _PAIRS_BY_PARENT


# Pals with a regular wild spawn. The default "what you can already get" set for
# breeding-path search -- everything else needs a boss, a raid, or breeding.
WILD_SPAWN_IDS: list[str] = [p["id"] for p in _PALS if p["regions"]]


def warm_breeding_cache() -> None:
    """Precompute the pairing tables up front so the first lookup isn't slow."""
    pairs_by_target()
    pairs_by_parent()
