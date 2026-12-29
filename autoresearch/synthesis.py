"""Thematic synthesis whose every claim is grounded in supplied source chunks."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import Field, model_validator

from autoresearch.cleaning import HashedNgramEncoder
from autoresearch.llm.client import LLMClient
from autoresearch.models import Chunk, Claim, ContractModel, Evidence

PROMPT_PATH = Path("prompts/synthesis/v1.md")
PROMPT_VERSION = "synthesis-v1"
MAX_SYNTHESIS_OUTPUT_TOKENS = 4096
MAX_SYNTHESIS_CHUNKS = 12
MAX_SYNTHESIS_CHARS = 30_000


class ThemeSummary(ContractModel):
    theme: str = Field(min_length=1)
    claims: list[Claim] = Field(default_factory=list)


class SynthesisResult(ContractModel):
    themes: list[ThemeSummary] = Field(default_factory=list)
    insufficient_evidence: bool = False
    limitation: str | None = None

    @model_validator(mode="after")
    def evidence_mode_is_consistent(self) -> SynthesisResult:
        has_claims = any(theme.claims for theme in self.themes)
        if not has_claims and not self.insufficient_evidence:
            raise ValueError("an empty synthesis must declare insufficient evidence")
        if has_claims and self.insufficient_evidence:
            raise ValueError("a synthesis with claims cannot declare no evidence")
        return self


class SynthesisAgent:
    def __init__(self, llm: LLMClient, prompt_template: str) -> None:
        self.llm = llm
        self.prompt_template = prompt_template

    def synthesize(
        self,
        chunks: list[Chunk],
        *,
        topic: str,
        retrieval_context: str = "",
    ) -> SynthesisResult:
        if not topic.strip():
            raise ValueError("topic must not be empty")
        if not chunks:
            return SynthesisResult(
                insufficient_evidence=True,
                limitation="The supplied corpus contains no source passages.",
            )
        chunks = select_synthesis_chunks(
            chunks,
            query=" ".join(part for part in (topic, retrieval_context) if part.strip()),
        )
        source = [chunk.model_dump(mode="json") for chunk in chunks]
        prompt = self.prompt_template.format(
            topic=json.dumps(topic, ensure_ascii=False),
            chunks_json=json.dumps(source, ensure_ascii=False),
        )
        validation_error: str | None = None
        valid_chunk_ids = json.dumps([chunk.chunk_id for chunk in chunks], ensure_ascii=False)
        for attempt in range(3):
            current_prompt = prompt
            if validation_error is not None:
                current_prompt += (
                    "\n\nYour previous JSON response was rejected by evidence validation: "
                    f"{validation_error}. Regenerate the complete response. Every evidence "
                    "chunk_id must be copied exactly from this allowed list: "
                    f"{valid_chunk_ids}. Article IDs are not chunk IDs. Every quote must "
                    "be copied exactly from its indicated chunk, including punctuation. "
                    "Omit any claim whose exact supporting quote you cannot verify."
                )
            result = self.llm.generate_json(
                current_prompt,
                SynthesisResult,
                params={"max_output_tokens": MAX_SYNTHESIS_OUTPUT_TOKENS},
            )
            try:
                validate_synthesis(result, chunks)
            except ValueError as exc:
                if attempt == 2:
                    raise
                validation_error = str(exc)
                continue
            return result
        raise AssertionError("synthesis validation retry loop exited unexpectedly")


def select_synthesis_chunks(chunks: list[Chunk], *, query: str) -> list[Chunk]:
    """Keep a bounded, deterministic set of relevant thesis and article passages."""
    total_chars = sum(len(item.text) for item in chunks)
    if len(chunks) <= MAX_SYNTHESIS_CHUNKS and total_chars <= MAX_SYNTHESIS_CHARS:
        return chunks
    encoder = HashedNgramEncoder()
    scored = [
        (index, chunk, encoder.similarity(query, chunk.text)) for index, chunk in enumerate(chunks)
    ]
    thesis = [item for item in scored if item[1].metadata.get("document_type") == "thesis"]
    literature = [item for item in scored if item[1].metadata.get("document_type") != "thesis"]

    def rank(values: list[tuple[int, Chunk, float]]) -> list[tuple[int, Chunk, float]]:
        return sorted(values, key=lambda item: (-item[2], item[0]))

    preferred = rank(thesis)[:6] + rank(literature)[:6]
    preferred_ids = {item[0] for item in preferred}
    preferred.extend(rank([item for item in scored if item[0] not in preferred_ids]))
    selected: list[tuple[int, Chunk, float]] = []
    total_chars = 0
    for item in preferred:
        if len(selected) >= MAX_SYNTHESIS_CHUNKS:
            break
        if total_chars + len(item[1].text) > MAX_SYNTHESIS_CHARS:
            continue
        selected.append(item)
        total_chars += len(item[1].text)
    return [item[1] for item in sorted(selected, key=lambda item: item[0])]


def validate_synthesis(result: SynthesisResult, chunks: list[Chunk]) -> None:
    by_id = {chunk.chunk_id: chunk.text for chunk in chunks}
    for theme in result.themes:
        for claim in theme.claims:
            for evidence in claim.evidence:
                text = by_id.get(evidence.chunk_id)
                if text is None:
                    raise ValueError(f"invalid evidence: unknown chunk_id {evidence.chunk_id}")
                if evidence.quote not in text:
                    raise ValueError(
                        f"invalid evidence: quote is not an exact substring of "
                        f"{evidence.chunk_id}: {evidence.quote!r}"
                    )


def render_synthesis(
    result: SynthesisResult,
    chunks: list[Chunk],
    *,
    source_titles: dict[str, str] | None = None,
) -> str:
    """Render claims with numbered source references and verbatim evidence."""
    by_chunk = {chunk.chunk_id: chunk for chunk in chunks}
    article_ids = sorted(
        {
            by_chunk[evidence.chunk_id].article_id
            for theme in result.themes
            for claim in theme.claims
            for evidence in claim.evidence
            if evidence.chunk_id in by_chunk
        }
    )
    numbers = {article_id: index for index, article_id in enumerate(article_ids, start=1)}
    lines = ["# Literature synthesis", ""]
    if result.insufficient_evidence:
        lines.extend(
            [
                "## Evidence is insufficient",
                "",
                result.limitation or "No supported claims could be generated from this corpus.",
                "",
            ]
        )
        return "\n".join(lines)
    for theme in result.themes:
        if not theme.claims:
            continue
        lines.extend([f"## {theme.theme}", ""])
        for claim in theme.claims:
            citations = sorted(
                {
                    numbers[by_chunk[item.chunk_id].article_id]
                    for item in claim.evidence
                    if item.chunk_id in by_chunk
                }
            )
            citation_text = ", ".join(str(value) for value in citations)
            lines.extend([f"- {claim.text} [{citation_text}]", ""])
            for item in claim.evidence:
                chunk = by_chunk[item.chunk_id]
                source_number = numbers[chunk.article_id]
                lines.append(f'  > "{item.quote}" - [{source_number}], {chunk.section}.')
                lines.append("")
    lines.extend(["## References", ""])
    for article_id, number in numbers.items():
        title = (source_titles or {}).get(article_id, article_id)
        lines.append(f"{number}. {title} ({article_id})")
    return "\n".join(lines).rstrip() + "\n"


def single_claim(theme: str, text: str, chunk_id: str, quote: str) -> SynthesisResult:
    """Small helper for deterministic fixtures and baseline outputs."""
    return SynthesisResult(
        themes=[
            ThemeSummary(
                theme=theme,
                claims=[Claim(text=text, evidence=[Evidence(chunk_id=chunk_id, quote=quote)])],
            )
        ]
    )
