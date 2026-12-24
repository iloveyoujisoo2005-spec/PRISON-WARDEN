
import discord
from discord.ext import commands

from config import TOKEN, BOT_NAME
from database import initialize_database


class PrisonBot(commands.Bot):

    def __init__(self):
        intents = discord.Intents.default()

        super().__init__(
            command_prefix="!",
            intents=intents
        )

    async def setup_hook(self):
        initialize_database()

        await self.tree.sync()

        print("Slash Commands synchronized!")


bot = PrisonBot()


@bot.event
async def on_ready():
    print("=" * 35)
    print(f"{BOT_NAME} ONLINE")
    print(f"Bot: {bot.user}")
    print(f"Servers: {len(bot.guilds)}")
    print("=" * 35)


@bot.tree.command(
    name="ping",
    description="Check prison bot status"
)
async def ping(interaction: discord.Interaction):

    await interaction.response.send_message(
        "🔒 PRISON WARDEN đang hoạt động!",
        ephemeral=True
    )


bot.run(TOKEN)
