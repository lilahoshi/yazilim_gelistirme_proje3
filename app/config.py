import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./data_local.db")
    max_ects_per_term: int = int(os.getenv("MAX_ECTS_PER_TERM", "30"))
    ai_provider: str = os.getenv("AI_PROVIDER", "mock")
    ai_model: str = os.getenv("AI_MODEL", "")
    ai_api_key: str = os.getenv("AI_API_KEY", "")
    ai_base_url: str = os.getenv("AI_BASE_URL", "http://localhost:11434")
    ai_timeout_seconds: int = int(os.getenv("AI_TIMEOUT_SECONDS", "15"))


settings = Settings()
