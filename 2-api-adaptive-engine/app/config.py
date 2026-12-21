import os

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class Settings(BaseSettings):
        model_config = SettingsConfigDict(env_file=".env", extra="ignore")

        database_url: str = "postgresql://mathsai:mathsai_dev@localhost:5432/mathsai"
        redis_url: str = "redis://localhost:6379/0"
        dev_in_memory: bool = True
        cors_origins: str = "*"
        telemetry_stream_key: str = "mathsai:telemetry:events"
        daily_feed_key_prefix: str = "mathsai:feed:daily"
        seen_set_key_prefix: str = "mathsai:seen"

    settings = Settings()
except ImportError:
    class _EnvSettings:
        database_url: str = os.getenv("DATABASE_URL", "postgresql://mathsai:mathsai_dev@localhost:5432/mathsai")
        redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        dev_in_memory: bool = os.getenv("DEV_IN_MEMORY", "true").lower() == "true"
        cors_origins: str = os.getenv("CORS_ORIGINS", "*")
        telemetry_stream_key: str = os.getenv("TELEMETRY_STREAM_KEY", "mathsai:telemetry:events")
        daily_feed_key_prefix: str = os.getenv("DAILY_FEED_KEY_PREFIX", "mathsai:feed:daily")
        seen_set_key_prefix: str = os.getenv("SEEN_SET_KEY_PREFIX", "mathsai:seen")

    settings = _EnvSettings()  # type: ignore[assignment]
