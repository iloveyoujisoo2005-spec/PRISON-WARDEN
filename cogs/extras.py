import time
import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands
from cogs._helpers import is_warden, write_log


class ExtrasCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="diemdanh", description="Điểm danh tù nhân hằng ngày")
    async def diemdanh(self, interaction: discord.Interaction):
        now = int(time.time())
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT last_checkin FROM inmates WHERE guild_id=? AND user_id=?",
                (interaction.guild.id, interaction.user.id),
            )
            row = await cur.fetchone()
            if row and now - (row["last_checkin"] or 0) < 86400:
                await interaction.response.send_message("⏳ Bạn đã điểm danh trong 24 giờ qua.", ephemeral=True)
                return
            await db.execute(
                """
                INSERT INTO inmates (guild_id, user_id, status, work_points, last_checkin)
                VALUES (?, ?, 'released', 5, ?)
                ON CONFLICT(guild_id, user_id) DO UPDATE SET
                    work_points = work_points + 5,
                    last_checkin = ?
                """,
                (interaction.guild.id, interaction.user.id, now, now),
            )
            await db.commit()
        await interaction.response.send_message("✅ Điểm danh thành công! Bạn nhận **+5 điểm lao động**.")

    @app_commands.command(name="laodong", description="Thực hiện lao động nhanh")
    async def laodong(self, interaction: discord.Interaction):
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                """
                INSERT INTO inmates (guild_id, user_id, status, work_points, tasks_completed)
                VALUES (?, ?, 'released', 10, 1)
                ON CONFLICT(guild_id, user_id) DO UPDATE SET
                    work_points = work_points + 10,
                    tasks_completed = tasks_completed + 1,
                    expires_at = CASE WHEN expires_at IS NOT NULL THEN expires_at - 180 ELSE NULL END
                """,
                (interaction.guild.id, interaction.user.id),
            )
            await db.commit()
        await interaction.response.send_message("⛏️ Bạn vừa hoàn thành ca lao động: **+10 điểm** và giảm **3 phút** án (nếu có).")

    @app_commands.command(name="thuong", description="Thưởng điểm lao động cho tù nhân")
    async def thuong(
        self,
        interaction: discord.Interaction,
        member: discord.Member,
        points: int,
        reason: str = "Cải tạo tốt",
    ):
        if not await is_warden(interaction, self.bot.db):
            await interaction.response.send_message("❌ Không có quyền.", ephemeral=True)
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                "UPDATE inmates SET work_points = work_points + ? WHERE guild_id=? AND user_id=?",
                (points, interaction.guild.id, member.id),
            )
            await db.commit()
        await write_log(
            self.bot,
            interaction.guild,
            self.bot.db,
            interaction.user.id,
            "thuong",
            f"Thưởng {points} điểm cho {member.mention} ({reason})",
        )
        await interaction.response.send_message(f"🎁 Đã thưởng **{points} điểm** cho {member.mention}. Lý do: {reason}")

    @app_commands.command(name="canhbao", description="Cảnh cáo thành viên")
    async def canhbao(self, interaction: discord.Interaction, member: discord.Member, reason: str):
        if not await is_warden(interaction, self.bot.db):
            await interaction.response.send_message("❌ Không có quyền.", ephemeral=True)
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                "INSERT INTO punishments (guild_id, user_id, kind, detail, issued_by, active, created_at) VALUES (?, ?, 'warn', ?, ?, 1, ?)",
                (interaction.guild.id, member.id, reason, interaction.user.id, time.time()),
            )
            await db.commit()
        await self.bot.db.add_violation(interaction.guild.id, member.id, "canhbao", reason, interaction.user.id)
        await interaction.response.send_message(f"⚠️ Đã cảnh cáo {member.mention}: **{reason}**")

    @app_commands.command(name="tao_phienxu", description="Mở phiên xét xử")
    async def tao_phienxu(self, interaction: discord.Interaction, defendant: discord.Member, charge: str):
        if not await is_warden(interaction, self.bot.db):
            await interaction.response.send_message("❌ Không có quyền.", ephemeral=True)
            return
        cfg = await self.bot.db.get_config(interaction.guild.id)
        ch = interaction.guild.get_channel(cfg.get("court_channel_id") or interaction.channel.id)
        embed = discord.Embed(title="⚖️ PHIÊN XÉT XỬ MỞ", color=discord.Color.gold())
        embed.add_field(name="Bị cáo", value=defendant.mention, inline=True)
        embed.add_field(name="Thẩm phán / Quản ngục", value=interaction.user.mention, inline=True)
        embed.add_field(name="Cáo buộc", value=charge, inline=False)
        msg = await ch.send(embed=embed)
        await msg.add_reaction("👍")
        await msg.add_reaction("👎")
        await interaction.response.send_message(f"✅ Đã mở phiên xét xử tại {ch.mention}.", ephemeral=True)

    @app_commands.command(name="phancong", description="Phân công nhiệm vụ cho tù nhân")
    async def phancong(self, interaction: discord.Interaction, member: discord.Member, task_id: int):
        if not await is_warden(interaction, self.bot.db):
            await interaction.response.send_message("❌ Không có quyền.", ephemeral=True)
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                "UPDATE tasks SET assigned_user_id=? WHERE guild_id=? AND id=?",
                (member.id, interaction.guild.id, task_id),
            )
            await db.commit()
        await interaction.response.send_message(f"📌 Đã phân công nhiệm vụ **#{task_id}** cho {member.mention}.")

    @app_commands.command(name="thanh_tuu", description="Xem thành tích của thành viên")
    async def thanh_tuu(self, interaction: discord.Interaction, member: discord.Member | None = None):
        target = member or interaction.user
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT work_points, tasks_completed FROM inmates WHERE guild_id=? AND user_id=?",
                (interaction.guild.id, target.id),
            )
            row = await cur.fetchone()
        pts = row["work_points"] if row else 0
        done = row["tasks_completed"] if row else 0
        badges = []
        if done >= 1:
            badges.append("🥉 Tân binh lao động")
        if done >= 10:
            badges.append("🥈 Gương mặt cải tạo")
        if pts >= 100:
            badges.append("🥇 Đại gia điểm số")
        await interaction.response.send_message(
            f"🏆 Thành tích của {target.mention}: **{pts} điểm**, **{done} nhiệm vụ**\nDanh hiệu: {', '.join(badges) or 'Chưa có'}"
        )

    @app_commands.command(name="bangxephang", description="Bảng xếp hạng lao động")
    async def bangxephang(self, interaction: discord.Interaction):
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT user_id, work_points, tasks_completed FROM inmates WHERE guild_id=? ORDER BY work_points DESC LIMIT 10",
                (interaction.guild.id,),
            )
            rows = await cur.fetchall()
        if not rows:
            await interaction.response.send_message("Chưa có dữ liệu bảng xếp hạng.")
            return
        lines = [f"**#{i+1}** <@{r['user_id']}> — {r['work_points']} điểm ({r['tasks_completed']} NV)" for i, r in enumerate(rows)]
        await interaction.response.send_message("🏅 **Bảng xếp hạng lao động:**\n" + "\n".join(lines))


async def setup(bot: commands.Bot):
    await bot.add_cog(ExtrasCog(bot))
