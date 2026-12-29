"""Offline tests for the step 1 foundations."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError
from sqlalchemy import create_engine, inspect

from alembic import command
from alembic.config import Config
from autoresearch.budget import BudgetExceeded, TokenBudget
from autoresearch.cache.disk import DiskCache
from autoresearch.http.client import HttpClient, HttpResponse, RateLimiter, Transport
from autoresearch.http.factory import create_http_client
from autoresearch.llm.client import InvalidLLMOutput, LLMClient, estimate_input_tokens
from autoresearch.llm.factory import create_llm_client
from autoresearch.llm.providers import (
    MockLLM,
    OllamaProvider,
    OpenAICompatibleProvider,
    ProviderResponse,
)
from autoresearch.logging_config import JsonFormatter
from autoresearch.models import (
    Article,
    Claim,
    Evidence,
    ExtractionCard,
    FieldEvidence,
    Gap,
    RunManifest,
)
from autoresearch.settings import Settings


class ResultModel(BaseModel):
    answer: str


class FakeTransport:
    def __init__(self, responses: list[HttpResponse]) -> None:
        self.responses = list(responses)
        self.calls = 0
        self.requests: list[tuple[str, str, dict[str, str], bytes | None, float]] = []

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        self.calls += 1
        self.requests.append((method, url, headers, body, timeout))
        return self.responses.pop(0)


class UsageProvider:
    cache_identity = "test-provider-usage"

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, prompt: str, *, model: str, params: dict[str, object]) -> ProviderResponse:
        del prompt, model, params
        self.calls += 1
        return ProviderResponse('{"answer":"supported"}', input_tokens=17, output_tokens=5)


class FailingProvider:
    cache_identity = "test-provider-failure"

    def complete(self, prompt: str, *, model: str, params: dict[str, object]) -> ProviderResponse:
        del prompt, model, params
        raise RuntimeError("provider unavailable")


def make_http_client(tmp_path: Path, transport: Transport, sleeps: list[float]) -> HttpClient:
    return HttpClient(
        user_agent="AutoResearch-test/0.1",
        timeout_seconds=1,
        requests_per_second=100_000,
        retry_attempts=2,
        cache=DiskCache(tmp_path, "http"),
        transport=transport,
        sleeper=sleeps.append,
    )


def test_settings_parse_defaults_and_reject_invalid_limits() -> None:
    settings = Settings(_env_file=None, llm_api_key="", max_articles=30)  # type: ignore[call-arg, arg-type]
    assert settings.llm_provider == "mock"
    assert settings.llm_api_key is None
    assert settings.max_articles == 30
    with pytest.raises(ValidationError):
        Settings(_env_file=None, max_articles=0)  # type: ignore[call-arg]


def test_settings_construct_configured_clients_without_secrets(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        cache_dir=tmp_path,
        contact_email="team@example.org",
    )  # type: ignore[call-arg]
    http = create_http_client(settings)
    llm = create_llm_client(settings)
    assert http.user_agent == settings.user_agent
    assert http.contact_email == "team@example.org"
    assert isinstance(llm.provider, MockLLM)


def test_structured_log_redacts_secret_fields() -> None:
    import logging

    record = logging.LogRecord("test", logging.INFO, "x.py", 1, "call completed", (), None)
    record.api_key = "do-not-log"
    record.run_id = "r1"
    output = JsonFormatter().format(record)
    parsed = json.loads(output)
    assert parsed["api_key"] == "[REDACTED]"
    assert parsed["run_id"] == "r1"
    assert "do-not-log" not in output


def test_contract_models_require_structured_fields() -> None:
    article = Article(
        id="PMID:123",
        title="Example",
        source="pubmed",
        fetched_at=datetime.now(UTC),
    )
    assert article.authors == []
    assert Claim(text="Supported", evidence=[Evidence(chunk_id="PMID:123#abs-1", quote="proof")])
    with pytest.raises(ValidationError):
        Claim(text="Unsupported", evidence=[])
    with pytest.raises(ValidationError):
        RunManifest.model_validate({"run_id": "r1", "model": "mock"})
    with pytest.raises(ValidationError, match="require evidence"):
        ExtractionCard(article_id="PMID:123", objective="Estimate effect")
    card = ExtractionCard(
        article_id="PMID:123",
        objective="Estimate effect",
        evidence=[
            FieldEvidence(
                field="objective",
                chunk_id="PMID:123#abs-1",
                quote="This study estimated effect",
            )
        ],
    )
    assert card.objective == "Estimate effect"
    with pytest.raises(ValidationError, match="two evidence"):
        Gap.model_validate(
            {
                "id": "gap-1",
                "type": "population",
                "description": "Underrepresented group",
                "evidence": [{"chunk_id": "PMID:123#abs-1", "quote": "small group"}],
                "negative_search": {"query": "targeted query", "hits": 0},
                "scores": {"novelty": 2, "feasibility": 3, "impact": 4, "evidence": 5},
                "status": "verified",
            }
        )


def test_mock_llm_returns_valid_json_and_cache_avoids_second_call(tmp_path: Path) -> None:
    provider = MockLLM(['{"answer":"supported"}'])
    client = LLMClient(
        provider,
        model="mock-v1",
        cache=DiskCache(tmp_path, "llm"),
        budget=TokenBudget(10_000),
    )
    first = client.generate_json("Summarize this", ResultModel)
    second = client.generate_json("Summarize this", ResultModel)
    assert first.answer == second.answer == "supported"
    assert provider.calls == 1
    assert client.provider_call_count == 1


def test_llm_repairs_invalid_json_at_most_twice(tmp_path: Path) -> None:
    provider = MockLLM(["not json", '{"wrong":true}', '{"answer":"fixed"}'])
    client = LLMClient(
        provider,
        model="mock-v1",
        cache=DiskCache(tmp_path, "llm"),
        budget=TokenBudget(20_000),
        max_retries=2,
    )
    assert client.generate_json("Summarize", ResultModel).answer == "fixed"
    assert provider.calls == 3
    assert client.provider_call_count == 3
    failing = LLMClient(
        MockLLM(["bad", "bad", "bad"]),
        model="mock-v1",
        cache=DiskCache(tmp_path, "llm-fail"),
        budget=TokenBudget(20_000),
        max_retries=2,
    )
    with pytest.raises(InvalidLLMOutput):
        failing.generate_json("Summarize", ResultModel)


def test_token_budget_rejects_call_before_provider_invocation(tmp_path: Path) -> None:
    provider = MockLLM(['{"answer":"unused"}'])
    client = LLMClient(
        provider,
        model="mock-v1",
        cache=DiskCache(tmp_path, "llm"),
        budget=TokenBudget(5),
        default_output_tokens=4,
    )
    with pytest.raises(BudgetExceeded):
        client.generate_json("abcdefgh", ResultModel)
    assert provider.calls == 0


def test_prompt_token_estimate_is_not_one_token_per_utf8_byte() -> None:
    assert estimate_input_tokens("a" * 1_000) == 500
    assert estimate_input_tokens("é" * 1_000) == 1_000


def test_llm_budget_reconciles_reservation_with_provider_usage(tmp_path: Path) -> None:
    budget = TokenBudget(1_000)
    provider = UsageProvider()
    client = LLMClient(
        provider,
        model="usage-v1",
        cache=DiskCache(tmp_path, "llm-usage"),
        budget=budget,
        max_retries=0,
        default_output_tokens=200,
    )

    for index in range(10):
        result = client.generate_json(f"Summarize this passage {index}", ResultModel)

    assert result.answer == "supported"
    assert provider.calls == 10
    assert budget.reported_tokens == 220
    assert budget.reserved_tokens == 220
    assert budget.remaining_tokens == 780


def test_failed_provider_call_releases_its_token_reservation(tmp_path: Path) -> None:
    budget = TokenBudget(1_000)
    client = LLMClient(
        FailingProvider(),
        model="failure-v1",
        cache=DiskCache(tmp_path, "llm-failure"),
        budget=budget,
        max_retries=0,
        default_output_tokens=200,
    )

    with pytest.raises(RuntimeError, match="provider unavailable"):
        client.generate_json("Summarize this", ResultModel)

    assert budget.reserved_tokens == 0
    assert budget.remaining_tokens == 1_000


def test_openai_compatible_adapter_uses_chat_completions_contract(tmp_path: Path) -> None:
    from pydantic import SecretStr

    from autoresearch.http.client import HttpResponse

    transport = FakeTransport(
        [
            HttpResponse(
                200,
                {},
                b'{"choices":[{"message":{"content":"{}"}}],'
                b'"usage":{"prompt_tokens":3,"completion_tokens":4}}',
            )
        ]
    )
    http = make_http_client(tmp_path, transport, [])
    provider = OpenAICompatibleProvider(
        http, base_url="https://llm.example/v1", api_key=SecretStr("test-secret")
    )
    response = provider.complete(
        "Return JSON",
        model="test-model",
        params={
            "max_output_tokens": 32,
            "json_schema": {
                "type": "object",
                "properties": {"answer": {"type": "string"}},
                "required": ["answer"],
            },
        },
    )
    method, url, headers, body, _ = transport.requests[0]
    payload = json.loads(body or b"{}")
    assert method == "POST"
    assert url == "https://llm.example/v1/chat/completions"
    assert headers["Authorization"] == "Bearer test-secret"
    assert payload["max_completion_tokens"] == 32
    assert payload["response_format"]["type"] == "json_schema"
    assert response.content == "{}"
    assert response.input_tokens == 3
    assert response.output_tokens == 4


def test_ollama_adapter_uses_native_chat_contract(tmp_path: Path) -> None:
    from autoresearch.http.client import HttpResponse

    transport = FakeTransport(
        [
            HttpResponse(
                200,
                {},
                b'{"message":{"content":"{}"},"prompt_eval_count":2,"eval_count":3}',
            )
        ]
    )
    http = make_http_client(tmp_path, transport, [])
    provider = OllamaProvider(http)
    schema = {
        "type": "object",
        "properties": {"answer": {"type": "string"}},
        "required": ["answer"],
    }
    response = provider.complete(
        "Return JSON",
        model="qwen3:4b",
        params={"max_output_tokens": 16, "json_schema": schema},
    )
    method, url, headers, body, _ = transport.requests[0]
    payload = json.loads(body or b"{}")
    assert method == "POST"
    assert url == "http://localhost:11434/api/chat"
    assert headers["User-Agent"] == "AutoResearch-test/0.1"
    assert payload["stream"] is False
    assert payload["think"] is False
    assert payload["options"]["num_predict"] == 16
    assert payload["format"] == schema
    assert response.content == "{}"
    assert response.input_tokens == 2
    assert response.output_tokens == 3


def test_http_get_cache_avoids_repeated_transport_call(tmp_path: Path) -> None:
    transport = FakeTransport([HttpResponse(200, {}, b'{"items":[1,2]}')])
    client = make_http_client(tmp_path, transport, [])
    assert client.request_json("GET", "https://example.test/items", cache_get=True) == {
        "items": [1, 2]
    }
    assert client.request_json("GET", "https://example.test/items", cache_get=True) == {
        "items": [1, 2]
    }
    assert transport.calls == 1


def test_http_retries_429_and_server_errors_with_backoff(tmp_path: Path) -> None:
    transport = FakeTransport(
        [
            HttpResponse(429, {"retry-after": "0"}, b'{"error":"slow down"}'),
            HttpResponse(503, {}, b'{"error":"unavailable"}'),
            HttpResponse(200, {}, b'{"ok":true}'),
        ]
    )
    sleeps: list[float] = []
    client = make_http_client(tmp_path, transport, sleeps)
    assert client.request_json("GET", "https://example.test/resource") == {"ok": True}
    assert transport.calls == 3
    assert sleeps == [0.0, 0.5]


def test_rate_limiter_enforces_interval_without_real_wait() -> None:
    now = [0.0]
    delays: list[float] = []

    def sleep_for(delay: float) -> None:
        delays.append(delay)
        now[0] += delay

    limiter = RateLimiter(2, clock=lambda: now[0], sleeper=sleep_for)
    limiter.wait()
    limiter.wait()
    assert delays == [0.5]
    assert now[0] == 0.5


def test_migration_up_and_down(tmp_path: Path) -> None:
    project_root = Path(__file__).parents[1]
    config = Config(str(project_root / "alembic.ini"))
    database_path = (tmp_path / "migration.db").as_posix()
    config.attributes["database_url"] = f"sqlite:///{database_path}"
    command.upgrade(config, "head")
    engine = create_engine(f"sqlite:///{database_path}")
    try:
        assert "run_manifests" in inspect(engine).get_table_names()
        command.downgrade(config, "base")
        assert "run_manifests" not in inspect(engine).get_table_names()
    finally:
        engine.dispose()
