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


def test_pals_that_drop_lists_commonest_first():
    pals = data.pals_that_drop("High Quality Pal Oil")
    assert pals
    ranks = [data.RARITY_ORDER[p["rarity"]] for p in pals]
    assert ranks == sorted(ranks)
    assert all("High Quality Pal Oil" in p["drops"] for p in pals)


def test_every_drop_item_round_trips_through_the_pals_that_drop_it():
    for item in data.DROP_ITEMS:
        assert data.pals_that_drop(item), item


def test_search_drops_ranks_prefix_matches_first():
    results = data.search_drops("high quality")
    assert results[0] == "High Quality Cloth"
    assert "High Quality Pal Oil" in results


def test_resolve_drop_accepts_an_exact_item_or_partial_text():
    assert autocomplete.resolve_drop("Wool") == "Wool"
    assert autocomplete.resolve_drop("pal oil") is not None
    assert autocomplete.resolve_drop("definitely not an item") is None


def test_drops_embed_marks_ranch_producers():
    embed = formatting.drops_embed("Wool", data.pals_that_drop("Wool"))
    page_field = next(f for f in embed.fields if f.name.startswith("Page"))
    assert "🧺" in page_field.value  # Lamball ranch-produces Wool
    assert any(f.name == "🧺 Ranch" for f in embed.fields)


def test_pal_icon_url_uses_the_wiki_file_name_convention():
    lamball = data.PALS_BY_ID[pal_id("Lamball")]
    noct = data.PALS_BY_ID[pal_id("Incineram Noct")]
    assert formatting.pal_icon_url(lamball).endswith("/Lamball_icon.png")
    assert formatting.pal_icon_url(noct).endswith("/Incineram_Noct_icon.png")


def test_pal_embed_carries_an_icon_thumbnail():
    embed = formatting.pal_embed(data.PALS_BY_ID[pal_id("Lamball")])
    assert embed.thumbnail.url == formatting.pal_icon_url(data.PALS_BY_ID[pal_id("Lamball")])


def test_max_work_level_matches_the_dataset():
    assert data.MAX_WORK_LEVEL == max(
        level for p in data.all_pals() for level in p["work_suitability"].values()
    )
