import asyncio
import os
import sys
from datetime import datetime
from sqlalchemy import text, select

# Adjust path for backend app imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import engine, AsyncSessionLocal
from app.models.user_bug_report import UserBugReport, UserFeedback


async def migrate_and_verify():
    print("=" * 60)
    print("PHASE 1 MIGRATION: UserFeedback & UserBugReport Schema Extension")
    print("=" * 60)

    # 1. Apply DDL statements
    async with engine.begin() as conn:
        print("[1/4] Applying column migrations to 'user_bug_reports'...")
        ddl_statements = [
            "ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS report_type VARCHAR(32) DEFAULT 'bug' NOT NULL;",
            "ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS admin_reply_text TEXT NULL;",
            "ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS admin_replied_by BIGINT NULL;",
            "ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS replied_at TIMESTAMP NULL;",
            "ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS reward_type VARCHAR(32) NULL;",
            "ALTER TABLE user_bug_reports ADD COLUMN IF NOT EXISTS voice_file_id VARCHAR(256) NULL;",
            "CREATE INDEX IF NOT EXISTS ix_user_bug_reports_type ON user_bug_reports (report_type);",
            "CREATE INDEX IF NOT EXISTS ix_user_bug_reports_created ON user_bug_reports (created_at DESC);",
        ]
        for stmt in ddl_statements:
            try:
                await conn.execute(text(stmt))
                print(f"  ✓ Executed: {stmt.split()[0:4]}")
            except Exception as e:
                print(f"  ! Notice on '{stmt[:35]}...': {e}")

    # 2. Inspect columns from database
    print("\n[2/4] Inspecting table columns...")
    async with AsyncSessionLocal() as session:
        is_postgres = "postgresql" in str(session.bind.url)
        if is_postgres:
            col_query = text("""
                SELECT column_name, data_type, is_nullable, column_default 
                FROM information_schema.columns 
                WHERE table_name = 'user_bug_reports'
                ORDER BY ordinal_position;
            """)
            res = await session.execute(col_query)
            cols = res.fetchall()
            found_cols = [c[0] for c in cols]
            print(f"  Found {len(found_cols)} columns in Supabase PostgreSQL:")
            for col in cols:
                if col[0] in ["id", "report_type", "category", "status", "admin_reply_text", "admin_replied_by", "reward_type"]:
                    print(f"    - {col[0]} ({col[1]}, default={col[3]})")
        else:
            res = await session.execute(text("PRAGMA table_info(user_bug_reports);"))
            cols = res.fetchall()
            found_cols = [c[1] for c in cols]
            print(f"  Found {len(found_cols)} columns in SQLite:")
            for col in cols:
                print(f"    - {col[1]} ({col[2]})")

        assert "report_type" in found_cols, "report_type column missing!"
        assert "admin_reply_text" in found_cols, "admin_reply_text column missing!"
        assert "admin_replied_by" in found_cols, "admin_replied_by column missing!"
        assert "replied_at" in found_cols, "replied_at column missing!"
        assert "reward_type" in found_cols, "reward_type column missing!"
        print("  ✓ All 5 new columns verified present in schema!")

    # 3. Test ORM Model functionality (Insert & Query suggestion + complaint)
    print("\n[3/4] Testing ORM model insert and round-trip query...")
    async with AsyncSessionLocal() as session:
        # Create a test suggestion
        suggestion = UserFeedback(
            telegram_id=843508714,
            report_type="suggestion",
            category="general",
            description="Test taklif: Musobaqalarga do'stlar jamoaviy reytingini kiritishni taklif qilaman.",
            status="pending",
            admin_notes="Test suggestion record",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        session.add(suggestion)

        # Create a test complaint
        complaint = UserFeedback(
            telegram_id=843508714,
            report_type="complaint",
            category="wheel",
            description="Test shikoyat: Omad barabanida tushgan sovg'a kechikib aks etdi.",
            status="pending",
            admin_notes="Test complaint record",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        session.add(complaint)

        await session.commit()
        await session.refresh(suggestion)
        await session.refresh(complaint)
        
        s_id = suggestion.id
        c_id = complaint.id
        print(f"  ✓ Inserted suggestion #{s_id} (type='{suggestion.report_type}')")
        print(f"  ✓ Inserted complaint #{c_id} (type='{complaint.report_type}')")

        # Query back by report_type
        stmt_s = select(UserFeedback).where(UserFeedback.report_type == "suggestion", UserFeedback.id == s_id)
        res_s = await session.execute(stmt_s)
        fetched_s = res_s.scalar_one()
        assert fetched_s.report_type == "suggestion"
        print(f"  ✓ Successfully queried suggestion #{fetched_s.id}: '{fetched_s.description[:40]}...'")

        # Test simulating two-way admin reply
        fetched_s.admin_reply_text = "Taklifingiz ko'rib chiqildi, yangi yangilanishga kiritamiz!"
        fetched_s.admin_replied_by = 843508714
        fetched_s.replied_at = datetime.utcnow()
        fetched_s.status = "plan_approved"
        fetched_s.reward_type = "idea_bounty"
        fetched_s.reward_granted = True
        fetched_s.reward_coins = 50
        await session.commit()
        print(f"  ✓ Simulated admin two-way reply & idea bounty on #{s_id}")

        # 4. Clean up test records
        print("\n[4/4] Cleaning up test records...")
        await session.delete(suggestion)
        await session.delete(complaint)
        await session.commit()
        print(f"  ✓ Cleaned up test records #{s_id} and #{c_id}.")

    print("\n" + "=" * 60)
    print("✅ PHASE 1 VERIFICATION COMPLETE: Schema & ORM 100% READY!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(migrate_and_verify())
