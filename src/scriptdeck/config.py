from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App configuration, read from environment variables and the .env file."""

    model_config = SettingsConfigDict(env_file=".env")

    database_url: str

    test_database_url: str | None = None

    secret_key: str = Field(min_length=32)

    access_token_expire_minutes: int = 30


settings = Settings()
