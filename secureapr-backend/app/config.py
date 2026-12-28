from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    FRONTEND_URL: str = "http://localhost:5173"
    UPLOAD_DIR: str = "storage"
    MAX_UPLOAD_MB: int = 5
    ANTHROPIC_API_KEY: str = ""
    LLM_MODEL: str = "claude-sonnet-5-5"
    LLM_PROVIDER: str = "anthropic"   # anthropic | openai  ("openai" = any OpenAI-compatible API)
    LLM_BASE_URL: str = ""            # e.g. http://localhost:11434/v1 (Ollama)
    LLM_API_KEY: str = ""             # key for the OpenAI-compatible provider (Ollama needs none)
    LLM_TIMEOUT: int = 180
    LLM_REASONING_EFFORT: str = ""    # "low" recommended for Gemini thinking models; empty = do not send
    MAX_REPAIR_ATTEMPTS: int = 3
    SANDBOX_IMAGE: str = "secureapr-sandbox"
    SANDBOX_TIMEOUT: int = 30
    SANDBOX_MEMORY: str = "256m"
    SANDBOX_CPUS: str = "0.5"
    SANDBOX_MAX_OUTPUT: int = 20000
    RATE_LIMITS_ENABLED: bool = True

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()