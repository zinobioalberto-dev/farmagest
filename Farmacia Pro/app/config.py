import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Application settings loaded from the environment / .env file."""

    APP_NAME: str = os.getenv("APP_NAME", "Farmacia Pro")
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", "sqlite+aiosqlite:///./farmacia_pro.db"
    )
    DEBUG: bool = os.getenv("DEBUG", "true").lower() in {"1", "true", "yes"}
    API_KEY: str = os.getenv("API_KEY", "")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "farmacia-pro-dev-secret-change-me")
    TOKEN_EXPIRE_MINUTES: int = int(os.getenv("TOKEN_EXPIRE_MINUTES", "480"))
    # Set to "true" in production (HTTPS) so auth cookies are marked Secure.
    COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() in {"1", "true", "yes"}
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASS: str = os.getenv("SMTP_PASS", "")
    SMTP_FROM: str = os.getenv("SMTP_FROM", "")
    SENTRY_DSN: str = os.getenv("SENTRY_DSN", "")


settings = Settings()