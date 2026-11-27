import asyncio
from sqlalchemy import text
from app.db.session import engine


async def run_migration():
    print("Running ALTER TABLE migration on Supabase...")
    async with engine.begin() as conn:
        # Phase 2 user updates
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS language VARCHAR(10) NOT NULL DEFAULT 'uz';"))
        await conn.execute(text("ALTER TABLE users ALTER COLUMN pubg_id DROP NOT NULL;"))
        await conn.execute(text("ALTER TABLE users ALTER COLUMN in_game_name DROP NOT NULL;"))
        
        # Phase 4 match updates
        await conn.execute(text("ALTER TABLE matches ADD COLUMN IF NOT EXISTS host_screenshot_url VARCHAR(512);"))
        await conn.execute(text("ALTER TABLE matches ADD COLUMN IF NOT EXISTS guest_screenshot_url VARCHAR(512);"))
        await conn.execute(text("ALTER TABLE matches ADD COLUMN IF NOT EXISTS dispute_reason VARCHAR(512);"))
        await conn.execute(text("ALTER TABLE matches ADD COLUMN IF NOT EXISTS is_afk_reported BOOLEAN NOT NULL DEFAULT FALSE;"))
        await conn.execute(text("ALTER TABLE matches ADD COLUMN IF NOT EXISTS afk_reported_by_id INT REFERENCES users(id) ON DELETE SET NULL;"))
        await conn.execute(text("ALTER TABLE matches ADD COLUMN IF NOT EXISTS expires_at TIMESTAMP WITH TIME ZONE;"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_matches_expires_at ON matches(expires_at);"))
    print("Supabase migration completed successfully!")


if __name__ == "__main__":
    asyncio.run(run_migration())
