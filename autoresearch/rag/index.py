"""Chroma-backed persistent chunk index and filtered retrieval API."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

import chromadb
from pydantic import BaseModel, ConfigDict, Field

from autoresearch.cache.disk import DiskCache
from autoresearch.models import Chunk
from autoresearch.rag.embeddings import CachedEmbedder, TextEmbedder


class RetrievalResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk: Chunk
    score: float = Field(ge=0, le=1)


class ChromaChunkIndex:
    """Index and retrieve chunks; repeated indexing updates rather than duplicates."""

    def __init__(
        self,
        path: Path,
        embedder: TextEmbedder,
        cache: DiskCache,
        *,
        collection_name: str = "autoresearch_chunks",
    ) -> None:
        self.path = path
        self.embedder = CachedEmbedder(embedder, cache)
        self._client = chromadb.PersistentClient(path=str(path))
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine", "embedding_model": embedder.model_name},
        )

    def index(self, chunks: Sequence[Chunk]) -> int:
        if not chunks:
            return 0
        identifiers = [chunk.chunk_id for chunk in chunks]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("chunk_id values must be unique in an indexing batch")
        embeddings = self.embedder.embed([chunk.text for chunk in chunks])
        self._collection.upsert(
            ids=identifiers,
            embeddings=cast(Any, embeddings),
            documents=[chunk.text for chunk in chunks],
            metadatas=[
                {
                    "article_id": chunk.article_id,
                    "section": chunk.section,
                    **chunk.metadata,
                }
                for chunk in chunks
            ],
        )
        return len(chunks)

    def count(self) -> int:
        return int(self._collection.count())

    def retrieve(
        self,
        query: str,
        *,
        k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[RetrievalResult]:
        if not query.strip():
            raise ValueError("query must not be empty")
        if k < 1:
            raise ValueError("k must be positive")
        count = self.count()
        if count == 0:
            return []
        vector = self.embedder.embed([query])[0]
        result = self._collection.query(
            query_embeddings=cast(Any, [vector]),
            n_results=min(k, count),
            where=filters,
            include=["documents", "metadatas", "distances"],
        )
        ids_group = result.get("ids")
        documents_group = result.get("documents")
        metadatas_group = result.get("metadatas")
        distances_group = result.get("distances")
        if not ids_group or not documents_group or not metadatas_group or not distances_group:
            return []
        ids = ids_group[0]
        documents = documents_group[0]
        metadatas = metadatas_group[0]
        distances = distances_group[0]
        matches: list[RetrievalResult] = []
        for chunk_id, document, metadata, distance in zip(
            ids, documents, metadatas, distances, strict=True
        ):
            if document is None or metadata is None or distance is None:
                continue
            clean_metadata = {
                key: value
                for key, value in metadata.items()
                if isinstance(value, str | int | float | bool)
            }
            article_id = clean_metadata.pop("article_id", None)
            section = clean_metadata.pop("section", None)
            if not isinstance(article_id, str) or not isinstance(section, str):
                continue
            chunk = Chunk(
                chunk_id=chunk_id,
                article_id=article_id,
                section=section,
                text=document,
                metadata=clean_metadata,
            )
            matches.append(
                RetrievalResult(
                    chunk=chunk,
                    score=max(0.0, min(1.0, 1.0 - float(distance))),
                )
            )
        return matches
