"""Shared paginated view for a list of breeding pairs that produce a target pal.

Used both by /breed's "I have a pal in mind" flow and by the "Show breeding
combos" button on a /pal overview.
"""

from __future__ import annotations

import discord

from palbot import breeding, data, formatting


class PairsPaginatorView(discord.ui.View):
    def __init__(self, target: dict, pairs: list[tuple[dict, dict]], page: int = 0):
        super().__init__(timeout=180)
        self.target = target
        self.pairs = pairs
        self.page = page
        self._sync_buttons()

    @property
    def total_pages(self) -> int:
        return max(1, (len(self.pairs) + formatting.PAIRS_PAGE_SIZE - 1) // formatting.PAIRS_PAGE_SIZE)

    def _sync_buttons(self) -> None:
        self.prev_button.disabled = self.page <= 0
        self.next_button.disabled = self.page >= self.total_pages - 1

    def embed(self) -> discord.Embed:
        return formatting.breeding_pairs_embed(self.target, self.pairs, self.page)

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.page -= 1
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.page += 1
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.embed(), view=self)


class ShowBreedingCombosView(discord.ui.View):
    """A 'Show breeding combos' button attachable to any pal-overview embed."""

    def __init__(self, pal_id: str):
        super().__init__(timeout=180)
        self.pal_id = pal_id

    @discord.ui.button(label="Show breeding combos", style=discord.ButtonStyle.primary, emoji="🥚")
    async def show_combos(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        target = data.get_pal(self.pal_id)
        pairs = breeding.find_pairs_for_target(self.pal_id)
        view = PairsPaginatorView(target, pairs)
        await interaction.response.send_message(embed=view.embed(), view=view, ephemeral=True)
