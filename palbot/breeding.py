"""Palworld breeding engine (1.0 mechanics).

Formula: a child's target rank is floor((parentA_rank + parentB_rank + 1) / 2);
the resulting pal is whichever pal in the breedable pool has the Combi Rank
closest to that target, ties broken toward the HIGHER Combi Rank (verified
in-game example: Turtacle 2410 + Aegidron 30 -> target 1220, tied between
Quivern 1210 and Nitemary 1230, real result is Nitemary). Some pre-1.0
guides claim ties instead go to the lower Paldeck index -- that appears to
be outdated, but isn't independently re-verified here either, so treat
exact ties as the least certain part of this engine.

Two of the same species always breed true, regardless of the formula --
that rule sits above everything else.

A fixed set of "special breeding combinations" override the formula for
specific parent pairs (e.g. Relaxaurus + Sparkit -> Relaxaurus Lux, or a
pal that's only obtainable by pairing two of itself) and take priority
over it. Source: data/breeding_overrides.json (see scripts/build_data.py).
"""

from __future__ import annotations

import heapq
from typing import NamedTuple, Optional

from palbot import data

INFINITE_COST = float("inf")


def _tie_break_key(pal: dict) -> int:
    return pal["combi_rank"]


def compute_child_id(pal_a_id: str, pal_b_id: str) -> str:
    if pal_a_id == pal_b_id:
        # Same-species pairs always breed true in-game. The formula already
        # gets this right for pals in the breedable pool (the target rank lands
        # exactly on the parent's own rank), but override-only variants are
        # excluded from the pool, so without this rule two Incineram Noct
        # would "produce" a Mammorest.
        return pal_a_id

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
    if not pal["regions"]:
        # No regular wild spawn -- it has to come from a boss/alpha, a raid, or
        # its own breeding step before this pair is even usable. Every pal has
        # *some* get_via entry, so an empty regions list is the real signal here.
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


class BreedingStep(NamedTuple):
    parent_a: dict
    parent_b: dict
    child: dict


def _shortest_recipes(target_id: str, owned_ids: set[str]) -> Optional[dict[str, tuple[str, str]]]:
    """Cheapest single recipe for every pal reachable from `owned_ids`.

    Ordinary shortest-path doesn't fit: a breeding step needs *both* parents, so
    the graph is a hypergraph and an edge only becomes usable once its two tails
    are final. This is Knuth's generalisation of Dijkstra to that case -- pop the
    cheapest pal, and relax only those pairs whose other parent is already
    settled. Costs rise by 1 per step, so a pal is never cheaper than either of
    its parents and the recipe map stays acyclic.

    Returns None when the target can't be reached at all.
    """
    cost: dict[str, int] = {pal_id: 0 for pal_id in owned_ids}
    recipe: dict[str, tuple[str, str]] = {}
    settled: set[str] = set()
    queue = [(0, pal_id) for pal_id in owned_ids]
    heapq.heapify(queue)
    index = data.pairs_by_parent()

    while queue:
        pal_cost, pal_id = heapq.heappop(queue)
        if pal_id in settled:
            continue
        settled.add(pal_id)
        if pal_id == target_id:
            return recipe

        for partner_id, child_id in index[pal_id]:
            # The pair is only usable once both parents are final.
            if partner_id not in settled or child_id in settled:
                continue
            child_cost = pal_cost + cost[partner_id] + 1
            if child_cost < cost.get(child_id, INFINITE_COST):
                cost[child_id] = child_cost
                recipe[child_id] = (pal_id, partner_id)
                heapq.heappush(queue, (child_cost, child_id))

    return None


def breeding_path(target_id: str, owned_ids: set[str]) -> Optional[list[BreedingStep]]:
    """A short breeding route from the pals in `owned_ids` to `target_id`.

    Steps come back in the order you'd actually do them: every step's parents
    are either owned or produced by an earlier step. Shared intermediates appear
    once -- you keep the pal, you don't breed it twice.

    Short, not provably shortest. The search minimises the cost of an *unfolded*
    recipe tree, which double-counts a pal used in two places, while the emitted
    list collapses those duplicates; so the route you get can be shorter than
    the number the search optimised, and a different route might be shorter
    still. Genuinely minimising the collapsed step count is NP-hard.

    One visible consequence: route length isn't monotone in `owned_ids` -- a
    bigger collection can tip the search toward a recipe that scores better
    unfolded but collapses to more steps. Reachability *is* monotone. Both only
    really bite on tiny starting sets; with a realistic collection of 10-30 pals
    the median answer is one or two steps.

    Returns [] when the target is already owned, None when it's unreachable.
    """
    if target_id in owned_ids:
        return []

    recipe = _shortest_recipes(target_id, owned_ids)
    if recipe is None:
        return None

    steps: list[BreedingStep] = []
    produced: set[str] = set()

    def emit(pal_id: str) -> None:
        if pal_id in owned_ids or pal_id in produced:
            return
        parent_a_id, parent_b_id = recipe[pal_id]
        emit(parent_a_id)
        emit(parent_b_id)
        produced.add(pal_id)
        steps.append(
            BreedingStep(
                data.PALS_BY_ID[parent_a_id],
                data.PALS_BY_ID[parent_b_id],
                data.PALS_BY_ID[pal_id],
            )
        )

    emit(target_id)
    return steps


def find_pairs_for_target(target_id: str) -> list[tuple[dict, dict]]:
    """All parent pairs that produce the given target pal, easiest parents first.

    Long lists are the norm here (some pals have >1000 valid pairs), so the
    ordering matters more than the completeness -- page 1 should be the page
    you actually want.
    """
    pairs = data.pairs_that_produce(target_id)
    resolved = [(data.PALS_BY_ID[a], data.PALS_BY_ID[b]) for a, b in pairs]
    return sorted(resolved, key=pair_difficulty_key)
