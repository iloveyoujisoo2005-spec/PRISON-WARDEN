import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands
from cogs._helpers import is_warden


class SystemCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _admin_guard(self, interaction: discord.Interaction) -> bool:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return False
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Chỉ Quản trị viên mới dùng được lệnh này.", ephemeral=True)
            return False
        return True

    @app_commands.command(name="setup", description="Thiết lập role, kênh và khu vực nhà tù")
    async def setup(
        self,
        interaction: discord.Interaction,
        prison_role: discord.Role,
        warden_role: discord.Role,
        prison_channel: discord.TextChannel,
        log_channel: discord.TextChannel,
        court_channel: discord.TextChannel | None = None,
    ):
        if not await self._admin_guard(interaction):
            return
        await self.bot.db.upsert_config(
            interaction.guild.id,
            prison_role_id=prison_role.id,
            warden_role_id=warden_role.id,
            prison_channel_id=prison_channel.id,
            log_channel_id=log_channel.id,
            court_channel_id=court_channel.id if court_channel else None,
        )
        await interaction.response.send_message("✅ Đã lưu thiết lập nhà tù.")

    @app_commands.command(name="cauhinh", description="Cấu hình tự động thả và thời gian giam mặc định")
    async def cauhinh(self, interaction: discord.Interaction, auto_release: bool, default_sentence_min: int):
        if not await self._admin_guard(interaction):
            return
        await self.bot.db.upsert_config(
            interaction.guild.id,
            auto_release=1 if auto_release else 0,
            default_sentence_min=max(1, default_sentence_min),
        )
        await interaction.response.send_message(f"✅ Auto thả: `{auto_release}` | Án mặc định: `{default_sentence_min}` phút.")

    @app_commands.command(name="taonhiemvu", description="Tạo nhiệm vụ lao động")
    async def taonhiemvu(self, interaction: discord.Interaction, title: str, reward_points: int = 10, reduction_min: int = 5):
        if not await is_warden(interaction, self.bot.db):
            await interaction.response.send_message("❌ Không có quyền.", ephemeral=True)
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            cur = await db.execute(
                "INSERT INTO tasks (guild_id, title, reward_points, reduction_min) VALUES (?, ?, ?, ?)",
                (interaction.guild.id, title, reward_points, reduction_min),
            )
            tid = cur.lastrowid
            await db.commit()
        await interaction.response.send_message(f"🛠️ Đã tạo nhiệm vụ **#{tid}**: {title}")

    @app_commands.command(name="xoanhiemvu", description="Xóa nhiệm vụ lao động")
    async def xoanhiemvu(self, interaction: discord.Interaction, task_id: int):
        if not await is_warden(interaction, self.bot.db):
            await interaction.response.send_message("❌ Không có quyền.", ephemeral=True)
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute("DELETE FROM tasks WHERE guild_id=? AND id=?", (interaction.guild.id, task_id))
            await db.commit()
        await interaction.response.send_message(f"🗑️ Đã xóa nhiệm vụ **#{task_id}**.")

    @app_commands.command(name="themluat", description="Thêm nội quy nhà tù")
    async def themluat(self, interaction: discord.Interaction, content: str):
        if not await self._admin_guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            cur = await db.execute("INSERT INTO rules (guild_id, content) VALUES (?, ?)", (interaction.guild.id, content))
            rid = cur.lastrowid
            await db.commit()
        await interaction.response.send_message(f"📌 Đã thêm luật **#{rid}**.")

    @app_commands.command(name="sualuat", description="Sửa nội quy nhà tù")
    async def sualuat(self, interaction: discord.Interaction, rule_id: int, content: str):
        if not await self._admin_guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute("UPDATE rules SET content=? WHERE guild_id=? AND id=?", (content, interaction.guild.id, rule_id))
            await db.commit()
        await interaction.response.send_message(f"✏️ Đã cập nhật luật **#{rule_id}**.")

    @app_commands.command(name="xemluat", description="Xem toàn bộ nội quy (quản lý)")
    async def xemluat(self, interaction: discord.Interaction):
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT id, content FROM rules WHERE guild_id=? ORDER BY id ASC", (interaction.guild.id,))
            rows = await cur.fetchall()
        if not rows:
            await interaction.response.send_message("Chưa có nội quy.")
            return
        await interaction.response.send_message("\n".join(f"`#{r['id']}` {r['content']}" for r in rows))

    @app_commands.command(name="nhatky", description="Xem nhật ký hoạt động gần đây")
    async def nhatky(self, interaction: discord.Interaction, limit: int = 10):
        if not await is_warden(interaction, self.bot.db):
            await interaction.response.send_message("❌ Không có quyền.", ephemeral=True)
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT command_name, detail FROM audit_logs WHERE guild_id=? ORDER BY id DESC LIMIT ?",
                (interaction.guild.id, min(20, max(1, limit))),
            )
            rows = await cur.fetchall()
        if not rows:
            await interaction.response.send_message("Chưa có nhật ký.")
            return
        await interaction.response.send_message("\n".join(f"• `/{r['command_name']}`: {r['detail']}" for r in rows))

    @app_commands.command(name="kiemtra", description="Kiểm tra trạng thái bot")
    async def kiemtra(self, interaction: discord.Interaction):
        latency_ms = round(self.bot.latency * 1000)
        cfg = await self.bot.db.get_config(interaction.guild.id)
        await interaction.response.send_message(
            f"🟢 Bot online | Ping: **{latency_ms}ms** | Role tù nhân: `{cfg.get('prison_role_id')}` | Log: `{cfg.get('log_channel_id')}`"
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(SystemCog(bot))
