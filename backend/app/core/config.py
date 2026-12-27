from pathlib import Path

from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from app.core.limits import DEFAULT_QUESTION_COUNT, HARD_QUESTION_MAX


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SCREENIQ_", env_file=Path(__file__).resolve().parents[3] / ".env", extra="ignore"
    )

    app_name: str = "ScreenIQ"
    frontend_origin: str = "http://localhost:5173"
    database_url: str = "sqlite:///./screeniq.db"
    ai_mode: Literal["groq", "development"] = "groq"
    groq_model: str = "openai/gpt-oss-20b"
    gemini_model: str = "gemini-3.5-flash-lite"
    question_safety_max: int = Field(default=20, ge=DEFAULT_QUESTION_COUNT, le=HARD_QUESTION_MAX)
    min_completion_percent: int = Field(default=60, ge=1, le=100)
    integrity_fast_seconds: float = Field(default=5, gt=0)
    integrity_large_paste_characters: int = Field(default=300, ge=1)
    groq_api_key: SecretStr = Field(default=SecretStr(""), validation_alias="GROQ_API_KEY")
    gemini_api_key: SecretStr = Field(default=SecretStr(""), validation_alias="GEMINI_API_KEY")
    web_dist: Path | None = None


settings = Settings()
