from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables or the .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    database_url: str = "sqlite:///./bi_db.sqlite3"
    max_retries: int = 3
    log_level: str = "INFO"


settings = Settings()