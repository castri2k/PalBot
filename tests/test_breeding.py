from palbot import breeding, data


def pal_id(name: str) -> str:
    return data.search_pals(name, limit=1)[0]["id"]


def test_unique_combo_relaxaurus_sparkit():
    child = breeding.compute_child(pal_id("Relaxaurus"), pal_id("Sparkit"))
    assert child["name"] == "Relaxaurus Lux"


def test_unique_combo_is_order_independent():
    a = breeding.compute_child(pal_id("Relaxaurus"), pal_id("Sparkit"))
    b = breeding.compute_child(pal_id("Sparkit"), pal_id("Relaxaurus"))
    assert a["id"] == b["id"]


def test_self_breeding_common_pal_returns_itself():
    lamball = pal_id("Lamball")
    child = breeding.compute_child(lamball, lamball)
    assert child["id"] == lamball


def test_override_child_excluded_from_formula_pool():
    # Relaxaurus Lux can only be produced via its unique combination, never
    # as the "closest combi rank" result of an unrelated pairing.
    lux_id = pal_id("Relaxaurus Lux")
    assert lux_id in data.OVERRIDE_CHILD_IDS
    assert all(p["id"] != lux_id for p in data.BREEDABLE_POOL)


def test_find_pairs_for_target_includes_known_pair():
    lux_id = pal_id("Relaxaurus Lux")
    pairs = breeding.find_pairs_for_target(lux_id)
    pair_ids = {frozenset((a["id"], b["id"])) for a, b in pairs}
    assert frozenset((pal_id("Relaxaurus"), pal_id("Sparkit"))) in pair_ids


def test_find_pairs_for_target_round_trips_through_compute_child():
    target_id = pal_id("Lamball")
    pairs = breeding.find_pairs_for_target(target_id)
    assert pairs
    for pal_a, pal_b in pairs:
        assert breeding.compute_child(pal_a["id"], pal_b["id"])["id"] == target_id


def test_search_pals_ranks_exact_and_prefix_first():
    results = data.search_pals("lamb")
    names = [p["name"] for p in results]
    assert names[0] == "Lamball"


def test_search_pals_is_case_insensitive():
    assert data.search_pals("RELAXAURUS")[0]["name"] == "Relaxaurus"


def test_formula_tie_break_matches_verified_in_game_example():
    # Turtacle (2410) + Aegidron (30) -> target 1220, exactly tied between
    # Quivern (1210) and Nitemary (1230); documented real in-game result is
    # Nitemary, i.e. ties break toward the HIGHER combi rank.
    child = breeding.compute_child(pal_id("Turtacle"), pal_id("Aegidron"))
    assert child["name"] == "Nitemary"


def test_total_pal_count_reflects_1_0_roster():
    # Palworld 1.0 (July 2026) brought the Paldeck to 204 base species + 84
    # elemental/regional variants; regression guard against silently
    # reverting to a stale pre-1.0 dataset (137 pals).
    assert len(data.all_pals()) == 288
