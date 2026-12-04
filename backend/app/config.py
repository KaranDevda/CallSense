from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All config comes from env / .env. Secrets never live in code."""

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    database_url: str = "postgresql://callsense:callsense@localhost:5432/callsense"
    anthropic_api_key: str = ""
    # "anthropic" (default) or "openai_compat" (Gemini/Groq/OpenRouter free tiers)
    llm_provider: str = "anthropic"
    llm_base_url: str = ""
    llm_api_key: str = ""
    model_sonnet: str = "claude-sonnet-5-5"
    model_haiku: str = "claude-haiku-5-5"
    cache_dir: str = ".cache/llm"
    # Feature flags (used by later phases / eval ablations)
    enable_evidence_verification: bool = True
    # Public-demo limits (Phase 8): no uploads, per-IP rate limit, daily run cap
    public_demo: bool = False
    daily_run_cap: int = 200
    run_rate_per_min: int = 10
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"


settings = Settings()
