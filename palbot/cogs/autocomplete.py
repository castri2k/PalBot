"""Shared slash-command autocomplete callbacks and argument resolution.

Autocomplete choices carry a pal *id* as their value, but Discord lets a user
submit whatever they typed without picking a suggestion, so every command that
takes a pal name has to cope with free text too.
"""

from __future__ import annotations

from typing import Optional

import discord
from discord import app_commands

from palbot import data

AUTOCOMPLETE_LIMIT = 25


async def pal_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    matches = data.search_pals(current, limit=AUTOCOMPLETE_LIMIT)
    return [app_commands.Choice(name=p["name"], value=p["id"]) for p in matches]


async def egg_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    matches = data.search_eggs(current, limit=AUTOCOMPLETE_LIMIT)
    return [app_commands.Choice(name=egg, value=egg) for egg in matches]


def resolve_pal(value: str) -> Optional[dict]:
    """Turn an autocomplete value (a pal id) or a typed name into a pal."""
    pal = data.get_pal(value)
    if pal is not None:
        return pal
    matches = data.search_pals(value, limit=1)
    return matches[0] if matches else None


def resolve_egg(value: str) -> Optional[str]:
    """Turn an autocomplete value or typed text into a known egg type."""
    if value in data.EGG_TYPES:
        return value
    matches = data.search_eggs(value, limit=1)
    return matches[0] if matches else None


def not_found_message(name: str) -> str:
    return (
        f"Couldn't find a pal matching '{name}'. "
        "Try typing part of the name and picking one of the suggestions."
    )
