import time
import discord
from database import PrisonDatabase


async def is_warden(interaction: discord.Interaction, db: PrisonDatabase) -> bool:
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return False
    if interaction.user.guild_permissions.administrator:
        return True
    cfg = await db.get_config(interaction.guild.id)
    warden_role_id = cfg.get("warden_role_id")
    return bool(warden_role_id and any(r.id == warden_role_id for r in interaction.user.roles))


async def write_log(bot, guild: discord.Guild, db: PrisonDatabase, actor_id: int, cmd: str, detail: str):
    await db.add_audit(guild.id, actor_id, cmd, detail)
    cfg = await db.get_config(guild.id)
    ch_id = cfg.get("log_channel_id")
    if ch_id:
        ch = guild.get_channel(ch_id)
        if isinstance(ch, discord.TextChannel):
            embed = discord.Embed(
                title=f"📋 Nhật ký: /{cmd}",
                description=detail,
                color=discord.Color.blurple(),
                timestamp=discord.utils.utcnow(),
            )
            await ch.send(embed=embed)


def format_remaining(expires_at: float | None) -> str:
    if not expires_at:
        return "Không xác định"
    diff = int(expires_at - time.time())
    if diff <= 0:
        return "Đã hết hạn (chờ thả)"
    hours, rem = divmod(diff, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours}g {minutes}p {seconds}s"
