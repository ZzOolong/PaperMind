from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PAPERMIND_",
        env_file=BACKEND_DIR.parent / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    data_dir: Path = Path("data")
    jwt_secret: SecretStr | None = Field(default=None, min_length=32)
    jwt_access_minutes: int = Field(default=30, ge=1, le=120)
    pdf_max_bytes: int = Field(default=25 * 1024 * 1024, ge=1, le=100 * 1024 * 1024)
    pdf_max_pages: int = Field(default=500, ge=1, le=2000)
    cors_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]
    llm_base_url: HttpUrl | None = None
    llm_provider: Literal["mock", "openai-compatible"] = "mock"
    llm_model: str | None = None
    llm_api_key: SecretStr | None = None
    embedding_base_url: HttpUrl | None = None
    embedding_provider: Literal["mock", "openai-compatible"] = "mock"
    embedding_model: str | None = None
    embedding_api_key: SecretStr | None = None
    ai_timeout_seconds: float = Field(default=30, ge=1, le=120)
    ai_retries: int = Field(default=1, ge=0, le=2)
    rag_min_similarity: float = Field(default=0.25, ge=0, le=1)
    ai_proxy_url: HttpUrl | None = None

    @property
    def ai_proxy_endpoint(self) -> str | None:
        return str(self.ai_proxy_url) if self.ai_proxy_url else None

    @field_validator("data_dir", mode="after")
    @classmethod
    def resolve_data_dir(cls, path: Path) -> Path:
        return (BACKEND_DIR / path).resolve()

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, origins: Sequence[str]) -> list[str]:
        for origin in origins:
            url = urlsplit(origin)
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname
                or (url.username is not None or origin != f"{url.scheme}://{url.netloc}")
            ):
                raise ValueError("CORS origins must be explicit HTTP(S) origins without paths.")
        return list(origins)


@lru_cache
def get_settings() -> Settings:
    return Settings()
