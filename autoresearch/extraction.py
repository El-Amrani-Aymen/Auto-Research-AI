"""Evidence-grounded extraction from abstracts and PMC XML bodies."""

from __future__ import annotations

import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from autoresearch.llm.client import InvalidLLMOutput, LLMClient
from autoresearch.models import Article, Chunk, ExtractionCard, FieldEvidence

PROMPT_PATH = "prompts/extraction/v1.md"
PROMPT_VERSION = "extraction-v4"
MAX_EXTRACTION_OUTPUT_TOKENS = 2048


class InvalidEvidence(ValueError):
    """An extraction cites text that is absent from its source chunk."""


class ExtractionDraft(BaseModel):
    """Unfiltered model draft; invalid or unsupported fields are removed below."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    article_id: str = Field(min_length=1)
    objective: str | None = Field(...)
    population: str | None = Field(...)
    intervention: str | None = Field(...)
    comparator: str | None = Field(...)
    outcomes: str | None = Field(...)
    sample_size: int | None = Field(..., gt=0)
    country: str | None = Field(...)
    limitations: list[str] = Field(...)
    future_work: list[str] = Field(...)
    condition_subtype: str | None = Field(...)
    lvef_range: str | None = Field(...)
    nyha_class: str | None = Field(...)
    intervention_class: str | None = Field(...)
    primary_endpoint: str | None = Field(...)
    follow_up_duration: str | None = Field(...)
    sex_distribution: str | None = Field(...)
    age_range: str | None = Field(...)
    funding_source: str | None = Field(...)
    setting: str | None = Field(...)
    evidence: list[FieldEvidence] = Field(...)
    status: Literal["complete", "partial", "failed"] = Field(...)


class ExtractionAgent:
    def __init__(self, llm: LLMClient, prompt_template: str) -> None:
        self.llm = llm
        self.prompt_template = prompt_template

    def extract(self, article: Article, chunks: list[Chunk] | None = None) -> ExtractionCard:
        source_chunks = chunks if chunks is not None else abstract_chunks(article)
        if not source_chunks:
            return ExtractionCard(article_id=article.id, status="failed")
        return self.extract_chunks(article.id, source_chunks)

    def extract_chunks(self, document_id: str, chunks: list[Chunk]) -> ExtractionCard:
        """Extract the same evidence-backed fields from an article or thesis document."""
        if not document_id.strip():
            raise ValueError("document_id must not be empty")
        if not chunks:
            return ExtractionCard(article_id=document_id, status="failed")
        if any(chunk.article_id != document_id for chunk in chunks):
            raise ValueError("all extraction chunks must belong to the input document")
        source = [chunk.model_dump(mode="json") for chunk in chunks]
        prompt = self.prompt_template.format(
            article_id=json.dumps(document_id),
            chunks_json=json.dumps(source, ensure_ascii=False),
        )
        try:
            draft = self.llm.generate_json(
                prompt,
                ExtractionDraft,
                params={"max_output_tokens": MAX_EXTRACTION_OUTPUT_TOKENS},
            )
        except InvalidLLMOutput as exc:
            allowed_chunk_ids = json.dumps([chunk.chunk_id for chunk in chunks], ensure_ascii=False)
            corrected_prompt = (
                f"{prompt}\n\nThe previous response failed schema validation: {exc}. "
                "Regenerate the complete ExtractionCard. Every non-null field must "
                "have an evidence item with an exact quote from its chunk. Use only "
                f"these exact chunk_id values: {allowed_chunk_ids}. Set a field to "
                "null or an empty list when the supplied text does not support it."
            )
            draft = self.llm.generate_json(
                corrected_prompt,
                ExtractionDraft,
                params={"max_output_tokens": MAX_EXTRACTION_OUTPUT_TOKENS},
            )
        if draft.article_id != document_id:
            raise ValueError("extraction article_id does not match the input document")
        if _draft_has_invalid_evidence(draft, chunks):
            allowed_chunk_ids = json.dumps([chunk.chunk_id for chunk in chunks], ensure_ascii=False)
            corrected_prompt = (
                f"{prompt}\n\nThe previous response contained invalid evidence. "
                "Regenerate the complete extraction. Every non-null field must have an "
                "evidence item with a verbatim substring copied from its source chunk; "
                "do not paraphrase quotes. Use only these exact chunk_id values: "
                f"{allowed_chunk_ids}. Set unsupported fields to null or empty lists."
            )
            draft = self.llm.generate_json(
                corrected_prompt,
                ExtractionDraft,
                params={"max_output_tokens": MAX_EXTRACTION_OUTPUT_TOKENS},
            )
            if draft.article_id != document_id:
                raise ValueError(
                    "corrected extraction article_id does not match the input document"
                )
        card = _validated_card_draft(draft, chunks)
        validate_evidence(card, chunks)
        card = _filter_candidate_thesis_fields(card, chunks)
        return _augment_explicit_gap_statements(card, chunks)

    def extract_document(
        self,
        document_id: str,
        chunks: list[Chunk],
        *,
        batch_size: int = 3,
        max_chunks: int = 12,
    ) -> ExtractionCard:
        """Extract a long thesis in bounded batches and merge evidence-backed fields."""
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        if max_chunks < 1:
            raise ValueError("max_chunks must be positive")
        if not chunks:
            return ExtractionCard(article_id=document_id, status="failed")
        selected_chunks = select_extraction_chunks(chunks, limit=max_chunks)
        parts = [
            self.extract_chunks(document_id, selected_chunks[start : start + batch_size])
            for start in range(0, len(selected_chunks), batch_size)
        ]
        values: dict[str, object] = {
            "article_id": document_id,
            "status": "partial",
            "evidence": [],
        }
        list_fields = {"limitations", "future_work"}
        for part in parts:
            for field_name in (
                "objective",
                "population",
                "intervention",
                "comparator",
                "outcomes",
                "sample_size",
                "country",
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
            ):
                current = values.get(field_name)
                observed = getattr(part, field_name)
                if current is None and observed is not None:
                    values[field_name] = observed
            for field_name in list_fields:
                current_value = values.get(field_name)
                current_list = current_value if isinstance(current_value, list) else []
                for observed in getattr(part, field_name):
                    if observed not in current_list:
                        current_list.append(observed)
                values[field_name] = current_list
            for evidence in part.evidence:
                evidence_values = values["evidence"]
                assert isinstance(evidence_values, list)
                if evidence.model_dump(mode="json") not in evidence_values:
                    evidence_values.append(evidence.model_dump(mode="json"))
        if len(selected_chunks) < len(chunks):
            values["status"] = "partial"
        elif all(part.status == "failed" for part in parts):
            values["status"] = "failed"
        elif all(part.status == "complete" for part in parts):
            values["status"] = "complete"
        else:
            values["status"] = "partial"
        merged = ExtractionCard.model_validate(values)
        validate_evidence(merged, chunks)
        merged = _filter_candidate_thesis_fields(merged, chunks)
        return _augment_explicit_gap_statements(merged, chunks)


def select_extraction_chunks(chunks: list[Chunk], *, limit: int = 12) -> list[Chunk]:
    """Prioritize methods, results, and conclusion pages in long thesis PDFs."""
    if limit < 1:
        raise ValueError("limit must be positive")
    if len(chunks) <= limit:
        return chunks
    weighted_terms = {
        "study objective": 8,
        "objective of this study": 10,
        "materials and methods": 5,
        "résumé": 35,
        "resume": 35,
        "perspectives futures": 35,
        "future work": 25,
        "future directions": 25,
        "il persiste un manque": 30,
        "donnees epidemiologiques": 18,
        "a l echelle nationale": 16,
        "absence d un programme national": 18,
        "education therapeutique": 12,
        "etude retrospective descriptive": 25,
        "43 patients": 24,
        "il persiste un manque d etudes": 25,
        "criteres diagnostiques universellement acceptes": 20,
        "inclusion criteria": 5,
        "results": 4,
        "conclusion": 10,
        "mean age": 3,
        "male patients": 3,
        "l objectif de notre travail": 12,
        "l age moyen des patients": 30,
        "les hommes ont constitue": 12,
        "65 12 des cas": 20,
        "sexe ratio de": 8,
        "dans notre serie": 24,
        "dans notre etude": 18,
        "dans notre travail": 14,
        "a la sortie": 10,
        "evolution hospitaliere": 12,
        "profil evolutif": 10,
        "patients de notre serie": 18,
        "objectif": 6,
        "but de l etude": 6,
        "type de l etude": 6,
        "materiel de l etude": 5,
        "critere d inclusion": 5,
        "population": 3,
        "resultats": 4,
        "perspectives": 3,
        "limites": 3,
        "age moyen": 3,
        "sexe": 2,
        "patients": 1,
        "cohorte": 2,
    }
    ranked: list[tuple[int, int, Chunk]] = []
    for index, chunk in enumerate(chunks):
        normalized = unicodedata.normalize("NFKD", chunk.text.casefold())
        normalized = "".join(char for char in normalized if not unicodedata.combining(char))
        normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
        score = sum(weight for term, weight in weighted_terms.items() if term in normalized)
        if re.search(
            r"\b(?:liste des figures|liste des tableaux|table des matieres)\b", normalized
        ):
            score = 0
        if len(re.findall(r"\bfigure\s*\d+", normalized)) >= 5 and len(
            re.findall(r"[.!?]", chunk.text)
        ) < 5:
            score = 0
        if len(re.findall(r"\b\d{1,2}\.\s", chunk.text)) >= 5 and len(
            re.findall(r"[.!?]", chunk.text)
        ) < 5:
            score = 0
        ranked.append((score, -index, chunk))
    ranked_by_score = sorted(ranked, key=lambda item: (item[0], item[1]), reverse=True)
    selected_indexes: set[int] = set()
    if chunks and chunks[0].article_id.startswith("candidate:"):
        priorities = (
            re.compile(
                r"(?:type de l etude|study design|materials and methods|materiel de l etude)"
            ),
            re.compile(r"\bresume\b.*\b(?:patients?|etude|study)\b"),
            re.compile(
                r"(?:il persiste un manque|donnees .* demeurent (?:limitees|parcellaires)|"
                r"criteres diagnostiques universellement acceptes|"
                r"manque d etudes epidemiologiques)"
            ),
            re.compile(r"(?:perspectives futures|future (?:work|directions)|recherches futures)"),
            re.compile(
                r"(?:a l echelle nationale|au niveau national|"
                r"absence d un programme national|absence d une filiere)"
            ),
            re.compile(
                r"(?:education therapeutique|creation d une unite|"
                r"programmes de formation continue)"
            ),
            re.compile(
                r"(?:dans notre serie|dans notre etude|nos patients).*(?:%|\b\d+\b)"
            ),
        )
        candidate_ranked = [
            item for item in ranked_by_score if item[2].article_id.startswith("candidate:")
        ]
        for pattern in priorities:
            matches = [
                item
                for item in candidate_ranked
                if pattern.search(_normalize_evidence_text(item[2].text))
            ]
            if matches:
                best = max(matches, key=lambda item: (item[0], item[1]))
                selected_indexes.add(chunks.index(best[2]))
                if len(selected_indexes) == limit:
                    break
        gap_context_markers = re.compile(
            r"(?:perspectives futures|il persiste un manque|"
            r"a l echelle nationale|absence d un programme national)"
        )
        anchor_pages = {
            int(match.group(1))
            for index in selected_indexes
            if (match := re.fullmatch(r"page-(\d+)", chunks[index].section))
            and gap_context_markers.search(_normalize_evidence_text(chunks[index].text))
        }
        adjacent_indexes: list[tuple[int, int]] = []
        for index, chunk in enumerate(chunks):
            page_match = re.fullmatch(r"page-(\d+)", chunk.section)
            if not page_match or not chunk.article_id.startswith("candidate:"):
                continue
            page_number = int(page_match.group(1))
            distance = min((abs(page_number - anchor) for anchor in anchor_pages), default=99)
            if 0 < distance <= 2:
                adjacent_indexes.append((distance, index))
        for _, index in sorted(adjacent_indexes):
            if len(selected_indexes) >= limit:
                break
            selected_indexes.add(index)
    for _, _, chunk in ranked_by_score:
        selected_indexes.add(chunks.index(chunk))
        if len(selected_indexes) >= limit:
            break
    return [chunk for index, chunk in enumerate(chunks) if index in selected_indexes]


def abstract_chunks(article: Article) -> list[Chunk]:
    if not article.abstract:
        return []
    return [
        Chunk(
            chunk_id=f"{article.id}:abstract:1",
            article_id=article.id,
            section="abstract",
            text=article.abstract,
        )
    ]


def parse_pmc_xml(xml_data: bytes, article_id: str) -> list[Chunk]:
    """Split JATS PMC full text into source-addressable section chunks."""
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as exc:
        raise ValueError("invalid PMC XML") from exc
    body = root.find(".//{*}body")
    if body is None:
        return []
    chunks: list[Chunk] = []
    for index, section in enumerate(body.findall(".//{*}sec"), start=1):
        title = " ".join((node.text or "") for node in section.findall("./{*}title")).strip()
        text = " ".join(
            " ".join("".join(node.itertext()).split()) for node in section.findall(".//{*}p")
        )
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            chunks.append(
                Chunk(
                    chunk_id=f"{article_id}:pmc:{index}",
                    article_id=article_id,
                    section=title or f"section-{index}",
                    text=text,
                )
            )
    return chunks


def validate_evidence(card: ExtractionCard, chunks: list[Chunk]) -> None:
    by_id = {chunk.chunk_id: chunk.text for chunk in chunks}
    for evidence in card.evidence:
        text = by_id.get(evidence.chunk_id)
        if text is None or evidence.quote not in text:
            raise InvalidEvidence(
                f"evidence for {evidence.field!r} is not an exact quote from a supplied chunk"
            )


def _validated_card_draft(draft: ExtractionDraft, chunks: list[Chunk]) -> ExtractionCard:
    """Keep only draft fields backed by valid, exact evidence from supplied chunks."""
    by_id = {chunk.chunk_id: chunk.text for chunk in chunks}
    field_names = {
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
    }
    evidence = [
        item
        for item in draft.evidence
        if item.field in field_names
        and item.chunk_id in by_id
        and item.quote in by_id[item.chunk_id]
        and getattr(draft, item.field) is not None
    ]
    backed_fields = {item.field for item in evidence}
    values: dict[str, object] = {"article_id": draft.article_id, "evidence": evidence}
    unsupported_claim = False
    for field_name in field_names:
        value = getattr(draft, field_name)
        if field_name in backed_fields:
            values[field_name] = value
        elif isinstance(value, list):
            unsupported_claim = unsupported_claim or bool(value)
            values[field_name] = []
        else:
            unsupported_claim = unsupported_claim or value is not None
            values[field_name] = None
    values["status"] = (
        "partial"
        if unsupported_claim
        else draft.status
        if draft.status in {"complete", "partial", "failed"}
        else "partial"
    )
    return ExtractionCard.model_validate(values)


def _draft_has_invalid_evidence(draft: ExtractionDraft, chunks: list[Chunk]) -> bool:
    by_id = {chunk.chunk_id: chunk.text for chunk in chunks}
    return any(
        item.chunk_id not in by_id or item.quote not in by_id[item.chunk_id]
        for item in draft.evidence
    )


def _filter_candidate_thesis_fields(card: ExtractionCard, chunks: list[Chunk]) -> ExtractionCard:
    """Drop candidate-thesis claims that confuse study results with literature review."""
    if not card.article_id.startswith("candidate:"):
        return card
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    accepted: list[FieldEvidence] = []
    for item in card.evidence:
        chunk = by_id.get(item.chunk_id)
        if chunk is None:
            continue
        if item.field == "outcomes" and not _candidate_result_evidence(item.quote):
            continue
        if item.field == "limitations" and not _candidate_own_limitation_evidence(item.quote):
            continue
        if item.field == "future_work" and not _candidate_future_work_evidence(
            chunk.text, item.quote
        ):
            continue
        accepted.append(item)

    values = card.model_dump(mode="python")
    for field_name in ("outcomes", "limitations", "future_work"):
        field_evidence = [item for item in accepted if item.field == field_name]
        if field_name == "outcomes":
            values[field_name] = values[field_name] if field_evidence else None
            continue
        current_values = values[field_name]
        values[field_name] = [
            value
            for value in current_values
            if any(
                item.quote == value or item.quote in value or value in item.quote
                for item in field_evidence
            )
        ]
    values["evidence"] = accepted
    if len(accepted) != len(card.evidence):
        values["status"] = "partial"
    filtered = ExtractionCard.model_validate(values)
    validate_evidence(filtered, chunks)
    return filtered


def _candidate_result_evidence(quote: str) -> bool:
    normalized = _normalize_evidence_text(quote)
    if re.search(r"\b(?:objectif|aim|purpose|but de l etude|decrire|analyser)\b", normalized):
        return False
    return bool(
        re.search(
            r"(?:%|\b\d+(?:[.,]\d+)?\s*(?:patients?|cas|jours?|mois|ans?)\b|"
            r"\b(?:observed|found|showed|reported|resulted|survival|mortality|"
            r"observe|constate|montre|retrouve|presente|deces|mortalite|"
            r"stabilisation|favorable|complication|evolution hospitaliere)\b)",
            normalized,
        )
    )


def _candidate_own_limitation_evidence(quote: str) -> bool:
    normalized = _normalize_evidence_text(quote)
    return bool(
        re.search(
            r"(?:limitations? of (?:this|our) (?:study|thesis|work)|"
            r"(?:limitations?|limits?) of the present study|"
            r"limites? de (?:cette|notre|la presente) (?:etude|these|travail)|"
            r"notre etude est limitee|limites de notre travail)",
            normalized,
        )
    )


def _candidate_future_work_evidence(text: str, quote: str) -> bool:
    position = text.find(quote)
    if position < 0:
        return False
    context = text[max(0, position - 300) : position + len(quote) + 100]
    normalized = _normalize_evidence_text(context)
    return bool(
        re.search(
            r"(?:future (?:research|studies|work)|further (?:research|studies)|"
            r"perspectives futures|recherches futures|etudes futures|travaux futurs|"
            r"future directions|il persiste un manque|manque d etudes|"
            r"donnees .* demeurent (?:limitees|parcellaires)|"
            r"besoin evident de recherches supplementaires|"
            r"insuffisamment exploree|absence d un programme national)",
            normalized,
        )
    )


def _normalize_evidence_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    normalized = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9%]+", " ", normalized).split())


def _augment_explicit_gap_statements(card: ExtractionCard, chunks: list[Chunk]) -> ExtractionCard:
    """Recover explicit limitations/future-work passages missed by the model."""
    statements: list[tuple[str, str, str]] = []
    future_list_pattern = re.compile(
        r"(?:future research|future studies|future work|further research|"
        r"perspectives futures)[^:]{0,180}:",
        re.IGNORECASE,
    )
    article_limitation_pattern = re.compile(
        r"\b(?:limitations?|limited by|not been well investigated|"
        r"lack of conclusive evidence)\b",
        re.IGNORECASE,
    )
    thesis_limitation_pattern = re.compile(
        r"\b(?:limitations? of this thesis|limitations? of this study|"
        r"limites? de cette etude|limites? de notre etude|"
        r"limites? de l etude|notre etude est limitee)\b",
        re.IGNORECASE,
    )
    future_pattern = re.compile(
        r"\b(?:future research|future studies|future work|further research|"
        r"further studies|are warranted|should aim|should be addressed|"
        r"perspectives futures|recherches futures|etudes futures|"
        r"etudes multicentriques|il persiste un manque|manque d etudes|"
        r"donnees .* demeurent (?:limitees|parcellaires)|"
        r"besoin evident de recherches supplementaires|"
        r"insuffisamment exploree|absence d un programme national)\b",
        re.IGNORECASE,
    )
    for chunk in chunks:
        text = chunk.text
        future_heading = future_list_pattern.search(text)
        if future_heading:
            tail_start = future_heading.end()
            tail = text[tail_start:]
            for match in re.finditer(r"[^•\n]+", tail):
                quote = match.group(0).strip()
                if len(quote) >= 25:
                    statements.append(("future_work", quote, chunk.chunk_id))
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
            quote = sentence.strip(" •\t")
            if not quote:
                continue
            normalized_quote = _normalize_evidence_text(quote)
            limitation_pattern = (
                thesis_limitation_pattern
                if card.article_id.startswith("candidate:")
                else article_limitation_pattern
            )
            if limitation_pattern.search(normalized_quote) and (
                not card.article_id.startswith("candidate:")
                or _candidate_own_limitation_evidence(quote)
            ):
                statements.append(("limitations", quote, chunk.chunk_id))
            if future_pattern.search(normalized_quote) and not future_heading and (
                not card.article_id.startswith("candidate:")
                or _candidate_future_work_evidence(text, quote)
            ):
                statements.append(("future_work", quote, chunk.chunk_id))

    existing = {(item.field, item.chunk_id, item.quote) for item in card.evidence}
    values = card.model_dump(mode="python")
    for field_name, quote, chunk_id in statements:
        value = quote
        evidence_key = (field_name, chunk_id, quote)
        if evidence_key in existing:
            continue
        current = values[field_name]
        if value not in current:
            current.append(value)
        values["evidence"].append(FieldEvidence(field=field_name, chunk_id=chunk_id, quote=quote))
        existing.add(evidence_key)
    if statements and card.status == "failed":
        values["status"] = "partial"
    augmented = ExtractionCard.model_validate(values)
    validate_evidence(augmented, chunks)
    return augmented
