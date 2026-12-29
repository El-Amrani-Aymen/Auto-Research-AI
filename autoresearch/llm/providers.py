"""Replaceable LLM provider adapters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from pydantic import SecretStr

from autoresearch.http.client import HttpClient


@dataclass(frozen=True)
class ProviderResponse:
    content: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLMProvider(Protocol):
    def complete(self, prompt: str, *, model: str, params: dict[str, Any]) -> ProviderResponse: ...


class OpenAICompatibleProvider:
    """Adapter for OpenAI-compatible POST /chat/completions endpoints."""

    def __init__(
        self,
        http: HttpClient,
        *,
        base_url: str,
        api_key: SecretStr | None = None,
    ) -> None:
        self.http = http
        self.url = f"{base_url.rstrip('/')}/chat/completions"
        self.api_key = api_key
        self.cache_identity = self.url

    def complete(self, prompt: str, *, model: str, params: dict[str, Any]) -> ProviderResponse:
        request_params = dict(params)
        max_tokens = request_params.pop("max_output_tokens", None)
        json_schema = request_params.pop("json_schema", None)
        if max_tokens is not None:
            request_params["max_completion_tokens"] = max_tokens
        if isinstance(json_schema, dict):
            request_params.setdefault(
                "response_format",
                {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "autoresearch_response",
                        "strict": False,
                        "schema": json_schema,
                    },
                },
            )
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            **request_params,
        }
        headers: dict[str, str] = {}
        if self.api_key is not None:
            headers["Authorization"] = f"Bearer {self.api_key.get_secret_value()}"
        result = self.http.request_json("POST", self.url, payload=payload, headers=headers)
        if not isinstance(result, dict):
            raise ValueError("OpenAI-compatible response must be a JSON object")
        choices = result.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ValueError("OpenAI-compatible response has no choices[0]")
        message = choices[0].get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ValueError("OpenAI-compatible response has no message content")
        usage = result.get("usage", {})
        if not isinstance(usage, dict):
            usage = {}
        return ProviderResponse(
            message["content"],
            int(usage.get("prompt_tokens", 0)),
            int(usage.get("completion_tokens", 0)),
        )


class OllamaProvider:
    """Adapter for Ollama's native POST /api/chat endpoint."""

    def __init__(
        self,
        http: HttpClient,
        *,
        base_url: str = "http://localhost:11434",
        context_tokens: int = 16_384,
    ) -> None:
        self.http = http
        self.url = f"{base_url.rstrip('/')}/api/chat"
        self.context_tokens = context_tokens
        self.cache_identity = f"{self.url}|structured-think-off-v1|ctx={context_tokens}"

    def complete(self, prompt: str, *, model: str, params: dict[str, Any]) -> ProviderResponse:
        request_params = dict(params)
        max_tokens = request_params.pop("max_output_tokens", None)
        json_schema = request_params.pop("json_schema", None)
        options = dict(request_params.pop("options", {}))
        options.setdefault("num_ctx", self.context_tokens)
        if max_tokens is not None:
            options["num_predict"] = max_tokens
        if isinstance(json_schema, dict):
            request_params.setdefault("think", False)
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            **request_params,
        }
        if isinstance(json_schema, dict):
            payload.setdefault("format", json_schema)
        if options:
            payload["options"] = options
        result = self.http.request_json("POST", self.url, payload=payload)
        if not isinstance(result, dict):
            raise ValueError("Ollama response must be a JSON object")
        message = result.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ValueError("Ollama response has no message content")
        return ProviderResponse(
            message["content"],
            int(result.get("prompt_eval_count", 0)),
            int(result.get("eval_count", 0)),
        )


class MockLLM:
    """Deterministic provider for offline tests and local development."""

    def __init__(self, responses: list[str] | None = None) -> None:
        self.responses = list(responses or ["{}"])
        self.calls = 0
        self.cache_identity = "mock"

    def complete(self, prompt: str, *, model: str, params: dict[str, Any]) -> ProviderResponse:
        del prompt, model, params
        self.calls += 1
        if not self.responses:
            raise RuntimeError("MockLLM has no responses remaining")
        return ProviderResponse(self.responses.pop(0))
