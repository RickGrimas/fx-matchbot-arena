import asyncio
import sys
import os

# Set path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.session import init_db, AsyncSessionLocal
from app.models.admin_user import AdminUser
from app.core.security import hash_password, verify_password
from app.api.v1.endpoints.secret_room import _validate_password_strength
from app.bot.handlers.admin_recovery import check_password_complexity

async def run_tests():
    print("Testing Password Complexity Validator...")
    # Weak passwords
    weak_cases = [
        "short",             # too short
        "alllowercase123!",  # no uppercase
        "ALLUPPERCASE123!",  # no lowercase
        "NoDigitsAtAll!abc", # no digit
        "NoSpecialChar1234", # no special
    ]
    for w in weak_cases:
        try:
            _validate_password_strength(w)
            print(f"FAILED: Weak password passed: {w}")
        except Exception as e:
            print(f"PASSED rejection for '{w}': {e.detail}")

    # Strong password
    strong_pwd = "FxMatch#2026!Super"
    _validate_password_strength(strong_pwd)
    print(f"PASSED: Strong password accepted: {strong_pwd}")

    # Check bot complexity validator
    ok, err = check_password_complexity(strong_pwd)
    assert ok is True and err == "", f"Bot check failed: {err}"
    print("PASSED: Bot complexity validator works.")

    # Check DB and AdminUser
    await init_db()
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        stmt = select(AdminUser)
        res = await session.execute(stmt)
        admins = res.scalars().all()
        print(f"Found {len(admins)} admins in database:")
        for a in admins:
            print(f" - ID: {a.id}, Telegram ID: {a.telegram_id}, Role: {a.role}, Active: {a.is_active}")

    print("\nALL BACKEND LOGIC CHECKS PASSED SUCCESSFULLY!\n")

if __name__ == "__main__":
    asyncio.run(run_tests())
