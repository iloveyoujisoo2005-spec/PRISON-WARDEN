import time
import aiosqlite


class PrisonDatabase:
    def __init__(self, path: str = "data/prison.db"):
        self.path = path

    async def init(self):
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(
                """
                CREATE TABLE IF NOT EXISTS guild_config (
                    guild_id INTEGER PRIMARY KEY,
                    prison_role_id INTEGER,
                    warden_role_id INTEGER,
                    prison_channel_id INTEGER,
                    log_channel_id INTEGER,
                    court_channel_id INTEGER,
                    auto_release INTEGER DEFAULT 1,
                    default_sentence_min INTEGER DEFAULT 30
                );

                CREATE TABLE IF NOT EXISTS inmates (
                    guild_id INTEGER,
                    user_id INTEGER,
                    status TEXT DEFAULT 'jailed',
                    reason TEXT,
                    jailed_by INTEGER,
                    expires_at REAL,
                    work_points INTEGER DEFAULT 0,
                    tasks_completed INTEGER DEFAULT 0,
                    last_checkin INTEGER DEFAULT 0,
                    PRIMARY KEY (guild_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS punishments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER,
                    user_id INTEGER,
                    kind TEXT,
                    detail TEXT,
                    issued_by INTEGER,
                    active INTEGER DEFAULT 1,
                    created_at REAL
                );

                CREATE TABLE IF NOT EXISTS violations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER,
                    user_id INTEGER,
                    action TEXT,
                    reason TEXT,
                    staff_id INTEGER,
                    created_at REAL
                );

                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER,
                    title TEXT,
                    reward_points INTEGER DEFAULT 10,
                    reduction_min INTEGER DEFAULT 5,
                    assigned_user_id INTEGER
                );

                CREATE TABLE IF NOT EXISTS rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER,
                    content TEXT
                );

                CREATE TABLE IF NOT EXISTS appeals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER,
                    user_id INTEGER,
                    kind TEXT,
                    content TEXT,
                    status TEXT DEFAULT 'pending',
                    created_at REAL
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER,
                    actor_id INTEGER,
                    command_name TEXT,
                    detail TEXT,
                    created_at REAL
                );
                """
            )
            await db.commit()

    async def get_config(self, guild_id: int) -> dict:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM guild_config WHERE guild_id = ?", (guild_id,))
            row = await cur.fetchone()
            return dict(row) if row else {"guild_id": guild_id, "auto_release": 1, "default_sentence_min": 30}

    async def upsert_config(self, guild_id: int, **kwargs):
        current = await self.get_config(guild_id)
        current.update(kwargs)
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO guild_config (
                    guild_id, prison_role_id, warden_role_id, prison_channel_id,
                    log_channel_id, court_channel_id, auto_release, default_sentence_min
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(guild_id) DO UPDATE SET
                    prison_role_id=excluded.prison_role_id,
                    warden_role_id=excluded.warden_role_id,
                    prison_channel_id=excluded.prison_channel_id,
                    log_channel_id=excluded.log_channel_id,
                    court_channel_id=excluded.court_channel_id,
                    auto_release=excluded.auto_release,
                    default_sentence_min=excluded.default_sentence_min
                """,
                (
                    guild_id,
                    current.get("prison_role_id"),
                    current.get("warden_role_id"),
                    current.get("prison_channel_id"),
                    current.get("log_channel_id"),
                    current.get("court_channel_id"),
                    current.get("auto_release", 1),
                    current.get("default_sentence_min", 30),
                ),
            )
            await db.commit()

    async def add_violation(self, guild_id: int, user_id: int, action: str, reason: str, staff_id: int):
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO violations (guild_id, user_id, action, reason, staff_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (guild_id, user_id, action, reason, staff_id, time.time()),
            )
            await db.commit()

    async def add_audit(self, guild_id: int, actor_id: int, command_name: str, detail: str):
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO audit_logs (guild_id, actor_id, command_name, detail, created_at) VALUES (?, ?, ?, ?, ?)",
                (guild_id, actor_id, command_name, detail, time.time()),
            )
            await db.commit()
