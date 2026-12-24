import time
import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands
from cogs._helpers import format_remaining


class InmateCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="hoso", description="Xem hồ sơ cá nhân")
    async def hoso(self, interaction: discord.Interaction):
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM inmates WHERE guild_id=? AND user_id=?", (interaction.guild.id, interaction.user.id))
            row = await cur.fetchone()
        if not row:
            await interaction.response.send_message("Bạn hiện không có hồ sơ trong nhà tù.", ephemeral=True)
            return
        embed = discord.Embed(title="🪪 Hồ sơ cá nhân", color=discord.Color.dark_grey())
        embed.add_field(name="Trạng thái", value=row["status"])
        embed.add_field(name="Điểm lao động", value=str(row["work_points"]))
        embed.add_field(name="Nhiệm vụ đã xong", value=str(row["tasks_completed"]))
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="toidanh", description="Xem lý do bị phạt")
    async def toidanh(self, interaction: discord.Interaction):
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT id, kind, detail, active FROM punishments WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 5",
                (interaction.guild.id, interaction.user.id),
            )
            rows = await cur.fetchall()
        if not rows:
            await interaction.response.send_message("Bạn không có hình phạt nào.", ephemeral=True)
            return
        msg = "\n".join(f"`#{r['id']}` ({r['kind']}, {'hiệu lực' if r['active'] else 'đã hủy'}): {r['detail']}" for r in rows)
        await interaction.response.send_message(msg, ephemeral=True)

    @app_commands.command(name="thoihan", description="Xem thời gian giam còn lại")
    async def thoihan(self, interaction: discord.Interaction):
        async with aiosqlite.connect(self.bot.db.path) as db:
            cur = await db.execute(
                "SELECT status, expires_at FROM inmates WHERE guild_id=? AND user_id=?",
                (interaction.guild.id, interaction.user.id),
            )
            row = await cur.fetchone()
        if not row or row[0] != "jailed":
            await interaction.response.send_message("Bạn hiện không bị giam.", ephemeral=True)
            return
        await interaction.response.send_message(f"⏳ Thời gian còn lại: **{format_remaining(row[1])}**", ephemeral=True)

    @app_commands.command(name="nhiemvu", description="Xem nhiệm vụ lao động")
    async def nhiemvu(self, interaction: discord.Interaction):
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM tasks WHERE guild_id=? AND (assigned_user_id IS NULL OR assigned_user_id=?)",
                (interaction.guild.id, interaction.user.id),
            )
            rows = await cur.fetchall()
        if not rows:
            await interaction.response.send_message("Hiện chưa có nhiệm vụ lao động nào.", ephemeral=True)
            return
        msg = "\n".join(f"`#{r['id']}` **{r['title']}** — +{r['reward_points']} điểm, giảm {r['reduction_min']}p" for r in rows)
        await interaction.response.send_message(msg, ephemeral=True)

    @app_commands.command(name="hoanthanh", description="Báo hoàn thành nhiệm vụ lao động")
    async def hoanthanh(self, interaction: discord.Interaction, task_id: int):
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM tasks WHERE guild_id=? AND id=?", (interaction.guild.id, task_id))
            task = await cur.fetchone()
            if not task:
                await interaction.response.send_message("❌ Không tìm thấy nhiệm vụ.", ephemeral=True)
                return
            await db.execute(
                """
                INSERT INTO inmates (guild_id, user_id, status, work_points, tasks_completed, expires_at)
                VALUES (?, ?, 'released', ?, 1, NULL)
                ON CONFLICT(guild_id, user_id) DO UPDATE SET
                    work_points = work_points + ?,
                    tasks_completed = tasks_completed + 1,
                    expires_at = CASE WHEN expires_at IS NOT NULL THEN expires_at - ? ELSE NULL END
                """,
                (
                    interaction.guild.id,
                    interaction.user.id,
                    task["reward_points"],
                    task["reward_points"],
                    task["reduction_min"] * 60,
                ),
            )
            await db.commit()
        await interaction.response.send_message(
            f"✅ Đã ghi nhận hoàn thành **#{task['id']}** (+{task['reward_points']} điểm, giảm {task['reduction_min']} phút)."
        )

    @app_commands.command(name="khieunai", description="Khiếu nại hình phạt")
    async def khieunai(self, interaction: discord.Interaction, content: str):
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                "INSERT INTO appeals (guild_id, user_id, kind, content, created_at) VALUES (?, ?, 'appeal', ?, ?)",
                (interaction.guild.id, interaction.user.id, content, time.time()),
            )
            await db.commit()
        await interaction.response.send_message("📨 Đã gửi đơn khiếu nại lên ban quản ngục.", ephemeral=True)

    @app_commands.command(name="xin_giam_an", description="Xin giảm án")
    async def xin_giam_an(self, interaction: discord.Interaction, reason: str):
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                "INSERT INTO appeals (guild_id, user_id, kind, content, created_at) VALUES (?, ?, 'reduction', ?, ?)",
                (interaction.guild.id, interaction.user.id, reason, time.time()),
            )
            await db.commit()
        await interaction.response.send_message("🙏 Đã gửi yêu cầu xin giảm án.", ephemeral=True)

    @app_commands.command(name="noiquy", description="Xem nội quy nhà tù")
    async def noiquy(self, interaction: discord.Interaction):
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT id, content FROM rules WHERE guild_id=? ORDER BY id ASC", (interaction.guild.id,))
            rows = await cur.fetchall()
        if not rows:
            await interaction.response.send_message("Chưa có nội quy nào được thiết lập.", ephemeral=True)
            return
        msg = "\n".join(f"**{r['id']}.** {r['content']}" for r in rows)
        await interaction.response.send_message(f"**📜 Nội quy nhà tù:**\n{msg}", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(InmateCog(bot))
