from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl, field_validator
from typing import List, Optional
import os


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "XAUUSD Trading Signal Platform"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "production"

    # Server
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "https://yourdomain.com"]

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://xauusd:password@localhost:5432/xauusd_trading"
    DATABASE_URL_SYNC: str = "postgresql://xauusd:password@localhost:5432/xauusd_trading"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # Auth
    SECRET_KEY: str = "changeme-generate-with-openssl-rand-hex-32"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Market Data APIs
    OANDA_API_KEY: Optional[str] = None
    OANDA_ACCOUNT_ID: Optional[str] = None
    OANDA_ENVIRONMENT: str = "practice"  # practice or live

    TWELVEDATA_API_KEY: Optional[str] = None
    ALPHAVANTAGE_API_KEY: Optional[str] = None
    POLYGON_API_KEY: Optional[str] = None

    # Notifications
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_CHAT_ID: Optional[str] = None
    DISCORD_WEBHOOK_URL: Optional[str] = None
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None

    # Trading Config
    DEFAULT_RISK_PCT: float = 0.5          # 0.5% default risk per trade
    MAX_RISK_PCT: float = 1.0              # hard cap
    MAX_DAILY_DRAWDOWN_PCT: float = 3.0    # max daily drawdown before halting
    MAX_OPEN_POSITIONS: int = 3
    MIN_RR_RATIO: float = 1.5             # minimum risk:reward to take a trade
    COOLDOWN_AFTER_LOSS_MINUTES: int = 30  # cooldown after stop hit
    MAX_TRADES_PER_DAY: int = 10

    # Symbol
    SYMBOL: str = "XAU_USD"
    SPREAD_PIPS: float = 3.0              # realistic gold spread
    SLIPPAGE_PIPS: float = 1.0            # slippage assumption

    # Data
    HISTORICAL_DATA_DAYS: int = 365       # 1 year of history to fetch
    CANDLE_LIMIT: int = 5000

    # Cache TTLs (seconds)
    CACHE_MARKET_DATA_TTL: int = 5
    CACHE_SIGNAL_TTL: int = 60
    CACHE_ANALYTICS_TTL: int = 300

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
