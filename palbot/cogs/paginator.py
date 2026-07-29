"""Generic first/prev/next/last paginator for embed-backed lists.

Some of these lists are long -- a few pals have over a thousand valid breeding
pairs -- so stepping one page at a time isn't enough on its own; First/Last
make the tail reachable without 50 clicks.

Subclasses supply `total_pages` and `embed()`; everything else is handled here.
"""

from __future__ import annotations

import discord

from palbot.cogs.base_view import BaseView, ShareButton


class PaginatorView(BaseView):
    def __init__(self, page: int = 0, timeout: float | None = 180):
        super().__init__(timeout=timeout)
        self.page = page
        # Deferred with a lambda: shares whichever page is on screen when clicked.
        self.add_item(ShareButton(lambda: self.embed(), row=0))

    @property
    def total_pages(self) -> int:
        raise NotImplementedError

    def embed(self) -> discord.Embed:
        raise NotImplementedError

    @property
    def _nav_buttons(self) -> tuple[discord.ui.Button, ...]:
        return (self.first_button, self.prev_button, self.next_button, self.last_button)

    def sync_buttons(self) -> None:
        if self.total_pages <= 1:
            # Nothing to navigate -- drop the row rather than show four dead buttons.
            for button in self._nav_buttons:
                self.remove_item(button)
            return

        # Re-add them if a previous state (e.g. a narrow filter) removed them.
        for button in self._nav_buttons:
            if button not in self.children:
                self.add_item(button)

        at_start = self.page <= 0
        at_end = self.page >= self.total_pages - 1
        self.first_button.disabled = at_start
        self.prev_button.disabled = at_start
        self.next_button.disabled = at_end
        self.last_button.disabled = at_end

    async def go_to(self, interaction: discord.Interaction, page: int) -> None:
        self.page = max(0, min(page, self.total_pages - 1))
        self.sync_buttons()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="⏮ First", style=discord.ButtonStyle.secondary, row=1)
    async def first_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self.go_to(interaction, 0)

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary, row=1)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self.go_to(interaction, self.page - 1)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary, row=1)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self.go_to(interaction, self.page + 1)

    @discord.ui.button(label="Last ⏭", style=discord.ButtonStyle.secondary, row=1)
    async def last_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self.go_to(interaction, self.total_pages - 1)
