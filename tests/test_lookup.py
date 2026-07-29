"""Tests for the reference-lookup data helpers and the embed builders."""

from palbot import data, formatting
from palbot.cogs import autocomplete


def pal_id(name: str) -> str:
    return data.search_pals(name, limit=1)[0]["id"]


def test_every_element_in_the_dataset_has_a_type_colour():
    # Regression guard: TYPE_COLORS once used "Electricity"/"Earth" while the
    # dataset says "Electric"/"Ground", greying out 69 pals.
    elements = {t for p in data.all_pals() for t in p["types"]}
    assert elements <= set(formatting.TYPE_COLORS)


def test_every_work_key_in_the_dataset_has_a_label():
    assert set(data.WORK_KEYS) <= set(formatting.WORK_LABELS)


def test_pal_embed_omits_description_when_the_dataset_has_none():
    embed = formatting.pal_embed(data.PALS_BY_ID[pal_id("Lamball")])
    assert embed.description is None


def test_pal_embed_surfaces_habitat_and_alpha():
    embed = formatting.pal_embed(data.PALS_BY_ID[pal_id("Lamball")])
    names = {field.name for field in embed.fields}
    assert "Habitat" in names
    assert "Alpha / Boss" in names


def test_no_pal_embed_field_exceeds_discords_limit():
    for pal in data.all_pals():
        for field in formatting.pal_embed(pal).fields:
            assert len(field.value) <= formatting.FIELD_VALUE_LIMIT, pal["name"]


def test_truncate_field_clips_on_a_line_boundary():
    value = "\n".join(f"line {i}" for i in range(100))
    clipped = formatting.truncate_field(value, limit=40)
    assert len(clipped) <= 40
    assert clipped.endswith("…")
    assert "line 4\n" not in clipped.removesuffix("…")


def test_pals_with_work_respects_min_level_and_sorts_descending():
    pals = data.pals_with_work("mining", min_level=4)
    levels = [p["work_suitability"]["mining"] for p in pals]
    assert levels == sorted(levels, reverse=True)
    assert min(levels) >= 4
    assert all("mining" in p["work_suitability"] for p in pals)


def test_pals_with_work_min_level_narrows_the_result():
    assert len(data.pals_with_work("mining", 5)) < len(data.pals_with_work("mining", 1))


def test_pals_from_egg_lists_rarest_first():
    pals = data.pals_from_egg("Huge Dragon Egg")
    ranks = [data.RARITY_ORDER[p["rarity"]] for p in pals]
    assert ranks == sorted(ranks, reverse=True)
    assert all("Huge Dragon Egg" in p["eggs"] for p in pals)


def test_egg_types_round_trip_through_the_pals_that_hatch_from_them():
    for egg in data.EGG_TYPES:
        assert data.pals_from_egg(egg), egg


def test_search_eggs_ranks_prefix_matches_first():
    results = data.search_eggs("large dark")
    assert results[0] == "Large Dark Egg"


def test_resolve_pal_accepts_an_id_or_a_typed_name():
    assert autocomplete.resolve_pal("Lamball")["name"] == "Lamball"
    assert autocomplete.resolve_pal("lamb")["name"] == "Lamball"
    assert autocomplete.resolve_pal("definitely not a pal") is None


def test_resolve_egg_accepts_an_exact_type_or_partial_text():
    assert autocomplete.resolve_egg("Large Dark Egg") == "Large Dark Egg"
    assert autocomplete.resolve_egg("huge dragon") == "Huge Dragon Egg"
    assert autocomplete.resolve_egg("omelette") is None


def test_compare_embed_reports_the_pair_offspring():
    embed = formatting.compare_embed(
        data.PALS_BY_ID[pal_id("Relaxaurus")], data.PALS_BY_ID[pal_id("Sparkit")]
    )
    offspring = next(f.value for f in embed.fields if f.name == "Bred together they make")
    assert "Relaxaurus Lux" in offspring


def test_max_work_level_matches_the_dataset():
    assert data.MAX_WORK_LEVEL == max(
        level for p in data.all_pals() for level in p["work_suitability"].values()
    )
