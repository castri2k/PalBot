from __future__ import annotations

from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from palbot import breeding, data, formatting
from palbot.cogs import autocomplete
from palbot.cogs.base_view import BaseView
from palbot.cogs.paginator import PaginatorView
from palbot.cogs.pairs_view import PairsPaginatorView, ShowBreedingCombosView
from palbot.cogs.pal_picker import PalSearchModal, SearchPromptView, start_pal_search

TARGET_MODAL_TITLE = "Which pal do you want to get?"
PARENT_A_MODAL_TITLE = "First parent pal name"
PARENT_B_MODAL_TITLE = "Second parent pal name"


async def send_pairs_for_target(interaction: discord.Interaction, target_id: str, *, edit: bool) -> None:
    target = data.get_pal(target_id)
    view = PairsPaginatorView(target, breeding.find_pairs_for_target(target_id))
    view.bind(interaction)
    if edit:
        await interaction.response.edit_message(content=None, embed=view.embed(), view=view)
    else:
        await interaction.response.send_message(embed=view.embed(), view=view, ephemeral=True)


async def send_child_for_parents(
    interaction: discord.Interaction, pal_a_id: str, pal_b_id: str, *, edit: bool
) -> None:
    pal_a, pal_b = data.get_pal(pal_a_id), data.get_pal(pal_b_id)
    child = breeding.compute_child(pal_a_id, pal_b_id)
    embed = formatting.breeding_result_embed(pal_a, pal_b, child)
    view = ShowBreedingCombosView(child["id"], embed)
    view.bind(interaction)
    if edit:
        await interaction.response.edit_message(content=None, embed=embed, view=view)
    else:
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


async def prompt_for_partner(
    interaction: discord.Interaction, known_parent_id: str, *, send_modal: bool
) -> None:
    """Ask for the other parent, then show what the pair produces.

    `send_modal` opens the search modal straight away, which is only legal when
    responding to a component interaction. A slash command has to put a button
    on a message first -- Discord won't let a modal's submit handler edit a
    message that never existed.
    """

    async def on_partner_picked(inter: discord.Interaction, partner_id: str) -> None:
        await send_child_for_parents(inter, known_parent_id, partner_id, edit=True)

    if send_modal:

        async def on_query(inter: discord.Interaction, query: str) -> None:
            await start_pal_search(inter, query, on_partner_picked, PARENT_B_MODAL_TITLE)

        await interaction.response.send_modal(PalSearchModal(PARENT_B_MODAL_TITLE, on_query))
        return

    known = data.get_pal(known_parent_id)
    view = SearchPromptView(PARENT_B_MODAL_TITLE, on_partner_picked, label="Pick the other parent")
    view.bind(interaction)
    await interaction.response.send_message(
        f"Got **{known['name']}** as one parent. Now pick the other one:",
        view=view,
        ephemeral=True,
    )


class BreedEntryView(BaseView):
    def __init__(self):
        super().__init__(timeout=180)

    @discord.ui.button(label="I have a pal in mind", style=discord.ButtonStyle.primary, emoji="🎯")
    async def target_mode(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        async def on_target_picked(inter: discord.Interaction, pal_id: str) -> None:
            await send_pairs_for_target(inter, pal_id, edit=True)

        async def on_query(inter: discord.Interaction, query: str) -> None:
            await start_pal_search(inter, query, on_target_picked, TARGET_MODAL_TITLE)

        await interaction.response.send_modal(PalSearchModal(TARGET_MODAL_TITLE, on_query))

    @discord.ui.button(label="Show me what two pals give me", style=discord.ButtonStyle.primary, emoji="🧬")
    async def combine_mode(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        async def on_parent_a_picked(inter: discord.Interaction, pal_a_id: str) -> None:
            await prompt_for_partner(inter, pal_a_id, send_modal=True)

        async def on_query_a(inter: discord.Interaction, query: str) -> None:
            await start_pal_search(inter, query, on_parent_a_picked, PARENT_A_MODAL_TITLE)

        await interaction.response.send_modal(PalSearchModal(PARENT_A_MODAL_TITLE, on_query_a))


class PathView(PaginatorView):
    def __init__(self, target: dict, steps: list, owned_count: int, used_starters: list[dict]):
        super().__init__()
        self.target = target
        self.steps = steps
        self.owned_count = owned_count
        self.used_starters = used_starters
        self.sync_buttons()

    @property
    def total_pages(self) -> int:
        return max(1, (len(self.steps) + formatting.PATH_PAGE_SIZE - 1) // formatting.PATH_PAGE_SIZE)

    def embed(self) -> discord.Embed:
        return formatting.breeding_path_embed(
            self.target, self.steps, self.owned_count, self.page, self.used_starters
        )


class BreedingCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="breed", description="Find Palworld breeding combinations.")
    @app_commands.describe(
        target="Pal you want to hatch — shows every parent pair that produces it",
        parent_a="First parent pal",
        parent_b="Second parent pal",
    )
    @app_commands.autocomplete(
        target=autocomplete.pal_autocomplete,
        parent_a=autocomplete.pal_autocomplete,
        parent_b=autocomplete.pal_autocomplete,
    )
    async def breed(
        self,
        interaction: discord.Interaction,
        target: Optional[str] = None,
        parent_a: Optional[str] = None,
        parent_b: Optional[str] = None,
    ) -> None:
        """Skipping every argument keeps the original click-through flow."""
        if target and (parent_a or parent_b):
            await interaction.response.send_message(
                "Pick one or the other: `target` to work backwards from a pal you want, "
                "or `parent_a`/`parent_b` to see what a pairing produces.",
                ephemeral=True,
            )
            return

        # Resolve up front so a typo in any argument reports that bad name rather
        # than silently falling through to a different mode.
        resolved: dict[str, dict] = {}
        for key, raw in (("target", target), ("parent_a", parent_a), ("parent_b", parent_b)):
            if not raw:
                continue
            pal = autocomplete.resolve_pal(raw)
            if pal is None:
                await interaction.response.send_message(
                    autocomplete.not_found_message(raw), ephemeral=True
                )
                return
            resolved[key] = pal

        if "target" in resolved:
            await send_pairs_for_target(interaction, resolved["target"]["id"], edit=False)
        elif "parent_a" in resolved and "parent_b" in resolved:
            await send_child_for_parents(
                interaction, resolved["parent_a"]["id"], resolved["parent_b"]["id"], edit=False
            )
        elif resolved:
            only_parent = resolved.get("parent_a") or resolved["parent_b"]
            await prompt_for_partner(interaction, only_parent["id"], send_modal=False)
        else:
            view = BreedEntryView()
            view.bind(interaction)
            await interaction.response.send_message(
                "How do you want to breed?",
                view=view,
                ephemeral=True,
            )


    @app_commands.command(
        name="path",
        description="Work out a multi-step breeding route from the pals you own to one you want.",
    )
    @app_commands.describe(
        target="The pal you're trying to breed",
        owned="Comma-separated pals you already have (defaults to everything with a wild spawn)",
    )
    @app_commands.autocomplete(
        target=autocomplete.pal_autocomplete,
        owned=autocomplete.pal_list_autocomplete,
    )
    async def path(
        self,
        interaction: discord.Interaction,
        target: str,
        owned: Optional[str] = None,
    ) -> None:
        goal = autocomplete.resolve_pal(target)
        if goal is None:
            await interaction.response.send_message(autocomplete.not_found_message(target), ephemeral=True)
            return

        if owned:
            starters, unknown = autocomplete.resolve_pal_list(owned)
            if unknown:
                await interaction.response.send_message(
                    f"Couldn't find {', '.join(repr(u) for u in unknown)} in the Paldeck. "
                    "Separate pals with commas and pick from the suggestions.",
                    ephemeral=True,
                )
                return
            if not starters:
                await interaction.response.send_message(
                    "Give me at least one pal in `owned`, or leave it blank to assume "
                    "you can catch anything with a wild spawn.",
                    ephemeral=True,
                )
                return
            owned_ids = {p["id"] for p in starters}
        else:
            owned_ids = set(data.WILD_SPAWN_IDS)

        steps = breeding.breeding_path(goal["id"], owned_ids)

        if steps is None:
            await interaction.response.send_message(
                f"There's no breeding route to **{goal['name']}** from those pals. "
                "Some species only ever breed true (a pair of themselves), so they have to be "
                "caught, beaten as a boss, or hatched — no combination of other pals produces them.",
                ephemeral=True,
            )
            return

        if not steps:
            await interaction.response.send_message(
                f"You already have **{goal['name']}** — no breeding needed."
                if owned
                else f"**{goal['name']}** spawns in the wild, so you can just go catch one.",
                ephemeral=True,
            )
            return

        # The starting pals the route actually consumes -- usually far fewer than
        # the owned set, and the genuinely actionable part of the answer.
        produced = {step.child["id"] for step in steps}
        used_ids = {
            parent["id"]
            for step in steps
            for parent in (step.parent_a, step.parent_b)
            if parent["id"] not in produced
        }
        used_starters = sorted((data.PALS_BY_ID[i] for i in used_ids), key=lambda p: p["name"])

        view = PathView(goal, steps, len(owned_ids), used_starters)
        view.bind(interaction)
        await interaction.response.send_message(embed=view.embed(), view=view, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(BreedingCog(bot))
