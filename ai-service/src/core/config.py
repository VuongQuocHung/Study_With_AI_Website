"""Application configuration — loads from .env."""

from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # ── Server ──
    APP_ENV: str = "development"
    DEBUG: bool = True

    # ── Database ──
    DATABASE_URL: str = "postgresql://user:pass@localhost:5432/ai_service"

    # ── LLM API Keys ──
    # ANTHROPIC_API_KEY: str = ""    # không dùng, giữ lại để chuyển đổi sau
    OPENAI_API_KEY: str = ""

    # ── CORS ──
    ALLOWED_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    # ── BKT ──
    BKT_MASTERY_THRESHOLD: float = 0.95  # P(L) threshold for mastery
    BKT_DEFAULT_P_INIT: float = 0.1
    BKT_DEFAULT_P_LEARN: float = 0.2
    BKT_DEFAULT_P_GUESS: float = 0.25
    BKT_DEFAULT_P_SLIP: float = 0.1

    # ── FSRS ──
    FSRS_REQUEST_RETENTION: float = 0.9  # Target retention rate
    FSRS_MAXIMUM_INTERVAL: int = 365     # Max days between reviews

    # ── Content ──
    CONTENT_LLM_MODEL: str = "gpt-4o-mini"  # "claude-sonnet-4-20250514"
    CONTENT_MAX_TOKENS: int = 2048

    # ── Exam ──
    EXAM_LLM_MODEL: str = "gpt-4o-mini"  # "claude-sonnet-4-20250514"
    EXAM_MAX_QUESTIONS_PER_REQUEST: int = 20

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
