"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM (OpenAI-compatible — defaults to Groq Free Tier)
    llm_provider: str = "groq"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "openai/gpt-oss-120b"
    llm_temperature: float = 0.0

    # Local embeddings (fastembed ONNX — 100% free, no API key)
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    rag_top_k: int = 4
    rag_min_similarity: float = 0.35

    # Voice STT (Groq Whisper Free Tier — OpenAI-compatible)
    stt_api_key: str = ""
    stt_base_url: str = "https://api.groq.com/openai/v1"
    stt_model: str = "whisper-large-v3-turbo"

    # Voice TTS (edge-tts — 100% free, no API key)
    tts_voice: str = "en-US-AriaNeural"
    tts_rate: str = "+0%"

    # PostgreSQL + pgvector
    database_url: str = "postgresql://helpdesk_admin:helpdesk_secret@localhost:5432/helpdesk"
    mcp_readonly_database_url: str = "postgresql://helpdesk_reader:reader_secret@localhost:5432/helpdesk"

    # App settings
    docs_dir: str = str(Path(__file__).resolve().parents[2] / "docs")
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"
    log_level: str = "INFO"
    max_audio_mb: int = 15

    @property
    def effective_stt_api_key(self) -> str:
        return self.stt_api_key.strip() or self.llm_api_key.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def has_llm_key(self) -> bool:
        key = self.llm_api_key.strip()
        return bool(key) and "your_" not in key.lower()


@lru_cache
def get_settings() -> Settings:
    return Settings()
