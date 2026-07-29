from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from palbot import breeding, data, formatting
from palbot.cogs.pairs_view import PairsPaginatorView, ShowBreedingCombosView
from palbot.cogs.pal_picker import PalSearchModal, start_pal_search

TARGET_MODAL_TITLE = "Which pal do you want to get?"
PARENT_A_MODAL_TITLE = "First parent pal name"
PARENT_B_MODAL_TITLE = "Second parent pal name"


class BreedEntryView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)

    @discord.ui.button(label="I have a pal in mind", style=discord.ButtonStyle.primary, emoji="🎯")
    async def target_mode(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        async def on_target_picked(inter: discord.Interaction, pal_id: str) -> None:
            target = data.get_pal(pal_id)
            pairs = breeding.find_pairs_for_target(pal_id)
            view = PairsPaginatorView(target, pairs)
            await inter.response.edit_message(content=None, embed=view.embed(), view=view)

        async def on_query(inter: discord.Interaction, query: str) -> None:
            await start_pal_search(inter, query, on_target_picked, TARGET_MODAL_TITLE)

        await interaction.response.send_modal(PalSearchModal(TARGET_MODAL_TITLE, on_query))

    @discord.ui.button(label="Show me what two pals give me", style=discord.ButtonStyle.primary, emoji="🧬")
    async def combine_mode(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        async def on_child_ready(inter: discord.Interaction, pal_a_id: str, pal_b_id: str) -> None:
            pal_a, pal_b = data.get_pal(pal_a_id), data.get_pal(pal_b_id)
            child = breeding.compute_child(pal_a_id, pal_b_id)
            embed = formatting.breeding_result_embed(pal_a, pal_b, child)
            view = ShowBreedingCombosView(child["id"])
            await inter.response.edit_message(content=None, embed=embed, view=view)

        async def on_parent_a_picked(inter: discord.Interaction, pal_a_id: str) -> None:
            async def on_parent_b_picked(inter2: discord.Interaction, pal_b_id: str) -> None:
                await on_child_ready(inter2, pal_a_id, pal_b_id)

            async def on_query_b(inter2: discord.Interaction, query: str) -> None:
                await start_pal_search(inter2, query, on_parent_b_picked, PARENT_B_MODAL_TITLE)

            await inter.response.send_modal(PalSearchModal(PARENT_B_MODAL_TITLE, on_query_b))

        async def on_query_a(inter: discord.Interaction, query: str) -> None:
            await start_pal_search(inter, query, on_parent_a_picked, PARENT_A_MODAL_TITLE)

        await interaction.response.send_modal(PalSearchModal(PARENT_A_MODAL_TITLE, on_query_a))


class BreedingCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="breed", description="Find Palworld breeding combinations.")
    async def breed(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_message(
            "How do you want to breed?",
            view=BreedEntryView(),
            ephemeral=True,
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(BreedingCog(bot))
