"""Reference lookups that aren't about breeding: /work, /egg, /drops and /compare."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from palbot import data, formatting
from palbot.cogs import autocomplete
from palbot.cogs.base_view import ShareOnlyView
from palbot.cogs.paginator import PaginatorView

# Discord caps a command option at 25 static choices; the 12 work types fit,
# so /work gets a proper dropdown instead of free text.
WORK_CHOICES = [
    app_commands.Choice(name=formatting.WORK_LABELS.get(key, key), value=key) for key in data.WORK_KEYS
]


class ListPaginatorView(PaginatorView):
    """Pages through a flat list of pals using a caller-supplied embed builder."""

    def __init__(self, items: list, build_embed, page: int = 0):
        super().__init__(page=page)
        self.items = items
        self._build_embed = build_embed
        self.sync_buttons()

    @property
    def total_pages(self) -> int:
        return max(1, (len(self.items) + formatting.LIST_PAGE_SIZE - 1) // formatting.LIST_PAGE_SIZE)

    def embed(self) -> discord.Embed:
        return self._build_embed(self.items, self.page)


class LookupCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="work", description="List the best pals for a work suitability, highest level first.")
    @app_commands.describe(suitability="The job to staff", min_level="Only show pals at this level or higher (default 1)")
    @app_commands.choices(suitability=WORK_CHOICES)
    async def work(
        self,
        interaction: discord.Interaction,
        suitability: app_commands.Choice[str],
        min_level: app_commands.Range[int, 1, data.MAX_WORK_LEVEL] = 1,
    ) -> None:
        work_key = suitability.value
        pals = data.pals_with_work(work_key, min_level)
        view = ListPaginatorView(
            pals, lambda items, page: formatting.work_embed(work_key, items, min_level, page)
        )
        view.bind(interaction)
        await interaction.response.send_message(embed=view.embed(), view=view, ephemeral=True)

    @app_commands.command(name="egg", description="Show which pals can hatch from an egg type.")
    @app_commands.describe(egg_type="The egg type, e.g. Large Dark Egg")
    @app_commands.autocomplete(egg_type=autocomplete.egg_autocomplete)
    async def egg(self, interaction: discord.Interaction, egg_type: str) -> None:
        resolved = autocomplete.resolve_egg(egg_type)
        if resolved is None:
            await interaction.response.send_message(
                f"Couldn't find an egg type matching '{egg_type}'. "
                "Try typing part of the name and picking a suggestion.",
                ephemeral=True,
            )
            return

        pals = data.pals_from_egg(resolved)
        view = ListPaginatorView(pals, lambda items, page: formatting.egg_embed(resolved, items, page))
        view.bind(interaction)
        await interaction.response.send_message(embed=view.embed(), view=view, ephemeral=True)

    @app_commands.command(name="drops", description="Find which pals drop an item, easiest to farm first.")
    @app_commands.describe(item="The item you're farming, e.g. High Quality Pal Oil")
    @app_commands.autocomplete(item=autocomplete.drop_autocomplete)
    async def drops(self, interaction: discord.Interaction, item: str) -> None:
        resolved = autocomplete.resolve_drop(item)
        if resolved is None:
            await interaction.response.send_message(
                f"Couldn't find a drop item matching '{item}'. "
                "Try typing part of the name and picking a suggestion.",
                ephemeral=True,
            )
            return

        pals = data.pals_that_drop(resolved)
        view = ListPaginatorView(pals, lambda items, page: formatting.drops_embed(resolved, items, page))
        view.bind(interaction)
        await interaction.response.send_message(embed=view.embed(), view=view, ephemeral=True)

    @app_commands.command(name="compare", description="Compare two pals' stats and work suitability side by side.")
    @app_commands.describe(pal_a="First pal", pal_b="Second pal")
    @app_commands.autocomplete(
        pal_a=autocomplete.pal_autocomplete,
        pal_b=autocomplete.pal_autocomplete,
    )
    async def compare(self, interaction: discord.Interaction, pal_a: str, pal_b: str) -> None:
        first, second = autocomplete.resolve_pal(pal_a), autocomplete.resolve_pal(pal_b)
        for raw, resolved in ((pal_a, first), (pal_b, second)):
            if resolved is None:
                await interaction.response.send_message(
                    autocomplete.not_found_message(raw), ephemeral=True
                )
                return

        embed = formatting.compare_embed(first, second)
        view = ShareOnlyView(embed)
        view.bind(interaction)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(LookupCog(bot))
