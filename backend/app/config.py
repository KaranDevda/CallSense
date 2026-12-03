from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All config comes from env / .env. Secrets never live in code."""

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    database_url: str = "postgresql://callsense:callsense@localhost:5432/callsense"
    anthropic_api_key: str = ""
    model_sonnet: str = "claude-sonnet-5-5"
    model_haiku: str = "claude-haiku-5-5"
    cache_dir: str = ".cache/llm"
    # Feature flags (used by later phases / eval ablations)
    enable_evidence_verification: bool = True


settings = Settings()
