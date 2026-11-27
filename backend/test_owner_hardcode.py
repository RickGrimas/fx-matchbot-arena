import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.session import init_db, AsyncSessionLocal
from app.models.admin_user import AdminUser
from app.bot.handlers.superadmin_ai import is_super_admin
from sqlalchemy import select

async def test_owner():
    print("Testing Owner Hardcode Setup...")
    await init_db()

    # 1. Verify in database
    async with AsyncSessionLocal() as session:
        stmt = select(AdminUser).where(AdminUser.telegram_id == 843508714)
        res = await session.execute(stmt)
        owner = res.scalar_one_or_none()
        assert owner is not None, "Owner 843508714 was not seeded!"
        assert owner.role == "super_admin", f"Expected super_admin, got {owner.role}"
        assert owner.is_active is True, "Owner is not active!"
        assert owner.has_permission("*"), "Owner does not have wildcard permission!"
        print(f"PASSED DB Verification: ID={owner.id}, TG={owner.telegram_id}, Role={owner.role}, FullName='{owner.full_name}'")

    # 2. Verify is_super_admin handler
    check = await is_super_admin(843508714)
    assert check is True, "is_super_admin(843508714) returned False!"
    print("PASSED Bot handler verification: is_super_admin(843508714) == True")

    print("\nALL OWNER HARDCODE TESTS PASSED (100%)!\n")

if __name__ == "__main__":
    asyncio.run(test_owner())
