"""Capture five real PubMed/MeSH validation fixtures using deterministic draft outputs."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from autoresearch.budget import TokenBudget
from autoresearch.cache.disk import DiskCache
from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.http.client import HttpClient, HttpResponse, Transport, UrllibTransport
from autoresearch.llm.client import LLMClient
from autoresearch.llm.providers import MockLLM
from autoresearch.query_agent import MeshResolver, QueryPlanner
from autoresearch.settings import Settings

ROOT = Path(__file__).parents[1]
INPUT_PATH = ROOT / "tests" / "fixtures" / "query_agent" / "five_topics.json"
OUTPUT_DIR = ROOT / "tests" / "fixtures" / "query_agent"


class RecordingTransport:
    def __init__(self) -> None:
        self.inner: Transport = UrllibTransport()
        self.topic_slug = ""
        self.mesh_files: set[str] = set()

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        response = self.inner.request(method, url, headers, body, timeout)
        if "/mesh/lookup/descriptor" in url:
            query = parse_qs(urlparse(url).query)
            candidate = query.get("label", ["unknown"])[0]
            slug = re.sub(r"[^a-z0-9]+", "_", candidate.casefold()).strip("_")
            filename = f"mesh_{slug}.json"
            (OUTPUT_DIR / filename).write_bytes(response.body)
            self.mesh_files.add(filename)
        elif "esearch.fcgi" in url:
            (OUTPUT_DIR / f"esearch_{self.topic_slug}.xml").write_bytes(response.body)
        return response


def main() -> int:
    settings = Settings()
    if not settings.ncbi_email:
        raise SystemExit("Set NCBI_EMAIL in the local ignored .env file first.")
    topics: list[dict[str, Any]] = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    recorder = RecordingTransport()
    http = HttpClient(
        user_agent=settings.user_agent,
        contact_email=settings.contact_email,
        timeout_seconds=settings.http_timeout_seconds,
        requests_per_second=settings.http_requests_per_second,
        retry_attempts=settings.http_retry_attempts,
        cache=DiskCache(settings.cache_dir, "query-agent-fixture-http"),
        transport=recorder,
    )
    responses = [
        json.dumps(
            {
                "keywords": topic["keywords"],
                "mesh_candidates": topic["mesh_candidates"],
                "pico": topic["pico"],
            }
        )
        for topic in topics
    ]
    planner = QueryPlanner(
        LLMClient(
            MockLLM(responses),
            model="fixture-query-planner-v1",
            cache=DiskCache(settings.cache_dir, "query-agent-fixture-llm-v4"),
            budget=TokenBudget(settings.llm_max_tokens_per_run),
        ),
        MeshResolver(http),
        PubMedConnector(
            http,
            email=settings.ncbi_email,
            tool=settings.ncbi_tool,
            api_key=settings.ncbi_api_key,
        ),
    )
    plans = []
    for topic in topics:
        recorder.topic_slug = re.sub(r"[^a-z0-9]+", "_", topic["topic"].casefold()).strip("_")
        plan = planner.finalize(topic["topic"], planner.draft(topic["topic"]))
        if plan.result_count <= 0:
            raise RuntimeError(f"No PubMed results for fixture topic: {topic['topic']}")
        plans.append(plan.model_dump(mode="json"))
    fixture = {
        "validation_source": "live NLM MeSH lookup and PubMed ESearch",
        "prompt_version": "query-planner-v1",
        "topics": plans,
    }
    (OUTPUT_DIR / "live_plans.json").write_text(
        json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Captured {len(plans)} live plans and {len(recorder.mesh_files)} MeSH responses.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
