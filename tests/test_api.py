"""Authenticated asynchronous API contract tests using fake runners."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from api.app import RunHandler, create_app
from autoresearch.models import PICO
from autoresearch.query_agent import QueryPlan

TOKEN = "test-local-token-that-is-long-enough-123456"


def _handler(
    pdf_data: bytes,
    title: str,
    topic: str | None,
    query_plan_json: str | None,
    run_dir: Path,
) -> tuple[dict[str, Any], dict[str, Path]]:
    run_dir.mkdir(parents=True, exist_ok=True)
    report = run_dir / "report.md"
    report.write_text(f"# {title}\n\n{topic or 'topic'}", encoding="utf-8")
    return {
        "title": title,
        "topic": topic,
        "query_plan_json": query_plan_json,
        "file_size": len(pdf_data),
    }, {"markdown": report}


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    handler: RunHandler = _handler
    return TestClient(create_app(token=TOKEN, run_handler=handler, output_root=tmp_path))


def test_health_is_public_but_reveals_no_configuration(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_run_submission_requires_bearer_token(client: TestClient) -> None:
    response = client.post(
        "/api/runs",
        files={"thesis_pdf": ("candidate.pdf", b"%PDF-1.4 payload", "application/pdf")},
        data={"title": "Candidate thesis"},
    )
    assert response.status_code == 401


def test_run_submission_returns_status_and_report_download(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/runs",
        headers={"Authorization": f"Bearer {TOKEN}"},
        files={"thesis_pdf": ("candidate.pdf", b"%PDF-1.4 payload", "application/pdf")},
        data={"title": "Candidate thesis", "topic": "cardiology"},
    )
    assert response.status_code == 202
    run_id = response.json()["run_id"]
    status = client.get(
        f"/api/runs/{run_id}", headers={"Authorization": f"Bearer {TOKEN}"}
    )
    assert status.status_code == 200
    assert status.json()["state"] == "completed"
    result = client.get(
        f"/api/runs/{run_id}/result", headers={"Authorization": f"Bearer {TOKEN}"}
    )
    assert result.json()["title"] == "Candidate thesis"
    report = client.get(
        f"/api/runs/{run_id}/reports/markdown",
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert report.status_code == 200
    assert "Candidate thesis" in report.text


def test_api_rejects_non_pdf_and_unknown_report_format(client: TestClient) -> None:
    bad = client.post(
        "/api/runs",
        headers={"Authorization": f"Bearer {TOKEN}"},
        files={"thesis_pdf": ("candidate.txt", b"not pdf", "application/pdf")},
        data={"title": "Candidate thesis"},
    )
    assert bad.status_code == 415
    unknown = client.get(
        "/api/runs/not-real/reports/arbitrary",
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert unknown.status_code == 404


def test_api_accepts_only_a_human_approved_query_plan(client: TestClient) -> None:
    plan = QueryPlan(
        topic="cardiology",
        keywords=["cardiology", "heart disease", "cardiovascular"],
        pico=PICO(p="Adults with heart disease"),
        pubmed_query='"cardiology"[Title/Abstract]',
        result_count=4,
        review_status="accepted",
        reviewed_at=datetime.now(UTC),
    )
    response = client.post(
        "/api/runs",
        headers={"Authorization": f"Bearer {TOKEN}"},
        files={"thesis_pdf": ("candidate.pdf", b"%PDF-1.4 payload", "application/pdf")},
        data={
            "title": "Candidate thesis",
            "topic": "cardiology",
            "query_plan_json": json.dumps(plan.model_dump(mode="json")),
        },
    )
    assert response.status_code == 202
    run_id = response.json()["run_id"]
    result = client.get(
        f"/api/runs/{run_id}/result", headers={"Authorization": f"Bearer {TOKEN}"}
    )
    assert result.json()["query_plan_json"] == json.dumps(plan.model_dump(mode="json"))

    unapproved = plan.model_copy(update={"review_status": "pending"})
    rejected = client.post(
        "/api/runs",
        headers={"Authorization": f"Bearer {TOKEN}"},
        files={"thesis_pdf": ("candidate.pdf", b"%PDF-1.4 payload", "application/pdf")},
        data={
            "title": "Candidate thesis",
            "topic": "cardiology",
            "query_plan_json": json.dumps(unapproved.model_dump(mode="json")),
        },
    )
    assert rejected.status_code == 422


def test_api_requires_a_long_nonempty_token() -> None:
    with pytest.raises(RuntimeError, match="at least 24 characters"):
        create_app(token="too-short")
