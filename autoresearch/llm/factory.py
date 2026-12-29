"""Build a configured LLM client without exposing provider details to callers."""

from autoresearch.budget import TokenBudget
from autoresearch.cache.disk import DiskCache
from autoresearch.http.factory import create_http_client
from autoresearch.llm.client import LLMClient
from autoresearch.llm.providers import (
    LLMProvider,
    MockLLM,
    OllamaProvider,
    OpenAICompatibleProvider,
)
from autoresearch.settings import Settings


def create_llm_client(settings: Settings) -> LLMClient:
    provider: LLMProvider
    if settings.llm_provider == "mock":
        provider = MockLLM()
    elif settings.llm_provider == "ollama":
        provider = OllamaProvider(
            create_http_client(
                settings, timeout_seconds=settings.llm_timeout_seconds, retry_attempts=0
            ),
            base_url=settings.llm_base_url or "http://localhost:11434",
            context_tokens=settings.llm_context_tokens,
        )
    else:
        if settings.llm_base_url is None:
            raise ValueError("LLM_BASE_URL is required for the openai_compatible provider")
        provider = OpenAICompatibleProvider(
            create_http_client(
                settings, timeout_seconds=settings.llm_timeout_seconds, retry_attempts=0
            ),
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
        )
    return LLMClient(
        provider,
        model=settings.llm_model,
        cache=DiskCache(settings.cache_dir, "llm"),
        budget=TokenBudget(settings.llm_max_tokens_per_run),
    )
