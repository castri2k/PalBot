"""Reusable "search then pick a pal" UI: a name-search Modal followed by a
paginated Select menu, used by every step of the /breed flow.

Discord select menus cap out at 25 options, so when a search matches more
than that we show the first page plus a "Show N more" button instead of
silently truncating results.
"""

from __future__ import annotations

from typing import Awaitable, Callable

import discord

from palbot import data
from palbot.cogs.base_view import BaseView

OnPicked = Callable[[discord.Interaction, str], Awaitable[None]]
SEARCH_PAGE_SIZE = 25


class PalSearchModal(discord.ui.Modal):
    def __init__(self, title: str, on_query: Callable[[discord.Interaction, str], Awaitable[None]]):
        super().__init__(title=title[:45])
        self._on_query = on_query
        self.query = discord.ui.TextInput(label="Pal name", placeholder="e.g. Relaxaurus", max_length=50)
        self.add_item(self.query)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await self._on_query(interaction, str(self.query.value))


class SearchPromptView(BaseView):
    """A button that (re)opens the pal search modal.

    Used both to recover from a no-match search and to kick off a search from a
    message, which a slash command can't do directly -- a modal opened as a
    command's first response has no message behind it for the submit handler to
    edit.
    """

    def __init__(self, modal_title: str, on_picked: OnPicked, label: str = "Search again"):
        super().__init__(timeout=120)
        self.modal_title = modal_title
        self.on_picked = on_picked
        self.search.label = label

    @discord.ui.button(style=discord.ButtonStyle.primary, emoji="🔎")
    async def search(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        async def on_query(inter: discord.Interaction, query: str) -> None:
            await start_pal_search(inter, query, self.on_picked, self.modal_title)

        await interaction.response.send_modal(PalSearchModal(self.modal_title, on_query))


class PalPickerView(BaseView):
    def __init__(self, matches: list[dict], on_picked: OnPicked, page: int = 0):
        super().__init__(timeout=120)
        self.matches = matches
        self.on_picked = on_picked
        self.page = page
        self._build()

    def _build(self) -> None:
        self.clear_items()
        start = self.page * SEARCH_PAGE_SIZE
        chunk = self.matches[start : start + SEARCH_PAGE_SIZE]

        options = [
            discord.SelectOption(
                label=p["name"][:100],
                description=f"#{p['zukan_index']}{p['zukan_suffix']} · {'/'.join(p['types'])}"[:100],
                value=p["id"],
            )
            for p in chunk
        ]
        select: discord.ui.Select = discord.ui.Select(placeholder="Select a pal...", options=options)

        async def _select_callback(interaction: discord.Interaction) -> None:
            await self.on_picked(interaction, select.values[0])

        select.callback = _select_callback
        self.add_item(select)

        remaining = len(self.matches) - (start + len(chunk))
        if remaining > 0:
            more = discord.ui.Button(
                label=f"Show {min(remaining, SEARCH_PAGE_SIZE)} more…",
                style=discord.ButtonStyle.secondary,
            )

            async def _more_callback(interaction: discord.Interaction) -> None:
                self.page += 1
                self._build()
                await interaction.response.edit_message(content=self.content(), view=self)

            more.callback = _more_callback
            self.add_item(more)

    def content(self) -> str:
        total = len(self.matches)
        shown = min(SEARCH_PAGE_SIZE * (self.page + 1), total)
        if total > SEARCH_PAGE_SIZE:
            return f"Found **{total}** matching pals — showing {shown} so far. Select one, or show more below."
        return f"Found **{total}** matching pal(s). Select one:"


async def start_pal_search(
    interaction: discord.Interaction,
    query: str,
    on_picked: OnPicked,
    modal_title: str = "Pal name",
) -> None:
    """Runs a search from a submitted modal query and edits the original message with results."""
    matches = data.search_pals(query)
    if not matches:
        view = SearchPromptView(modal_title, on_picked)
        view.bind(interaction)
        await interaction.response.edit_message(
            content=f"No pal found matching '{query}'. Try a different spelling.",
            embed=None,
            view=view,
        )
        return

    view = PalPickerView(matches, on_picked)
    view.bind(interaction)
    await interaction.response.edit_message(content=view.content(), embed=None, view=view)
