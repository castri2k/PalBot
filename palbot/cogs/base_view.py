"""Shared base for the bot's interactive views.

Two behaviours every view here wants:

- On timeout, grey out the controls. A timed-out discord.ui.View otherwise
  leaves live-looking buttons that fail with Discord's opaque "This
  interaction failed". Ephemeral messages can only be reached through an
  interaction token, so the view remembers the interaction it was sent
  with (refreshed on every component click, which keeps the token young).

- On an error inside a callback, tell the user something broke instead of
  timing the interaction out silently.
"""

from __future__ import annotations

import traceback
from typing import Callable

import discord

ERROR_MESSAGE = "Something went wrong handling that — try running the command again."


class BaseView(discord.ui.View):
    def __init__(self, timeout: float | None = 180):
        super().__init__(timeout=timeout)
        self._origin: discord.Interaction | None = None

    def bind(self, interaction: discord.Interaction) -> None:
        """Remember the interaction whose response this view is attached to."""
        self._origin = interaction

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        # Every click refreshes the stored token, so the timeout edit below
        # always has a valid one to work with.
        self._origin = interaction
        return True

    async def on_timeout(self) -> None:
        if self._origin is None:
            return
        for item in self.children:
            item.disabled = True
        try:
            await self._origin.edit_original_response(view=self)
        except discord.HTTPException:
            pass  # message deleted or token expired -- nothing left to grey out

    async def on_error(
        self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item
    ) -> None:
        traceback.print_exception(type(error), error, error.__traceback__)
        try:
            if interaction.response.is_done():
                await interaction.followup.send(ERROR_MESSAGE, ephemeral=True)
            else:
                await interaction.response.send_message(ERROR_MESSAGE, ephemeral=True)
        except discord.HTTPException:
            pass


class ShareButton(discord.ui.Button):
    """Reposts the view's current embed publicly to the channel.

    Every command reply is ephemeral by design; this is the escape hatch for
    showing a result to the rest of the server. The shared copy is a plain
    embed with no controls -- the interactive view stays private to whoever
    ran the command. `get_embed` is called at click time so paginated views
    share the page currently on screen.
    """

    def __init__(self, get_embed: Callable[[], discord.Embed], row: int = 0):
        super().__init__(
            label="Share to channel", emoji="📤", style=discord.ButtonStyle.secondary, row=row
        )
        self._get_embed = get_embed

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_message(
            content=f"📤 Shared by **{interaction.user.display_name}**",
            embed=self._get_embed(),
            allowed_mentions=discord.AllowedMentions.none(),
        )


class ShareOnlyView(BaseView):
    """A lone share button, for embeds that need no other controls."""

    def __init__(self, embed: discord.Embed):
        super().__init__(timeout=180)
        self.add_item(ShareButton(lambda: embed))
