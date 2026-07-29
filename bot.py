from __future__ import annotations

import os

import discord
from discord.ext import commands
from dotenv import load_dotenv

from palbot import data

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = os.getenv("GUILD_ID")

EXTENSIONS = ["palbot.cogs.pal_info", "palbot.cogs.breeding", "palbot.cogs.lookup"]


class PalBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=discord.Intents.default())

    async def setup_hook(self) -> None:
        data.warm_breeding_cache()

        for extension in EXTENSIONS:
            await self.load_extension(extension)

        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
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


def main() -> None:
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN is not set. Copy .env.example to .env and fill it in.")
    bot.run(TOKEN)


if __name__ == "__main__":
    main()
