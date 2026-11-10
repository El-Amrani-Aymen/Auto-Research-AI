"""Evidence-grounded extraction from abstracts and PMC XML bodies."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from autoresearch.llm.client import LLMClient
from autoresearch.models import Article, Chunk, ExtractionCard

PROMPT_PATH = "prompts/extraction/v1.md"
PROMPT_VERSION = "extraction-v1"


class InvalidEvidence(ValueError):
    """An extraction cites text that is absent from its source chunk."""


class ExtractionAgent:
    def __init__(self, llm: LLMClient, prompt_template: str) -> None:
        self.llm = llm
        self.prompt_template = prompt_template

    def extract(self, article: Article, chunks: list[Chunk] | None = None) -> ExtractionCard:
        source_chunks = chunks if chunks is not None else abstract_chunks(article)
        if not source_chunks:
            return ExtractionCard(article_id=article.id, status="failed")
        if any(chunk.article_id != article.id for chunk in source_chunks):
            raise ValueError("all extraction chunks must belong to the input article")
        source = [chunk.model_dump(mode="json") for chunk in source_chunks]
        prompt = self.prompt_template.format(
            article_id=json.dumps(article.id),
            chunks_json=json.dumps(source, ensure_ascii=False),
        )
        card = self.llm.generate_json(prompt, ExtractionCard)
        if card.article_id != article.id:
            raise ValueError("extraction article_id does not match the input article")
        validate_evidence(card, source_chunks)
        return card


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
