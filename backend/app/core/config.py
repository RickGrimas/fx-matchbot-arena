import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "PUBG Mobile 1v1 Matchmaking API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Environment variables
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/fxtdm"
    BOT_TOKEN: str = ""
    DEEPSEEK_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    MINI_APP_URL: str = "https://fxtdm-frontend.onrender.com"
    
    # AI Models
    DEEPSEEK_MODEL: str = "deepseek-chat"
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    OPENAI_VISION_MODEL: str = "gpt-4o"
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Security & Admin Settings
    JWT_SECRET: str = "fxtdm_super_secret_jwt_key_2026_change_in_prod"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    SECRET_ROOM_KEY: str = "SecretRoom#2026!FxMatch"
    ROOT_OWNER_TELEGRAM_ID: int = 843508714
    DEFAULT_SUPER_ADMIN_PASSWORD: str = "admin123"
    DEFAULT_SUPER_ADMIN_TELEGRAM_ID: int = 843508714
    SUPER_ADMIN_IDS: list[int] = [843508714, 123456789]
    SUPPORT_CHAT_ID: Optional[int] = None
    NOTIFY_ADMIN_ON_SUGGESTIONS: bool = False
    NOTIFY_ADMIN_ON_COMPLAINTS: bool = False
    NOTIFY_ADMIN_ON_BUGS: bool = True

    model_config = SettingsConfigDict(
        env_file=[
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), ".env"),
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"),
            ".env"
        ],
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
