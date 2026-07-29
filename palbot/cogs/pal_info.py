from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from palbot import formatting
from palbot.cogs import autocomplete
from palbot.cogs.pairs_view import ShowBreedingCombosView


class PalInfoCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="pal", description="Look up a Palworld pal's stats, types, work suitability, and breeding rank.")
    @app_commands.describe(name="The pal's name")
    @app_commands.autocomplete(name=autocomplete.pal_autocomplete)
    async def pal(self, interaction: discord.Interaction, name: str) -> None:
        pal = autocomplete.resolve_pal(name)
        if pal is None:
            await interaction.response.send_message(autocomplete.not_found_message(name), ephemeral=True)
            return

        embed = formatting.pal_embed(pal)
        view = ShowBreedingCombosView(pal["id"], embed)
        view.bind(interaction)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(PalInfoCog(bot))
