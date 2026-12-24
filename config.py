
import os

TOKEN = os.getenv("DISCORD_TOKEN")

BOT_NAME = "PRISON WARDEN"

if not TOKEN:
    raise ValueError(
        "Missing DISCORD_TOKEN environment variable"
    )
