"""Tests for multi-step breeding path search."""

import random

import pytest

from palbot import breeding, data
from palbot.cogs import autocomplete


def pal_id(name: str) -> str:
    return data.search_pals(name, limit=1)[0]["id"]


def ids(*names: str) -> set[str]:
    return {pal_id(n) for n in names}


def assert_executable(steps, owned_ids, target_id):
    """Every step's parents must already be in hand, and produce what it claims."""
    have = set(owned_ids)
    for step in steps:
        assert step.parent_a["id"] in have, f"{step.parent_a['name']} not available yet"
        assert step.parent_b["id"] in have, f"{step.parent_b['name']} not available yet"
        actual = breeding.compute_child(step.parent_a["id"], step.parent_b["id"])
        assert actual["id"] == step.child["id"]
        have.add(step.child["id"])
    assert target_id in have


def test_owning_the_target_needs_no_steps():
    assert breeding.breeding_path(pal_id("Lamball"), ids("Lamball")) == []


def test_single_step_path_uses_the_known_override():
    steps = breeding.breeding_path(pal_id("Relaxaurus Lux"), ids("Relaxaurus", "Sparkit"))
    assert len(steps) == 1
    assert steps[0].child["name"] == "Relaxaurus Lux"
    assert {steps[0].parent_a["name"], steps[0].parent_b["name"]} == {"Relaxaurus", "Sparkit"}


def test_breeds_true_species_are_unreachable_from_anything_else():
    # Jetragon only ever breeds true, so no combination of other pals makes one.
    assert breeding.breeding_path(pal_id("Jetragon"), ids("Lamball", "Cattiva")) is None


def test_a_breeds_true_species_is_reachable_from_itself():
    assert breeding.breeding_path(pal_id("Jetragon"), ids("Jetragon")) == []


def test_one_common_pal_cannot_bootstrap_anything():
    # Lamball + Lamball is just Lamball again, so the closure never grows.
    assert breeding.breeding_path(pal_id("Anubis"), ids("Lamball")) is None


def test_multi_step_path_is_executable_in_order():
    target = pal_id("Anubis")
    owned = ids("Lamball", "Cattiva")
    steps = breeding.breeding_path(target, owned)
    assert len(steps) > 1
    assert_executable(steps, owned, target)


def test_intermediates_are_never_bred_twice():
    target = pal_id("Anubis")
    steps = breeding.breeding_path(target, ids("Lamball", "Cattiva"))
    children = [s.child["id"] for s in steps]
    assert len(children) == len(set(children))


def test_final_step_produces_the_target():
    target = pal_id("Anubis")
    steps = breeding.breeding_path(target, ids("Lamball", "Cattiva"))
    assert steps[-1].child["id"] == target


def test_a_bigger_collection_never_loses_reachability():
    # Reachability is monotone in the owned set even though route *length*
    # isn't -- see test_route_length_is_not_monotone_in_the_owned_set.
    target = pal_id("Anubis")
    small = ids("Lamball", "Cattiva")
    bigger = small | ids("Foxparks", "Pengullet", "Rushoar", "Depresso")
    assert breeding.breeding_path(target, small) is not None
    assert breeding.breeding_path(target, bigger) is not None


def test_route_length_is_not_monotone_in_the_owned_set():
    """Pins down a known wart so it isn't mistaken for a regression.

    The search minimises an unfolded recipe tree, so a larger owned set can tip
    it toward a recipe that scores better as a tree but collapses to more steps.
    Adding four pals to a Lamball+Cattiva start makes the Anubis route longer,
    not shorter. Only shows up on pathological tiny starts; with a realistic
    collection the answer is one or two steps either way.
    """
    target = pal_id("Anubis")
    small = ids("Lamball", "Cattiva")
    bigger = small | ids("Foxparks", "Pengullet", "Rushoar", "Depresso")
    assert len(breeding.breeding_path(target, bigger)) > len(breeding.breeding_path(target, small))


@pytest.mark.parametrize("size", [2, 5, 20])
def test_random_paths_are_always_executable(size):
    rng = random.Random(size)
    checked = 0
    for _ in range(40):
        owned = {p["id"] for p in rng.sample(data.all_pals(), size)}
        target = rng.choice(data.ALL_PAL_IDS)
        steps = breeding.breeding_path(target, owned)
        if not steps:
            continue
        assert_executable(steps, owned, target)
        checked += 1
    assert checked, "expected at least one reachable target in the sample"


def test_wild_spawn_default_set_covers_most_of_the_paldeck():
    # /path with no `owned` assumes anything with a wild spawn, so this set
    # decides what the default answer looks like.
    assert len(data.WILD_SPAWN_IDS) == 265
    assert all(data.PALS_BY_ID[i]["regions"] for i in data.WILD_SPAWN_IDS)


def test_pairs_by_parent_matches_pairs_by_target():
    index = data.pairs_by_parent()
    from_parents = set()
    for parent_id, entries in index.items():
        for partner_id, child_id in entries:
            from_parents.add((frozenset((parent_id, partner_id)), child_id))
    from_targets = {
        (frozenset(pair), child_id)
        for child_id, pairs in data.pairs_by_target().items()
        for pair in pairs
    }
    assert from_parents == from_targets


def test_resolve_pal_list_collapses_duplicates_and_reports_unknowns():
    pals, unknown = autocomplete.resolve_pal_list("Lamball, lamball, Cattiva, notapal")
    assert [p["name"] for p in pals] == ["Lamball", "Cattiva"]
    assert unknown == ["notapal"]


def test_split_pal_list_ignores_blank_fragments():
    assert autocomplete.split_pal_list(" Lamball , , Cattiva ,") == ["Lamball", "Cattiva"]
