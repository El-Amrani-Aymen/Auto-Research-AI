"""Deterministic, overlap-preserving chunk construction."""

from __future__ import annotations

import re

from autoresearch.models import Chunk


def chunk_text(
    document_id: str,
    section: str,
    text: str,
    *,
    max_chars: int = 1200,
    overlap_chars: int = 150,
    metadata: dict[str, str | int | float | bool] | None = None,
) -> list[Chunk]:
    if max_chars <= 0 or overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("chunk size must be positive and overlap smaller than chunk size")
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    chunks: list[Chunk] = []
    start = 0
    index = 1
    while start < len(normalized):
        end = min(start + max_chars, len(normalized))
        if end < len(normalized):
            boundary = normalized.rfind(" ", start + max_chars // 2, end)
            if boundary > start:
                end = boundary
        excerpt = normalized[start:end].strip()
        if excerpt:
            chunks.append(
                Chunk(
                    chunk_id=f"{document_id}:{section}:{index}",
                    article_id=document_id,
                    section=section,
                    text=excerpt,
                    metadata=metadata or {},
                )
            )
            index += 1
        if end >= len(normalized):
            break
        start = max(end - overlap_chars, start + 1)
        while start < len(normalized) and normalized[start].isspace():
            start += 1
    return chunks
