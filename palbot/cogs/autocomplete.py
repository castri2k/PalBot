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


async def drop_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    matches = data.search_drops(current, limit=AUTOCOMPLETE_LIMIT)
    return [app_commands.Choice(name=item, value=item) for item in matches]


def resolve_drop(value: str) -> Optional[str]:
    """Turn an autocomplete value or typed text into a known drop item."""
    if value in data.DROP_ITEMS:
        return value
    matches = data.search_drops(value, limit=1)
    return matches[0] if matches else None


# Discord rejects a choice whose value is longer than this, which caps how long
# an owned-pal list can grow while still being autocompletable.
CHOICE_VALUE_LIMIT = 100


def split_pal_list(value: str) -> list[str]:
    """Split a comma-separated pal list into non-empty, stripped fragments."""
    return [fragment.strip() for fragment in value.split(",") if fragment.strip()]


def resolve_pal_list(value: str) -> tuple[list[dict], list[str]]:
    """Resolve a comma-separated pal list into (pals, unrecognised fragments).

    Duplicates are collapsed -- owning two of something changes nothing here.
    """
    pals: dict[str, dict] = {}
    unknown: list[str] = []
    for fragment in split_pal_list(value):
        pal = resolve_pal(fragment)
        if pal is None:
            unknown.append(fragment)
        else:
            pals[pal["id"]] = pal
    return list(pals.values()), unknown


async def pal_list_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    """Autocomplete the last entry of a comma-separated list, keeping the rest.

    Discord only ever hands back the whole field, so each suggestion has to be
    the full list with the final fragment completed.
    """
    head, _, tail = current.rpartition(",")
    prefix = f"{head.strip()}, " if head.strip() else ""
    already = {p.lower() for p in split_pal_list(head)}

    choices: list[app_commands.Choice[str]] = []
    for pal in data.search_pals(tail.strip(), limit=AUTOCOMPLETE_LIMIT * 2):
        if pal["name"].lower() in already:
            continue
        value = f"{prefix}{pal['name']}"
        if len(value) > CHOICE_VALUE_LIMIT:
            continue
        choices.append(app_commands.Choice(name=value[:100], value=value))
        if len(choices) == AUTOCOMPLETE_LIMIT:
            break
    return choices


def not_found_message(name: str) -> str:
    return (
        f"Couldn't find a pal matching '{name}'. "
        "Try typing part of the name and picking one of the suggestions."
    )
