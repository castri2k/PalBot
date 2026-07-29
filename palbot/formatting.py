"""Builds Discord embeds from pal data dicts."""

from __future__ import annotations

import re

import discord

from palbot import data

WORK_LABELS: dict[str, str] = {
    "handiwork": "Handiwork",
    "watering": "Watering",
    "planting": "Planting",
    "generating_electricity": "Generating Electricity",
    "gathering": "Gathering",
    "lumbering": "Lumbering",
    "mining": "Mining",
    "oil_extraction": "Oil Extraction",
    "medicine_production": "Medicine Production",
    "cooling": "Cooling",
    "transporting": "Transporting",
    "farming": "Farming",
    "kindling": "Kindling",
}

TYPE_COLORS: dict[str, discord.Color] = {
    "Fire": discord.Color.from_rgb(240, 101, 63),
    "Water": discord.Color.from_rgb(68, 143, 227),
    "Grass": discord.Color.from_rgb(122, 179, 70),
    "Electricity": discord.Color.from_rgb(240, 210, 60),
    "Ice": discord.Color.from_rgb(130, 214, 224),
    "Earth": discord.Color.from_rgb(178, 128, 74),
    "Dark": discord.Color.from_rgb(110, 89, 140),
    "Dragon": discord.Color.from_rgb(150, 90, 220),
    "Neutral": discord.Color.from_rgb(180, 180, 170),
}
DEFAULT_COLOR = discord.Color.light_grey()

_CHARACTER_TAG_RE = re.compile(r"<characterName id=\|([^|]+)\|/>")
_ITEM_TAG_RE = re.compile(r"<itemName id=\|([^|]+)\|/>")
_ANY_TAG_RE = re.compile(r"<[^>]+>")


def clean_text(text: str) -> str:
    if not text:
        return ""

    def resolve_character(match: re.Match) -> str:
        pal = data.get_pal(match.group(1))
        return pal["name"] if pal else match.group(1)

    text = _CHARACTER_TAG_RE.sub(resolve_character, text)
    text = _ITEM_TAG_RE.sub(lambda m: m.group(1), text)
    text = _ANY_TAG_RE.sub("", text)
    return text.replace("\r\n", "\n").strip()


def pal_display_title(pal: dict) -> str:
    suffix = f"{pal['zukan_index']}{pal['zukan_suffix']}"
    return f"{pal['name']} (#{suffix})"


def pal_color(pal: dict) -> discord.Color:
    if not pal["types"]:
        return DEFAULT_COLOR
    return TYPE_COLORS.get(pal["types"][0], DEFAULT_COLOR)


def pal_embed(pal: dict) -> discord.Embed:
    embed = discord.Embed(
        title=pal_display_title(pal),
        description=clean_text(pal.get("description", "")) or "No description available.",
        color=pal_color(pal),
    )
    embed.add_field(name="Type", value=" / ".join(pal["types"]) or "Unknown", inline=True)
    embed.add_field(name="Rarity", value=str(pal["rarity"]), inline=True)
    embed.add_field(name="Size", value=pal["size"], inline=True)
    embed.add_field(name="Combi Rank", value=str(pal["combi_rank"]), inline=True)
    embed.add_field(name="Nocturnal", value="Yes" if pal["nocturnal"] else "No", inline=True)

    stats = pal["stats"]
    embed.add_field(
        name="Base Stats",
        value=(f"HP: **{stats['hp']}**\nAttack: **{stats['attack']}**\nDefense: **{stats['defense']}**"),
        inline=True,
    )

    if pal["work_suitability"]:
        lines = "\n".join(
            f"{WORK_LABELS.get(key, key)} Lv{level}"
            for key, level in sorted(pal["work_suitability"].items(), key=lambda kv: -kv[1])
        )
    else:
        lines = "None"
    embed.add_field(name="Work Suitability", value=lines, inline=True)

    partner = pal["partner_skill"]
    if partner.get("title"):
        embed.add_field(
            name=f"Partner Skill: {partner['title']}",
            value=clean_text(partner.get("description", "")) or "—",
            inline=False,
        )

    if pal["active_skills"]:
        lines = "\n".join(
            f"Lv{s['level_learned']} **{s['name']}**"
            + (f" — {s['element']}, Power {s['power']}, CD {s['cooldown_seconds']}s" if "power" in s else "")
            for s in pal["active_skills"]
        )
        embed.add_field(name="Active Skills", value=lines, inline=False)

    if pal["drops"]:
        embed.add_field(name="Drops", value=", ".join(pal["drops"]), inline=False)

    if pal["ranch_produce"]:
        embed.add_field(name="Ranch Produce", value=", ".join(pal["ranch_produce"]), inline=True)

    if pal["eggs"]:
        embed.add_field(name="Hatches From", value=", ".join(pal["eggs"]), inline=True)

    if pal["get_via"]:
        embed.add_field(name="How to Obtain", value="\n".join(f"• {g}" for g in pal["get_via"][:5]), inline=False)

    embed.set_footer(text="Data: beliarance/palworld-kb — Palworld 1.0")
    return embed


def breeding_result_embed(pal_a: dict, pal_b: dict, child: dict) -> discord.Embed:
    embed = pal_embed(child)
    embed.add_field(
        name="Bred from",
        value=f"{pal_a['name']} + {pal_b['name']}",
        inline=False,
    )
    return embed


PAIRS_PAGE_SIZE = 20


def breeding_pairs_embed(target: dict, pairs: list[tuple[dict, dict]], page: int = 0) -> discord.Embed:
    total_pages = max(1, (len(pairs) + PAIRS_PAGE_SIZE - 1) // PAIRS_PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    start = page * PAIRS_PAGE_SIZE
    chunk = pairs[start : start + PAIRS_PAGE_SIZE]

    embed = discord.Embed(
        title=f"Breeding pairs for {target['name']}",
        description=(
            f"Found **{len(pairs)}** combination(s) that produce {target['name']}."
            if pairs
            else f"No breeding combinations found for {target['name']}."
        ),
        color=pal_color(target),
    )
    if chunk:
        lines = "\n".join(f"{a['name']} + {b['name']}" for a, b in chunk)
        embed.add_field(name=f"Page {page + 1}/{total_pages}", value=lines, inline=False)
    embed.set_footer(text="Data: beliarance/palworld-kb — Palworld 1.0")
    return embed
