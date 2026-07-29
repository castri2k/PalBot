"""Shared paginated view for a list of breeding pairs that produce a target pal.

Used both by /breed's "I have a pal in mind" flow and by the "Show breeding
combos" button on a /pal overview.

Pairs arrive pre-sorted easiest-parents-first (see breeding.find_pairs_for_target),
and popular targets can have well over a thousand of them, so this view also
offers a parent-name filter to cut a list down to combos you can actually run.
"""

from __future__ import annotations

import discord

from palbot import breeding, data, formatting
from palbot.cogs.base_view import BaseView, ShareButton
from palbot.cogs.paginator import PaginatorView


class ParentFilterModal(discord.ui.Modal):
    def __init__(self, view: "PairsPaginatorView"):
        super().__init__(title="Filter by parent")
        self._view = view
        self.query = discord.ui.TextInput(
            label="Parent name (blank to clear)",
            placeholder="e.g. Lamball",
            required=False,
            max_length=50,
        )
        self.add_item(self.query)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        self._view.apply_filter(str(self.query.value))
        await interaction.response.edit_message(embed=self._view.embed(), view=self._view)


class PairsPaginatorView(PaginatorView):
    def __init__(self, target: dict, pairs: list[tuple[dict, dict]], page: int = 0):
        super().__init__(page=page)
        self.target = target
        self.all_pairs = pairs
        self.pairs = pairs
        self.parent_filter = ""
        self._sync()

    @property
    def total_pages(self) -> int:
        return max(1, (len(self.pairs) + formatting.PAIRS_PAGE_SIZE - 1) // formatting.PAIRS_PAGE_SIZE)

    def embed(self) -> discord.Embed:
        return formatting.breeding_pairs_embed(
            self.target,
            self.pairs,
            self.page,
            total_unfiltered=len(self.all_pairs),
            parent_filter=self.parent_filter,
        )

    def apply_filter(self, query: str) -> None:
        self.parent_filter = query.strip()
        if self.parent_filter:
            needle = self.parent_filter.lower()
            self.pairs = [
                (a, b) for a, b in self.all_pairs if needle in a["name"].lower() or needle in b["name"].lower()
            ]
        else:
            self.pairs = self.all_pairs
        self.page = 0
        self._sync()

    def _sync(self) -> None:
        self.sync_buttons()
        # A filter is only worth offering when there's more than one page to sift
        # through -- but keep the controls once one is applied, or there'd be no
        # way to clear it.
        if len(self.all_pairs) <= formatting.PAIRS_PAGE_SIZE and not self.parent_filter:
            self.remove_item(self.filter_button)
            self.remove_item(self.clear_filter_button)
        else:
            self.clear_filter_button.disabled = not self.parent_filter

    @discord.ui.button(label="Filter by parent", style=discord.ButtonStyle.primary, emoji="🔎", row=0)
    async def filter_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.send_modal(ParentFilterModal(self))

    @discord.ui.button(label="Clear filter", style=discord.ButtonStyle.secondary, row=0)
    async def clear_filter_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.apply_filter("")
        await interaction.response.edit_message(embed=self.embed(), view=self)


class ShowBreedingCombosView(BaseView):
    """'Show breeding combos' and 'Share' buttons attachable to any pal-overview embed."""

    def __init__(self, pal_id: str, embed: discord.Embed):
        super().__init__(timeout=180)
        self.pal_id = pal_id
        self.add_item(ShareButton(lambda: embed))

    @discord.ui.button(label="Show breeding combos", style=discord.ButtonStyle.primary, emoji="🥚")
    async def show_combos(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        target = data.get_pal(self.pal_id)
        pairs = breeding.find_pairs_for_target(self.pal_id)
        view = PairsPaginatorView(target, pairs)
        view.bind(interaction)
        await interaction.response.send_message(embed=view.embed(), view=view, ephemeral=True)
