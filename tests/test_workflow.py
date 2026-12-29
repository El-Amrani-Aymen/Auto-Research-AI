"""Offline integration test for candidate thesis to sourced PICO report."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from autoresearch.budget import TokenBudget
from autoresearch.cache.disk import DiskCache
from autoresearch.connectors.base import ConnectorSearchResult
from autoresearch.extraction import ExtractionAgent
from autoresearch.http.client import HttpClient, HttpResponse
from autoresearch.llm.client import LLMClient
from autoresearch.llm.providers import MockLLM
from autoresearch.models import PICO, Article, Chunk, ExtractionCard, FieldEvidence
from autoresearch.proposals import ThesisQuestionAgent
from autoresearch.query_agent import QueryPlan
from autoresearch.rag import ChromaChunkIndex, HashingEmbedder
from autoresearch.reporting import export_research_run
from autoresearch.synthesis import SynthesisAgent
from autoresearch.theses import (
    HalThesisConnector,
    ImportedThesis,
    ThesisRecord,
)
from autoresearch.workflow import (
    MAX_NEGATIVE_SEARCH_RECORDS,
    CandidateThesisWorkflow,
    WorkflowApprovalPaused,
    WorkflowCheckpoint,
)


class _EmptyHalTransport:
    def __init__(self, *, include_prior_thesis: bool = False) -> None:
        self.include_prior_thesis = include_prior_thesis
        self.request_count = 0

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        self.request_count += 1
        if self.include_prior_thesis:
            body = (
                b'{"response":{"numFound":1,"start":0,"docs":[{"docType_s":"THESE",'
                b'"halId_s":"prior-001","title_s":["Prior cardiac thesis"],'
                b'"abstract_s":["Long-term outcomes were not assessed."]}]}}'
            )
        else:
            body = b'{"response":{"numFound":0,"start":0,"docs":[]}}'
        return HttpResponse(200, {}, body)


class _ArticleConnector:
    def __init__(self) -> None:
        now = datetime.now(UTC)
        self.articles = [
            Article(
                id=f"pmid:{number}",
                pmid=str(number),
                doi=f"10.1000/test.{number}",
                title=f"Cardiac follow-up cohort {number}",
                abstract=f"Study {number}. Long-term outcomes were not assessed.",
                source="pubmed",
                year=2024,
                fetched_at=now,
            )
            for number in (1, 2)
        ]
        self.search_count = 0
        self.queries: list[str] = []

    def search(self, query: str, *, retmax: int = 20, retstart: int = 0) -> ConnectorSearchResult:
        self.search_count += 1
        self.queries.append(query)
        if "AND" in query:
            return ConnectorSearchResult(
                query=query, count=0, ids=[], retstart=retstart, retmax=retmax
            )
        selected = self.articles[retstart : retstart + retmax]
        return ConnectorSearchResult(
            query=query,
            count=len(self.articles),
            ids=[article.id for article in selected],
            retstart=retstart,
            retmax=retmax,
        )

    def fetch(self, ids: Sequence[str]) -> list[Article]:
        return [article for article in self.articles if article.id in ids]


class _CountedConnector:
    def __init__(self, count: int) -> None:
        self.count = count
        self.search_offsets: list[int] = []

    def search(self, query: str, *, retmax: int = 20, retstart: int = 0) -> ConnectorSearchResult:
        self.search_offsets.append(retstart)
        returned = max(0, min(retmax, self.count - retstart))
        return ConnectorSearchResult(
            query=query,
            count=self.count,
            ids=[str(100_000 + retstart + index) for index in range(returned)],
            retstart=retstart,
            retmax=retmax,
        )

    def fetch(self, ids: Sequence[str]) -> list[Article]:
        return [
            Article(
                id=f"pubmed:{pmid}",
                pmid=pmid,
                doi=None,
                title=f"Unrelated cardiac record {pmid}",
                abstract="An unrelated record without the targeted concept.",
                authors=[],
                year=2024,
                journal="Test journal",
                source="pubmed",
                fetched_at=datetime.now(UTC),
            )
            for pmid in ids
        ]


class _ListArticleConnector:
    def __init__(self, articles: list[Article]) -> None:
        self.articles = articles

    def search(self, query: str, *, retmax: int = 20, retstart: int = 0) -> ConnectorSearchResult:
        selected = self.articles[retstart : retstart + retmax]
        return ConnectorSearchResult(
            query=query,
            count=len(self.articles),
            ids=[article.id for article in selected],
            retstart=retstart,
            retmax=retmax,
        )

    def fetch(self, ids: Sequence[str]) -> list[Article]:
        return [article for article in self.articles if article.id in ids]


def _complete_extraction_draft(response: dict[str, object]) -> dict[str, object]:
    required_fields: dict[str, object] = {
        "objective": None,
        "population": None,
        "intervention": None,
        "comparator": None,
        "outcomes": None,
        "sample_size": None,
        "country": None,
        "limitations": [],
        "future_work": [],
        "condition_subtype": None,
        "lvef_range": None,
        "nyha_class": None,
        "intervention_class": None,
        "primary_endpoint": None,
        "follow_up_duration": None,
        "sex_distribution": None,
        "age_range": None,
        "funding_source": None,
        "setting": None,
        "evidence": [],
        "status": "partial",
    }
    required_fields.update(response)
    return required_fields


def _llm(tmp_path: Path) -> LLMClient:
    extraction_responses = [
        json.dumps(
            {
                "article_id": "hal:prior-001",
                "limitations": ["Long-term outcomes were not assessed."],
                "evidence": [
                    {
                        "field": "limitations",
                        "chunk_id": "hal:prior-001:abstract:1",
                        "quote": "Long-term outcomes were not assessed.",
                    }
                ],
                "status": "partial",
            }
        ),
        *[
            json.dumps(
                {
                    "article_id": f"pmid:{number}",
                    "limitations": ["Long-term outcomes were not assessed."],
                    "evidence": [
                        {
                            "field": "limitations",
                            "chunk_id": f"pmid:{number}:abstract:1",
                            "quote": "Long-term outcomes were not assessed.",
                        }
                    ],
                    "status": "partial",
                }
            )
            for number in (1, 2)
        ],
    ]
    extraction_responses = [
        json.dumps(_complete_extraction_draft(json.loads(response)))
        for response in extraction_responses
    ]
    synthesis_response = {
        "themes": [
            {
                "theme": "Candidate thesis evidence",
                "claims": [
                    {
                        "text": "Candidate source text is available for review.",
                        "evidence": [
                            {
                                "chunk_id": "candidate:demo:page-1:1",
                                "quote": "Candidate thesis methods need comparison.",
                            }
                        ],
                    }
                ],
            }
        ],
        "insufficient_evidence": False,
    }
    proposal_response = {
        "proposals": [
            {
                "id": f"question-{number}",
                "gap_id": "gap-001",
                "statement": f"Cardiac follow-up research question {number}?",
                "pico": {
                    "p": "Adults with cardiac disease",
                    "i": f"Exposure {number}",
                    "c": "Usual care",
                    "o": f"Long-term outcome {number}",
                },
                "supporting_refs": ["pmid:1:abstract:1", "pmid:2:abstract:1"],
            }
            for number in (1, 2, 3)
        ],
        "insufficient_verified_gaps": False,
    }
    return LLMClient(
        MockLLM(
            [
                json.dumps(
                    _complete_extraction_draft(
                        {
                            "article_id": "candidate:demo",
                            "evidence": [],
                        }
                    )
                ),
                *extraction_responses,
                json.dumps(synthesis_response),
                json.dumps(proposal_response),
            ]
        ),
        model="mock-workflow-v1",
        cache=DiskCache(tmp_path, "workflow-llm"),
        budget=TokenBudget(100_000),
        max_retries=0,
    )


def test_negative_search_paginates_a_small_complete_result_set() -> None:
    connector = _CountedConnector(count=132)
    workflow = CandidateThesisWorkflow.__new__(CandidateThesisWorkflow)
    workflow.article_connectors = {"PubMed": connector}
    errors: dict[str, str] = {}

    result = workflow._negative_search('("right heart failure") AND ("multicenter")', errors)

    assert connector.search_offsets == [0, 100]
    assert result.source_counts == {"PubMed": 132}
    assert result.reviewed_records == 132
    assert result.complete
    assert result.lexical_candidates == []
    assert not errors


def test_negative_search_stays_incomplete_above_screening_cap() -> None:
    connector = _CountedConnector(count=MAX_NEGATIVE_SEARCH_RECORDS + 1)
    workflow = CandidateThesisWorkflow.__new__(CandidateThesisWorkflow)
    workflow.article_connectors = {"PubMed": connector}

    result = workflow._negative_search('("right heart failure") AND ("multicenter")', {})

    assert connector.search_offsets == [0, 100]
    assert result.reviewed_records == MAX_NEGATIVE_SEARCH_RECORDS
    assert not result.complete


def test_negative_search_excludes_candidate_thesis_same_cohort() -> None:
    now = datetime.now(UTC)
    same_cohort = Article(
        id="pmid:43217563",
        pmid="43217563",
        doi=None,
        title="Right heart failure cohort at Hassan II Hospital in Agadir",
        abstract="A retrospective cohort of 43 patients was studied.",
        source="pubmed",
        fetched_at=now,
    )
    different_cohort = Article(
        id="pmid:76543210",
        pmid="76543210",
        doi=None,
        title="Right heart failure cohort in Rabat",
        abstract="A retrospective cohort of 43 patients was studied.",
        source="pubmed",
        fetched_at=now,
    )
    candidate_chunk = Chunk(
        chunk_id="candidate:demo:methods:1",
        article_id="candidate:demo",
        section="methods",
        text="The study took place in the cardiology service of Hassan II Hospital in Agadir.",
    )
    candidate_card = ExtractionCard(
        article_id="candidate:demo",
        sample_size=43,
        setting="service de cardiologie de l’hôpital Hassan II d’Agadir",
        evidence=[
            FieldEvidence(
                field="sample_size", chunk_id=candidate_chunk.chunk_id, quote="43 patients"
            ),
            FieldEvidence(
                field="setting",
                chunk_id=candidate_chunk.chunk_id,
                quote="Hassan II Hospital in Agadir",
            ),
        ],
    )
    workflow = CandidateThesisWorkflow.__new__(CandidateThesisWorkflow)
    workflow.article_connectors = {"PubMed": _ListArticleConnector([same_cohort, different_cohort])}

    result = workflow._negative_search(
        '("right heart failure") AND (cohort)',
        {},
        cards=[candidate_card],
        chunks=[candidate_chunk],
    )

    assert result.complete
    assert result.reviewed_records == 2
    assert result.lexical_candidates == ["pmid:76543210 — Right heart failure cohort in Rabat"]
    assert result.excluded_same_cohort == [
        "pmid:43217563 — Right heart failure cohort at Hassan II Hospital in Agadir"
    ]


def test_candidate_thesis_run_searches_and_writes_evidence_backed_proposals(
    tmp_path: Path,
) -> None:
    candidate_thesis = ThesisRecord(
        thesis_id="candidate:demo",
        title="Cardiac research candidate",
        repository="user-upload",
        document_type="CANDIDATE",
    )
    candidate = ImportedThesis(
        thesis=candidate_thesis,
        chunks=[
            Chunk(
                chunk_id="candidate:demo:page-1:1",
                article_id="candidate:demo",
                section="page-1",
                text="Candidate thesis methods need comparison.",
            )
        ],
        page_count=1,
    )
    llm = _llm(tmp_path)
    accepted_plan = QueryPlan(
        topic="cardiology",
        keywords=["cardiology", "heart disease", "cardiovascular disease"],
        pico=PICO(p="Adults with heart disease"),
        pubmed_query="cardiology[Title/Abstract]",
        result_count=10,
        review_status="accepted",
        reviewed_at=datetime.now(UTC),
    )
    hal_transport = _EmptyHalTransport(include_prior_thesis=True)
    article_connector = _ArticleConnector()
    rag_indices: list[ChromaChunkIndex] = []

    def rag_index_factory(run_id: str) -> ChromaChunkIndex:
        index = ChromaChunkIndex(
            tmp_path / "rag" / run_id,
            HashingEmbedder(dimensions=64),
            DiskCache(tmp_path, "rag-embeddings"),
        )
        rag_indices.append(index)
        return index

    workflow = CandidateThesisWorkflow(
        thesis_connector=HalThesisConnector(
            HttpClient(
                user_agent="AutoResearch-tests/0.1",
                timeout_seconds=1,
                requests_per_second=100_000,
                retry_attempts=0,
                cache=DiskCache(tmp_path, "workflow-http"),
                transport=hal_transport,
            )
        ),
        article_connectors={"PubMed": article_connector},
        extraction_agent=ExtractionAgent(llm, "{article_id} {chunks_json}"),
        synthesis_agent=SynthesisAgent(llm, "{topic} {chunks_json}"),
        proposal_agent=ThesisQuestionAgent(llm, "{candidate_title} {gaps_json}"),
        doi_lookup=lambda _: True,
        pmid_lookup=lambda _: True,
        rag_index_factory=rag_index_factory,
    )
    checkpoint_path = tmp_path / "workflow-checkpoint.json"

    def pause_after_extraction(phase: str, details: dict[str, object]) -> bool:
        del details
        return phase != "extraction"

    with pytest.raises(WorkflowApprovalPaused, match="paused after evidence extraction"):
        workflow.run(
            candidate_thesis=candidate,
            topic="cardiology",
            download_prior_full_text=False,
            checkpoint_path=checkpoint_path,
            approval_callback=pause_after_extraction,
            query_plan=accepted_plan,
        )
    checkpoint = WorkflowCheckpoint.model_validate_json(checkpoint_path.read_text(encoding="utf-8"))
    assert checkpoint.stage == "extracted"
    assert checkpoint.llm_provider_calls == 4
    workflow.synthesis_agent = SynthesisAgent(llm, "{topic} {chunks_json}")
    result = workflow.run(
        candidate_thesis=candidate,
        topic="cardiology",
        download_prior_full_text=False,
        checkpoint_path=checkpoint_path,
        resume_from=checkpoint_path,
        approval_callback=lambda _phase, _details: True,
        query_plan=accepted_plan,
    )
    assert hal_transport.request_count == 1
    assert article_connector.search_count == 2  # collection plus the required negative search
    assert article_connector.queries[0] == accepted_plan.pubmed_query
    assert result.coverage.returned_count == {"HAL/TEL": 1, "PubMed": 2}
    assert [thesis.thesis_id for thesis in result.prior_theses] == ["hal:prior-001"]
    assert len(result.corpus.articles) == 2
    assert [card.article_id for card in result.extraction_cards] == [
        "candidate:demo",
        "hal:prior-001",
        "pmid:1",
        "pmid:2",
    ]
    assert result.gaps.gaps[0].status == "verified"
    assert "hal:prior-001:abstract:1" in {
        evidence.chunk_id for evidence in result.gaps.gaps[0].evidence
    }
    assert len(result.proposals.proposals) == 3
    assert result.verification.valid
    assert result.manifest.duration_seconds == result.duration_seconds
    assert result.manifest.llm_provider_calls == 6
    assert result.manifest.params["synthesis_retrieval_mode"] == "chroma_hashing_v1"
    synthesis_chunk_ids = result.manifest.params["synthesis_chunk_ids"]
    assert isinstance(synthesis_chunk_ids, list)
    assert "candidate:demo:page-1:1" in synthesis_chunk_ids
    assert len(rag_indices) == 1
    assert rag_indices[0].count() == 4
    assert result.query_plan == accepted_plan
    assert "Human-approved search plan" in result.report_markdown
    resumed_result = workflow.run(
        candidate_thesis=candidate,
        topic="cardiology",
        download_prior_full_text=False,
        resume_from=checkpoint_path,
        query_plan=accepted_plan,
    )
    assert resumed_result == result
    assert article_connector.search_count == 2
    with pytest.raises(ValueError, match="checkpoint does not match"):
        workflow.run(
            candidate_thesis=candidate,
            topic="a different topic",
            download_prior_full_text=False,
            resume_from=checkpoint_path,
        )
    assert "Research gaps" in result.report_markdown
    assert "Medical-use notice" in result.report_markdown
    files = export_research_run(result, tmp_path / "exports")
    assert set(files) == {"json", "markdown", "word", "pdf", "bibtex"}
    assert files["pdf"].read_bytes().startswith(b"%PDF-")
    assert files["word"].read_bytes().startswith(b"PK")
    assert "@article" in files["bibtex"].read_text(encoding="utf-8")
