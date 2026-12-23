from pathlib import Path

from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SCREENIQ_", env_file=Path(__file__).resolve().parents[3] / ".env", extra="ignore"
    )

    app_name: str = "ScreenIQ"
    frontend_origin: str = "http://localhost:5173"
    database_url: str = "sqlite:///./screeniq.db"
    ai_mode: Literal["groq", "development"] = "groq"
    groq_model: str = "openai/gpt-oss-20b"
    groq_api_key: SecretStr = Field(default=SecretStr(""), validation_alias="GROQ_API_KEY")
    web_dist: Path | None = None


settings = Settings()
