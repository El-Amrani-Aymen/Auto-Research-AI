"""Authenticated local API with background thesis-analysis runs."""

from __future__ import annotations

import hashlib
import hmac
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Annotated, Any
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, SecretStr, ValidationError
from starlette.concurrency import run_in_threadpool

from autoresearch.app_factory import create_candidate_workflow
from autoresearch.connectors.europepmc import EuropePMCConnector
from autoresearch.connectors.openalex import OpenAlexConnector
from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.http.factory import create_http_client
from autoresearch.models import Article, Gap, GapResearchContext
from autoresearch.query_agent import QueryPlan
from autoresearch.reporting import export_research_run, write_selected_gap_pdf
from autoresearch.settings import Settings
from autoresearch.theses import (
    ThesisRecord,
    import_thesis_pdf,
    infer_candidate_thesis_metadata,
)
from autoresearch.workflow import ResearchRunResult

logger = logging.getLogger(__name__)
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
EXPORT_FORMATS = {"json", "markdown", "word", "pdf", "bibtex"}
RunHandler = Callable[
    [bytes, str, str | None, str | None, Path], tuple[dict[str, Any], dict[str, Path]]
]
QueryPlanHandler = Callable[[bytes, str | None, str | None], dict[str, Any]]
GapResearchHandler = Callable[[ResearchRunResult, Gap], GapResearchContext]


class RunStatus(BaseModel):
    run_id: str
    state: str = Field(pattern="^(queued|running|completed|failed)$")
    progress: int = Field(ge=0, le=100)
    error: str | None = None


class QueryPlanPreview(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    topic: str = Field(min_length=1, max_length=1000)
    query_plan: QueryPlan


class GapReportRequest(BaseModel):
    gap_id: str = Field(min_length=1, max_length=300)


@dataclass
class _Run:
    status: RunStatus
    result: dict[str, Any] | None = None
    exports: dict[str, Path] = field(default_factory=dict)


class _RunRegistry:
    def __init__(self) -> None:
        self._runs: dict[str, _Run] = {}
        self._lock = RLock()

    def add(self, run_id: str) -> None:
        with self._lock:
            self._runs[run_id] = _Run(status=RunStatus(run_id=run_id, state="queued", progress=0))

    def get(self, run_id: str) -> _Run | None:
        with self._lock:
            return self._runs.get(run_id)

    def update(self, run_id: str, **values: Any) -> None:
        with self._lock:
            run = self._runs[run_id]
            run.status = run.status.model_copy(update=values)

    def complete(self, run_id: str, result: dict[str, Any], exports: dict[str, Path]) -> None:
        with self._lock:
            run = self._runs[run_id]
            run.result = result
            run.exports = exports
            run.status = run.status.model_copy(update={"state": "completed", "progress": 100})


def _default_handler(
    pdf_data: bytes, title: str, topic: str | None, query_plan_json: str | None, run_dir: Path
) -> tuple[dict[str, Any], dict[str, Path]]:
    settings = Settings()
    digest = hashlib.sha256(pdf_data).hexdigest()[:16]
    candidate = ThesisRecord(
        thesis_id=f"candidate:{digest}",
        title=title,
        repository="user-upload",
        document_type="CANDIDATE",
    )
    imported = import_thesis_pdf(pdf_data, candidate)
    query_plan = (
        QueryPlan.model_validate_json(query_plan_json) if query_plan_json is not None else None
    )
    result = create_candidate_workflow(settings).run(
        candidate_thesis=imported,
        topic=topic,
        theses_limit=settings.analysis_prior_theses_limit,
        articles_per_source=settings.analysis_articles_per_source,
        max_extracted_articles=settings.analysis_max_extracted_articles,
        download_prior_full_text=settings.analysis_download_prior_full_text,
        checkpoint_path=run_dir / "workflow-checkpoint.json",
        query_plan=query_plan,
    )
    exports = export_research_run(result, run_dir)
    return result.model_dump(mode="json"), exports


def _default_query_plan_handler(
    pdf_data: bytes, title: str | None, topic: str | None
) -> dict[str, Any]:
    metadata = infer_candidate_thesis_metadata(
        pdf_data,
        fallback_title=title or "Candidate thesis",
    )
    resolved_title = title.strip() if title and title.strip() else metadata.title
    resolved_topic = (
        topic.strip()
        if topic and topic.strip()
        else _topic_from_metadata(resolved_title, metadata.keywords)
    )
    plan = create_candidate_workflow(Settings()).draft_query_plan(resolved_topic)
    return {
        "title": resolved_title,
        "topic": resolved_topic,
        "query_plan": plan.model_dump(mode="json"),
    }


def _topic_from_metadata(title: str, keywords: list[str]) -> str:
    if not keywords:
        return title
    return f"{title}; keywords: {', '.join(keywords)}"


def create_app(
    *,
    token: str | None = None,
    run_handler: RunHandler | None = None,
    query_plan_handler: QueryPlanHandler | None = None,
    gap_research_handler: GapResearchHandler | None = None,
    output_root: Path = Path("data/api-runs"),
) -> FastAPI:
    if token is None:
        configured = Settings().api_token
        token = configured.get_secret_value() if isinstance(configured, SecretStr) else None
    if not token or len(token) < 24:
        raise RuntimeError("API_TOKEN must be configured with at least 24 characters")
    handler = run_handler or _default_handler
    planner_handler = query_plan_handler or _default_query_plan_handler
    registry = _RunRegistry()
    application = FastAPI(
        title="AutoResearch API",
        version="0.1.0",
        description="Local thesis and medical literature research assistant. Not clinical advice.",
    )
    application.state.registry = registry

    def authorize(authorization: str | None = Header(default=None)) -> None:
        supplied = authorization.removeprefix("Bearer ") if authorization else ""
        if not hmac.compare_digest(supplied.encode(), token.encode()):
            raise HTTPException(status_code=401, detail="Bearer token is missing or invalid")

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.post("/api/query-plan", response_model=QueryPlanPreview)
    async def prepare_query_plan(
        thesis_pdf: Annotated[UploadFile, File()],
        title: Annotated[str | None, Form(max_length=300)] = None,
        topic: Annotated[str | None, Form(max_length=1000)] = None,
        authorization: str | None = Header(default=None),
    ) -> QueryPlanPreview:
        authorize(authorization)
        if thesis_pdf.content_type not in {"application/pdf", "application/octet-stream"}:
            raise HTTPException(status_code=415, detail="Upload a PDF thesis file")
        pdf_data = await thesis_pdf.read(MAX_UPLOAD_BYTES + 1)
        if len(pdf_data) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="PDF exceeds the 50 MiB upload limit")
        if not pdf_data.startswith(b"%PDF-"):
            raise HTTPException(status_code=415, detail="Uploaded file is not a valid PDF")
        try:
            preview = await run_in_threadpool(planner_handler, pdf_data, title, topic)
            return QueryPlanPreview.model_validate(preview)
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(
                status_code=502, detail=f"Could not prepare PubMed plan: {exc}"
            ) from exc

    @application.post("/api/runs", status_code=202)
    async def submit_run(
        background_tasks: BackgroundTasks,
        thesis_pdf: Annotated[UploadFile, File()],
        title: Annotated[str | None, Form(max_length=300)] = None,
        topic: Annotated[str | None, Form(max_length=1000)] = None,
        query_plan_json: Annotated[str | None, Form(max_length=100_000)] = None,
        authorization: str | None = Header(default=None),
    ) -> RunStatus:
        authorize(authorization)
        if thesis_pdf.content_type not in {"application/pdf", "application/octet-stream"}:
            raise HTTPException(status_code=415, detail="Upload a PDF thesis file")
        pdf_data = await thesis_pdf.read(MAX_UPLOAD_BYTES + 1)
        if len(pdf_data) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="PDF exceeds the 50 MiB upload limit")
        if not pdf_data.startswith(b"%PDF-"):
            raise HTTPException(status_code=415, detail="Uploaded file is not a valid PDF")
        fallback_title = Path(thesis_pdf.filename or "Candidate thesis.pdf").stem
        metadata = infer_candidate_thesis_metadata(pdf_data, fallback_title=title or fallback_title)
        resolved_title = title.strip() if title and title.strip() else metadata.title
        resolved_topic = (
            topic.strip()
            if topic and topic.strip()
            else _topic_from_metadata(resolved_title, metadata.keywords)
        )
        if query_plan_json is not None:
            try:
                plan = QueryPlan.model_validate_json(query_plan_json)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail="Invalid search plan JSON") from exc
            if (
                plan.review_status != "accepted"
                or plan.reviewed_at is None
                or plan.result_count < 1
                or plan.topic.casefold().strip() != resolved_topic.casefold().strip()
            ):
                raise HTTPException(
                    status_code=422,
                    detail="Search plan must be approved, have results, and match the topic",
                )
        run_id = str(uuid4())
        registry.add(run_id)
        run_dir = output_root / run_id
        background_tasks.add_task(
            _execute_run,
            registry,
            handler,
            run_id,
            pdf_data,
            resolved_title,
            resolved_topic,
            query_plan_json,
            run_dir,
        )
        return RunStatus(run_id=run_id, state="queued", progress=0)

    @application.get("/api/runs/{run_id}", response_model=RunStatus)
    def get_status(run_id: str, authorization: str | None = Header(default=None)) -> RunStatus:
        authorize(authorization)
        run = registry.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")
        return run.status

    @application.get("/api/runs/{run_id}/result")
    def get_result(run_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        authorize(authorization)
        run = registry.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")
        if run.status.state != "completed" or run.result is None:
            raise HTTPException(status_code=409, detail="Run has no completed result")
        return run.result

    @application.get("/api/runs/{run_id}/reports/{format_name}")
    def download_report(
        run_id: str,
        format_name: str,
        authorization: str | None = Header(default=None),
    ) -> FileResponse:
        authorize(authorization)
        run = registry.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")
        if format_name not in EXPORT_FORMATS:
            raise HTTPException(status_code=404, detail="Unknown report format")
        path = run.exports.get(format_name)
        if path is None or not path.is_file():
            raise HTTPException(status_code=409, detail="Report export is not available")
        return FileResponse(path)

    @application.post("/api/runs/{run_id}/gap-report")
    def create_gap_report(
        run_id: str,
        request: GapReportRequest,
        authorization: str | None = Header(default=None),
    ) -> FileResponse:
        authorize(authorization)
        run = registry.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")
        if run.status.state != "completed" or run.result is None:
            raise HTTPException(status_code=409, detail="Run has no completed result")
        try:
            result = ResearchRunResult.model_validate(run.result)
        except ValidationError as exc:
            logger.exception(
                "Completed run result failed schema validation", extra={"run_id": run_id}
            )
            raise HTTPException(
                status_code=500, detail="The completed run result is invalid"
            ) from exc
        if not any(gap.id == request.gap_id for gap in result.gaps.gaps):
            raise HTTPException(status_code=404, detail="Selected gap was not found")
        try:
            selected_gap = next(gap for gap in result.gaps.gaps if gap.id == request.gap_id)
            research_context = (gap_research_handler or _default_gap_research_handler)(
                result, selected_gap
            )
            path = write_selected_gap_pdf(
                result,
                request.gap_id,
                output_root / run_id / "selected-gap-report.pdf",
                research_context=research_context,
            )
        except Exception as exc:
            logger.exception("Selected-gap report generation failed", extra={"run_id": run_id})
            raise HTTPException(
                status_code=500, detail="Could not generate selected-gap report"
            ) from exc
        return FileResponse(
            path,
            media_type="application/pdf",
            filename="rapport-gap-selectionne.pdf",
        )

    return application


def _default_gap_research_handler(
    result: ResearchRunResult, gap: Gap
) -> GapResearchContext:
    """Fetch a small, source-traceable set of additional records for the selected gap."""
    settings = Settings()
    query = _gap_research_query(result, gap)
    http = create_http_client(
        settings,
        timeout_seconds=min(settings.http_timeout_seconds, 6),
        retry_attempts=0,
    )
    source_counts: dict[str, int] = {}
    fetched_counts: dict[str, int] = {}
    additional_articles: list[Article] = []
    errors: list[str] = []

    ncbi_email = settings.ncbi_email or settings.contact_email
    if ncbi_email:
        try:
            pubmed = PubMedConnector(
                http,
                email=ncbi_email,
                tool=settings.ncbi_tool,
                api_key=settings.ncbi_api_key,
            )
            pubmed_search = pubmed.search(query, retmax=8, sort="relevance")
            source_counts["PubMed"] = pubmed_search.count
            fetched = pubmed.fetch(pubmed_search.ids[:8])
            fetched_counts["PubMed"] = len(fetched)
            additional_articles.extend(fetched)
        except Exception as exc:
            errors.append(f"PubMed : {type(exc).__name__}")
    else:
        errors.append("PubMed : adresse de contact NCBI absente de la configuration")

    try:
        europe_pmc = EuropePMCConnector(http)
        europe_search, articles = europe_pmc.search_articles(query, retmax=8)
        source_counts["Europe PMC"] = europe_search.count
        fetched_counts["Europe PMC"] = len(articles)
        additional_articles.extend(articles)
    except Exception as exc:
        errors.append(f"Europe PMC : {type(exc).__name__}")

    try:
        openalex = OpenAlexConnector(http, email=settings.openalex_email)
        openalex_search = openalex.search(query, retmax=5)
        source_counts["OpenAlex"] = openalex_search.count
        fetched = openalex.fetch(openalex_search.ids[:5])
        fetched_counts["OpenAlex"] = len(fetched)
        additional_articles.extend(fetched)
    except Exception as exc:
        errors.append(f"OpenAlex : {type(exc).__name__}")

    existing_keys = {_article_identity(item.article) for item in result.corpus.articles}
    unique: list[Article] = []
    seen = set(existing_keys)
    for article in additional_articles:
        key = _article_identity(article)
        if key not in seen:
            seen.add(key)
            unique.append(article)

    return GapResearchContext(
        query=query,
        searched_at=datetime.now(UTC),
        source_counts=source_counts,
        fetched_counts=fetched_counts,
        articles=unique,
        errors=errors,
    )


def _gap_research_query(result: ResearchRunResult, gap: Gap) -> str:
    query = gap.negative_search.query.strip()
    if query and "\ufffd" not in query and len(query) <= 900:
        return query

    keywords = result.query_plan.keywords[:4] if result.query_plan is not None else []
    if not keywords:
        keywords = [result.topic[:120].strip() or result.candidate_thesis.title[:120]]
    safe_keywords = [keyword.replace('"', "").strip() for keyword in keywords]
    focus = " OR ".join(f'"{keyword}"' for keyword in safe_keywords if keyword)
    claim = gap.description.casefold()
    if any(term in claim for term in ("epidemi", "prevalence", "incidence", "population")):
        concepts = (
            "prospective OR cohort OR registry OR epidemiology OR prevalence OR incidence"
        )
    elif any(term in claim for term in ("imaging", "echocardiography", "diagnostic")):
        concepts = "imaging OR echocardiography OR diagnosis OR validation"
    elif any(term in claim for term in ("trial", "treatment", "therapy", "therapeutic")):
        concepts = "clinical trial OR treatment OR therapy OR outcomes"
    else:
        concepts = "prospective OR cohort OR registry OR outcomes"
    return f"({focus}) AND ({concepts})"


def _article_identity(article: Article) -> str:
    if article.doi:
        return f"doi:{article.doi.casefold()}"
    if article.pmid:
        return f"pmid:{article.pmid}"
    return "title:" + " ".join(article.title.casefold().split())


def _execute_run(
    registry: _RunRegistry,
    handler: RunHandler,
    run_id: str,
    pdf_data: bytes,
    title: str,
    topic: str | None,
    query_plan_json: str | None,
    run_dir: Path,
) -> None:
    registry.update(run_id, state="running", progress=5)
    try:
        result, exports = handler(pdf_data, title, topic, query_plan_json, run_dir)
        registry.complete(run_id, result, exports)
    except Exception as exc:
        logger.exception("Research run failed", extra={"run_id": run_id})
        registry.update(
            run_id,
            state="failed",
            progress=100,
            error=f"{type(exc).__name__}: {exc}",
        )
