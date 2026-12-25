from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    eva_name: str = "Eva"
    eva_wake_word: str = "eva"
    eva_locale: str = "it-IT"

    database_url: str = "postgresql+asyncpg://eva:eva_dev_pass@localhost:5432/eva_db"

    llm_provider: str = "gemini"  # gemini | claude | ollama
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-latest"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"

    searxng_url: str = "http://127.0.0.1:8080"
    searxng_timeout_s: float = 8.0

    log_level: str = "INFO"


settings = Settings()