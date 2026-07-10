"""Application configuration — loads from .env."""

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── Server ──
    APP_ENV: str = "development"
    DEBUG: bool | str = True
    ALLOWED_ORIGINS: list[str] = ["http://localhost:5173", "https://c2-app-164.onrender.com"]

    # ── MongoDB Atlas ──
    MONGODB_URL: str = ""
    MONGODB_DB_NAME: str = "VinUni-Study-app"

    # ── FSRS ──
    FSRS_REQUEST_RETENTION: float = 0.9
    FSRS_MAX_INTERVAL_DAYS: int = 365
    FSRS_AVERAGE_INIT_DELAY_HOURS: int = 4
    FSRS_STUDY_SESSION_DAILY_LIMIT: int = 15
    FSRS_STUDY_SESSION_PREVIEW_LIMIT: int = 15
    FSRS_STUDY_SESSION_OPTIONAL_LIMIT: int = 5
    FSRS_TOPIC_DAILY_REVIEW_LIMIT: int = 5
    FSRS_TOPIC_REVIEW_COOLDOWN_MINUTES: int = 30

    model_config = {"env_file": ".env", "extra": "ignore"}

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value):
        """Cho phép khai báo ALLOWED_ORIGINS dạng list hoặc chuỗi phân tách dấu phẩy."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


settings = Settings()
