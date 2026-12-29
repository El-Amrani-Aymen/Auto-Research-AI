"""Offline query planner tests, including five B13 topic examples and human approval."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autoresearch.budget import TokenBudget
from autoresearch.cache.disk import DiskCache
from autoresearch.connectors.pubmed import PubMedConnector, parse_esearch_xml
from autoresearch.http.client import HttpClient, HttpResponse, Transport
from autoresearch.llm.client import InvalidLLMOutput, LLMClient
from autoresearch.llm.providers import MockLLM
from autoresearch.models import PICO
from autoresearch.query_agent import (
    MESH_LOOKUP_URL,
    MeshResolver,
    QueryDraft,
    QueryPlan,
    QueryPlanner,
    accept_plan,
    save_plan,
)

FIXTURES = Path(__file__).parent / "fixtures" / "query_agent"


class QueueTransport:
    def __init__(self, responses: list[object]) -> None:
        self.responses = list(responses)
        self.requests: list[str] = []

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        self.requests.append(url)
        response = self.responses.pop(0)
        content = response if isinstance(response, bytes) else json.dumps(response).encode()
        return HttpResponse(200, {"content-type": "application/json"}, content)


def make_http(tmp_path: Path, transport: Transport) -> HttpClient:
    return HttpClient(
        user_agent="AutoResearch-query-tests/0.1",
        timeout_seconds=1,
        requests_per_second=100_000,
        retry_attempts=0,
        cache=DiskCache(tmp_path, "query-agent-http"),
        transport=transport,
    )


def _draft_response(topic: dict[str, object]) -> str:
    return json.dumps(
        {
            "keywords": topic["keywords"],
            "mesh_candidates": topic["mesh_candidates"],
            "pico": topic["pico"],
        }
    )


def test_five_spec_topics_produce_searchable_queries_with_verified_mesh(
    tmp_path: Path,
) -> None:
    topics = json.loads((FIXTURES / "five_topics.json").read_text(encoding="utf-8"))
    mesh_response = [{"resource": "http://id.nlm.nih.gov/mesh/D006333", "label": "Heart Failure"}]
    responses: list[object] = [mesh_response]
    responses.extend(
        b"<eSearchResult><Count>12</Count><IdList><Id>123</Id></IdList></eSearchResult>"
        for _ in topics
    )
    transport = QueueTransport(responses)
    http = make_http(tmp_path, transport)
    planner = QueryPlanner(
        LLMClient(
            MockLLM([_draft_response(topic) for topic in topics]),
            model="mock-query-v1",
            cache=DiskCache(tmp_path, "query-agent-llm"),
            budget=TokenBudget(100_000),
        ),
        MeshResolver(http),
        PubMedConnector(http, email="developer@example.org", tool="AutoResearchTest"),
    )

    plans = [planner.finalize(item["topic"], planner.draft(item["topic"])) for item in topics]

    assert len(plans) == 5
    assert all(plan.result_count == 12 for plan in plans)
    assert all(plan.mesh_terms[0].label == "Heart Failure" for plan in plans)
    assert all("[MeSH Terms]" in plan.pubmed_query for plan in plans)
    assert all('"2015"[Date - Publication]' in plan.pubmed_query for plan in plans)
    assert sum(url.startswith(MESH_LOOKUP_URL) for url in transport.requests) == 1
    assert sum("esearch.fcgi" in url for url in transport.requests) == 5


def test_captured_live_five_topic_fixture_has_exact_mesh_hits_and_pubmed_results() -> None:
    live_path = FIXTURES / "live_plans.json"
    if not live_path.exists():
        pytest.skip("real NLM/PubMed verification fixtures have not been captured")
    live = json.loads(live_path.read_text(encoding="utf-8"))
    assert len(live["topics"]) == 5
    for plan in live["topics"]:
        assert plan["result_count"] > 0
        result = parse_esearch_xml(
            (FIXTURES / f"esearch_{_slug(plan['topic'])}.xml").read_bytes(),
            plan["pubmed_query"],
            retmax=1,
        )
        assert result.count == plan["result_count"]
        assert result.ids
        for descriptor in plan["mesh_terms"]:
            mesh_records = json.loads(
                (FIXTURES / f"mesh_{_slug(descriptor['label'])}.json").read_text(encoding="utf-8")
            )
            assert any(
                item["label"].casefold() == descriptor["label"].casefold()
                and item["resource"] == descriptor["uri"]
                for item in mesh_records
            )


def test_unverified_mesh_candidates_are_never_added_to_query(tmp_path: Path) -> None:
    transport = QueueTransport(
        [
            [{"resource": "http://id.nlm.nih.gov/mesh/D006333", "label": "Heart Failure"}],
            b"<eSearchResult><Count>3</Count><IdList><Id>1</Id></IdList></eSearchResult>",
        ]
    )
    http = make_http(tmp_path, transport)
    resolver = MeshResolver(http)
    assert resolver.verify("Made Up Cardiac Descriptor") is None


def test_final_plan_drops_unverified_mesh_candidates(tmp_path: Path) -> None:
    transport = QueueTransport(
        [
            [{"resource": "http://id.nlm.nih.gov/mesh/D006333", "label": "Heart Failure"}],
            [],
            b"<eSearchResult><Count>3</Count><IdList><Id>1</Id></IdList></eSearchResult>",
        ]
    )
    http = make_http(tmp_path, transport)
    planner = QueryPlanner(
        LLMClient(
            MockLLM([]),
            model="mock-query-v1",
            cache=DiskCache(tmp_path, "unused-llm"),
            budget=TokenBudget(100_000),
        ),
        MeshResolver(http),
        PubMedConnector(http, email="developer@example.org", tool="AutoResearchTest"),
        prompt_text="unused",
    )
    draft = QueryDraft(
        keywords=["heart failure", "cardiac failure", "ventricular dysfunction"],
        mesh_candidates=["Heart Failure", "Made Up Cardiac Descriptor"],
        pico=PICO(p="adults", i=None, c=None, o="mortality"),
    )

    plan = planner.finalize("heart failure", draft)

    assert [term.label for term in plan.mesh_terms] == ["Heart Failure"]
    assert plan.unverified_mesh_candidates == ["Made Up Cardiac Descriptor"]
    assert "Made Up" not in plan.pubmed_query
    assert plan.result_count == 3
    assert plan.prompt_version == "query-planner-v2"


def test_invalid_llm_json_uses_existing_r6_failure_path(tmp_path: Path) -> None:
    planner = QueryPlanner(
        LLMClient(
            MockLLM(["not JSON", "still not JSON", "again invalid"]),
            model="mock-query-v1",
            cache=DiskCache(tmp_path, "invalid-query-llm"),
            budget=TokenBudget(100_000),
        ),
        MeshResolver(make_http(tmp_path, QueueTransport([]))),
        PubMedConnector(
            make_http(tmp_path, QueueTransport([])),
            email="developer@example.org",
            tool="AutoResearchTest",
        ),
        prompt_text="Plan {{topic}}",
    )
    with pytest.raises(InvalidLLMOutput):
        planner.draft("heart failure")


def test_only_human_accepted_plans_can_be_saved(tmp_path: Path) -> None:
    plan_data = {
        "topic": "heart failure",
        "keywords": ["heart failure", "cardiac failure", "ventricular dysfunction"],
        "mesh_terms": [],
        "pico": {"p": "adults", "i": None, "c": None, "o": "mortality"},
        "pubmed_query": '"heart failure"[Title/Abstract]',
        "result_count": 1,
    }

    plan = QueryPlan.model_validate(plan_data)
    no_results = plan.model_copy(update={"result_count": 0})
    with pytest.raises(ValueError, match="no PubMed results"):
        save_plan(accept_plan(no_results), tmp_path / "empty.json")
    with pytest.raises(ValueError, match="accepted"):
        save_plan(plan, tmp_path / "rejected.json")
    accepted = accept_plan(plan)
    save_plan(accepted, tmp_path / "accepted.json")
    stored = json.loads((tmp_path / "accepted.json").read_text(encoding="utf-8"))
    assert stored["review_status"] == "accepted"
    assert stored["reviewed_at"] is not None


def _slug(value: str) -> str:
    import re

    return re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")
