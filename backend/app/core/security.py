import asyncio
import base64
import hmac
import hashlib
import json
import secrets
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Optional, Callable, Any
import bcrypt
import jwt
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db

security_scheme = HTTPBearer(auto_error=False)


class InMemoryRateLimiter:
    """Thread/asyncio-safe sliding-window rate limiter for sensitive endpoints with auto memory cleanup."""
    def __init__(self):
        self._requests: dict[str, list[float]] = {}
        self._lock = asyncio.Lock()
        self._check_counter = 0

    async def check(self, key: str, max_requests: int, window_seconds: int) -> bool:
        now = time.time()
        cutoff = now - window_seconds
        async with self._lock:
            self._check_counter += 1
            # Periodic RAM garbage collection: purge stale keys every 200 requests
            if self._check_counter >= 200:
                self._check_counter = 0
                stale_keys = [k for k, ts in self._requests.items() if not ts or ts[-1] < cutoff]
                for k in stale_keys:
                    del self._requests[k]
                if len(self._requests) > 10000:
                    for k in list(self._requests.keys())[:2500]:
                        self._requests.pop(k, None)

            timestamps = self._requests.setdefault(key, [])
            while timestamps and timestamps[0] < cutoff:
                timestamps.pop(0)
            if len(timestamps) >= max_requests:
                return False
            timestamps.append(now)
            return True


rate_limiter = InMemoryRateLimiter()


def get_client_ip(request: Request) -> str:
    """Extract real client IP considering reverse-proxy headers (Cloudflare, Render, Nginx)."""
    cf_connecting_ip = request.headers.get("cf-connecting-ip")
    if cf_connecting_ip:
        return cf_connecting_ip.strip()

    x_forwarded_for = request.headers.get("x-forwarded-for")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()

    x_real_ip = request.headers.get("x-real-ip")
    if x_real_ip:
        return x_real_ip.strip()

    if request.client:
        return request.client.host

    return "unknown"


def get_rate_limit_identity(request: Request) -> str:
    """
    Extract cryptographically verified identity for rate limiting to prevent CGNAT IP collisions
    while blocking spoofed Bearer token / query-param rate-limit bypass attacks.
    """
    auth = request.headers.get("authorization")
    if auth and auth.startswith("Bearer "):
        token = auth[7:].strip()
        try:
            payload_data = jwt.decode(
                token,
                settings.JWT_SECRET,
                algorithms=[settings.JWT_ALGORITHM],
            )
            user_id = payload_data.get("sub") or payload_data.get("telegram_id")
            if user_id:
                return f"usr_{user_id}"
        except Exception:
            pass

    return f"ip_{get_client_ip(request)}"


def check_rate_limit(max_requests: int = 60, window_seconds: int = 60) -> Callable:
    """Dependency factory: sliding window rate limiter per player identity/IP + route."""
    async def rate_limit_dependency(request: Request):
        identity = get_rate_limit_identity(request)
        endpoint = request.url.path
        key = f"{identity}:{endpoint}"
        allowed = await rate_limiter.check(key, max_requests, window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Juda ko'p so'rovlar yuborildi. Iltimos {window_seconds} soniyadan keyin qayta urining."
            )
        return True
    return rate_limit_dependency


def validate_telegram_init_data(
    init_data: str,
    bot_token: str | None = None,
    max_age_seconds: int = 86400,
) -> dict:
    """
    Validate Telegram WebApp initData string using HMAC-SHA256 and auth_date freshness.
    Returns parsed dictionary of data if valid, raises ValueError if invalid or expired.
    """
    token = bot_token or settings.BOT_TOKEN
    if not token:
        raise ValueError("Bot token is missing")

    parsed_data = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
    if "hash" not in parsed_data:
        raise ValueError("Hash is missing from initData")

    received_hash = parsed_data.pop("hash")
    
    # Sort keys alphabetically and construct data_check_string
    data_check_arr = [f"{k}={v}" for k, v in sorted(parsed_data.items())]
    data_check_string = "\n".join(data_check_arr)

    # Compute secret key and hash
    secret_key = hmac.new(b"WebAppData", token.encode("utf-8"), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Invalid initData signature")

    # Prevent Replay Attacks: validate auth_date freshness (default 24h window, 5m clock skew tolerance)
    auth_date_raw = parsed_data.get("auth_date")
    if auth_date_raw is not None:
        try:
            auth_ts = int(auth_date_raw)
        except (ValueError, TypeError):
            raise ValueError("Invalid auth_date in initData")
        now_ts = int(time.time())
        if max_age_seconds > 0 and (now_ts - auth_ts > max_age_seconds or auth_ts > now_ts + 300):
            raise ValueError("Expired initData: auth_date is too old")
    elif settings.ENVIRONMENT.lower() == "production":
        raise ValueError("Missing auth_date in initData")

    # Parse user field if present
    if "user" in parsed_data:
        try:
            parsed_data["user"] = json.loads(parsed_data["user"])
        except json.JSONDecodeError:
            pass

    return parsed_data


def hash_password(password: str) -> str:
    """Hash password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def verify_stealth_passkey(plain_key: str, stored_value: Optional[str]) -> bool:
    """
    Verify Secret Room stealth passkey against bcrypt hash or legacy plaintext.
    When a custom key exists in DB (stored_value), fallback to settings.SECRET_ROOM_KEY is strictly disabled.
    """
    if not plain_key:
        return False
    target = stored_value.strip() if (stored_value and stored_value.strip()) else settings.SECRET_ROOM_KEY
    if not target:
        return False
    if target.startswith(("$2b$", "$2a$", "$2y$")):
        return verify_password(plain_key, target)
    return hmac.compare_digest(plain_key.encode("utf-8"), target.encode("utf-8"))


def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None
) -> str:
    """Create a signed JWT token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT token."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
            headers={"WWW-Authenticate": "Bearer"}
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token signature",
            headers={"WWW-Authenticate": "Bearer"}
        )


def generate_otp_code(length: int = 6) -> str:
    """Generate a cryptographically secure 6-digit numeric OTP code."""
    return "".join(secrets.choice("0123456789") for _ in range(length))


def generate_compliant_password(length: int = 10) -> str:
    """Generate a cryptographically secure password guaranteed to satisfy all complexity rules."""
    import string
    uppers = string.ascii_uppercase
    lowers = string.ascii_lowercase
    digits = string.digits
    symbols = "!@#$%^&*-_"

    pwd = [
        secrets.choice(uppers),
        secrets.choice(lowers),
        secrets.choice(digits),
        secrets.choice(symbols)
    ]
    all_chars = uppers + lowers + digits + symbols
    for _ in range(max(length - 4, 4)):
        pwd.append(secrets.choice(all_chars))
    secrets.SystemRandom().shuffle(pwd)
    return "".join(pwd)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db)
):
    """
    Dependency: Extract, decode and verify Player JWT token.
    Returns authenticated User model instance.
    """
    from app.models.user import User

    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autentifikatsiya talab qilinadi: Bearer token taqdim etilmadi",
            headers={"WWW-Authenticate": "Bearer"}
        )

    payload = decode_access_token(credentials.credentials)
    if payload.get("type") == "otp_pending" or payload.get("token_scope") == "otp_pending":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="2FA OTP tasdiqlanmagan vaqtinchalik token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    raw_sub = payload.get("sub")
    telegram_id: Optional[int] = payload.get("telegram_id")

    user_id: Optional[int] = int(raw_sub) if raw_sub and str(raw_sub).isdigit() else None
    if not user_id and not telegram_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yaroqsiz token ma'lumotlari",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = None
    if user_id:
        query = select(User).where(User.id == user_id)
        result = await db.execute(query)
        user = result.scalar_one_or_none()

    if not user and (telegram_id or user_id):
        fallback_tg = telegram_id or user_id
        query = select(User).where(User.telegram_id == fallback_tg)
        result = await db.execute(query)
        user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Foydalanuvchi akkaunti topilmadi"
        )

    if user.is_banned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akkauntingiz qoidabuzarlik sababli bloklangan"
        )

    user._token_payload = payload
    return user


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db)
):
    """Optional player authentication dependency."""
    if not credentials or not credentials.credentials:
        return None
    try:
        return await get_current_user(credentials, db)
    except HTTPException:
        return None


async def get_current_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db)
):
    """Dependency: Extract, verify JWT token and return authenticated AdminUser object."""
    from app.models.admin_user import AdminUser

    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"}
        )

    payload = decode_access_token(credentials.credentials)

    # Strict Domain Separation: reject player tokens and 2FA pending tokens
    token_scope = payload.get("token_scope")
    token_type = payload.get("type")
    token_role = payload.get("role")
    if (
        token_type == "otp_pending"
        or token_scope in ("player", "otp_pending")
        or token_role not in ("super_admin", "sub_admin")
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Valid administrator token required"
        )

    raw_sub = payload.get("sub")
    admin_id: Optional[int] = int(raw_sub) if raw_sub and str(raw_sub).isdigit() else None
    telegram_id: Optional[int] = payload.get("telegram_id")
    
    if not admin_id and not telegram_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials payload"
        )

    # Load admin user from database
    query = select(AdminUser).where(AdminUser.id == admin_id)
    result = await db.execute(query)
    admin = result.scalar_one_or_none()

    if not admin or not admin.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin account is inactive or not found"
        )

    # Cross-verify telegram_id if present in token payload to prevent ID collision
    if telegram_id is not None and int(admin.telegram_id) != int(telegram_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin identity mismatch"
        )

    # Attach token payload info to admin object for quick access
    admin._token_payload = payload
    return admin


def require_permission(perm_key: str) -> Callable:
    """Dependency factory: require a specific permission key or super_admin status."""
    async def permission_checker(admin = Depends(get_current_admin)):
        if admin.role == "super_admin":
            return admin
        if not admin.has_permission(perm_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Missing required permission '{perm_key}'"
            )
        return admin
    return permission_checker


async def require_super_admin(admin = Depends(get_current_admin)):
    """Dependency: Require super_admin role."""
    if admin.role != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Only Super Administrators can perform this action"
        )
    return admin


async def require_secret_room_access(admin = Depends(get_current_admin)):
    """Dependency: Require stealth_master access level for the Secret Room."""
    if admin.role != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    access_level = getattr(admin, "_token_payload", {}).get("access_level")
    if access_level != "stealth_master":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Secret Room authentication key required"
        )
    return admin


# In-memory cache for maintenance mode to eliminate redundant DB queries on high-frequency routes
_maintenance_cache = None
_maintenance_cache_time = 0.0

def invalidate_maintenance_cache():
    global _maintenance_cache, _maintenance_cache_time
    _maintenance_cache = None
    _maintenance_cache_time = 0.0

async def check_maintenance_mode(db: AsyncSession):
    """Enforce platform-wide killswitch if maintenance mode is active (cached for 15s)."""
    global _maintenance_cache, _maintenance_cache_time
    import time
    now = time.time()
    if now - _maintenance_cache_time < 15.0 and _maintenance_cache is not None:
        m_data = _maintenance_cache
    else:
        from app.models.system_setting import SystemSetting
        import json
        stmt = select(SystemSetting.value_json).where(SystemSetting.key == "maintenance_mode")
        res = await db.execute(stmt)
        val = res.scalar_one_or_none()
        m_data = None
        if val:
            try:
                m_data = json.loads(val) if isinstance(val, str) else val
            except Exception:
                m_data = None
        _maintenance_cache = m_data
        _maintenance_cache_time = now

    if isinstance(m_data, dict) and m_data.get("enabled"):
        reason = m_data.get("reason") or "Platformada texnik profilaktika ishlari olib borilmoqda."
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"TEXNIK ISHLAR: {reason}"
        )


async def log_admin_action(
    db: AsyncSession,
    action: str,
    target: Optional[str] = None,
    details: Optional[Any] = None,
    admin_id: Optional[int] = None,
    admin_name: Optional[str] = None,
    ip_address: Optional[str] = None,
    **kwargs
):
    """Log admin action to admin_audit_logs (crash-proof with flexible kwargs)."""
    from app.models.admin_user import AdminAuditLog
    import json
    
    if not target and "target_entity" in kwargs:
        t_id = kwargs.get("target_id", "")
        target = f"{kwargs['target_entity']}:{t_id}"
    elif not target and "target_id" in kwargs:
        target = str(kwargs.get("target_id"))
        
    if not ip_address and "request" in kwargs:
        req = kwargs.get("request")
        if req and hasattr(req, "client") and req.client:
            ip_address = req.client.host

    details_str = json.dumps(details) if isinstance(details, (dict, list)) else (str(details) if details is not None else None)
    log_entry = AdminAuditLog(
        admin_id=admin_id,
        admin_name=admin_name,
        action=action,
        target=target,
        details=details_str,
        ip_address=ip_address
    )
    db.add(log_entry)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
