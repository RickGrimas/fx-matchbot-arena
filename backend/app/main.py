import asyncio
import logging
import re
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.api.v1.router import api_router

logger = logging.getLogger("fxtdm.backend")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager to handle startup/shutdown tasks (e.g., bot polling & match timer sweeper)."""
    # 1. Initialize database and automatic dev fallback if Supabase is offline
    from app.db.session import init_db
    await init_db()

    # 1.1 Initialize Telegram bot dynamic menu cache from DB
    from app.services.bot_menu_service import bot_menu_service
    await bot_menu_service.init_menu()

    # 1.2 Initialize Telegram mandatory channel subscription settings from DB
    from app.services.mandatory_subscription_service import mandatory_sub_service
    await mandatory_sub_service.init_settings()

    # 1.3 Initialize Referral System settings and math engine from DB
    from app.services.referral_service import referral_service
    await referral_service.init_settings()

    # 1.4 Start Matchmaking Sweeper for match timeouts (15-min limit)
    from app.services.matchmaking_service import matchmaking_service
    matchmaking_service.start_sweeper()

    # 2. Start Daily 00:00 midnight wheel rotation scheduler
    from app.services.spin_scheduler import spin_scheduler
    spin_scheduler.start()

    # 2.1 Start Server Billing Alert Scheduler (notifies 843508714 prior to renewal)
    from app.services.billing_alert_service import billing_alert_scheduler

    bot_task = None
    bot_status = {
        "configured": bool(settings.BOT_TOKEN and settings.BOT_TOKEN != "your_bot_token_here"),
        "started": False,
        "polling_active": False,
        "last_error": None
    }
    app.state.bot_status = bot_status

    if bot_status["configured"]:
        try:
            from app.bot.bot import bot, dp
            from aiogram.types import MenuButtonWebApp, WebAppInfo
            logger.info("Initializing Telegram bot in background lifespan...")

            # Start hosting billing alert scheduler with bot instance
            billing_alert_scheduler.start(bot=bot)

            # 1. Clean webhook with safe timeout
            try:
                await asyncio.wait_for(bot.delete_webhook(drop_pending_updates=False), timeout=15.0)
            except Exception as del_err:
                logger.warning(f"delete_webhook warning: {del_err}")

            # 1.1 Fetch and cache active Telegram bot username for referral links
            try:
                bot_me = await asyncio.wait_for(bot.get_me(), timeout=10.0)
                if bot_me and bot_me.username:
                    referral_service.set_bot_username(bot_me.username)
            except Exception as me_err:
                logger.warning(f"Could not fetch bot username on startup: {me_err}")

            # 2. Configure clean default chat menu button (Mini App button is unlocked ONLY for verified subscribers)
            try:
                from aiogram.types import MenuButtonCommands
                await asyncio.wait_for(
                    bot.set_chat_menu_button(menu_button=MenuButtonCommands()),
                    timeout=10.0
                )
                logger.info("Registered clean global commands menu button (unsubscribed users will not see Mini App button)")
            except Exception as mb_err:
                logger.warning(f"Could not configure clean default menu button on startup: {mb_err}")

            # 3. Resilient Polling Loop with auto-reconnect on network drops
            async def _resilient_polling_loop():
                bot_status["started"] = True
                while True:
                    try:
                        logger.info("Starting Telegram Bot dp.start_polling...")
                        bot_status["polling_active"] = True
                        bot_status["last_error"] = None
                        await dp.start_polling(
                            bot,
                            handle_signals=False,
                            allowed_updates=["message", "callback_query", "chat_member", "my_chat_member"]
                        )
                    except asyncio.CancelledError:
                        bot_status["polling_active"] = False
                        logger.info("Telegram bot polling task cancelled.")
                        break
                    except Exception as poll_exc:
                        bot_status["polling_active"] = False
                        bot_status["last_error"] = str(poll_exc)
                        logger.error(f"Telegram polling loop exception: {poll_exc}. Re-polling in 5s...")
                        await asyncio.sleep(5)

            bot_task = asyncio.create_task(_resilient_polling_loop())
        except Exception as e:
            bot_status["last_error"] = str(e)
            logger.error(f"Failed to start Telegram Bot in lifespan: {e}")

    # 4. Render Free Tier Anti-Sleep Keep-Alive loop (pings external URL every 8 minutes)
    keep_alive_task = None
    async def _render_keep_alive_loop():
        import urllib.request
        target_url = getattr(settings, "RENDER_EXTERNAL_URL", None) or "https://fxtdm-backend-fra.onrender.com/ping"
        logger.info(f"Initialized anti-sleep keep-alive task targeting: {target_url}")
        # Wait 3 minutes after initial boot before first ping
        await asyncio.sleep(180)
        while True:
            try:
                def _ping_sync():
                    req = urllib.request.Request(
                        target_url,
                        headers={"User-Agent": "FXArena-AntiSleep/1.0"}
                    )
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        return resp.getcode()

                status_code = await asyncio.to_thread(_ping_sync)
                logger.info(f"Keep-alive self-ping sent to {target_url} -> HTTP {status_code}")
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.debug(f"Keep-alive ping non-critical error: {e}")

            # Ping every 8 minutes (480 seconds) to ensure Render 15-minute idle timer never fires
            await asyncio.sleep(480)

    keep_alive_task = asyncio.create_task(_render_keep_alive_loop())

    yield

    # Shutdown tasks
    matchmaking_service.stop_sweeper()
    spin_scheduler.stop()
    billing_alert_scheduler.stop()
    if keep_alive_task:
        keep_alive_task.cancel()
        try:
            await keep_alive_task
        except asyncio.CancelledError:
            pass
    if bot_task:
        logger.info("Stopping Telegram bot polling...")
        bot_task.cancel()
        try:
            await bot_task
        except asyncio.CancelledError:
            pass


_is_prod = settings.ENVIRONMENT.lower() == "production"
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=None if _is_prod else f"{settings.API_V1_STR}/openapi.json",
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    lifespan=lifespan,
)

# Set strict CORS origins (only official project domains & Telegram WebApp)
ALLOWED_ORIGIN_REGEX = re.compile(
    r"^https?://(localhost|127\.0\.0\.1|fxtdm(-[a-z0-9-]+)?\.onrender\.com|([a-z0-9-]+\.)?telegram\.org)(:\d+)?$"
)
ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:8000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:8000",
    "https://fxtdm-frontend.onrender.com",
    "https://fxtdm-frontend-y7yx.onrender.com",
    "https://fxtdm-backend.onrender.com",
    "https://fxtdm-backend-fra.onrender.com",
    settings.MINI_APP_URL.rstrip("/"),
]

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX.pattern,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """Attach HTTP security headers while preserving Telegram WebApp iframe embedding."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error on {request.method} {request.url.path}: {exc}", exc_info=True)
    
    # Asynchronously and safely record into system_issues telemetry without slowing response
    try:
        from app.services.telemetry_service import telemetry_service, scrub_sensitive_text
        query_str = scrub_sensitive_text(str(request.url.query)) if request.url.query else None
        client_ip = request.client.host if request.client else "unknown"
        asyncio.create_task(
            telemetry_service.log_unhandled_exception(
                error=exc,
                endpoint=request.url.path,
                http_method=request.method,
                custom_notes=f"Client IP: {client_ip}, Query: {query_str}" if query_str else f"Client IP: {client_ip}"
            )
        )
    except Exception as t_err:
        logger.debug(f"Telemetry dispatch notice: {t_err}")

    response = JSONResponse(
        status_code=500,
        content={"detail": "Serverda ichki xatolik yuz berdi. Iltimos qaytadan urinib ko'ring."}
    )
    origin = request.headers.get("origin")
    if origin and (origin in ALLOWED_ORIGINS or ALLOWED_ORIGIN_REGEX.match(origin)):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Headers"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "*"
    return response


from fastapi.exceptions import HTTPException as FastAPIHTTPException

@app.exception_handler(FastAPIHTTPException)
async def http_5xx_exception_handler(request: Request, exc: FastAPIHTTPException):
    """Intercept explicit HTTP 5xx errors and mirror to telemetry."""
    if exc.status_code >= 500:
        logger.error(f"HTTP {exc.status_code} Server Error on {request.method} {request.url.path}: {exc.detail}")
        try:
            from app.services.telemetry_service import telemetry_service
            asyncio.create_task(
                telemetry_service.log_unhandled_exception(
                    error=Exception(f"HTTP {exc.status_code}: {exc.detail}"),
                    endpoint=request.url.path,
                    http_method=request.method,
                    severity="P1",
                    custom_notes=f"Explicit HTTP {exc.status_code} raised on endpoint"
                )
            )
        except Exception:
            pass

    response = JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=getattr(exc, "headers", None)
    )
    origin = request.headers.get("origin")
    if origin and (origin in ALLOWED_ORIGINS or ALLOWED_ORIGIN_REGEX.match(origin)):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Headers"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "*"
    return response

import os
from fastapi.staticfiles import StaticFiles

# Mount static files directory for media uploads (slideshow, avatars, etc.)
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
os.makedirs(os.path.join(static_dir, "uploads", "slides"), exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Include V1 API Routes
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/")
async def root():
    return {
        "status": "online",
        "app": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "timestamp": time.time()
    }


@app.get("/ping")
async def ping(request: Request):
    """Endpoint for UptimeRobot keep-alive and Telegram Bot runtime diagnostics."""
    b_stat = getattr(request.app.state, "bot_status", {})
    return {
        "status": "pong",
        "timestamp": time.time(),
        "bot": {
            "configured": b_stat.get("configured", bool(settings.BOT_TOKEN)),
            "started": b_stat.get("started", False),
            "polling_active": b_stat.get("polling_active", False),
            "last_error": b_stat.get("last_error")
        }
    }


@app.get(f"{settings.API_V1_STR}/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    """Check backend and database health"""
    from app.db.session import db_status_info
    try:
        result = await db.execute(text("SELECT 1"))
        db_status = db_status_info if result.scalar() == 1 else "unhealthy"
    except Exception as e:
        db_status = f"disconnected: {str(e)}"
    
    return {
        "backend": "healthy",
        "database": db_status,
        "environment": settings.ENVIRONMENT
    }
