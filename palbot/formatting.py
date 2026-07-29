"""Builds Discord embeds from pal data dicts."""

from __future__ import annotations

import re
from urllib.parse import quote

import discord

from palbot import breeding, data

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

# Keys must match the element names in data/pals.json exactly -- the dataset
# says "Electric" and "Ground", not "Electricity"/"Earth".
TYPE_COLORS: dict[str, discord.Color] = {
    "Fire": discord.Color.from_rgb(240, 101, 63),
    "Water": discord.Color.from_rgb(68, 143, 227),
    "Grass": discord.Color.from_rgb(122, 179, 70),
    "Electric": discord.Color.from_rgb(240, 210, 60),
    "Ice": discord.Color.from_rgb(130, 214, 224),
    "Ground": discord.Color.from_rgb(178, 128, 74),
    "Dark": discord.Color.from_rgb(110, 89, 140),
    "Dragon": discord.Color.from_rgb(150, 90, 220),
    "Neutral": discord.Color.from_rgb(180, 180, 170),
}
DEFAULT_COLOR = discord.Color.light_grey()

FOOTER = "Data: beliarance/palworld-kb — Palworld 1.0"

# Discord's hard caps; overflowing either one makes the API reject the message.
FIELD_VALUE_LIMIT = 1024
EMBED_TITLE_LIMIT = 256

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


def truncate_field(value: str, limit: int = FIELD_VALUE_LIMIT) -> str:
    """Clip an embed field value to Discord's limit on a line boundary where possible."""
    if len(value) <= limit:
        return value
    clipped = value[: limit - 1]
    if "\n" in clipped:
        clipped = clipped[: clipped.rindex("\n")]
    return clipped + "…"


def pal_display_title(pal: dict) -> str:
    suffix = f"{pal['zukan_index']}{pal['zukan_suffix']}"
    return f"{pal['name']} (#{suffix})"


def pal_color(pal: dict) -> discord.Color:
    if not pal["types"]:
        return DEFAULT_COLOR
    return TYPE_COLORS.get(pal["types"][0], DEFAULT_COLOR)


# Paldeck icons by the wiki's stable Special:FilePath naming convention
# (palworld.wiki.gg is one of the dataset's two scraped sources). Built at
# render time from the pal's display name -- the dataset carries no image
# data of its own. If a name ever stops matching the wiki's file name,
# Discord just shows the embed without a thumbnail.
ICON_URL_BASE = "https://palworld.wiki.gg/wiki/Special:FilePath/"


def pal_icon_url(pal: dict) -> str:
    return ICON_URL_BASE + quote(f"{pal['name'].replace(' ', '_')}_icon.png")


def pal_embed(pal: dict) -> discord.Embed:
    # The 1.0 dataset carries no flavour text, so only set a description when a
    # future refresh actually supplies one -- an unconditional "No description
    # available." on all 288 pals is pure noise.
    embed = discord.Embed(
        title=pal_display_title(pal),
        description=clean_text(pal.get("description", "")) or None,
        color=pal_color(pal),
    )
    embed.set_thumbnail(url=pal_icon_url(pal))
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
        embed.add_field(name="Active Skills", value=truncate_field(lines), inline=False)

    if pal["drops"]:
        embed.add_field(name="Drops", value=truncate_field(", ".join(pal["drops"])), inline=False)

    if pal["ranch_produce"]:
        embed.add_field(name="Ranch Produce", value=", ".join(pal["ranch_produce"]), inline=True)

    if pal["eggs"]:
        embed.add_field(name="Hatches From", value=", ".join(pal["eggs"]), inline=True)

    if pal["regions"]:
        embed.add_field(name="Habitat", value=truncate_field(", ".join(pal["regions"])), inline=False)

    if pal["alpha"]:
        embed.add_field(
            name="Alpha / Boss",
            value=truncate_field("\n".join(f"• {a}" for a in pal["alpha"])),
            inline=False,
        )

    if pal["get_via"]:
        embed.add_field(
            name="How to Obtain",
            value=truncate_field("\n".join(f"• {g}" for g in pal["get_via"][:5])),
            inline=False,
        )

    embed.set_footer(text=FOOTER)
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
LIST_PAGE_SIZE = 20

RARITY_SHORT: dict[str, str] = {"Common": "C", "Rare": "R", "Epic": "E", "Legendary": "L"}


def page_bounds(total_items: int, page: int, page_size: int) -> tuple[int, int, int]:
    """Clamp a page index and return (page, total_pages, start_offset)."""
    total_pages = max(1, (total_items + page_size - 1) // page_size)
    page = max(0, min(page, total_pages - 1))
    return page, total_pages, page * page_size


def _pair_line(pal_a: dict, pal_b: dict) -> str:
    rarity_a = RARITY_SHORT.get(pal_a["rarity"], "?")
    rarity_b = RARITY_SHORT.get(pal_b["rarity"], "?")
    if pal_a["id"] == pal_b["id"]:
        return f"2× **{pal_a['name']}** `{rarity_a}`"
    return f"**{pal_a['name']}** `{rarity_a}` + **{pal_b['name']}** `{rarity_b}`"


def breeding_pairs_embed(
    target: dict,
    pairs: list[tuple[dict, dict]],
    page: int = 0,
    total_unfiltered: int | None = None,
    parent_filter: str = "",
) -> discord.Embed:
    page, total_pages, start = page_bounds(len(pairs), page, PAIRS_PAGE_SIZE)
    chunk = pairs[start : start + PAIRS_PAGE_SIZE]

    if pairs:
        description = f"Found **{len(pairs)}** combination(s) that produce {target['name']}."
        if total_unfiltered is not None and total_unfiltered != len(pairs):
            description += f" (filtered from {total_unfiltered})"
        description += "\nSorted easiest-to-source parents first."
    elif parent_filter:
        description = f"No combination for {target['name']} uses a parent matching '{parent_filter}'."
    else:
        description = f"No breeding combinations found for {target['name']}."

    embed = discord.Embed(
        title=f"Breeding pairs for {target['name']}",
        description=description,
        color=pal_color(target),
    )
    embed.set_thumbnail(url=pal_icon_url(target))
    if parent_filter:
        embed.add_field(name="Filter", value=f"parent contains `{parent_filter}`", inline=False)
    if chunk:
        lines = "\n".join(_pair_line(a, b) for a, b in chunk)
        embed.add_field(name=f"Page {page + 1}/{total_pages}", value=truncate_field(lines), inline=False)
    embed.set_footer(text=f"{FOOTER} · rarity: C/R/E/L")
    return embed


def work_embed(work_key: str, pals: list[dict], min_level: int, page: int = 0) -> discord.Embed:
    label = WORK_LABELS.get(work_key, work_key)
    page, total_pages, start = page_bounds(len(pals), page, LIST_PAGE_SIZE)
    chunk = pals[start : start + LIST_PAGE_SIZE]

    embed = discord.Embed(
        title=f"Best pals for {label}",
        description=(
            f"**{len(pals)}** pal(s) with {label} Lv{min_level} or higher, best first."
            if pals
            else f"No pal has {label} at Lv{min_level} or higher."
        ),
        color=DEFAULT_COLOR,
    )
    if chunk:
        lines = "\n".join(
            f"**Lv{p['work_suitability'][work_key]}** {p['name']} "
            f"`{RARITY_SHORT.get(p['rarity'], '?')}` · {'/'.join(p['types'])}"
            for p in chunk
        )
        embed.add_field(name=f"Page {page + 1}/{total_pages}", value=truncate_field(lines), inline=False)
    embed.set_footer(text=FOOTER)
    return embed


def egg_embed(egg_type: str, pals: list[dict], page: int = 0) -> discord.Embed:
    page, total_pages, start = page_bounds(len(pals), page, LIST_PAGE_SIZE)
    chunk = pals[start : start + LIST_PAGE_SIZE]

    embed = discord.Embed(
        title=f"Hatches from {egg_type}",
        description=(
            f"**{len(pals)}** pal(s) can hatch from this egg, rarest first."
            if pals
            else f"Nothing hatches from {egg_type} in the current dataset."
        ),
        color=DEFAULT_COLOR,
    )
    if chunk:
        lines = "\n".join(
            f"**{p['name']}** `{RARITY_SHORT.get(p['rarity'], '?')}` · {'/'.join(p['types'])}" for p in chunk
        )
        embed.add_field(name=f"Page {page + 1}/{total_pages}", value=truncate_field(lines), inline=False)
    embed.set_footer(text=FOOTER)
    return embed


def drops_embed(item: str, pals: list[dict], page: int = 0) -> discord.Embed:
    page, total_pages, start = page_bounds(len(pals), page, LIST_PAGE_SIZE)
    chunk = pals[start : start + LIST_PAGE_SIZE]

    embed = discord.Embed(
        title=f"Who drops {item}",
        description=(
            f"**{len(pals)}** pal(s) drop {item}, commonest (easiest to farm) first."
            if pals
            else f"No pal drops {item} in the current dataset."
        ),
        color=DEFAULT_COLOR,
    )
    if chunk:
        lines = "\n".join(
            f"**{p['name']}** `{RARITY_SHORT.get(p['rarity'], '?')}` · {'/'.join(p['types'])}"
            + (" 🧺" if item in p["ranch_produce"] else "")
            for p in chunk
        )
        embed.add_field(name=f"Page {page + 1}/{total_pages}", value=truncate_field(lines), inline=False)
    if any(item in p["ranch_produce"] for p in pals):
        embed.add_field(
            name="🧺 Ranch",
            value="Marked pals also produce this at a Ranch — no combat needed.",
            inline=False,
        )
    embed.set_footer(text=FOOTER)
    return embed


PATH_PAGE_SIZE = 12


def breeding_path_embed(
    target: dict,
    steps: list,
    owned_count: int,
    page: int = 0,
    used_starters: list[dict] | None = None,
) -> discord.Embed:
    page, total_pages, start = page_bounds(len(steps), page, PATH_PAGE_SIZE)
    chunk = steps[start : start + PATH_PAGE_SIZE]

    embed = discord.Embed(title=f"Breeding path to {target['name']}", color=pal_color(target))
    embed.set_thumbnail(url=pal_icon_url(target))
    embed.description = (
        f"**{len(steps)}** breeding step(s) from your {owned_count} pal(s)."
        if len(steps) != 1
        else f"**1** breeding step from your {owned_count} pal(s)."
    )
    if len(steps) > 8:
        embed.description += (
            "\nThat's a long route — add more pals to `owned` and it'll usually get much shorter."
        )

    if used_starters:
        embed.add_field(
            name="Starting from",
            value=truncate_field(", ".join(p["name"] for p in used_starters)),
            inline=False,
        )

    if chunk:
        lines = "\n".join(
            f"**{start + i + 1}.** {s.parent_a['name']} + {s.parent_b['name']} → **{s.child['name']}**"
            for i, s in enumerate(chunk)
        )
        embed.add_field(name=f"Steps {page + 1}/{total_pages}", value=truncate_field(lines), inline=False)

    embed.set_footer(text=f"{FOOTER} · shortest route found, not guaranteed minimal")
    return embed


def _stat_line(label: str, value_a: int, value_b: int) -> str:
    marker_a = " ⬆" if value_a > value_b else ""
    marker_b = " ⬆" if value_b > value_a else ""
    return f"{label}: **{value_a}**{marker_a} vs **{value_b}**{marker_b}"


def compare_embed(pal_a: dict, pal_b: dict) -> discord.Embed:
    embed = discord.Embed(
        title=f"{pal_a['name']} vs {pal_b['name']}",
        color=pal_color(pal_a),
    )
    embed.add_field(
        name=pal_display_title(pal_a),
        value=f"{'/'.join(pal_a['types']) or 'Unknown'} · {pal_a['rarity']} · Size {pal_a['size']}",
        inline=True,
    )
    embed.add_field(
        name=pal_display_title(pal_b),
        value=f"{'/'.join(pal_b['types']) or 'Unknown'} · {pal_b['rarity']} · Size {pal_b['size']}",
        inline=True,
    )

    stats_a, stats_b = pal_a["stats"], pal_b["stats"]
    embed.add_field(
        name="Base Stats",
        value="\n".join(
            [
                _stat_line("HP", stats_a["hp"], stats_b["hp"]),
                _stat_line("Attack", stats_a["attack"], stats_b["attack"]),
                _stat_line("Defense", stats_a["defense"], stats_b["defense"]),
            ]
        ),
        inline=False,
    )

    work_keys = sorted(set(pal_a["work_suitability"]) | set(pal_b["work_suitability"]))
    if work_keys:
        lines = []
        for key in work_keys:
            level_a = pal_a["work_suitability"].get(key, 0)
            level_b = pal_b["work_suitability"].get(key, 0)
            lines.append(_stat_line(WORK_LABELS.get(key, key), level_a, level_b))
        embed.add_field(name="Work Suitability", value=truncate_field("\n".join(lines)), inline=False)

    embed.add_field(
        name="Combi Rank",
        value=f"{pal_a['combi_rank']} vs {pal_b['combi_rank']}",
        inline=True,
    )
    embed.add_field(
        name="Bred together they make",
        value=f"**{breeding.compute_child(pal_a['id'], pal_b['id'])['name']}**",
        inline=True,
    )
    embed.set_footer(text=FOOTER)
    return embed
