"""Offline Chroma retrieval, caching, filtering, and idempotence tests."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from autoresearch.cache.disk import DiskCache
from autoresearch.models import Chunk
from autoresearch.rag import ChromaChunkIndex, HashingEmbedder
from autoresearch.rag.chunking import chunk_text
from autoresearch.rag.embeddings import CachedEmbedder

FIXTURE = Path(__file__).parent / "fixtures" / "rag" / "benchmark.json"


class CountingEmbedder:
    model_name = "counting-test-v1"

    def __init__(self) -> None:
        self.calls = 0
        self.inner = HashingEmbedder(dimensions=64)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        return self.inner.embed(texts)


def _fixture_chunks() -> tuple[list[Chunk], list[dict[str, str]]]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    chunks = [Chunk.model_validate(item) for item in data["documents"]]
    return chunks, data["questions"]


def test_ten_query_benchmark_places_expected_chunk_in_top_five(tmp_path: Path) -> None:
    chunks, questions = _fixture_chunks()
    index = ChromaChunkIndex(
        tmp_path / "chroma",
        HashingEmbedder(),
        DiskCache(tmp_path / "cache", "embeddings"),
    )
    index.index(chunks)
    hits = sum(
        any(
            result.chunk.chunk_id == question["expected_chunk_id"]
            for result in index.retrieve(question["query"], k=5)
        )
        for question in questions
    )
    assert len(questions) == 10
    assert hits >= 8


def test_reindexing_is_idempotent_and_updates_chunk_text(tmp_path: Path) -> None:
    index = ChromaChunkIndex(
        tmp_path / "chroma",
        HashingEmbedder(dimensions=64),
        DiskCache(tmp_path / "cache", "embeddings"),
    )
    original = Chunk(
        chunk_id="article:abstract:1",
        article_id="article",
        section="abstract",
        text="Original study text.",
    )
    updated = original.model_copy(update={"text": "Updated study text."})
    index.index([original])
    index.index([updated])
    assert index.count() == 1
    assert index.retrieve("Updated study text", k=1)[0].chunk.text == "Updated study text."


def test_persistent_index_survives_reopen_and_filters_metadata(tmp_path: Path) -> None:
    path = tmp_path / "persistent"
    cache = DiskCache(tmp_path / "cache", "embeddings")
    chunks, _ = _fixture_chunks()
    index = ChromaChunkIndex(path, HashingEmbedder(dimensions=64), cache)
    index.index(chunks)
    reopened = ChromaChunkIndex(path, HashingEmbedder(dimensions=64), cache)
    results = reopened.retrieve(
        "NYHA class symptoms in heart failure",
        k=5,
        filters={"article_id": "fixture:hf"},
    )
    assert results
    assert all(item.chunk.article_id == "fixture:hf" for item in results)


def test_embedding_cache_avoids_second_encoder_call(tmp_path: Path) -> None:
    encoder = CountingEmbedder()
    cached = CachedEmbedder(encoder, DiskCache(tmp_path, "embeddings"))
    first = cached.embed(["heart failure summary"])
    second = cached.embed(["heart failure summary"])
    assert first == second
    assert encoder.calls == 1


def test_chunking_is_stable_overlapping_and_skips_empty_text() -> None:
    text = " ".join(f"word{index}" for index in range(80))
    chunks = chunk_text("thesis:1", "methods", text, max_chars=100, overlap_chars=20)
    assert len(chunks) > 1
    assert chunks[0].chunk_id == "thesis:1:methods:1"
    assert chunks[0].text[-15:] in chunks[1].text
    assert chunk_text("empty", "abstract", "   ") == []
