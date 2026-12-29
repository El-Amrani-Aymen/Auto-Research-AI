"""Offline anchored-synthesis tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autoresearch.budget import TokenBudget
from autoresearch.cache.disk import DiskCache
from autoresearch.llm.client import LLMClient
from autoresearch.llm.providers import MockLLM
from autoresearch.models import Chunk
from autoresearch.synthesis import (
    SynthesisAgent,
    SynthesisResult,
    render_synthesis,
    validate_synthesis,
)


def _chunk() -> Chunk:
    return Chunk(
        chunk_id="pmid:123:abstract:1",
        article_id="pmid:123",
        section="abstract",
        text="The trial enrolled 120 adults with heart failure and followed them for 12 months.",
    )


def _llm(tmp_path: Path, response: dict[str, object]) -> LLMClient:
    return LLMClient(
        MockLLM([json.dumps(response)]),
        model="mock-synthesis-v1",
        cache=DiskCache(tmp_path, "synthesis-llm"),
        budget=TokenBudget(50_000),
    )


def test_synthesis_claims_are_exact_and_render_numbered_citations(tmp_path: Path) -> None:
    chunk = _chunk()
    response = {
        "themes": [
            {
                "theme": "Study population and follow-up",
                "claims": [
                    {
                        "text": (
                            "The trial enrolled 120 adults with heart failure and followed "
                            "them for 12 months."
                        ),
                        "evidence": [
                            {
                                "chunk_id": chunk.chunk_id,
                                "quote": (
                                    "The trial enrolled 120 adults with heart failure and "
                                    "followed them for 12 months."
                                ),
                            }
                        ],
                    }
                ],
            }
        ],
        "insufficient_evidence": False,
    }
    prompt = Path("prompts/synthesis/v1.md").read_text(encoding="utf-8")
    result = SynthesisAgent(_llm(tmp_path, response), prompt).synthesize(
        [chunk], topic="heart failure"
    )
    rendered = render_synthesis(result, [chunk], source_titles={"pmid:123": "Trial record"})
    assert "[1]" in rendered
    assert "Trial record (pmid:123)" in rendered
    assert "The trial enrolled 120 adults" in rendered


def test_synthesis_rejects_a_fabricated_quote(tmp_path: Path) -> None:
    chunk = _chunk()
    response = {
        "themes": [
            {
                "theme": "Results",
                "claims": [
                    {
                        "text": "The treatment reduced mortality.",
                        "evidence": [
                            {"chunk_id": chunk.chunk_id, "quote": "Mortality fell by 20 percent."}
                        ],
                    }
                ],
            }
        ],
        "insufficient_evidence": False,
    }
    prompt = Path("prompts/synthesis/v1.md").read_text(encoding="utf-8")
    invalid_responses = json.dumps(response)
    llm = LLMClient(
        MockLLM([invalid_responses, invalid_responses, invalid_responses]),
        model="mock-synthesis-v1",
        cache=DiskCache(tmp_path, "invalid-synthesis-llm"),
        budget=TokenBudget(50_000),
    )
    with pytest.raises(ValueError, match="invalid evidence"):
        SynthesisAgent(llm, prompt).synthesize([chunk], topic="heart failure")


def test_synthesis_rejects_chunk_ids_outside_corpus() -> None:
    chunk = _chunk()
    result = SynthesisResult.model_validate(
        {
            "themes": [
                {
                    "theme": "Results",
                    "claims": [
                        {
                            "text": "Supported claim",
                            "evidence": [{"chunk_id": "unknown", "quote": "some source quote"}],
                        }
                    ],
                }
            ],
            "insufficient_evidence": False,
        }
    )
    with pytest.raises(ValueError, match="invalid evidence"):
        validate_synthesis(result, [chunk])


def test_empty_corpus_returns_insufficient_evidence_without_llm(tmp_path: Path) -> None:
    prompt = Path("prompts/synthesis/v1.md").read_text(encoding="utf-8")
    result = SynthesisAgent(_llm(tmp_path, {}), prompt).synthesize([], topic="heart failure")
    assert result.insufficient_evidence is True
    assert "no source passages" in (result.limitation or "")
