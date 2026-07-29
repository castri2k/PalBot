from __future__ import annotations

import os
import traceback

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from palbot import data

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")

_raw_guild_id = os.getenv("GUILD_ID")
try:
    GUILD_ID = int(_raw_guild_id) if _raw_guild_id else None
except ValueError:
    raise SystemExit(
        f"GUILD_ID must be a numeric Discord server id, got {_raw_guild_id!r}. "
        "Fix it in .env, or remove it to sync commands globally."
    )

EXTENSIONS = ["palbot.cogs.pal_info", "palbot.cogs.breeding", "palbot.cogs.lookup"]


class PalBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=discord.Intents.default())

    async def setup_hook(self) -> None:
        data.warm_breeding_cache()

        for extension in EXTENSIONS:
            await self.load_extension(extension)

        if GUILD_ID:
            guild = discord.Object(id=GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            print(f"Synced commands to guild {GUILD_ID}")
        else:
            await self.tree.sync()
            print("Synced commands globally (may take up to an hour to propagate)")


bot = PalBot()


@bot.event
async def on_ready() -> None:
    print(f"Logged in as {bot.user} (id={bot.user.id})")


@bot.tree.error
async def on_app_command_error(
    interaction: discord.Interaction, error: app_commands.AppCommandError
) -> None:
    """Surface unexpected command failures to the user instead of letting the
    interaction silently time out into "The application did not respond"."""
    traceback.print_exception(type(error), error, error.__traceback__)
    message = "Something went wrong handling that command — try again in a moment."
    try:
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)
    except discord.HTTPException:
        pass


def main() -> None:
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN is not set. Copy .env.example to .env and fill it in.")
    bot.run(TOKEN)


if __name__ == "__main__":
    main()
