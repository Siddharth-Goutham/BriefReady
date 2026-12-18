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
    DATABASE_URL = os.getenv("DATABASE_URL", "")

    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
    PRIMARY_LLM_BASE_URL = os.getenv("PRIMARY_LLM_BASE_URL", "")
    PRIMARY_LLM_API_KEY = os.getenv("PRIMARY_LLM_API_KEY", "") or OPENROUTER_API_KEY
    PRIMARY_LLM_MODEL = os.getenv("PRIMARY_LLM_MODEL", "")

    FALLBACK_LLM_BASE_URL = os.getenv("FALLBACK_LLM_BASE_URL", "")
    FALLBACK_LLM_API_KEY = os.getenv("FALLBACK_LLM_API_KEY", "")
    FALLBACK_LLM_MODEL = os.getenv("FALLBACK_LLM_MODEL", "")

    LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
    MAX_CLIENT_MESSAGE_CHARS = int(os.getenv("MAX_CLIENT_MESSAGE_CHARS", "8000"))

    RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
    RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")

    @classmethod
    def llm_status(cls) -> dict:
        """Return non-secret configuration status for primary and fallback providers."""
        primary_key = (
            os.getenv("PRIMARY_LLM_API_KEY", cls.PRIMARY_LLM_API_KEY)
            or os.getenv("OPENROUTER_API_KEY", cls.OPENROUTER_API_KEY)
        ).strip()
        primary_base = (
            os.getenv("PRIMARY_LLM_BASE_URL", cls.PRIMARY_LLM_BASE_URL) or ""
        ).strip()
        primary_model = (
            os.getenv("PRIMARY_LLM_MODEL", cls.PRIMARY_LLM_MODEL) or ""
        ).strip()
        if primary_key:
            primary_base = primary_base or "https://openrouter.ai/api/v1"
            primary_model = (
                primary_model
                or (os.getenv("OPENROUTER_MODEL", "") or "").strip()
                or "google/gemma-4-31b-it:free"
            )

        fallback_base = (
            os.getenv("FALLBACK_LLM_BASE_URL", cls.FALLBACK_LLM_BASE_URL) or ""
        ).strip()
        fallback_key = (
            os.getenv("FALLBACK_LLM_API_KEY", cls.FALLBACK_LLM_API_KEY) or ""
        ).strip()
        fallback_model = (
            os.getenv("FALLBACK_LLM_MODEL", cls.FALLBACK_LLM_MODEL) or ""
        ).strip()

        primary_configured = all([primary_base, primary_key, primary_model])
        fallback_configured = all([fallback_base, fallback_key, fallback_model])
        return {
            "primary": {
                "configured": primary_configured,
                "base_url": primary_base or None,
                "model": primary_model or None,
            },
            "fallback": {
                "configured": fallback_configured,
                "base_url": fallback_base or None,
                "model": fallback_model or None,
            },
        }

