from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore"
    )
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    database_url: str | None = None
    run_worker_with_api: bool = False
    session_seconds: int = Field(default=28800, ge=60, le=86400)
    storage_root: Path = Path(__file__).resolve().parents[2] / "var"
    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    openai_reasoning_effort: str = "low"
    openai_max_output_tokens: int = Field(default=8192, ge=512, le=32768)
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = Field(default=1536, ge=1, le=3072)
    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_collection_prefix: str = Field(default="apcotex", pattern=r"^[A-Za-z0-9_-]{1,70}$")
    qdrant_api_key: str = ""
    vector_store: Literal["qdrant", "postgres"] = "postgres"
    max_upload_bytes: int = 25 * 1024 * 1024
    context_token_limit: int = 24000


settings = Settings()
