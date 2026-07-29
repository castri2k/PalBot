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


def test_self_breeding_override_only_variant_breeds_true():
    # Incineram Noct is only ever produced by its override pair, so it's
    # excluded from the formula pool -- without an explicit breed-true rule
    # the formula would map two of them to a completely different pal.
    noct = pal_id("Incineram Noct")
    child = breeding.compute_child(noct, noct)
    assert child["id"] == noct


def test_every_species_breeds_true_with_itself():
    for pal in data.all_pals():
        assert breeding.compute_child_id(pal["id"], pal["id"]) == pal["id"]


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


def test_pairs_are_sorted_easiest_parents_first():
    pairs = breeding.find_pairs_for_target(pal_id("Felbat"))
    costs = [breeding.pair_difficulty_key(p) for p in pairs]
    assert costs == sorted(costs)


def test_easiest_pair_uses_commoner_parents_than_the_hardest():
    # The whole point of the ordering: page 1 should be reachable parents, not
    # a Legendary pairing buried 50 pages from the alphabetical tail.
    pairs = breeding.find_pairs_for_target(pal_id("Felbat"))
    rarity = lambda pair: sum(data.RARITY_ORDER[p["rarity"]] for p in pair)
    assert rarity(pairs[0]) < rarity(pairs[-1])


def test_self_pair_is_preferred_over_an_equally_rare_two_species_pair():
    # Needing two of one common species beats needing one each of two.
    same = data.PALS_BY_ID[pal_id("Lamball")]
    other = data.PALS_BY_ID[pal_id("Cattiva")]
    assert data.RARITY_ORDER[same["rarity"]] == data.RARITY_ORDER[other["rarity"]]
    assert breeding.pair_difficulty_key((same, same)) < breeding.pair_difficulty_key((same, other))


def test_sorting_preserves_the_full_pair_set():
    target_id = pal_id("Lamball")
    sorted_pairs = breeding.find_pairs_for_target(target_id)
    raw_pairs = data.pairs_that_produce(target_id)
    assert len(sorted_pairs) == len(raw_pairs)
    assert {frozenset((a["id"], b["id"])) for a, b in sorted_pairs} == {
        frozenset(pair) for pair in raw_pairs
    }
