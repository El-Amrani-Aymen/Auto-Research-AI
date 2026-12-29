"""Versioned query planning with exact MeSH verification and human approval."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode

from pydantic import Field, model_validator

from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.http.client import HttpClient, HttpRequestError
from autoresearch.llm.client import LLMClient
from autoresearch.models import PICO, ContractModel

MESH_LOOKUP_URL = "https://id.nlm.nih.gov/mesh/lookup/descriptor"
QUERY_PROMPT_VERSION = "query-planner-v2"
PROMPT_PATH = Path(__file__).parents[1] / "prompts" / "query_planner" / "v1.md"


class QueryDraft(ContractModel):
    """Unverified structured proposal returned by the language model."""

    keywords: list[str] = Field(min_length=3, max_length=12)
    mesh_candidates: list[str] = Field(default_factory=list, max_length=10)
    pico: PICO

    @model_validator(mode="after")
    def keep_pico_values_concise(self) -> QueryDraft:
        values: dict[str, str | None] = {}
        for field_name in ("p", "i", "c", "o"):
            value = getattr(self.pico, field_name)
            if value:
                phrase = re.split(r"[;,\n]", value, maxsplit=1)[0].strip()
                values[field_name] = phrase[:180] or None
            else:
                values[field_name] = None
        self.pico = PICO(**values)
        return self


class VerifiedMeshTerm(ContractModel):
    label: str = Field(min_length=1)
    uri: str = Field(min_length=1)
    mesh_id: str = Field(pattern=r"^D\d+$")


class QueryPlan(ContractModel):
    topic: str = Field(min_length=1)
    keywords: list[str] = Field(min_length=3)
    mesh_terms: list[VerifiedMeshTerm] = Field(default_factory=list)
    unverified_mesh_candidates: list[str] = Field(default_factory=list)
    pico: PICO
    pubmed_query: str = Field(min_length=1)
    result_count: int = Field(ge=0)
    year_from: int = 2015
    languages: list[str] = Field(default_factory=lambda: ["English", "French"])
    preferred_study_types: list[str] = Field(
        default_factory=lambda: [
            "Randomized Controlled Trial",
            "Meta-Analysis",
            "Systematic Review",
            "Cohort Studies",
            "Guideline",
        ]
    )
    prompt_version: str = QUERY_PROMPT_VERSION
    review_status: Literal["pending", "accepted"] = "pending"
    reviewed_at: datetime | None = None


class MeshVerificationError(RuntimeError):
    """The MeSH lookup service could not verify the proposed descriptor."""


class MeshResolver:
    def __init__(self, http: HttpClient, *, year: str = "current") -> None:
        self.http = http
        self.year = year

    def verify(self, candidate: str) -> VerifiedMeshTerm | None:
        if not candidate.strip():
            return None
        params = urlencode(
            {"label": candidate.strip(), "match": "exact", "year": self.year, "limit": 50}
        )
        try:
            payload = self.http.request_json("GET", f"{MESH_LOOKUP_URL}?{params}", cache_get=True)
        except HttpRequestError as exc:
            raise MeshVerificationError(f"MeSH lookup failed: {exc}") from exc
        if not isinstance(payload, list):
            raise MeshVerificationError("MeSH lookup returned an invalid response")
        normalized = _normalize_label(candidate)
        for item in payload:
            if not isinstance(item, dict):
                continue
            label = item.get("label")
            uri = item.get("resource")
            if not isinstance(label, str) or not isinstance(uri, str):
                continue
            if _normalize_label(label) != normalized:
                continue
            mesh_id = uri.rstrip("/").rsplit("/", 1)[-1]
            if re.fullmatch(r"D\d+", mesh_id):
                return VerifiedMeshTerm(label=label, uri=uri, mesh_id=mesh_id)
        return None


class QueryPlanner:
    def __init__(
        self,
        llm: LLMClient,
        mesh: MeshResolver,
        pubmed: PubMedConnector,
        *,
        prompt_text: str | None = None,
    ) -> None:
        self.llm = llm
        self.mesh = mesh
        self.pubmed = pubmed
        self.prompt_text = (
            prompt_text if prompt_text is not None else PROMPT_PATH.read_text(encoding="utf-8")
        )

    def draft(self, topic: str) -> QueryDraft:
        if not topic.strip():
            raise ValueError("topic must not be empty")
        prompt = self.prompt_text.replace("{{topic}}", topic.strip())
        return self.llm.generate_json(
            prompt,
            QueryDraft,
            params={"temperature": 0.0, "max_output_tokens": 2048},
        )

    def finalize(self, topic: str, draft: QueryDraft) -> QueryPlan:
        verified: list[VerifiedMeshTerm] = []
        unverified: list[str] = []
        seen: set[str] = set()
        mesh_candidates = [*_topic_mesh_candidates(topic), *draft.mesh_candidates]
        for candidate in mesh_candidates:
            descriptor = self.mesh.verify(candidate)
            if descriptor is None:
                unverified.append(candidate)
            elif descriptor.mesh_id not in seen:
                verified.append(descriptor)
                seen.add(descriptor.mesh_id)
        query = build_pubmed_query(
            draft.keywords,
            verified,
            required_concepts=_topic_search_concepts(topic),
        )
        result = self.pubmed.search(query, retmax=1)
        return QueryPlan(
            topic=topic.strip(),
            keywords=_unique_strings(draft.keywords),
            mesh_terms=verified,
            unverified_mesh_candidates=unverified,
            pico=draft.pico,
            pubmed_query=query,
            result_count=result.count,
        )


def build_pubmed_query(
    keywords: list[str],
    mesh_terms: list[VerifiedMeshTerm],
    *,
    year_from: int = 2015,
    required_concepts: list[str] | None = None,
) -> str:
    if not keywords:
        raise ValueError("at least one keyword is required")
    if not 1900 <= year_from <= 2100:
        raise ValueError("year_from must be between 1900 and 2100")
    keyword_terms = [f"{_quote_term(item)}[Title/Abstract]" for item in _unique_strings(keywords)]
    keyword_group = "(" + " OR ".join(keyword_terms) + ")"
    mesh_terms_query = [f"{_quote_term(item.label)}[MeSH Terms]" for item in mesh_terms]
    if mesh_terms_query:
        mesh_group = "(" + " OR ".join(mesh_terms_query) + ")"
        secondary_group = f"{mesh_group} AND {keyword_group}"
    else:
        secondary_group = keyword_group
    if required_concepts:
        required_group = (
            "("
            + " OR ".join(
                f"{_quote_term(item)}[Title/Abstract]"
                for item in _unique_strings(required_concepts)
            )
            + ")"
        )
        concepts = f"{required_group} AND ({secondary_group})"
    else:
        concepts = secondary_group
    language_filter = "(english[Language] OR french[Language])"
    date_filter = f'("{year_from}"[Date - Publication] : "3000"[Date - Publication])'
    preferred_types = (
        '"randomized controlled trial"[Publication Type] OR '
        '"meta-analysis"[Publication Type] OR '
        '"systematic review"[Publication Type] OR '
        '"cohort studies"[Title/Abstract] OR "guideline"[Publication Type]'
    )
    return f"({concepts}) AND {date_filter} AND {language_filter} AND ({preferred_types})"


def _topic_mesh_candidates(topic: str) -> list[str]:
    normalized = _normalize_topic(topic)
    if "insuffisance cardiaque droite" in normalized or any(
        phrase in normalized for phrase in ("right heart failure", "right-sided heart failure")
    ):
        return ["Heart Failure", "Ventricular Dysfunction, Right"]
    if "heart failure" in normalized or "insuffisance cardiaque" in normalized:
        return ["Heart Failure"]
    return []


def _topic_search_concepts(topic: str) -> list[str]:
    normalized = _normalize_topic(topic)
    if "insuffisance cardiaque droite" in normalized or any(
        phrase in normalized for phrase in ("right heart failure", "right-sided heart failure")
    ):
        return [
            "right heart failure",
            "right-sided heart failure",
            "right ventricular failure",
            "insuffisance cardiaque droite",
        ]
    if "heart failure" in normalized or "insuffisance cardiaque" in normalized:
        return ["heart failure", "cardiac failure", "insuffisance cardiaque"]
    return []


def _normalize_topic(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold().replace("�", " "))
    plain = "".join(character for character in decomposed if not unicodedata.combining(character))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plain).split())


def accept_plan(plan: QueryPlan) -> QueryPlan:
    return plan.model_copy(update={"review_status": "accepted", "reviewed_at": datetime.now(UTC)})


def save_plan(plan: QueryPlan, path: Path) -> None:
    if plan.review_status != "accepted" or plan.reviewed_at is None:
        raise ValueError("only an explicitly accepted query plan can be saved")
    if plan.result_count < 1:
        raise ValueError("a query plan with no PubMed results cannot be saved")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(plan.model_dump(mode="json"), ensure_ascii=False, indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )


def _quote_term(term: str) -> str:
    return '"' + " ".join(term.strip().replace('"', " ").split()) + '"'


def _normalize_label(value: str) -> str:
    return " ".join(value.casefold().split())


def _unique_strings(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        normalized = " ".join(value.split())
        key = normalized.casefold()
        if normalized and key not in seen:
            result.append(normalized)
            seen.add(key)
    return result
