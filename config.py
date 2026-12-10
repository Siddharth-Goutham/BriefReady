import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application configuration loaded from environment variables."""

    APP_NAME = "BriefReady"
    APP_SUBTITLE = "Interactive Visual Fork"

    FLASK_ENV = os.getenv("FLASK_ENV", "production")
    DEBUG = FLASK_ENV == "development"
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///briefready.db")

    PRIMARY_LLM_BASE_URL = os.getenv("PRIMARY_LLM_BASE_URL", "")
    PRIMARY_LLM_API_KEY = os.getenv("PRIMARY_LLM_API_KEY", "")
    PRIMARY_LLM_MODEL = os.getenv("PRIMARY_LLM_MODEL", "")

    FALLBACK_LLM_BASE_URL = os.getenv("FALLBACK_LLM_BASE_URL", "")
    FALLBACK_LLM_API_KEY = os.getenv("FALLBACK_LLM_API_KEY", "")
    FALLBACK_LLM_MODEL = os.getenv("FALLBACK_LLM_MODEL", "")

    LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
    MAX_CLIENT_MESSAGE_CHARS = int(os.getenv("MAX_CLIENT_MESSAGE_CHARS", "8000"))

    @classmethod
    def llm_status(cls) -> dict:
        """Return non-secret configuration status for primary and fallback providers."""
        primary_configured = all(
            [
                os.getenv("PRIMARY_LLM_BASE_URL", cls.PRIMARY_LLM_BASE_URL),
                os.getenv("PRIMARY_LLM_API_KEY", cls.PRIMARY_LLM_API_KEY),
                os.getenv("PRIMARY_LLM_MODEL", cls.PRIMARY_LLM_MODEL),
            ]
        )
        fallback_configured = all(
            [
                os.getenv("FALLBACK_LLM_BASE_URL", cls.FALLBACK_LLM_BASE_URL),
                os.getenv("FALLBACK_LLM_API_KEY", cls.FALLBACK_LLM_API_KEY),
                os.getenv("FALLBACK_LLM_MODEL", cls.FALLBACK_LLM_MODEL),
            ]
        )
        return {
            "primary": {
                "configured": primary_configured,
                "base_url": os.getenv("PRIMARY_LLM_BASE_URL", cls.PRIMARY_LLM_BASE_URL) or None,
                "model": os.getenv("PRIMARY_LLM_MODEL", cls.PRIMARY_LLM_MODEL) or None,
            },
            "fallback": {
                "configured": fallback_configured,
                "base_url": os.getenv("FALLBACK_LLM_BASE_URL", cls.FALLBACK_LLM_BASE_URL) or None,
                "model": os.getenv("FALLBACK_LLM_MODEL", cls.FALLBACK_LLM_MODEL) or None,
            },
        }

