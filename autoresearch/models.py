"""Pydantic contracts shared by the pipeline agents."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class ContractModel(BaseModel):
    """Base class for strict, forward-compatible data contracts."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Article(ContractModel):
    id: str = Field(min_length=1)
    pmid: str | None = None
    doi: str | None = None
    title: str = Field(min_length=1)
    abstract: str | None = None
    authors: list[str] = Field(default_factory=list)
    year: int | None = Field(default=None, ge=1800, le=2100)
    journal: str | None = None
    study_type: str | None = None
    language: str | None = None
    country: str | None = None
    source: Literal["pubmed", "europepmc", "openalex"]
    open_access_url: HttpUrl | None = None
    license: str | None = None
    fetched_at: datetime


class Chunk(ContractModel):
    chunk_id: str = Field(min_length=1)
    article_id: str = Field(min_length=1)
    section: str = Field(min_length=1)
    text: str = Field(min_length=1)


class FieldEvidence(ContractModel):
    field: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class ExtractionCard(ContractModel):
    article_id: str = Field(min_length=1)
    objective: str | None = None
    population: str | None = None
    intervention: str | None = None
    comparator: str | None = None
    outcomes: str | None = None
    sample_size: int | None = Field(default=None, gt=0)
    country: str | None = None
    limitations: list[str] = Field(default_factory=list)
    future_work: list[str] = Field(default_factory=list)
    condition_subtype: str | None = None
    lvef_range: str | None = None
    nyha_class: str | None = None
    intervention_class: str | None = None
    primary_endpoint: str | None = None
    follow_up_duration: str | None = None
    sex_distribution: str | None = None
    age_range: str | None = None
    funding_source: str | None = None
    setting: str | None = None
    evidence: list[FieldEvidence] = Field(default_factory=list)
    status: Literal["complete", "partial", "failed"] = "partial"

    @model_validator(mode="after")
    def extracted_values_have_evidence(self) -> ExtractionCard:
        evidence_fields = {item.field for item in self.evidence}
        extracted_fields = (
            "objective",
            "population",
            "intervention",
            "comparator",
            "outcomes",
            "sample_size",
            "country",
            "limitations",
            "future_work",
            "condition_subtype",
            "lvef_range",
            "nyha_class",
            "intervention_class",
            "primary_endpoint",
            "follow_up_duration",
            "sex_distribution",
            "age_range",
            "funding_source",
            "setting",
        )
        missing = [
            field
            for field in extracted_fields
            if getattr(self, field) and field not in evidence_fields
        ]
        if missing:
            raise ValueError(f"extracted fields require evidence: {', '.join(missing)}")
        return self


class Evidence(ContractModel):
    chunk_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class Claim(ContractModel):
    text: str = Field(min_length=1)
    evidence: list[Evidence] = Field(min_length=1)


class NegativeSearch(ContractModel):
    query: str = Field(min_length=1)
    hits: int = Field(ge=0)


class GapScores(ContractModel):
    novelty: float
    feasibility: float
    impact: float
    evidence: float


class Gap(ContractModel):
    id: str = Field(min_length=1)
    type: Literal["population", "method", "geography", "contradiction", "stated_limit", "temporal"]
    description: str = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)
    negative_search: NegativeSearch
    scores: GapScores
    status: Literal["verified", "unverified"]

    @model_validator(mode="after")
    def verified_gap_has_two_evidence_items(self) -> Gap:
        if self.status == "verified" and len(self.evidence) < 2:
            raise ValueError("a verified gap requires at least two evidence items")
        return self


class PICO(ContractModel):
    p: str | None = None
    i: str | None = None
    c: str | None = None
    o: str | None = None


class Problematique(ContractModel):
    id: str = Field(min_length=1)
    gap_id: str = Field(min_length=1)
    statement: str = Field(min_length=1)
    pico: PICO
    feasibility_notes: str | None = None
    supporting_refs: list[str] = Field(default_factory=list)


class RunManifest(ContractModel):
    run_id: str = Field(min_length=1)
    model: str = Field(min_length=1)
    prompt_versions: dict[str, str] = Field(default_factory=dict)
    params: dict[str, object] = Field(default_factory=dict)
    started_at: datetime
    config_hash: str = Field(min_length=1)
