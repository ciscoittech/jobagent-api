from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """
    Application Settings
    ====================
    Central configuration for the Jobs API service.
    All settings can be overridden via environment variables.

    Environment variables are loaded from .env file automatically
    via pydantic-settings. Variable names are case-insensitive.

    Example .env:
        DATABASE_URL=sqlite+aiosqlite:///./jobs.db
        DEBUG=true
        PORT=8001
    """

    # OpenRouter - LLM API for AI-powered features
    # Used for: job analysis, company insights, Telegram bot responses
    openrouter_api_key: str = ""
    default_model: str = "qwen/qwen3-coder-30b-a3b-instruct"

    # Langfuse - LLM observability and tracing
    # Optional: enables tracking of LLM calls for debugging
    langfuse_secret_key: str = ""
    langfuse_public_key: str = ""
    langfuse_host: str = ""
    langfuse_base_url: str = ""  # Alternative name

    @property
    def langfuse_url(self) -> str:
        """Returns the Langfuse URL, with sensible default."""
        return self.langfuse_host or self.langfuse_base_url or "https://us.cloud.langfuse.com"

    # Database Configuration
    # ---------------------
    # SQLite (local dev): sqlite+aiosqlite:///./jobs.db
    # PostgreSQL (prod):  postgresql+asyncpg://user:pass@host/db
    #
    # The connection.py module auto-detects which driver to use
    # based on the URL scheme (sqlite vs postgresql)
    database_url: str = "sqlite+aiosqlite:///./jobs.db"

    # Server
    port: int = 8001
    debug: bool = False  # SECURITY: Default to False in production

    # CORS - comma-separated list of allowed origins
    cors_origins: str = "http://localhost:4000,http://localhost:3000"

    # Telegram Bot Configuration
    # -------------------------
    # Get bot token from @BotFather on Telegram
    # Webhook URL is where Telegram sends updates (your server URL + /api/v1/telegram/webhook)
    telegram_bot_token: str = ""
    telegram_webhook_url: str = ""  # e.g., https://yourserver.com/api/v1/telegram/webhook

    @property
    def telegram_enabled(self) -> bool:
        """Check if Telegram bot is configured."""
        return bool(self.telegram_bot_token)

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
