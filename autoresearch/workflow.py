"""End-to-end candidate-thesis research workflow across thesis and medical sources."""

from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import Field

from autoresearch.cleaning import ArticleCleaner, CleanedCorpus
from autoresearch.connectors.base import Connector, ConnectorSearchResult
from autoresearch.connectors.europepmc import EuropePMCConnector
from autoresearch.extraction import PROMPT_VERSION as EXTRACTION_PROMPT_VERSION
from autoresearch.extraction import ExtractionAgent, abstract_chunks
from autoresearch.gaps import (
    GapAgent,
    GapAnalysis,
    NegativeSearchResult,
    query_for_source,
    record_matches_query,
)
from autoresearch.models import (
    Article,
    Chunk,
    ContractModel,
    ExtractionCard,
    RunManifest,
)
from autoresearch.proposals import ProposalResult, ThesisQuestionAgent
from autoresearch.query_agent import QueryPlan, QueryPlanner
from autoresearch.rag import ChromaChunkIndex
from autoresearch.synthesis import (
    MAX_SYNTHESIS_CHARS,
    MAX_SYNTHESIS_CHUNKS,
    SynthesisAgent,
    SynthesisResult,
    render_synthesis,
)
from autoresearch.theses import HalThesisConnector, ImportedThesis, ThesisRecord
from autoresearch.verification import IdentifierLookup, VerificationReport, verify_outputs

MAX_NEGATIVE_SEARCH_RECORDS = 200
NEGATIVE_SEARCH_PAGE_SIZE = 100


class SourceCoverage(ContractModel):
    returned_count: dict[str, int] = Field(default_factory=dict)
    errors: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class ResearchRunResult(ContractModel):
    manifest: RunManifest
    topic: str
    query_plan: QueryPlan | None = None
    candidate_thesis: ThesisRecord
    prior_theses: list[ThesisRecord]
    corpus: CleanedCorpus
    extraction_cards: list[ExtractionCard]
    synthesis: SynthesisResult
    gaps: GapAnalysis
    proposals: ProposalResult
    verification: VerificationReport
    coverage: SourceCoverage
    report_markdown: str
    duration_seconds: float = Field(ge=0)


class WorkflowCheckpoint(ContractModel):
    """Validated local state that lets a run continue after completed phases."""

    schema_version: Literal[1] = 1
    input_hash: str = Field(min_length=1)
    stage: Literal["collected", "extracting", "extracted", "synthesized", "completed"]
    run_id: str = Field(min_length=1)
    started_at: datetime
    accumulated_seconds: float = Field(default=0, ge=0)
    llm_provider_calls: int = Field(default=0, ge=0)
    topic: str = Field(min_length=1)
    query_plan: QueryPlan | None = None
    prior_theses: list[ThesisRecord]
    corpus: CleanedCorpus
    chunks: list[Chunk]
    extraction_cards: list[ExtractionCard] = Field(default_factory=list)
    source_titles: dict[str, str]
    returned_count: dict[str, int]
    source_errors: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    synthesis: SynthesisResult | None = None
    synthesis_retrieval_mode: Literal["chroma_hashing_v1", "lexical_fallback_v1"] = (
        "lexical_fallback_v1"
    )
    synthesis_chunk_ids: list[str] = Field(default_factory=list)
    completed_result: ResearchRunResult | None = None


class WorkflowApprovalPaused(RuntimeError):
    """The interactive operator chose to stop at a review checkpoint."""


class CandidateThesisWorkflow:
    """Search previous theses and medical literature, then synthesize evidence."""

    def __init__(
        self,
        *,
        thesis_connector: HalThesisConnector,
        article_connectors: dict[str, Connector],
        extraction_agent: ExtractionAgent,
        synthesis_agent: SynthesisAgent,
        proposal_agent: ThesisQuestionAgent,
        query_planner: QueryPlanner | None = None,
        doi_lookup: IdentifierLookup | None = None,
        pmid_lookup: IdentifierLookup | None = None,
        rag_index_factory: Callable[[str], ChromaChunkIndex] | None = None,
        cleaner: ArticleCleaner | None = None,
        gap_agent: GapAgent | None = None,
    ) -> None:
        self.thesis_connector = thesis_connector
        self.article_connectors = article_connectors
        self.extraction_agent = extraction_agent
        self.synthesis_agent = synthesis_agent
        self.proposal_agent = proposal_agent
        self.query_planner = query_planner
        self.doi_lookup = doi_lookup
        self.pmid_lookup = pmid_lookup
        self.rag_index_factory = rag_index_factory
        self.cleaner = cleaner or ArticleCleaner()
        self.gap_agent = gap_agent or GapAgent()

    def draft_query_plan(self, topic: str) -> QueryPlan:
        """Prepare a pending, source-checked PubMed plan for UI review."""
        if self.query_planner is None:
            raise RuntimeError("automatic PubMed query planning is not configured")
        clean_topic = topic.strip()
        if not clean_topic:
            raise ValueError("query-plan topic must not be empty")
        return self.query_planner.finalize(clean_topic, self.query_planner.draft(clean_topic))

    def run(
        self,
        *,
        candidate_thesis: ImportedThesis,
        topic: str | None = None,
        theses_limit: int = 10,
        articles_per_source: int = 30,
        max_extracted_articles: int | None = None,
        download_prior_full_text: bool = True,
        checkpoint_path: Path | None = None,
        resume_from: Path | None = None,
        approval_callback: Callable[[str, dict[str, object]], bool] | None = None,
        query_plan: QueryPlan | None = None,
    ) -> ResearchRunResult:
        checkpoint_clock = time.perf_counter()
        llm_calls_at_start = self.extraction_agent.llm.provider_call_count
        resolved_topic = (topic or candidate_thesis.thesis.title).strip()
        if not resolved_topic:
            raise ValueError("candidate thesis or topic must provide a non-empty search topic")
        if max_extracted_articles is not None and max_extracted_articles < 1:
            raise ValueError("max_extracted_articles must be positive when provided")
        if query_plan is not None:
            if query_plan.review_status != "accepted" or query_plan.reviewed_at is None:
                raise ValueError("only a human-approved search plan can drive the workflow")
            if query_plan.result_count < 1:
                raise ValueError("an approved search plan must have PubMed results")
            if query_plan.topic.casefold().strip() != resolved_topic.casefold().strip():
                raise ValueError("approved search plan topic does not match the workflow topic")
        input_hash = _run_input_hash(
            candidate_thesis,
            resolved_topic,
            theses_limit,
            articles_per_source,
            max_extracted_articles,
            download_prior_full_text,
            {
                "model": self.extraction_agent.llm.model,
                "sources": sorted(self.article_connectors),
                "identifier_checks": bool(self.doi_lookup or self.pmid_lookup),
                "prompts": {
                    "extraction": self.extraction_agent.prompt_template,
                    "synthesis": self.synthesis_agent.prompt_template,
                    "proposals": self.proposal_agent.prompt_template,
                },
                "query_plan": (
                    query_plan.model_dump(mode="json") if query_plan is not None else None
                ),
                "synthesis_retrieval": (
                    "chroma_hashing_v1"
                    if self.rag_index_factory is not None
                    else "lexical_fallback_v1"
                ),
            },
        )
        if resume_from is not None:
            checkpoint_path = checkpoint_path or resume_from
            try:
                state = WorkflowCheckpoint.model_validate_json(
                    resume_from.read_text(encoding="utf-8")
                )
            except (OSError, ValueError) as exc:
                raise ValueError(f"could not read a valid workflow checkpoint: {exc}") from exc
            if state.input_hash != input_hash:
                raise ValueError("checkpoint does not match this thesis, topic, or search limits")
            if state.stage == "completed":
                if state.completed_result is None:
                    raise ValueError("completed checkpoint is missing its result")
                return state.completed_result
            started_at = state.started_at
            accumulated_seconds = state.accumulated_seconds
            accumulated_llm_calls = state.llm_provider_calls
            prior_theses = state.prior_theses
            corpus = state.corpus
            research_chunks = state.chunks
            source_titles = state.source_titles
            counts = state.returned_count
            errors = state.source_errors
            warnings = state.warnings
            cards = state.extraction_cards
            synthesis = state.synthesis
            if state.query_plan != query_plan:
                raise ValueError("checkpoint query plan does not match the supplied approved plan")
        else:
            started_at = datetime.now(UTC)
            accumulated_seconds = 0.0
            accumulated_llm_calls = 0
            warnings = []
            errors = {}
            counts = {}

            try:
                prior_theses = self.thesis_connector.search(
                    resolved_topic, limit=theses_limit
                ).theses
                counts["HAL/TEL"] = len(prior_theses)
            except Exception as exc:
                errors["HAL/TEL"] = f"{type(exc).__name__}: {exc}"
                prior_theses = []
            prior_theses = [
                thesis
                for thesis in prior_theses
                if thesis.thesis_id != candidate_thesis.thesis.thesis_id
            ]
            research_chunks = list(candidate_thesis.chunks)
            source_titles = {candidate_thesis.thesis.thesis_id: candidate_thesis.thesis.title}
            for index, thesis in enumerate(prior_theses):
                source_titles[thesis.thesis_id] = thesis.title
                imported = None
                if download_prior_full_text and index < 5 and thesis.pdf_url is not None:
                    try:
                        imported = self.thesis_connector.import_open_pdf(thesis)
                    except Exception as exc:
                        warnings.append(
                            f"Full text unavailable for {thesis.thesis_id}; "
                            "using metadata/abstract: "
                            f"{type(exc).__name__}: {exc}"
                        )
                if imported is not None:
                    thesis_chunks = imported.chunks
                elif thesis.abstract:
                    from autoresearch.rag.chunking import chunk_text

                    thesis_chunks = chunk_text(
                        thesis.thesis_id,
                        "abstract",
                        thesis.abstract,
                        metadata={"document_type": "thesis", "repository": thesis.repository},
                    )
                else:
                    thesis_chunks = []
                research_chunks.extend(thesis_chunks)

            collected_articles: list[Article] = []
            for source, connector in self.article_connectors.items():
                try:
                    source_query = (
                        query_plan.pubmed_query
                        if query_plan is not None and source.casefold() == "pubmed"
                        else resolved_topic
                    )
                    if isinstance(connector, EuropePMCConnector):
                        _, articles = connector.search_articles(
                            source_query, retmax=articles_per_source
                        )
                    else:
                        search_result = connector.search(source_query, retmax=articles_per_source)
                        articles = connector.fetch(search_result.ids)
                    collected_articles.extend(articles)
                    counts[source] = len(articles)
                except Exception as exc:
                    errors[source] = f"{type(exc).__name__}: {exc}"
            corpus = self.cleaner.clean_and_rank(collected_articles, query=resolved_topic)
            articles = [item.article for item in corpus.articles]
            for article in articles:
                source_titles[article.id] = article.title
                if article.abstract:
                    research_chunks.extend(abstract_chunks(article))
            cards = []
            synthesis = None
            state = WorkflowCheckpoint(
                input_hash=input_hash,
                stage="collected",
                run_id=str(uuid4()),
                started_at=started_at,
                topic=resolved_topic,
                query_plan=query_plan,
                prior_theses=prior_theses,
                corpus=corpus,
                chunks=research_chunks,
                source_titles=source_titles,
                returned_count=counts,
                source_errors=errors,
                warnings=warnings,
                synthesis_retrieval_mode=(
                    "chroma_hashing_v1"
                    if self.rag_index_factory is not None
                    else "lexical_fallback_v1"
                ),
            )

        phase_on_entry = state.stage
        synthesis_retrieval_mode = state.synthesis_retrieval_mode
        synthesis_chunk_ids = list(state.synthesis_chunk_ids)

        def save_checkpoint(
            stage: Literal["collected", "extracting", "extracted", "synthesized"],
        ) -> None:
            nonlocal state
            state = state.model_copy(
                update={
                    "stage": stage,
                    "accumulated_seconds": accumulated_seconds
                    + time.perf_counter()
                    - checkpoint_clock,
                    "llm_provider_calls": accumulated_llm_calls
                    + self.extraction_agent.llm.provider_call_count
                    - llm_calls_at_start,
                    "extraction_cards": cards,
                    "source_titles": source_titles,
                    "returned_count": counts,
                    "source_errors": errors,
                    "warnings": warnings,
                    "chunks": research_chunks,
                    "synthesis": synthesis,
                    "synthesis_retrieval_mode": synthesis_retrieval_mode,
                    "synthesis_chunk_ids": synthesis_chunk_ids,
                }
            )
            if checkpoint_path is not None:
                _write_checkpoint(checkpoint_path, state)

        if phase_on_entry == "collected":
            save_checkpoint("collected")
            if approval_callback is not None and not approval_callback(
                "sources",
                {
                    "counts": counts,
                    "prior_theses": [
                        {
                            "id": thesis.thesis_id,
                            "title": thesis.title,
                            "url": str(thesis.record_url) if thesis.record_url else None,
                        }
                        for thesis in prior_theses
                    ],
                    "medical_articles": [
                        {
                            "id": item.article.id,
                            "title": item.article.title,
                            "source": item.article.source,
                            "relevance_score": item.relevance_score,
                        }
                        for item in corpus.articles
                    ],
                    "errors": errors,
                },
            ):
                raise WorkflowApprovalPaused("Run paused after source collection.")

        articles = [item.article for item in corpus.articles]
        known_cards = {card.article_id: card for card in cards}
        extraction_jobs: list[tuple[str, list[Chunk], Article | None, str]] = [
            (
                candidate_thesis.thesis.thesis_id,
                candidate_thesis.chunks,
                None,
                "candidate thesis",
            )
        ]
        chunks_by_source: dict[str, list[Chunk]] = {
            thesis.thesis_id: [
                chunk for chunk in research_chunks if chunk.article_id == thesis.thesis_id
            ]
            for thesis in prior_theses
        }
        extraction_jobs.extend(
            (thesis.thesis_id, chunks_by_source[thesis.thesis_id], None, "prior thesis")
            for thesis in prior_theses
            if chunks_by_source[thesis.thesis_id]
        )
        extraction_articles = (
            articles if max_extracted_articles is None else articles[:max_extracted_articles]
        )
        if len(extraction_articles) < len(articles):
            warnings.append(
                f"Detailed extraction was limited to the top {len(extraction_articles)} "
                f"of {len(articles)} ranked medical articles; all collected abstracts "
                "remain available for synthesis."
            )
        extraction_jobs.extend(
            (article.id, [], article, "article") for article in extraction_articles
        )
        if phase_on_entry in {"collected", "extracting"}:
            for source_id, source_chunks, job_article, source_kind in extraction_jobs:
                existing = known_cards.get(source_id)
                if existing is not None and existing.status != "failed":
                    continue
                try:
                    card = (
                        self.extraction_agent.extract(job_article)
                        if job_article is not None
                        else self.extraction_agent.extract_document(source_id, source_chunks)
                    )
                except Exception as exc:
                    warnings.append(
                        f"Extraction failed for {source_kind} {source_id}: "
                        f"{type(exc).__name__}: {exc}"
                    )
                    card = ExtractionCard(article_id=source_id, status="failed")
                if source_id in known_cards:
                    cards[cards.index(known_cards[source_id])] = card
                else:
                    cards.append(card)
                known_cards[source_id] = card
                save_checkpoint("extracting")
            save_checkpoint("extracted")
        if phase_on_entry != "synthesized" and approval_callback is not None:
            extraction_summary = {
                "documents": len(cards),
                "successful": sum(card.status != "failed" for card in cards),
                "failed": sum(card.status == "failed" for card in cards),
                "cards": [card.model_dump(mode="json") for card in cards],
            }
            if not approval_callback("extraction", extraction_summary):
                raise WorkflowApprovalPaused("Run paused after evidence extraction.")
        if synthesis is None:
            synthesis_chunks = research_chunks
            if self.rag_index_factory is not None:
                rag_index = self.rag_index_factory(state.run_id)
                synthesis_chunks = retrieve_synthesis_chunks(
                    rag_index,
                    research_chunks,
                    query=" ".join((resolved_topic, candidate_thesis.thesis.title)),
                    candidate_id=candidate_thesis.thesis.thesis_id,
                    article_ids={article.id for article in articles},
                )
                synthesis_retrieval_mode = "chroma_hashing_v1"
                synthesis_chunk_ids = [chunk.chunk_id for chunk in synthesis_chunks]
            synthesis = self.synthesis_agent.synthesize(
                synthesis_chunks,
                topic=resolved_topic,
                retrieval_context=candidate_thesis.thesis.title,
            )
            save_checkpoint("synthesized")
        if approval_callback is not None and not approval_callback(
            "synthesis",
            {
                "themes": len(synthesis.themes),
                "chunks": len(research_chunks),
                "result": synthesis.model_dump(mode="json"),
            },
        ):
            raise WorkflowApprovalPaused("Run paused after synthesis.")
        gaps = self.gap_agent.analyze(
            cards=cards,
            chunks=research_chunks,
            topic=resolved_topic,
            negative_search=lambda query: self._negative_search(
                query, errors, cards=cards, chunks=research_chunks
            ),
        )
        proposals = self.proposal_agent.propose(
            candidate_title=candidate_thesis.thesis.title,
            gaps=gaps.gaps,
        )
        verification = verify_outputs(
            articles=articles,
            chunks=research_chunks,
            synthesis=synthesis,
            extraction_cards=cards,
            thesis_ids={item.thesis.thesis_id for item in [candidate_thesis]}
            | {item.thesis_id for item in prior_theses},
            doi_lookup=self.doi_lookup,
            pmid_lookup=self.pmid_lookup,
        )
        if errors:
            warnings.append(
                "Some source searches failed; negative-search checks are incomplete "
                "for those sources."
            )
        report = render_synthesis(
            synthesis,
            research_chunks,
            source_titles=source_titles,
        )
        report = _append_source_inventory(
            report,
            candidate_thesis=candidate_thesis.thesis,
            prior_theses=prior_theses,
            articles=articles,
            counts=counts,
            errors=errors,
        )
        if query_plan is not None:
            report = _append_query_plan(report, query_plan)
        report = _append_gap_summary(report, gaps)
        report = _append_proposals(report, proposals)
        duration_seconds = accumulated_seconds + time.perf_counter() - checkpoint_clock
        manifest = RunManifest(
            run_id=state.run_id,
            model=self.extraction_agent.llm.model,
            prompt_versions={
                "extraction": EXTRACTION_PROMPT_VERSION,
                "synthesis": "synthesis-v1",
                "proposals": "proposals-v1",
            },
            params={
                "topic": resolved_topic,
                "query_plan_review_status": (
                    query_plan.review_status if query_plan is not None else "not_provided"
                ),
                "articles_per_source": articles_per_source,
                "max_extracted_articles": max_extracted_articles,
                "articles_selected_for_extraction": len(extraction_articles),
                "theses_limit": theses_limit,
                "synthesis_chunk_limit": MAX_SYNTHESIS_CHUNKS,
                "synthesis_character_limit": MAX_SYNTHESIS_CHARS,
                "synthesis_retrieval_mode": synthesis_retrieval_mode,
                "synthesis_chunk_ids": synthesis_chunk_ids,
                "candidate_id": candidate_thesis.thesis.thesis_id,
                "online_identifier_checks": bool(self.doi_lookup or self.pmid_lookup),
            },
            started_at=started_at,
            duration_seconds=duration_seconds,
            llm_provider_calls=accumulated_llm_calls
            + self.extraction_agent.llm.provider_call_count
            - llm_calls_at_start,
            config_hash=input_hash,
        )
        run_result = ResearchRunResult(
            manifest=manifest,
            topic=resolved_topic,
            query_plan=query_plan,
            candidate_thesis=candidate_thesis.thesis,
            prior_theses=prior_theses,
            corpus=corpus,
            extraction_cards=cards,
            synthesis=synthesis,
            gaps=gaps,
            proposals=proposals,
            verification=verification,
            coverage=SourceCoverage(
                returned_count=counts,
                errors=errors,
                warnings=warnings,
            ),
            report_markdown=report,
            duration_seconds=duration_seconds,
        )
        state = state.model_copy(
            update={
                "stage": "completed",
                "accumulated_seconds": duration_seconds,
                "llm_provider_calls": manifest.llm_provider_calls,
                "extraction_cards": cards,
                "source_titles": source_titles,
                "returned_count": counts,
                "source_errors": errors,
                "warnings": warnings,
                "chunks": research_chunks,
                "synthesis": synthesis,
                "completed_result": run_result,
            }
        )
        if checkpoint_path is not None:
            _write_checkpoint(checkpoint_path, state)
        return run_result

    def _negative_search(
        self,
        query: str,
        errors: dict[str, str],
        *,
        cards: list[ExtractionCard] | None = None,
        chunks: list[Chunk] | None = None,
    ) -> NegativeSearchResult:
        source_counts: dict[str, int] = {}
        sources: list[str] = []
        search_errors: list[str] = []
        lexical_candidates: dict[str, str] = {}
        excluded_same_cohort: dict[str, str] = {}
        reviewed_records = 0
        complete = True
        for source, connector in self.article_connectors.items():
            source_count: int | None = None
            start = 0
            try:
                source_query = query_for_source(query, source)
                while True:
                    page_size = min(
                        NEGATIVE_SEARCH_PAGE_SIZE,
                        MAX_NEGATIVE_SEARCH_RECORDS - start,
                    )
                    if page_size < 1:
                        break
                    result: ConnectorSearchResult
                    if isinstance(connector, EuropePMCConnector):
                        result, articles = connector.search_articles(
                            source_query, retmax=page_size, retstart=start
                        )
                    else:
                        result = connector.search(source_query, retmax=page_size, retstart=start)
                        articles = connector.fetch(result.ids)
                    if source_count is None:
                        source_count = result.count
                        source_counts[source] = source_count
                        sources.append(source)
                        if source_count > MAX_NEGATIVE_SEARCH_RECORDS:
                            complete = False
                    elif result.count != source_count:
                        complete = False
                    expected = min(page_size, max(0, source_count - start))
                    reviewed_records += len(articles)
                    if len(articles) < expected:
                        complete = False
                    for article in articles:
                        if not record_matches_query(query, article.title, article.abstract):
                            continue
                        identity = (
                            f"doi:{article.doi.casefold()}"
                            if article.doi
                            else f"pmid:{article.pmid}"
                            if article.pmid
                            else f"title:{' '.join(article.title.casefold().split())}"
                        )
                        if (
                            cards is not None
                            and chunks is not None
                            and _same_candidate_cohort(article, cards, chunks)
                        ):
                            excluded_same_cohort.setdefault(
                                identity, f"{article.id} — {article.title}"
                            )
                            continue
                        lexical_candidates.setdefault(
                            identity,
                            f"{article.id} — {article.title}",
                        )
                    if source_count == 0 or start + expected >= min(
                        source_count, MAX_NEGATIVE_SEARCH_RECORDS
                    ):
                        break
                    if expected == 0:
                        complete = False
                        break
                    start += expected
            except Exception as exc:
                message = f"{source}: {type(exc).__name__}: {exc}"
                errors[f"negative_search:{source}"] = message
                search_errors.append(message)
                complete = False
        return NegativeSearchResult(
            source_counts=source_counts,
            sources=sources,
            reviewed_records=reviewed_records,
            lexical_candidates=list(lexical_candidates.values()),
            excluded_same_cohort=list(excluded_same_cohort.values()),
            complete=complete and not search_errors,
            errors=search_errors,
        )


def _same_candidate_cohort(
    article: Article,
    cards: list[ExtractionCard],
    chunks: list[Chunk],
) -> bool:
    """Exclude an article that republishes the candidate thesis's exact cohort.

    A matching sample size alone is not enough. We also require the publication
    to name at least two distinctive terms from the candidate study setting.
    """
    candidate_chunks = {
        chunk.article_id for chunk in chunks if chunk.article_id.startswith("candidate:")
    }
    article_text = _normalize_cohort_text(f"{article.title} {article.abstract or ''}")
    for card in cards:
        if card.article_id not in candidate_chunks or not card.sample_size or not card.setting:
            continue
        setting_terms = {
            token
            for token in _normalize_cohort_text(card.setting).split()
            if len(token) >= 4
            and token
            not in {
                "service",
                "cardiologie",
                "hopital",
                "hospital",
                "centre",
                "regional",
                "department",
                "patients",
            }
            and not token.isdigit()
        }
        if len(setting_terms.intersection(article_text.split())) < 2:
            continue
        sample = str(card.sample_size)
        sample_patterns = (
            rf"\b{sample}\s+(?:patients?|participants?|cases?|subjects?|individuals?)\b",
            rf"\b(?:n|sample|cohort|series)\s*(?:of|=|:)?\s*{sample}\b",
            rf"\b(?:included|enrolled|recruited)\s+{sample}\s+(?:patients?|participants?|cases?|subjects?)\b",
        )
        if any(re.search(pattern, article_text) for pattern in sample_patterns):
            return True
    return False


def retrieve_synthesis_chunks(
    index: ChromaChunkIndex,
    chunks: list[Chunk],
    *,
    query: str,
    candidate_id: str,
    article_ids: set[str],
) -> list[Chunk]:
    """Index one run and retrieve a bounded, source-balanced synthesis context."""
    if not chunks:
        return []
    indexed_chunks: list[Chunk] = []
    for chunk in chunks:
        document_type = chunk.metadata.get("document_type")
        if not isinstance(document_type, str):
            document_type = "article" if chunk.article_id in article_ids else "thesis"
        indexed_chunks.append(
            chunk.model_copy(
                update={
                    "metadata": {**chunk.metadata, "document_type": document_type},
                }
            )
        )
    index.index(indexed_chunks)
    retrieved = sorted(
        index.retrieve(query, k=index.count()),
        key=lambda item: (-item.score, item.chunk.chunk_id),
    )
    candidate = [item for item in retrieved if item.chunk.article_id == candidate_id]
    prior_theses = [
        item
        for item in retrieved
        if item.chunk.article_id != candidate_id
        and item.chunk.metadata.get("document_type") == "thesis"
    ]
    articles = [
        item for item in retrieved if item.chunk.metadata.get("document_type") == "article"
    ]
    balanced = candidate[:4] + prior_theses[:2] + articles[:6]
    chosen: list[Chunk] = []
    chosen_ids: set[str] = set()
    total_chars = 0
    for item in [*balanced, *retrieved]:
        if item.chunk.chunk_id in chosen_ids or len(chosen) >= MAX_SYNTHESIS_CHUNKS:
            continue
        if total_chars + len(item.chunk.text) > MAX_SYNTHESIS_CHARS:
            continue
        chosen.append(item.chunk)
        chosen_ids.add(item.chunk.chunk_id)
        total_chars += len(item.chunk.text)
    return chosen


def _normalize_cohort_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", without_accents).strip()


def _run_input_hash(
    candidate: ImportedThesis,
    topic: str,
    theses_limit: int,
    articles_per_source: int,
    max_extracted_articles: int | None,
    download_prior_full_text: bool,
    workflow_signature: dict[str, object],
) -> str:
    payload = {
        "candidate": candidate.model_dump(mode="json"),
        "topic": topic,
        "theses_limit": theses_limit,
        "articles_per_source": articles_per_source,
        "max_extracted_articles": max_extracted_articles,
        "download_prior_full_text": download_prior_full_text,
        "workflow_signature": workflow_signature,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _write_checkpoint(path: Path, checkpoint: WorkflowCheckpoint) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(checkpoint.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _append_gap_summary(report: str, gaps: GapAnalysis) -> str:
    lines = [report.rstrip(), "", "## Research gaps", ""]
    if not gaps.gaps:
        lines.extend(["No evidence-backed limitation pattern was detected.", ""])
    else:
        for gap in gaps.gaps:
            source_counts = (
                ", ".join(
                    f"{source}={count}"
                    for source, count in gap.negative_search.source_counts.items()
                )
                or "not recorded"
            )
            lines.extend(
                [
                    f"- **{gap.status.upper()} — {gap.type}:** {gap.description}",
                    f"  Negative search: {gap.negative_search.query} "
                    f"({gap.negative_search.hits} possible lexical hits in "
                    f"{gap.negative_search.reviewed_records} screened records; "
                    f"catalog counts by source: {source_counts}; "
                    f"screen complete: {gap.negative_search.complete}).",
                    *[
                        f"    Possible lexical hit (not relevance-judged): {item}"
                        for item in gap.negative_search.lexical_candidates
                    ],
                    "  Evidence: "
                    + "; ".join(f'{item.chunk_id}: "{item.quote}"' for item in gap.evidence),
                    "",
                ]
            )
    lines.extend(
        [
            "## Coverage and limitations",
            "",
            gaps.scope_note,
            gaps.score_note,
            "",
            "Research assistance only; not clinical advice or a treatment recommendation.",
        ]
    )
    return "\n".join(lines) + "\n"


def _append_query_plan(report: str, plan: QueryPlan) -> str:
    lines = [
        report.rstrip(),
        "",
        "## Human-approved search plan",
        "",
        f"Reviewed at: {plan.reviewed_at.isoformat() if plan.reviewed_at else 'not recorded'}.",
        f"Keywords: {', '.join(plan.keywords)}.",
        "Verified MeSH descriptors: "
        f"{', '.join(term.label for term in plan.mesh_terms) or 'none'}.",
        f"Unverified MeSH candidates: {', '.join(plan.unverified_mesh_candidates) or 'none'}.",
        f"PICO: P={plan.pico.p or '—'}; I={plan.pico.i or '—'}; "
        f"C={plan.pico.c or '—'}; O={plan.pico.o or '—'}.",
        f"PubMed query: `{plan.pubmed_query}` ({plan.result_count} results at planning time).",
    ]
    return "\n".join(lines) + "\n"


def _append_source_inventory(
    report: str,
    *,
    candidate_thesis: ThesisRecord,
    prior_theses: list[ThesisRecord],
    articles: list[Article],
    counts: dict[str, int],
    errors: dict[str, str],
) -> str:
    lines = [
        report.rstrip(),
        "",
        "## Candidate and source coverage",
        "",
        f"Candidate thesis: {candidate_thesis.title} ({candidate_thesis.thesis_id}).",
        "Search returns: "
        f"{', '.join(f'{source}: {count}' for source, count in sorted(counts.items()))}.",
        "Prior-thesis search: HAL/TEL public API, filtered to document type THESE.",
        "Coverage does not include every online repository. Toubk@l was not bulk queried; "
        "upload an individually obtained document where permitted.",
        "",
        "### Prior thesis records",
        "",
    ]
    if prior_theses:
        for thesis in prior_theses:
            link = f" {thesis.record_url}" if thesis.record_url else ""
            file_link = f"; document: {thesis.pdf_url}" if thesis.pdf_url else ""
            lines.append(
                f"- {thesis.title} ({thesis.year or 'year not listed'}; "
                f"{thesis.thesis_id}){link}{file_link}"
            )
    else:
        lines.append("- No prior thesis records were returned, or HAL/TEL was unavailable.")
    lines.extend(["", "### Medical literature records", ""])
    if articles:
        for article in articles:
            identifier = article.pmid or article.doi or article.id
            lines.append(f"- {article.title} ({article.source}; {identifier})")
    else:
        lines.append("- No medical-literature records were collected.")
    if errors:
        lines.extend(["", "### Source errors", ""])
        lines.extend(f"- {source}: {message}" for source, message in sorted(errors.items()))
    lines.extend(
        [
            "",
            "Full texts were used only when provided by the source; inaccessible documents "
            "fall back to abstracts where available. Search totals and source failures are "
            "recorded in the JSON run manifest.",
        ]
    )
    return "\n".join(lines) + "\n"


def _append_proposals(report: str, proposals: ProposalResult) -> str:
    lines = [report.rstrip(), "", "## Proposed thesis questions", ""]
    if proposals.insufficient_verified_gaps:
        lines.extend(
            [
                "No thesis questions were generated because no verified gap is available.",
                proposals.reason or "",
            ]
        )
    else:
        for proposal in proposals.proposals:
            pico = proposal.pico
            lines.extend(
                [
                    f"### {proposal.id} — {proposal.statement}",
                    f"- P: {pico.p}",
                    f"- I: {pico.i}",
                    f"- C: {pico.c}",
                    f"- O: {pico.o}",
                    f"- Evidence gap: {proposal.gap_id}; chunks: "
                    f"{', '.join(proposal.supporting_refs)}",
                    "- Requires academic and clinical feasibility review.",
                    "",
                ]
            )
    lines.extend(
        [
            "## Medical-use notice",
            "",
            "Academic research assistance only. This report is not clinical advice, "
            "diagnosis, or a treatment recommendation.",
        ]
    )
    return "\n".join(lines) + "\n"
