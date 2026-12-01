from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Postgres connection string. For Supabase use the project's direct or pooled
    # connection string (Project settings > Database).
    database_url: str = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"

    # Used to verify the sign-in tokens the React app sends.
    supabase_url: str = "http://127.0.0.1:54321"
    # Only for projects still on the legacy shared JWT secret. Leave empty to verify
    # tokens with the project's public signing keys (JWKS), which is the default.
    supabase_jwt_secret: str = ""
    jwt_audience: str = "authenticated"

    # Optional. Without a key, transcripts are kept as the note body.
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-5-5"

    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
