"""LLM orchestration: validated JSON output, budget enforcement, and response caching."""

from __future__ import annotations

import hashlib
import json
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from autoresearch.budget import TokenBudget
from autoresearch.cache.disk import DiskCache
from autoresearch.llm.providers import LLMProvider, ProviderResponse

T = TypeVar("T", bound=BaseModel)


class InvalidLLMOutput(RuntimeError):
    """Provider output failed JSON parsing or Pydantic validation after retries."""


class LLMClient:
    def __init__(
        self,
        provider: LLMProvider,
        *,
        model: str,
        cache: DiskCache,
        budget: TokenBudget,
        max_retries: int = 2,
        default_output_tokens: int = 1024,
    ) -> None:
        if max_retries < 0 or max_retries > 2:
            raise ValueError("max_retries must be between 0 and 2")
        if default_output_tokens <= 0:
            raise ValueError("default_output_tokens must be positive")
        self.provider = provider
        self.model = model
        self.cache = cache
        self.budget = budget
        self.max_retries = max_retries
        self.default_output_tokens = default_output_tokens

    def generate_json(
        self,
        prompt: str,
        response_model: type[T],
        *,
        params: dict[str, Any] | None = None,
    ) -> T:
        call_params = dict(params or {})
        output_tokens = int(call_params.get("max_output_tokens", self.default_output_tokens))
        call_params.setdefault("max_output_tokens", output_tokens)
        schema = response_model.model_json_schema()
        call_params.setdefault("json_schema", schema)
        schema_json = json.dumps(schema, sort_keys=True, separators=(",", ":"))
        schema_hash = hashlib.sha256(schema_json.encode("utf-8")).hexdigest()
        cache_key = self.cache.key(
            {
                "prompt": prompt,
                "model": self.model,
                "provider": getattr(
                    self.provider, "cache_identity", type(self.provider).__qualname__
                ),
                "params": call_params,
                "schema": schema_hash,
            }
        )
        cached = self.cache.get_json(cache_key)
        if isinstance(cached, dict):
            return response_model.model_validate(cached)

        current_prompt = (
            f"{prompt}\n\nReturn only a JSON object conforming to this JSON Schema:\n{schema_json}"
        )
        error_message = ""
        for attempt in range(self.max_retries + 1):
            estimated_input_tokens = max(1, len(current_prompt.encode("utf-8")))
            self.budget.reserve(estimated_input_tokens + output_tokens)
            response: ProviderResponse = self.provider.complete(
                current_prompt, model=self.model, params=call_params
            )
            self.budget.record_usage(response.input_tokens, response.output_tokens)
            try:
                parsed = response_model.model_validate_json(response.content)
            except (ValidationError, ValueError) as exc:
                error_message = str(exc)
                if attempt >= self.max_retries:
                    break
                current_prompt = (
                    f"{prompt}\n\nReturn only valid JSON matching this JSON Schema: {schema_json}. "
                    f"Previous output failed validation: {error_message}"
                )
                continue
            self.cache.set_json(cache_key, parsed.model_dump(mode="json"))
            return parsed
        raise InvalidLLMOutput(f"LLM output did not match the requested schema: {error_message}")
