from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]
DATABASE_PATH = BASE_DIR / "nexus_ai.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Nexus AI API"
    environment: str = "development"
    debug: bool = True

    database_url: str = f"sqlite:///{DATABASE_PATH.as_posix()}"

    openai_api_key: str | None = None
    openai_base_url: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_timeout: float = 30.0
    openai_max_tokens: int = 1200
    openai_temperature: float = 0.7
    max_history_messages: int = 30

    system_prompt: str = (
        "You are Nexus, a precise and friendly AI assistant. "
        "Answer clearly, use Markdown when useful, provide code when relevant, "
        "and ask concise follow-up questions when more context is needed."
    )

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
    cors_origin_regex: str = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
    rate_limit: str = "20/minute"

    jwt_secret: str | None = None
    jwt_algorithm: str = "HS256"
    jwt_access_expire_minutes: int = 60
    jwt_refresh_expire_minutes: int = 60 * 24 * 7
    auth_rate_limit: str = "10/minute"
    upload_rate_limit: str = "10/minute"
    document_chat_rate_limit: str = "20/minute"
    default_user_id: str = "local-user"

    upload_dir: str = str(BASE_DIR / "uploads")
    max_upload_mb: int = 25
    chroma_dir: str = str(BASE_DIR / "chroma_db")
    chroma_collection: str = "nexus_documents"
    chunk_size: int = 1000
    chunk_overlap: int = 150
    rag_top_k: int = 5
    rag_similarity_threshold: float = 0.0
    max_context_chars: int = 12000

    web_search_enabled: bool = True
    web_search_timeout: int = 15
    web_max_results: int = 5
    web_max_pages: int = 3
    web_page_chars: int = 6000
    web_user_agent: str = "NexusAI/1.0 (+https://localhost)"
    search_rate_limit: str = "12/minute"

    research_enabled: bool = True
    research_max_iterations: int = 2
    research_max_queries: int = 8
    research_max_sources: int = 12
    research_max_pages: int = 6
    research_task_timeout: int = 600
    research_max_concurrent_per_user: int = 2
    research_rate_limit: str = "6/minute"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def openai_configured(self) -> bool:
        return bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
