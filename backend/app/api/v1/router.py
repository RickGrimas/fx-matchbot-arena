from fastapi import APIRouter
from app.api.v1.endpoints import (
    users,
    ai,
    matchmaking,
    admin_auth,
    admin_dashboard,
    admin_matches,
    admin_spin,
    admin_bot,
    secret_room,
    spin_game,
    slideshow,
    coins,
    cards,
    admin_cards,
    tasks,
    admin_tasks,
    tournaments,
    admin_tournaments,
    admin_event_cards,
    system_telemetry,
)

api_router = APIRouter()

# Player & Core Routers
api_router.include_router(users.router, prefix="/users", tags=["Users & Profile"])
api_router.include_router(coins.router, prefix="/coins", tags=["FX Coins & 3D Tapping"])
api_router.include_router(tournaments.router, prefix="/tournaments", tags=["Tournaments & Competitions"])
api_router.include_router(cards.router, prefix="/cards", tags=["FX PUBG 25 Cards Collection"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["Tactical Missions & Tasks"])
api_router.include_router(slideshow.router, prefix="/slideshow", tags=["Slideshow & Banners"])
api_router.include_router(ai.router, prefix="/ai", tags=["AI Agents (DeepSeek & OpenAI)"])
api_router.include_router(matchmaking.router, prefix="/matchmaking", tags=["Matchmaking & Battles"])
api_router.include_router(spin_game.router, prefix="/spin", tags=["Spin Wheel Game"])

# Phase 6 Admin Panel Routers
api_router.include_router(admin_auth.router, prefix="/admin/auth", tags=["Admin Authentication"])
api_router.include_router(admin_dashboard.router, prefix="/admin/dashboard", tags=["Admin Dashboard & HQ"])
api_router.include_router(admin_matches.router, prefix="/admin/matches", tags=["Admin Matches & Disputes"])
api_router.include_router(admin_tournaments.router, prefix="/admin/tournaments", tags=["Admin Tournaments & Archives"])
api_router.include_router(admin_spin.router, prefix="/admin/spin", tags=["Admin Spin Decoy"])
api_router.include_router(admin_cards.router, prefix="/admin/cards", tags=["Admin Cards & Limits"])
api_router.include_router(admin_event_cards.router, prefix="/admin/event-cards", tags=["Admin Event Cards & Staging"])
api_router.include_router(admin_tasks.router, prefix="/admin/tasks", tags=["Admin Tasks Management"])
api_router.include_router(admin_bot.router, prefix="/admin/bot", tags=["Admin Bot & AI Broadcast"])
api_router.include_router(system_telemetry.router, prefix="/system", tags=["System Telemetry & DevOps"])

# Super Admin Secret Stealth Room Router
api_router.include_router(
    secret_room.router,
    prefix="/secret",
    tags=["Super Admin Secret Stealth Room"],
    include_in_schema=False,
)
