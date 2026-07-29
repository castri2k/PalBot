"""Tests for the interactive view state (pagination and the parent filter)."""

from palbot import breeding, data, formatting
from palbot.cogs.pairs_view import PairsPaginatorView


def pal_id(name: str) -> str:
    return data.search_pals(name, limit=1)[0]["id"]


def big_view() -> PairsPaginatorView:
    target_id = pal_id("Felbat")
    return PairsPaginatorView(
        data.PALS_BY_ID[target_id], breeding.find_pairs_for_target(target_id)
    )


def test_long_pair_list_paginates():
    view = big_view()
    assert view.total_pages > 1
    assert view.first_button.disabled and view.prev_button.disabled
    assert not view.next_button.disabled and not view.last_button.disabled


def test_paging_to_the_last_page_disables_forward_buttons():
    view = big_view()
    view.page = view.total_pages - 1
    view.sync_buttons()
    assert view.next_button.disabled and view.last_button.disabled
    assert not view.prev_button.disabled


def test_parent_filter_narrows_pairs_and_resets_to_page_one():
    view = big_view()
    total = len(view.pairs)
    view.page = 5
    view.apply_filter("Lamball")
    assert 0 < len(view.pairs) < total
    assert view.page == 0
    assert all(
        "lamball" in a["name"].lower() or "lamball" in b["name"].lower() for a, b in view.pairs
    )


def test_clearing_the_filter_restores_every_pair_and_the_nav_buttons():
    view = big_view()
    total = len(view.pairs)
    view.apply_filter("Lamball")
    view.apply_filter("")
    assert len(view.pairs) == total
    for button in (view.first_button, view.prev_button, view.next_button, view.last_button):
        assert button in view.children


def test_filter_with_no_matches_leaves_a_way_to_clear_it():
    view = big_view()
    view.apply_filter("definitely not a pal")
    assert view.pairs == []
    assert view.clear_filter_button in view.children
    assert not view.clear_filter_button.disabled
    assert "definitely not a pal" in view.embed().description


def test_short_pair_list_hides_navigation_and_filter_controls():
    target_id = pal_id("Relaxaurus Lux")
    view = PairsPaginatorView(
        data.PALS_BY_ID[target_id], breeding.find_pairs_for_target(target_id)
    )
    assert len(view.pairs) <= formatting.PAIRS_PAGE_SIZE
    assert view.children == []


def test_embed_reports_the_unfiltered_total_alongside_the_filtered_one():
    view = big_view()
    total = len(view.all_pairs)
    view.apply_filter("Lamball")
    assert f"filtered from {total}" in view.embed().description
