import os
import discord
from aiohttp import web
from discord.ext import commands
from database import PrisonDatabase

intents = discord.Intents.default()
intents.members = True

EXTENSIONS = (
    "cogs.warden",
    "cogs.inmate",
    "cogs.system",
    "cogs.extras",
)


class PrisonBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)
        self.db = PrisonDatabase("data/prison.db")
        self._runner: web.AppRunner | None = None

    async def _start_health_server(self):
        app = web.Application()
        app.router.add_get("/", lambda request: web.Response(text="OK"))
        runner = web.AppRunner(app)
        await runner.setup()
        port = int(os.environ.get("PORT", 10000))
        site = web.TCPSite(runner, "0.0.0.0", port)
        await site.start()
        self._runner = runner

    async def setup_hook(self):
        os.makedirs("data", exist_ok=True)
        await self.db.init()
        for ext in EXTENSIONS:
            await self.load_extension(ext)
        await self.tree.sync()
        await self._start_health_server()

    async def close(self):
        if self._runner:
            await self._runner.cleanup()
        await super().close()


bot = PrisonBot()


def _get_token() -> str:
    token = os.environ.get("DISCORD_TOKEN")
    if token:
        return token
    try:
        import config  # type: ignore
        return getattr(config, "DISCORD_TOKEN", "") or getattr(config, "TOKEN", "")
    except ImportError:
        return ""


if __name__ == "__main__":
    bot_token = _get_token()
    if not bot_token:
        raise RuntimeError("Thiếu DISCORD_TOKEN trong biến môi trường hoặc config.py")
    bot.run(bot_token)
