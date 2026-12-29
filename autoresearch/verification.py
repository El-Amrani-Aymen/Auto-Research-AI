"""Independent, deterministic integrity checks for generated research outputs."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from pydantic import Field

from autoresearch.extraction import InvalidEvidence, validate_evidence
from autoresearch.models import Article, Chunk, ContractModel, ExtractionCard
from autoresearch.synthesis import SynthesisResult, validate_synthesis


class VerificationIssue(ContractModel):
    code: Literal[
        "unknown_article",
        "invalid_doi",
        "invalid_pmid",
        "invalid_evidence",
        "duplicate_identifier_conflict",
    ]
    subject_id: str = Field(min_length=1)
    message: str = Field(min_length=1)


class VerificationReport(ContractModel):
    valid: bool
    checked_articles: int = Field(ge=0)
    checked_claims: int = Field(ge=0)
    checked_extraction_cards: int = Field(ge=0)
    issues: list[VerificationIssue] = Field(default_factory=list)
    semantic_review_required: bool = True


IdentifierLookup = Callable[[str], bool]


def verify_outputs(
    *,
    articles: list[Article],
    chunks: list[Chunk],
    synthesis: SynthesisResult,
    extraction_cards: list[ExtractionCard] | None = None,
    thesis_ids: set[str] | None = None,
    doi_lookup: IdentifierLookup | None = None,
    pmid_lookup: IdentifierLookup | None = None,
) -> VerificationReport:
    """Check IDs and exact evidence, with optional injected online identifier checks.

    Lookups are injected so unit tests stay offline. If absent, DOI/PMID syntax and
    membership in the supplied local corpus are checked, but online existence is not
    claimed.
    """
    issues: list[VerificationIssue] = []
    article_by_id = {article.id: article for article in articles}
    source_ids = set(article_by_id) | (thesis_ids or set())
    chunk_by_id = {chunk.chunk_id: chunk for chunk in chunks}
    claims = [claim for theme in synthesis.themes for claim in theme.claims]

    try:
        validate_synthesis(synthesis, chunks)
    except ValueError as exc:
        issues.append(
            VerificationIssue(
                code="invalid_evidence", subject_id="synthesis", message=str(exc)
            )
        )

    for claim in claims:
        for evidence in claim.evidence:
            chunk = chunk_by_id.get(evidence.chunk_id)
            if chunk is None:
                issues.append(
                    VerificationIssue(
                        code="unknown_article",
                        subject_id=evidence.chunk_id,
                        message="Evidence refers to a chunk outside the supplied corpus.",
                    )
                )
            elif chunk.article_id not in source_ids:
                issues.append(
                    VerificationIssue(
                        code="unknown_article",
                        subject_id=chunk.article_id,
                        message="Evidence chunk belongs to an article outside the supplied corpus.",
                    )
                )

    seen_ids: dict[tuple[str, str], str] = {}
    for article in articles:
        for kind, value, pattern, lookup in (
            ("doi", article.doi, r"^10\.\d{4,9}/\S+$", doi_lookup),
            ("pmid", article.pmid, r"^\d+$", pmid_lookup),
        ):
            if value is None:
                continue
            identifier = value.strip()
            issue_code: Literal[
                "invalid_doi", "invalid_pmid", "duplicate_identifier_conflict"
            ] | None = None
            if not _matches(pattern, identifier):
                issue_code = "invalid_doi" if kind == "doi" else "invalid_pmid"
            elif lookup is not None and not lookup(identifier):
                issue_code = "invalid_doi" if kind == "doi" else "invalid_pmid"
            else:
                key = (kind, identifier.casefold())
                previous = seen_ids.get(key)
                if previous is not None and previous != article.id:
                    issue_code = "duplicate_identifier_conflict"
                seen_ids[key] = article.id
            if issue_code is not None:
                issues.append(
                    VerificationIssue(
                        code=issue_code,
                        subject_id=article.id,
                        message=f"The article's {kind.upper()} failed validation.",
                    )
                )

    cards = extraction_cards or []
    for card in cards:
        if card.article_id not in source_ids:
            issues.append(
                VerificationIssue(
                    code="unknown_article",
                    subject_id=card.article_id,
                    message="Extraction card refers to an article outside the corpus.",
                )
            )
        card_chunks = [chunk for chunk in chunks if chunk.article_id == card.article_id]
        try:
            validate_evidence(card, card_chunks)
        except (InvalidEvidence, ValueError) as exc:
            issues.append(
                VerificationIssue(
                    code="invalid_evidence", subject_id=card.article_id, message=str(exc)
                )
            )

    return VerificationReport(
        valid=not issues,
        checked_articles=len(articles),
        checked_claims=len(claims),
        checked_extraction_cards=len(cards),
        issues=issues,
        semantic_review_required=True,
    )


def _matches(pattern: str, value: str) -> bool:
    import re

    return re.fullmatch(pattern, value) is not None
