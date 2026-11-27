import os
import logging
from typing import AsyncGenerator
from sqlalchemy import text, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from app.core.config import settings

logger = logging.getLogger("fxtdm.db")

# Fix connection scheme for SQLAlchemy asyncpg if user provided standard postgresql://
db_url = settings.DATABASE_URL
if db_url.startswith("postgresql://"):
    db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)
elif db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql+asyncpg://", 1)

# Primary Engine setup with high-concurrency connection pooling (for up to 1000 users)
is_postgres = "postgresql" in db_url
engine_kwargs = {
    "echo": (settings.ENVIRONMENT == "development"),
    "future": True,
    "pool_pre_ping": True,
}

if is_postgres:
    engine_kwargs.update({
        "pool_size": 20,
        "max_overflow": 30,
        "pool_timeout": 30,
        "pool_recycle": 300,
        "connect_args": {
            "statement_cache_size": 0,
            "prepared_statement_cache_size": 0,
            "command_timeout": 15,
        }
    })

engine = create_async_engine(db_url, **engine_kwargs)

_active_sessionmaker = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# Status info for health check
db_status_info = "connected (PostgreSQL)"


class _SessionMakerProxy:
    """Proxy object so that any existing imports of AsyncSessionLocal dynamically delegate to the active engine."""
    def __call__(self, *args, **kwargs):
        return _active_sessionmaker(*args, **kwargs)


AsyncSessionLocal = _SessionMakerProxy()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with _active_sessionmaker() as session:
        try:
            yield session
        finally:
            await session.close()


async def seed_dev_admins(session: AsyncSession) -> None:
    """
    Seed default dev accounts:
    - Super Admin: 123456789 (password: admin123)
    - Sub-Admin: 987654321 (Ali Hakam, password: subadmin123)
    - Sub-Admin: 998877665 (Test Inspector, password: subadmin123)
    """
    from app.models.admin_user import AdminUser, AdminPermission
    from app.core.security import hash_password, verify_password

    # 1. Primary Root Owner & Super Admin (843508714)
    stmt_owner = select(AdminUser).where(AdminUser.telegram_id == 843508714)
    res_owner = await session.execute(stmt_owner)
    root_owner = res_owner.scalar_one_or_none()

    if not root_owner:
        root_owner = AdminUser(
            telegram_id=843508714,
            username="owner_fx",
            full_name="Bosh Administrator (Tizim Egasi)",
            password_hash=hash_password("admin123"),
            role="super_admin",
            is_active=True
        )
        session.add(root_owner)
        await session.flush()
        session.add(AdminPermission(
            admin_id=root_owner.id,
            permission_key="*",
            is_enabled=True
        ))
        await session.commit()
    else:
        root_owner.role = "super_admin"
        root_owner.is_active = True
        has_wildcard = any(p.permission_key == "*" for p in root_owner.permissions)
        if not has_wildcard:
            session.add(AdminPermission(
                admin_id=root_owner.id,
                permission_key="*",
                is_enabled=True
            ))
        await session.commit()

    # 2. Secondary Dev Super Admin (123456789)
    stmt = select(AdminUser).where(AdminUser.telegram_id == 123456789)
    res = await session.execute(stmt)
    super_admin = res.scalar_one_or_none()

    if not super_admin:
        super_admin = AdminUser(
            telegram_id=123456789,
            username="super_admin",
            full_name="Super Administrator",
            password_hash=hash_password("admin123"),
            role="super_admin",
            is_active=True
        )
        session.add(super_admin)
        await session.flush()
        session.add(AdminPermission(
            admin_id=super_admin.id,
            permission_key="*",
            is_enabled=True
        ))
        await session.commit()
    else:
        # Keep existing custom password, ensure role is active
        super_admin.role = "super_admin"
        super_admin.is_active = True
        await session.commit()

    # 3. Sub-Admins
    dev_users = [
        {
            "telegram_id": 987654321,
            "username": "ali_hakam",
            "full_name": "Ali Hakam",
            "permissions": [
                "can_manage_spin_decoy",
                "can_manage_bot",
                "can_manage_slideshow",
                "can_manage_rules"
            ]
        },
        {
            "telegram_id": 998877665,
            "username": "test_inspector",
            "full_name": "Test Inspector",
            "permissions": [
                "can_manage_spin_decoy",
                "can_manage_bot"
            ]
        }
    ]

    for dev in dev_users:
        stmt = select(AdminUser).where(AdminUser.telegram_id == dev["telegram_id"])
        res = await session.execute(stmt)
        admin = res.scalar_one_or_none()

        if not admin:
            admin = AdminUser(
                telegram_id=dev["telegram_id"],
                username=dev["username"],
                full_name=dev["full_name"],
                password_hash=hash_password("subadmin123"),
                role="sub_admin",
                is_active=True
            )
            session.add(admin)
            await session.flush()

            for perm_key in dev["permissions"]:
                session.add(AdminPermission(
                    admin_id=admin.id,
                    permission_key=perm_key,
                    is_enabled=True
                ))
            await session.commit()
        else:
            # Preserve user-customized password (Strict Rule 5 compliance)
            existing_perms_stmt = select(AdminPermission).where(AdminPermission.admin_id == admin.id)
            existing_perms_res = await session.execute(existing_perms_stmt)
            existing_perms = {p.permission_key: p for p in existing_perms_res.scalars().all()}

            for perm_key in dev["permissions"]:
                if perm_key not in existing_perms:
                    session.add(AdminPermission(
                        admin_id=admin.id,
                        permission_key=perm_key,
                        is_enabled=True
                    ))
                elif not existing_perms[perm_key].is_enabled:
                    existing_perms[perm_key].is_enabled = True

            await session.commit()


# Backward compatibility alias
seed_dev_subadmins = seed_dev_admins


SQLITE_COLUMN_MIGRATIONS = [
    ("users", "phone_number", "VARCHAR(32)", "NULL"),
    ("users", "bonus_spins", "INTEGER", "0"),
    ("users", "daily_spins_count", "INTEGER", "0"),
    ("users", "daily_spins_reset_at", "DATETIME", "NULL"),
    ("users", "coins", "INTEGER", "0"),
    ("users", "energy", "INTEGER", "3000"),
    ("users", "daily_taps_count", "INTEGER", "0"),
    ("users", "daily_refills_used", "INTEGER", "0"),
    ("users", "last_energy_updated_at", "DATETIME", "NULL"),
    ("users", "daily_taps_reset_at", "DATETIME", "NULL"),
    ("users", "daily_coach_queries_count", "INTEGER", "0"),
    ("users", "daily_coach_queries_reset_at", "DATETIME", "NULL"),
    ("users", "referred_by_id", "BIGINT", "NULL"),
    ("users", "referral_status", "VARCHAR(20)", "'none'"),
    ("users", "referral_rewarded", "BOOLEAN", "0"),
    ("users", "referrals_count", "INTEGER", "0"),
    ("users", "referral_coins_earned", "INTEGER", "0"),
    ("users", "referral_spins_earned", "INTEGER", "0"),
    ("users", "is_bot", "BOOLEAN", "0"),
    ("users", "lifetime_coins", "INTEGER", "0"),
    ("users", "tournament_referrals", "INTEGER", "0"),
    ("seasons", "prize_1st", "VARCHAR(128)", "'1800 UC'"),
    ("seasons", "prize_2nd", "VARCHAR(128)", "'660 UC'"),
    ("seasons", "prize_3rd", "VARCHAR(128)", "'325 UC'"),
    ("seasons", "total_coins_collected", "INTEGER", "0"),
    ("season_leaderboard_snapshots", "pubg_id", "VARCHAR(32)", "NULL"),
    ("season_leaderboard_snapshots", "phone_number", "VARCHAR(32)", "NULL"),
    ("season_leaderboard_snapshots", "first_name", "VARCHAR(128)", "NULL"),
    ("season_leaderboard_snapshots", "coins_collected", "INTEGER", "0"),
    ("season_leaderboard_snapshots", "tournament_referrals", "INTEGER", "0"),
    ("season_leaderboard_snapshots", "total_referrals", "INTEGER", "0"),
    ("season_leaderboard_snapshots", "prize_won", "VARCHAR(128)", "NULL"),
    ("prize_catalog", "tier", "VARCHAR(16)", "'normal'"),
    ("prize_catalog", "default_weight", "REAL", "1.0"),
    ("prize_catalog", "daily_max_drop", "INTEGER", "-1"),
    ("prize_catalog", "weekly_max_drop", "INTEGER", "-1"),
    ("prize_catalog", "monthly_max_drop", "INTEGER", "-1"),
    ("spin_rewards_secret", "tier", "VARCHAR(16)", "'normal'"),
    ("spin_rewards_secret", "weekly_max_drop", "INTEGER", "-1"),
    ("spin_rewards_secret", "current_week_drops", "INTEGER", "0"),
    ("spin_rewards_secret", "last_week_reset_at", "DATETIME", "NULL"),
    ("spin_rewards_secret", "monthly_max_drop", "INTEGER", "-1"),
    ("spin_rewards_secret", "current_month_drops", "INTEGER", "0"),
    ("spin_rewards_secret", "last_month_reset_at", "DATETIME", "NULL"),
    ("spin_rewards_decoy", "tier", "VARCHAR(16)", "'normal'"),
    ("user_bug_reports", "voice_file_id", "VARCHAR(256)", "NULL"),
]


async def _sync_sqlite_columns(conn) -> None:
    """Safely add missing SQLite columns and indexes to existing tables."""
    for tbl, col, col_type, default_val in SQLITE_COLUMN_MIGRATIONS:
        info_res = await conn.execute(text(f"PRAGMA table_info({tbl})"))
        cols = [r[1] for r in info_res.fetchall()]
        if cols and col not in cols:
            if default_val == "NULL":
                await conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN {col} {col_type} NULL;"))
            else:
                await conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN {col} {col_type} DEFAULT {default_val} NOT NULL;"))
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_referred_by_id ON users (referred_by_id);"))
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_phone_number ON users (phone_number);"))
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_leaderboard ON users (is_banned, is_bot, coins DESC);"))
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_system_settings_key ON system_settings (key);"))


async def ensure_active_season(session: AsyncSession) -> None:
    """
    Ensure at least one active tournament/competition exists in the seasons catalog.
    If no active season is set, create or activate Musobaqa #1 with default prize pool and a 14-day window.
    """
    try:
        from datetime import datetime, timedelta
        from app.models.season import Season
        from sqlalchemy import select, func

        stmt = select(Season).where(Season.is_active == True)
        res = await session.execute(stmt)
        active = res.scalar_one_or_none()

        if not active:
            # Check total seasons count - only initialize Musobaqa #1 on a fresh/empty database!
            # If seasons already exist and none is active, respect the admin's off-season/paused state.
            count_stmt = select(func.count(Season.id))
            count_res = await session.execute(count_stmt)
            total_count = count_res.scalar_one() or 0

            if total_count == 0:
                now = datetime.utcnow()
                new_season = Season(
                    number=1,
                    name="Musobaqa #1",
                    theme_code="genesis",
                    status="active",
                    is_active=True,
                    start_date=now,
                    end_date=now + timedelta(days=14),
                    prize_1st="1800 UC",
                    prize_2nd="660 UC",
                    prize_3rd="325 UC",
                    total_participants=0,
                    total_coins_collected=0,
                    total_coins_rewarded=0,
                    total_matches=0,
                )
                session.add(new_season)
                await session.commit()
                logger.info(f"Initialized initial tournament '{new_season.name}' (ID: {new_season.id}, Ends: {new_season.end_date})")
    except Exception as e:
        logger.warning(f"Active tournament check notice: {e}")


async def init_db() -> None:
    """
    Test database connection during application lifespan startup.
    If the remote PostgreSQL (Supabase) is unavailable or paused (ENOTFOUND),
    and we are in development environment, smoothly fallback to a local SQLite database
    so that local testing, dev accounts and the admin panel function without HTTP 500 errors.
    """
    global engine, _active_sessionmaker, db_status_info

    is_connected = False
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        is_connected = True
        is_sqlite_active = engine.dialect.name == "sqlite"
        db_status_info = "connected (SQLite)" if is_sqlite_active else "connected (PostgreSQL)"
        logger.info(f"Successfully connected to primary {engine.dialect.name} database.")

        # Ensure schema tables and columns are synchronized
        try:
            from app.models import Base
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                if is_sqlite_active:
                    await _sync_sqlite_columns(conn)
                else:
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS bonus_spins INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_spins_count INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_spins_reset_at TIMESTAMP NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS coins INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS energy INTEGER DEFAULT 3000 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_taps_count INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_refills_used INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_coach_queries_count INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_coach_queries_reset_at TIMESTAMP NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS referred_by_id BIGINT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_status VARCHAR(20) DEFAULT 'none' NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_rewarded BOOLEAN DEFAULT FALSE NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS referrals_count INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_coins_earned INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_spins_earned INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_referred_by_id ON users (referred_by_id);"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_number VARCHAR(32) NULL;"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_phone_number ON users (phone_number);"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS is_bot BOOLEAN DEFAULT FALSE NOT NULL;"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_is_bot ON users (is_bot);"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS lifetime_coins INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS tournament_referrals INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE seasons ADD COLUMN IF NOT EXISTS prize_1st VARCHAR(128) DEFAULT '1800 UC';"))
                    await conn.execute(text("ALTER TABLE seasons ADD COLUMN IF NOT EXISTS prize_2nd VARCHAR(128) DEFAULT '660 UC';"))
                    await conn.execute(text("ALTER TABLE seasons ADD COLUMN IF NOT EXISTS prize_3rd VARCHAR(128) DEFAULT '325 UC';"))
                    await conn.execute(text("ALTER TABLE seasons ADD COLUMN IF NOT EXISTS total_coins_collected INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE season_leaderboard_snapshots ADD COLUMN IF NOT EXISTS pubg_id VARCHAR(32) NULL;"))
                    await conn.execute(text("ALTER TABLE season_leaderboard_snapshots ADD COLUMN IF NOT EXISTS phone_number VARCHAR(32) NULL;"))
                    await conn.execute(text("ALTER TABLE season_leaderboard_snapshots ADD COLUMN IF NOT EXISTS first_name VARCHAR(128) NULL;"))
                    await conn.execute(text("ALTER TABLE season_leaderboard_snapshots ADD COLUMN IF NOT EXISTS coins_collected INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE season_leaderboard_snapshots ADD COLUMN IF NOT EXISTS tournament_referrals INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE season_leaderboard_snapshots ADD COLUMN IF NOT EXISTS total_referrals INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE season_leaderboard_snapshots ADD COLUMN IF NOT EXISTS prize_won VARCHAR(128) NULL;"))
                    await conn.execute(text("UPDATE users SET lifetime_coins = coins WHERE (lifetime_coins = 0 OR lifetime_coins IS NULL) AND coins > 0;"))
                    await conn.execute(text("ALTER TABLE prize_catalog ADD COLUMN IF NOT EXISTS tier VARCHAR(16) DEFAULT 'normal' NOT NULL;"))
                    await conn.execute(text("ALTER TABLE prize_catalog ADD COLUMN IF NOT EXISTS default_weight FLOAT DEFAULT 1.0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE prize_catalog ADD COLUMN IF NOT EXISTS daily_max_drop INTEGER DEFAULT -1 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE prize_catalog ADD COLUMN IF NOT EXISTS weekly_max_drop INTEGER DEFAULT -1 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE prize_catalog ADD COLUMN IF NOT EXISTS monthly_max_drop INTEGER DEFAULT -1 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE spin_rewards_secret ADD COLUMN IF NOT EXISTS tier VARCHAR(16) DEFAULT 'normal' NOT NULL;"))
                    await conn.execute(text("ALTER TABLE spin_rewards_secret ADD COLUMN IF NOT EXISTS weekly_max_drop INTEGER DEFAULT -1 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE spin_rewards_secret ADD COLUMN IF NOT EXISTS current_week_drops INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE spin_rewards_secret ADD COLUMN IF NOT EXISTS last_week_reset_at TIMESTAMP NULL;"))
                    await conn.execute(text("ALTER TABLE spin_rewards_secret ADD COLUMN IF NOT EXISTS monthly_max_drop INTEGER DEFAULT -1 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE spin_rewards_secret ADD COLUMN IF NOT EXISTS current_month_drops INTEGER DEFAULT 0 NOT NULL;"))
                    await conn.execute(text("ALTER TABLE spin_rewards_secret ADD COLUMN IF NOT EXISTS last_month_reset_at TIMESTAMP NULL;"))
                    await conn.execute(text("ALTER TABLE spin_rewards_decoy ADD COLUMN IF NOT EXISTS tier VARCHAR(16) DEFAULT 'normal' NOT NULL;"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_leaderboard ON users (is_banned, is_bot, coins DESC);"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_system_settings_key ON system_settings (key);"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_system_issues_hash ON system_issues (issue_hash);"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_system_issues_status ON system_issues (status, severity);"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_user_bug_reports_status ON user_bug_reports (status);"))
                    await conn.execute(text("ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS report_type VARCHAR(32) DEFAULT 'bug' NOT NULL;"))
                    await conn.execute(text("ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS admin_reply_text TEXT NULL;"))
                    await conn.execute(text("ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS admin_replied_by BIGINT NULL;"))
                    await conn.execute(text("ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS replied_at TIMESTAMP NULL;"))
                    await conn.execute(text("ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS reward_type VARCHAR(32) NULL;"))
                    await conn.execute(text("ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS voice_file_id VARCHAR(256) NULL;"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_user_bug_reports_type ON user_bug_reports (report_type);"))
                    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_user_bug_reports_created ON user_bug_reports (created_at DESC);"))
        except Exception as col_err:
            logger.warning(f"Database column check deferred: {col_err}")
    except Exception as e:
        logger.warning(f"Primary database connection failed: {e}")
        if settings.ENVIRONMENT == "development":
            logger.info("Switching to local SQLite development database (local_fxtdm.db)...")
            db_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                "local_fxtdm.db"
            )
            sqlite_url = f"sqlite+aiosqlite:///{db_path}"
            engine = create_async_engine(sqlite_url, echo=False)
            _active_sessionmaker = async_sessionmaker(
                bind=engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autocommit=False,
                autoflush=False
            )
            try:
                from app.models import Base
                async with engine.begin() as conn:
                    await conn.run_sync(Base.metadata.create_all)
                # Ensure SQLite column sync for task limits
                try:
                    from migrate_sqlite_tasks import migrate_sqlite
                    migrate_sqlite()
                except Exception:
                    pass

                # Ensure SQLite column sync for users and spin tables
                try:
                    async with engine.begin() as conn:
                        await _sync_sqlite_columns(conn)
                except Exception as spin_sync_err:
                    logger.warning(f"SQLite spin tables sync notice: {spin_sync_err}")
                is_connected = True
                db_status_info = "connected (local SQLite dev fallback)"
                logger.info(f"Local SQLite database initialized at {db_path} with all tables.")
            except Exception as schema_err:
                logger.error(f"Failed to create local SQLite schema: {schema_err}")

    # Seed development accounts and spin system if connected
    if is_connected:
        try:
            async with _active_sessionmaker() as session:
                await seed_dev_admins(session)
                try:
                    from app.services.spin_service import seed_spin_system
                    await seed_spin_system(session)
                except Exception as spin_seed_err:
                    logger.warning(f"Spin system seed deferred or error: {spin_seed_err}")
                try:
                    await ensure_active_season(session)
                except Exception as season_seed_err:
                    logger.warning(f"Active tournament seed deferred or error: {season_seed_err}")
            logger.info("Development admin accounts, spin system, and tournament verified successfully.")
        except Exception as seed_err:
            logger.error(f"Error seeding development accounts: {seed_err}")
