import time
import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands
from cogs._helpers import format_remaining, is_warden, write_log


class WardenCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _guard(self, interaction: discord.Interaction) -> bool:
        if not await is_warden(interaction, self.bot.db):
            await interaction.response.send_message("❌ Bạn không có quyền Quản ngục.", ephemeral=True)
            return False
        return True

    @app_commands.command(name="bat", description="Bắt thành viên vi phạm")
    async def bat(self, interaction: discord.Interaction, member: discord.Member, reason: str):
        if not await self._guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                "INSERT INTO punishments (guild_id, user_id, kind, detail, issued_by, active, created_at) VALUES (?, ?, 'arrest', ?, ?, 1, ?)",
                (interaction.guild.id, member.id, reason, interaction.user.id, time.time()),
            )
            await db.commit()
        await self.bot.db.add_violation(interaction.guild.id, member.id, "bat", reason, interaction.user.id)
        await write_log(self.bot, interaction.guild, self.bot.db, interaction.user.id, "bat", f"Bắt {member.mention} — Lý do: {reason}")
        await interaction.response.send_message(f"👮 Đã bắt {member.mention}. Lý do: **{reason}**")

    @app_commands.command(name="giam", description="Đưa thành viên vào tù")
    async def giam(self, interaction: discord.Interaction, member: discord.Member, minutes: int, reason: str):
        if not await self._guard(interaction):
            return
        expires_at = time.time() + max(1, minutes) * 60
        cfg = await self.bot.db.get_config(interaction.guild.id)
        role = interaction.guild.get_role(cfg.get("prison_role_id") or 0)
        if role:
            await member.add_roles(role, reason=f"Giam giữ: {reason}")

        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                """
                INSERT INTO inmates (guild_id, user_id, status, reason, jailed_by, expires_at)
                VALUES (?, ?, 'jailed', ?, ?, ?)
                ON CONFLICT(guild_id, user_id) DO UPDATE SET
                    status='jailed', reason=excluded.reason, jailed_by=excluded.jailed_by, expires_at=excluded.expires_at
                """,
                (interaction.guild.id, member.id, reason, interaction.user.id, expires_at),
            )
            await db.commit()

        await self.bot.db.add_violation(interaction.guild.id, member.id, "giam", f"{minutes} phút — {reason}", interaction.user.id)
        await write_log(self.bot, interaction.guild, self.bot.db, interaction.user.id, "giam", f"Giam {member.mention} {minutes} phút ({reason})")
        await interaction.response.send_message(f"🔒 Đã giam {member.mention} trong **{minutes} phút**. Lý do: {reason}")

    @app_commands.command(name="tha", description="Thả tù nhân")
    async def tha(self, interaction: discord.Interaction, member: discord.Member, note: str = "Mãn hạn / được thả"):
        if not await self._guard(interaction):
            return
        cfg = await self.bot.db.get_config(interaction.guild.id)
        role = interaction.guild.get_role(cfg.get("prison_role_id") or 0)
        if role and role in member.roles:
            await member.remove_roles(role, reason=note)

        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                "UPDATE inmates SET status='released', expires_at=NULL WHERE guild_id=? AND user_id=?",
                (interaction.guild.id, member.id),
            )
            await db.commit()
        await write_log(self.bot, interaction.guild, self.bot.db, interaction.user.id, "tha", f"Thả {member.mention} ({note})")
        await interaction.response.send_message(f"🔓 Đã thả {member.mention}. Ghi chú: {note}")

    @app_commands.command(name="phat", description="Giao hình phạt")
    async def phat(self, interaction: discord.Interaction, member: discord.Member, detail: str):
        if not await self._guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            cur = await db.execute(
                "INSERT INTO punishments (guild_id, user_id, kind, detail, issued_by, active, created_at) VALUES (?, ?, 'fine', ?, ?, 1, ?)",
                (interaction.guild.id, member.id, detail, interaction.user.id, time.time()),
            )
            pid = cur.lastrowid
            await db.commit()
        await self.bot.db.add_violation(interaction.guild.id, member.id, "phat", detail, interaction.user.id)
        await write_log(self.bot, interaction.guild, self.bot.db, interaction.user.id, "phat", f"Phạt #{pid} cho {member.mention}: {detail}")
        await interaction.response.send_message(f"⚖️ Đã giao hình phạt **#{pid}** cho {member.mention}: {detail}")

    @app_commands.command(name="huy_phat", description="Hủy hình phạt theo ID")
    async def huy_phat(self, interaction: discord.Interaction, punishment_id: int):
        if not await self._guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute("UPDATE punishments SET active=0 WHERE guild_id=? AND id=?", (interaction.guild.id, punishment_id))
            await db.commit()
        await write_log(self.bot, interaction.guild, self.bot.db, interaction.user.id, "huy_phat", f"Hủy hình phạt #{punishment_id}")
        await interaction.response.send_message(f"✅ Đã hủy hình phạt **#{punishment_id}**.")

    @app_commands.command(name="giam_an", description="Giảm thời gian giam (phút)")
    async def giam_an(self, interaction: discord.Interaction, member: discord.Member, minutes: int):
        if not await self._guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                "UPDATE inmates SET expires_at = COALESCE(expires_at, ?) - ? WHERE guild_id=? AND user_id=?",
                (time.time(), minutes * 60, interaction.guild.id, member.id),
            )
            await db.commit()
        await write_log(self.bot, interaction.guild, self.bot.db, interaction.user.id, "giam_an", f"Giảm {minutes} phút cho {member.mention}")
        await interaction.response.send_message(f"📉 Đã giảm **{minutes} phút** án cho {member.mention}.")

    @app_commands.command(name="gia_han", description="Gia hạn thời gian giam (phút)")
    async def gia_han(self, interaction: discord.Interaction, member: discord.Member, minutes: int):
        if not await self._guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            await db.execute(
                "UPDATE inmates SET expires_at = COALESCE(expires_at, ?) + ? WHERE guild_id=? AND user_id=?",
                (time.time(), minutes * 60, interaction.guild.id, member.id),
            )
            await db.commit()
        await write_log(self.bot, interaction.guild, self.bot.db, interaction.user.id, "gia_han", f"Gia hạn +{minutes} phút cho {member.mention}")
        await interaction.response.send_message(f"📈 Đã gia hạn thêm **{minutes} phút** cho {member.mention}.")

    @app_commands.command(name="tracu", description="Tra cứu hồ sơ tù nhân")
    async def tracu(self, interaction: discord.Interaction, member: discord.Member):
        if not await self._guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM inmates WHERE guild_id=? AND user_id=?", (interaction.guild.id, member.id))
            row = await cur.fetchone()
        if not row:
            await interaction.response.send_message(f"Không có hồ sơ giam giữ cho {member.mention}.", ephemeral=True)
            return
        embed = discord.Embed(title=f"🪪 Hồ sơ: {member.display_name}", color=discord.Color.orange())
        embed.add_field(name="Trạng thái", value=row["status"], inline=True)
        embed.add_field(name="Thời hạn còn lại", value=format_remaining(row["expires_at"]), inline=True)
        embed.add_field(name="Điểm lao động", value=str(row["work_points"]), inline=True)
        embed.add_field(name="Lý do", value=row["reason"] or "—", inline=False)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="danhsach", description="Xem danh sách tù nhân đang bị giam")
    async def danhsach(self, interaction: discord.Interaction):
        if not await self._guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM inmates WHERE guild_id=? AND status='jailed'", (interaction.guild.id,))
            rows = await cur.fetchall()
        if not rows:
            await interaction.response.send_message("Hiện không có tù nhân nào đang bị giam.")
            return
        lines = [f"• <@{r['user_id']}> — còn {format_remaining(r['expires_at'])} ({r['reason'] or 'không rõ'})" for r in rows[:25]]
        await interaction.response.send_message("**🔒 Danh sách tù nhân:**\n" + "\n".join(lines))

    @app_commands.command(name="lichsu", description="Xem lịch sử vi phạm của thành viên")
    async def lichsu(self, interaction: discord.Interaction, member: discord.Member):
        if not await self._guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM violations WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 10",
                (interaction.guild.id, member.id),
            )
            rows = await cur.fetchall()
        if not rows:
            await interaction.response.send_message(f"{member.mention} chưa có lịch sử vi phạm.")
            return
        lines = [f"`#{r['id']}` [{r['action']}] {r['reason']}" for r in rows]
        await interaction.response.send_message(f"**📜 Lịch sử vi phạm của {member.mention}:**\n" + "\n".join(lines))

    @app_commands.command(name="thongke", description="Thống kê hoạt động nhà tù")
    async def thongke(self, interaction: discord.Interaction):
        if not await self._guard(interaction):
            return
        async with aiosqlite.connect(self.bot.db.path) as db:
            jailed = (await (await db.execute("SELECT COUNT(*) FROM inmates WHERE guild_id=? AND status='jailed'", (interaction.guild.id,))).fetchone())[0]
            violations = (await (await db.execute("SELECT COUNT(*) FROM violations WHERE guild_id=?", (interaction.guild.id,))).fetchone())[0]
            active_pun = (await (await db.execute("SELECT COUNT(*) FROM punishments WHERE guild_id=? AND active=1", (interaction.guild.id,))).fetchone())[0]
        embed = discord.Embed(title="📊 Thống kê nhà tù", color=discord.Color.green())
        embed.add_field(name="Đang bị giam", value=str(jailed))
        embed.add_field(name="Hình phạt đang hiệu lực", value=str(active_pun))
        embed.add_field(name="Tổng vi phạm ghi nhận", value=str(violations))
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(WardenCog(bot))
