-- ========================================================
-- PUBG Mobile 1v1 Matchmaking TMA - Supabase Schema Init
-- Project Reference: klgekhvqfcbctqgzrnza
-- ========================================================

-- 1. Create Users Table
CREATE TABLE IF NOT EXISTS public.users (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT NOT NULL UNIQUE,
    username VARCHAR(64),
    language VARCHAR(10) NOT NULL DEFAULT 'uz',
    pubg_id VARCHAR(32),
    in_game_name VARCHAR(64),
    server VARCHAR(32) NOT NULL DEFAULT 'Yevropa',
    device VARCHAR(32) NOT NULL DEFAULT 'Telefon',
    play_style VARCHAR(32) NOT NULL DEFAULT 'Assaulter',
    elo_rating INT NOT NULL DEFAULT 1000,
    matches_played INT NOT NULL DEFAULT 0,
    wins INT NOT NULL DEFAULT 0,
    losses INT NOT NULL DEFAULT 0,
    role VARCHAR(16) NOT NULL DEFAULT 'user',
    is_banned BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_users_telegram_id ON public.users(telegram_id);
CREATE INDEX IF NOT EXISTS ix_users_pubg_id ON public.users(pubg_id);
CREATE INDEX IF NOT EXISTS ix_users_elo_rating ON public.users(elo_rating);

-- 2. Create Matches Table
CREATE TABLE IF NOT EXISTS public.matches (
    id SERIAL PRIMARY KEY,
    host_id INT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    guest_id INT REFERENCES public.users(id) ON DELETE SET NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'queued',
    host_score INT,
    guest_score INT,
    winner_id INT REFERENCES public.users(id) ON DELETE SET NULL,
    room_code VARCHAR(32),
    verifier_code VARCHAR(8),
    screenshot_url VARCHAR(512),
    host_screenshot_url VARCHAR(512),
    guest_screenshot_url VARCHAR(512),
    ai_verified BOOLEAN NOT NULL DEFAULT FALSE,
    ai_confidence VARCHAR(32),
    dispute_reason VARCHAR(512),
    is_afk_reported BOOLEAN NOT NULL DEFAULT FALSE,
    afk_reported_by_id INT REFERENCES public.users(id) ON DELETE SET NULL,
    expires_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_matches_status ON public.matches(status);
CREATE INDEX IF NOT EXISTS ix_matches_host_id ON public.matches(host_id);
CREATE INDEX IF NOT EXISTS ix_matches_guest_id ON public.matches(guest_id);
CREATE INDEX IF NOT EXISTS ix_matches_expires_at ON public.matches(expires_at);

-- 3. Create AI Logs Table
CREATE TABLE IF NOT EXISTS public.ai_logs (
    id SERIAL PRIMARY KEY,
    user_id INT REFERENCES public.users(id) ON DELETE SET NULL,
    match_id INT REFERENCES public.matches(id) ON DELETE SET NULL,
    agent_type VARCHAR(64) NOT NULL,
    prompt_summary TEXT,
    response_summary TEXT,
    status VARCHAR(32) NOT NULL DEFAULT 'success',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_ai_logs_agent_type ON public.ai_logs(agent_type);

-- Migration / Update statements for existing database schema
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS language VARCHAR(10) NOT NULL DEFAULT 'uz';
ALTER TABLE public.users ALTER COLUMN pubg_id DROP NOT NULL;
ALTER TABLE public.users ALTER COLUMN in_game_name DROP NOT NULL;

-- Phase 4 match updates
ALTER TABLE public.matches ADD COLUMN IF NOT EXISTS host_screenshot_url VARCHAR(512);
ALTER TABLE public.matches ADD COLUMN IF NOT EXISTS guest_screenshot_url VARCHAR(512);
ALTER TABLE public.matches ADD COLUMN IF NOT EXISTS dispute_reason VARCHAR(512);
ALTER TABLE public.matches ADD COLUMN IF NOT EXISTS is_afk_reported BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE public.matches ADD COLUMN IF NOT EXISTS afk_reported_by_id INT REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE public.matches ADD COLUMN IF NOT EXISTS expires_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_matches_expires_at ON public.matches(expires_at);

