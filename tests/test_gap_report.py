"""Selected-gap report and API tests using an explicit offline fixture."""

from __future__ import annotations

import json
import urllib.request
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from api.app import RunHandler, create_app
from autoresearch.cleaning import CleanedCorpus, RankedArticle
from autoresearch.gaps import GapAnalysis
from autoresearch.models import (
    PICO,
    Article,
    Evidence,
    Gap,
    GapResearchContext,
    GapScores,
    NegativeSearch,
    Problematique,
    RunManifest,
)
from autoresearch.proposals import ProposalResult
from autoresearch.query_agent import QueryPlan
from autoresearch.reporting import (
    evidence_source_label,
    gap_choice_label,
    gap_claim_text,
    gap_explanation,
    gap_origin_label,
    gap_status_reason,
    gap_title,
    write_selected_gap_pdf,
)
from autoresearch.synthesis import SynthesisResult
from autoresearch.theses import ThesisRecord
from autoresearch.verification import VerificationReport
from autoresearch.workflow import ResearchRunResult, SourceCoverage

TOKEN = "test-local-token-that-is-long-enough-123456"


def _result(*, verified: bool = False, long_quote: bool = False) -> ResearchRunResult:
    candidate = ThesisRecord(
        thesis_id="candidate:fixture",
        title="Thèse candidate sur l’insuffisance cardiaque",
        repository="document fourni",
        document_type="CANDIDATE",
        year=2025,
    )
    article = Article(
        id="PMID:12345",
        pmid="12345",
        title="Right heart failure: a review",
        authors=["Example A"],
        year=2024,
        journal="Example Journal",
        source="pubmed",
        fetched_at=datetime(2025, 1, 1, tzinfo=UTC),
    )
    evidence = [
        Evidence(
            chunk_id="candidate:fixture:page-210:1",
            quote=(
                "Les essais randomisés demeurent limités. " * 60
                if long_quote
                else "Les essais randomisés demeurent limités."
            ),
        )
    ]
    if verified:
        evidence.append(
            Evidence(
                chunk_id="PMID:12345:abstract:1",
                quote="Further studies are needed to clarify the evidence.",
            )
        )
    gap = Gap(
        id="gap-fixture",
        type="stated_limit",
        description="Thesis-stated research gap candidate: essais randomisés encore limités",
        evidence=evidence,
        negative_search=NegativeSearch(
            query="right heart failure randomized studies",
            hits=0,
            executed=verified,
            complete=verified,
            sources=["pubmed", "europepmc"] if verified else [],
            searched_at=datetime(2025, 2, 1, tzinfo=UTC) if verified else None,
        ),
        scores=GapScores(novelty=0.5, feasibility=0.5, impact=0.5, evidence=0.5),
        status="verified" if verified else "unverified",
    )
    proposals = ProposalResult(
        proposals=(
            [
                Problematique(
                    id=f"question-{index}",
                    gap_id=gap.id,
                    statement=f"Question de recherche {index}",
                    pico=PICO(p="Adultes", i="Suivi", c="Usuel", o="Évolution"),
                    supporting_refs=[item.chunk_id for item in evidence],
                )
                for index in range(3)
            ]
            if verified
            else []
        ),
        insufficient_verified_gaps=not verified,
    )
    return ResearchRunResult(
        manifest=RunManifest(
            run_id="run-fixture",
            model="offline-test-fixture",
            started_at=datetime(2025, 2, 1, tzinfo=UTC),
            duration_seconds=0,
            llm_provider_calls=0,
            config_hash="fixture",
        ),
        topic="Insuffisance cardiaque droite",
        candidate_thesis=candidate,
        prior_theses=[],
        corpus=CleanedCorpus(
            query="Insuffisance cardiaque droite",
            input_count=1,
            deduplicated_count=1,
            filtered_count=1,
            articles=[RankedArticle(article=article, relevance_score=0.8, score_components={})],
        ),
        extraction_cards=[],
        synthesis=SynthesisResult(insufficient_evidence=True),
        gaps=GapAnalysis(gaps=[gap]),
        proposals=proposals,
        verification=VerificationReport(
            valid=True,
            checked_articles=1,
            checked_claims=0,
            checked_extraction_cards=0,
        ),
        coverage=SourceCoverage(returned_count={"pubmed": 1}),
        report_markdown="# Test fixture report",
        duration_seconds=0,
    )


def test_selected_gap_report_has_sections_unicode_and_page_numbers(tmp_path: Path) -> None:
    result = _result(long_quote=True)
    path = write_selected_gap_pdf(result, "gap-fixture", tmp_path / "selected.pdf")
    reader = PdfReader(path)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)

    assert len(reader.pages) >= 10
    assert "Contexte de la thèse candidate" in text
    assert "Méthode et recherche enregistrée" in text
    assert "Questions à examiner avant de retenir le gap" in text
    assert "Thèse candidate sur l’insuffisance cardiaque" in text
    assert "Formulation extraite" in text
    assert "Travaux existants" in text
    assert "Références" in text
    assert "La PICO n’est pas proposée" in text
    assert "Thèse candidate (PDF fourni)" in text
    assert "user-upload" not in text
    assert "Page 1" in text
    assert "demeurent limités." in text


def test_verified_gap_can_include_pico_and_human_source_labels(tmp_path: Path) -> None:
    result = _result(verified=True)
    gap = result.gaps.gaps[0]

    assert gap_title(gap) == "Limite de recherche à examiner"
    assert gap_claim_text(gap) == "essais randomisés encore limités"
    broken_line = gap.model_copy(
        update={"description": "Thesis-stated research gap candidate: spécifi- quement étudié"}
    )
    assert gap_claim_text(broken_line) == "spécifiquement étudié"
    assert "Vérifié par les contrôles automatiques" in gap_status_reason(gap)
    assert "validation scientifique indépendante" in gap_status_reason(gap)
    assert "limite" in gap_explanation(gap)
    assert evidence_source_label(result, gap.evidence[0].chunk_id).endswith("p. 210")
    label = gap_choice_label(gap, 2)
    assert label.startswith("Piste 2 — Limite de recherche à examiner")
    assert "essais randomisés encore limités" in label
    assert gap.id not in label
    path = write_selected_gap_pdf(result, gap.id, tmp_path / "verified.pdf")
    report_text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    assert "Question PICO" in report_text
    assert "Adultes" in report_text


def test_gap_origin_comes_only_from_resolvable_evidence() -> None:
    result = _result()
    candidate_gap = result.gaps.gaps[0]
    assert gap_origin_label(result, candidate_gap) == "Thèse candidate"

    verified_result = _result(verified=True)
    assert gap_origin_label(verified_result, verified_result.gaps.gaps[0]) == (
        "Thèse candidate et autres documents"
    )

    unknown_evidence_gap = candidate_gap.model_copy(
        update={
            "evidence": [
                Evidence(
                    chunk_id="unknown-document:page-4:1",
                    quote="A source that is not in this run's metadata.",
                )
            ]
        }
    )
    assert gap_origin_label(result, unknown_evidence_gap).startswith("Origine indéterminée")


def test_api_generates_pdf_for_selected_gap_and_rejects_unknown_gap(tmp_path: Path) -> None:
    result = _result()
    plan = QueryPlan(
        topic=result.topic,
        keywords=["right heart failure", "cardiology", "echocardiography"],
        pico=PICO(p="Adults", i="Not specified", c="Not specified", o="Clinical outcomes"),
        pubmed_query='"right heart failure"[Title/Abstract]',
        result_count=4,
        review_status="accepted",
        reviewed_at=datetime.now(UTC),
    )

    def handler(
        _pdf_data: bytes,
        _title: str,
        _topic: str | None,
        _query_plan_json: str | None,
        _run_dir: Path,
    ) -> tuple[dict[str, Any], dict[str, Path]]:
        return result.model_dump(mode="json"), {}

    run_handler: RunHandler = handler
    research_context = GapResearchContext(
        query="right heart failure epidemiology",
        searched_at=datetime(2025, 2, 2, tzinfo=UTC),
        source_counts={"PubMed": 9},
        articles=[result.corpus.articles[0].article],
    )
    client = TestClient(
        create_app(
            token=TOKEN,
            run_handler=run_handler,
            gap_research_handler=lambda _result, _gap: research_context,
            query_plan_handler=lambda _pdf, title, _topic: {
                "title": title or result.candidate_thesis.title,
                "topic": result.topic,
                "query_plan": plan.model_dump(mode="json"),
            },
            output_root=tmp_path,
        )
    )
    upload = {"thesis_pdf": ("candidate.pdf", b"%PDF-1.4 payload", "application/pdf")}
    preview = client.post(
        "/api/query-plan",
        headers={"Authorization": f"Bearer {TOKEN}"},
        files=upload,
        data={"title": result.candidate_thesis.title, "topic": result.topic},
    )
    assert preview.status_code == 200
    assert preview.json()["query_plan"]["result_count"] == 4

    started = client.post(
        "/api/runs",
        headers={"Authorization": f"Bearer {TOKEN}"},
        files=upload,
        data={
            "title": result.candidate_thesis.title,
            "topic": result.topic,
            "query_plan_json": json.dumps(plan.model_dump(mode="json")),
        },
    )
    assert started.status_code == 202
    run_id = started.json()["run_id"]

    unauthorized = client.post(
        f"/api/runs/{run_id}/gap-report",
        json={"gap_id": "gap-fixture"},
    )
    report = client.post(
        f"/api/runs/{run_id}/gap-report",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={"gap_id": "gap-fixture"},
    )
    missing = client.post(
        f"/api/runs/{run_id}/gap-report",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={"gap_id": "not-a-gap"},
    )

    assert report.status_code == 200
    assert report.content.startswith(b"%PDF-")
    report_text = "\n".join(
        page.extract_text() or "" for page in PdfReader(BytesIO(report.content)).pages
    )
    assert "right heart failure epidemiology" in report_text
    assert "PubMed : 9" in report_text
    assert unauthorized.status_code == 401
    assert missing.status_code == 404


def test_streamlit_requires_gap_choice_and_downloads_its_report(
    monkeypatch: Any,
) -> None:
    result = _result()
    gap = result.gaps.gaps[0]
    gap = gap.model_copy(
        update={
            "negative_search": gap.negative_search.model_copy(
                update={
                    "executed": True,
                    "hits": 2,
                    "lexical_candidates": [
                        "PMID:98765 - Prospective right heart failure cohort"
                    ],
                }
            )
        }
    )
    result.gaps.gaps[0] = gap
    report_bytes = b"%PDF-1.4 selected-gap-fixture"
    requested_gap_ids: list[str] = []

    def fake_urlopen(request: object, timeout: float = 0) -> MagicMock:
        del timeout
        if isinstance(request, urllib.request.Request):
            if request.full_url.endswith("/gap-report") and request.data is not None:
                payload = json.loads(cast(bytes, request.data).decode("utf-8"))
                requested_gap_ids.append(str(payload["gap_id"]))
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = report_bytes
        return response

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("API_TOKEN", TOKEN)
    monkeypatch.setenv("AUTORESEARCH_API_URL", "http://offline-test.invalid")

    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "ui" / "app.py"), default_timeout=30
    )
    app.session_state["autoresearch_result"] = result.model_dump(mode="json")
    app.session_state["autoresearch_run_id"] = "run-fixture"
    app.run()

    generate_button = next(
        button for button in app.button if button.label == "Générer mon rapport PDF"
    )
    assert generate_button.disabled
    assert app.radio[0].value is None
    assert all(gap.id not in str(option) for option in app.radio[0].options)
    assert any("Origine : Thèse candidate" in caption.value for caption in app.caption)
    assert any(
        "Correspondances \u00e0 examiner" in markdown.value for markdown in app.markdown
    )
    assert any("PMID:98765" in markdown.value for markdown in app.markdown)

    app.radio[0].set_value(0).run()
    generate_button = next(
        button for button in app.button if button.label == "Générer mon rapport PDF"
    )
    assert not generate_button.disabled
    generate_button.click().run()

    assert requested_gap_ids == [gap.id]
    assert any(button.label == "Télécharger le rapport PDF" for button in app.download_button)
    assert not app.exception
