from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ───────────────────────────────────────────────────────────────────
    app_env: Literal["development", "production", "testing"] = "development"
    log_level: str = "INFO"
    max_upload_size_mb: int = 50
    data_dir: str = "/data"

    # ── LLM Provider ─────────────────────────────────────────────────────────
    llm_provider: Literal["openai", "ollama"] = "openai"

    # OpenAI
    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-large"
    openai_embedding_dimensions: int = 3072

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "llama3.2:3b"
    ollama_embedding_model: str = "nomic-embed-text"

    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://ragfinance:ragfinance_secret@localhost:5432/ragfinance_db"

    # ── Security ──────────────────────────────────────────────────────────────
    secret_key: str = "change-this-in-production"
    access_token_expire_minutes: int = 60
    algorithm: str = "HS256"

    # ── RAG Pipeline ─────────────────────────────────────────────────────────
    retrieval_top_k_initial: int = 20
    retrieval_top_k_rerank: int = 5
    chunk_size_tokens: int = 512
    chunk_overlap_tokens: int = 50
    rrf_k: int = 60

    @property
    def active_chat_model(self) -> str:
        return self.openai_chat_model if self.llm_provider == "openai" else self.ollama_chat_model

    @property
    def active_embedding_model(self) -> str:
        return self.openai_embedding_model if self.llm_provider == "openai" else self.ollama_embedding_model


settings = Settings()


