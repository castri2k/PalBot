from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from palbot import data, formatting
from palbot.cogs.pairs_view import ShowBreedingCombosView

AUTOCOMPLETE_LIMIT = 25


class PalInfoCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="pal", description="Look up a Palworld pal's stats, types, work suitability, and breeding rank.")
    @app_commands.describe(name="The pal's name")
    async def pal(self, interaction: discord.Interaction, name: str) -> None:
        pal = data.get_pal(name)
        if pal is None:
            matches = data.search_pals(name, limit=1)
            pal = matches[0] if matches else None

        if pal is None:
            await interaction.response.send_message(
                f"Couldn't find a pal matching '{name}'. Try typing part of the name and picking a suggestion.",
                ephemeral=True,
            )
            return

        embed = formatting.pal_embed(pal)
        view = ShowBreedingCombosView(pal["id"])
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @pal.autocomplete("name")
    async def pal_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        matches = data.search_pals(current, limit=AUTOCOMPLETE_LIMIT)
        return [app_commands.Choice(name=p["name"], value=p["id"]) for p in matches]


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(PalInfoCog(bot))
