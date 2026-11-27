import asyncio
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.parse
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

# Ensure backend directory is in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from app.main import app, ping, ALLOWED_ORIGIN_REGEX
from app.core.security import (
    create_access_token,
    get_current_admin,
    get_current_user,
    get_rate_limit_identity,
    hash_password,
    validate_telegram_init_data,
    verify_stealth_passkey,
)
from app.api.v1.endpoints.admin_auth import verify_admin_otp, _otp_failed_attempts
from app.schemas.admin import AdminOTPVerifyRequest


def _sign_init_data(bot_token: str, auth_date: int) -> str:
    params = {
        "auth_date": str(auth_date),
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        "user": json.dumps({"id": 555777999, "username": "redteam_tester"}),
    }
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    sig = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    params["hash"] = sig
    return urllib.parse.urlencode(params)


async def test_openapi_and_ping_stealth():
    print("\n--- Test 1: OpenAPI /secret Stealth & /ping Sanitization ---")
    schema = app.openapi()
    paths = list(schema.get("paths", {}).keys())
    secret_paths = [p for p in paths if "/secret" in p]
    assert len(secret_paths) == 0, f"Secret paths leaked in OpenAPI schema: {secret_paths}"

    req = MagicMock()
    req.app.state.bot_status = {"configured": True, "started": True, "polling_active": True, "last_error": None}
    ping_res = await ping(req)
    assert "token_prefix" not in ping_res.get("bot", {}), "BOT_TOKEN prefix leaked in /ping!"
    print(f"  ✓ OpenAPI schema contains 0 /secret routes ({len(paths)} public/admin routes).")
    print("  ✓ /ping response does not expose BOT_TOKEN prefix.")


async def test_jwt_domain_separation():
    print("\n--- Test 2: JWT Domain Separation (Player / OTP vs Admin) ---")
    mock_db = MagicMock()
    mock_db.execute = AsyncMock()

    # Player token attempting admin access
    player_token = create_access_token({
        "sub": "1",
        "telegram_id": 111222333,
        "role": "user",
        "token_scope": "player",
    })
    try:
        await get_current_admin(
            credentials=HTTPAuthorizationCredentials(scheme="Bearer", credentials=player_token),
            db=mock_db,
        )
        raise AssertionError("Player JWT was accepted by get_current_admin!")
    except HTTPException as exc:
        assert exc.status_code == 403

    # 2FA pending OTP token attempting admin or user access
    otp_token = create_access_token({
        "sub": "1",
        "telegram_id": 843508714,
        "type": "otp_pending",
        "token_scope": "otp_pending",
    })
    creds_otp = HTTPAuthorizationCredentials(scheme="Bearer", credentials=otp_token)
    for fn in (get_current_admin, get_current_user):
        try:
            await fn(credentials=creds_otp, db=mock_db)
            raise AssertionError(f"otp_pending JWT bypassed {fn.__name__}!")
        except HTTPException as exc:
            assert exc.status_code in (401, 403)

    print("  ✓ Player JWT (sub=1) strictly rejected by Admin routes (HTTP 403).")
    print("  ✓ 2FA otp_pending JWT strictly rejected by both Admin and Player routes.")


def test_stealth_passkey_bcrypt_and_cors():
    print("\n--- Test 3: Bcrypt Stealth Passkey & Strict CORS Origin Regex ---")
    custom_key = "MyUltraSecure!SecretRoom#2027"
    hashed_key = hash_password(custom_key)

    assert verify_stealth_passkey("SecretRoom#2026!FxMatch", hashed_key) is False, (
        "Default fallback SECRET_ROOM_KEY must fail when DB stores custom hash!"
    )
    assert verify_stealth_passkey(custom_key, hashed_key) is True

    # CORS Origin Regex Red-Team assertions
    assert ALLOWED_ORIGIN_REGEX.match("https://evil-hacker.onrender.com") is None, (
        "Evil attacker onrender.com subdomain must NOT match CORS regex!"
    )
    assert ALLOWED_ORIGIN_REGEX.match("https://fxtdm-frontend-y7yx.onrender.com") is not None
    assert ALLOWED_ORIGIN_REGEX.match("https://fxtdm-frontend.onrender.com") is not None
    assert ALLOWED_ORIGIN_REGEX.match("https://web.telegram.org") is not None
    print("  ✓ Stealth passkey enforces bcrypt hash and blocks old default fallback.")
    print("  ✓ CORS regex blocks arbitrary *.onrender.com attacker domains while allowing official origins.")


async def test_otp_burn_and_rate_limit_jwt():
    print("\n--- Test 4: 3-Attempt OTP Burn, Replay Protection & Rate-Limit JWT Check ---")
    # Spoofed unsigned JWT must fall back to IP
    req_spoof = MagicMock()
    req_spoof.headers = {"authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI5OTkifQ.invalid_sig"}
    req_spoof.path_params = {}
    req_spoof.query_params = {"telegram_id": "999"}
    req_spoof.client.host = "203.0.113.77"
    assert get_rate_limit_identity(req_spoof) == "ip_203.0.113.77"

    # Real signed JWT gets isolated usr_ identity
    valid_jwt = create_access_token({"sub": "42", "token_scope": "player"})
    req_real = MagicMock()
    req_real.headers = {"authorization": f"Bearer {valid_jwt}"}
    req_real.path_params = {}
    req_real.query_params = {}
    req_real.client.host = "203.0.113.77"
    assert get_rate_limit_identity(req_real) == "usr_42"

    # Replay Attack on initData (48 hours old)
    test_bot_token = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"
    old_init = _sign_init_data(test_bot_token, int(time.time()) - 48 * 3600)
    try:
        validate_telegram_init_data(old_init, bot_token=test_bot_token)
        raise AssertionError("Expired 48h initData was NOT blocked!")
    except ValueError as exc:
        assert "Expired initData" in str(exc)

    # 3-attempt OTP burn + blocking universal "000000"
    fake_admin = MagicMock()
    fake_admin.telegram_id = 888999000
    fake_admin.otp_code = "918273"
    fake_admin.otp_expires_at = datetime.utcnow() + timedelta(minutes=5)

    mock_db = MagicMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = fake_admin
    mock_db.execute = AsyncMock(return_value=mock_result)
    mock_db.commit = AsyncMock()

    mock_req = MagicMock()
    mock_req.headers = {}
    mock_req.client.host = "127.0.0.1"
    _otp_failed_attempts.pop(fake_admin.telegram_id, None)

    for attempt_code in ("000000", "111111", "222222"):
        try:
            await verify_admin_otp(
                otp_data=AdminOTPVerifyRequest(telegram_id=fake_admin.telegram_id, otp_code=attempt_code),
                request=mock_req,
                db=mock_db,
            )
            raise AssertionError(f"OTP {attempt_code} should have been rejected!")
        except HTTPException as exc:
            assert exc.status_code == 400

    assert fake_admin.otp_code is None, "OTP code was NOT burned after 3 failed attempts!"
    print("  ✓ Spoofed JWT and query-param rate-limit bypasses blocked (fell back to real IP).")
    print("  ✓ Expired 48h initData Replay Attack blocked.")
    print("  ✓ Universal '000000' blocked and OTP burned after 3 failed attempts.")


async def main():
    print("=" * 72)
    print("FX ARENA RED-TEAM CYBERSECURITY HARDENING VERIFICATION SUITE")
    print("=" * 72)
    await test_openapi_and_ping_stealth()
    await test_jwt_domain_separation()
    test_stealth_passkey_bcrypt_and_cors()
    await test_otp_burn_and_rate_limit_jwt()
    print("\n" + "=" * 72)
    print("ALL RED-TEAM SECURITY HARDENING CHECKS PASSED 100%!")
    print("=" * 72)


if __name__ == "__main__":
    asyncio.run(main())
