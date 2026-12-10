from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    max_upload_mb: int = 10
    playwright_timeout_ms: int = 15000
    llm_timeout_ms: int = 30000
    log_level: str = "INFO"

    @property
    def GEMINI_API_KEY(self) -> str:
        """Uppercase alias for gemini_api_key."""
        return self.gemini_api_key

    @property
    def MAX_UPLOAD_MB(self) -> int:
        """Uppercase alias for max_upload_mb."""
        return self.max_upload_mb

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()

