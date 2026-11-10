"""Typed application configuration loaded from environment and an optional .env file."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated runtime settings; secrets are never represented as plain strings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    llm_provider: Literal["openai_compatible", "ollama", "mock"] = "mock"
    llm_model: str = "mock"
    llm_api_key: SecretStr | None = None
    llm_base_url: str | None = None
    llm_max_tokens_per_run: int = Field(default=200_000, gt=0)
    ncbi_api_key: SecretStr | None = None
    ncbi_email: str | None = None
    ncbi_tool: str = "AutoResearch"
    openalex_email: str | None = None
    crossref_email: str | None = None
    contact_email: str | None = None
    cache_dir: Path = Path(".cache")
    database_url: str = "sqlite:///./autoresearch.db"
    max_articles: int = Field(default=100, gt=0)
    http_requests_per_second: float = Field(default=3.0, gt=0)
    http_timeout_seconds: float = Field(default=20.0, gt=0)
    http_retry_attempts: int = Field(default=3, ge=0, le=5)
    user_agent: str = "AutoResearch/0.1"

    @field_validator(
        "llm_api_key",
        "ncbi_api_key",
        "llm_base_url",
        "ncbi_email",
        "openalex_email",
        "crossref_email",
        "contact_email",
        mode="before",
    )
    @classmethod
    def blank_optional_values_become_none(cls, value: object) -> object:
        """Treat blank entries in .env as missing optional values."""
        if isinstance(value, str) and not value.strip():
            return None
        return value
