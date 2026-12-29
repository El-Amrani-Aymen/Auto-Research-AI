"""Persistent retrieval over evidence-addressable source chunks."""

from autoresearch.rag.embeddings import EmbeddingError, HashingEmbedder, TextEmbedder
from autoresearch.rag.index import ChromaChunkIndex, RetrievalResult

__all__ = [
    "ChromaChunkIndex",
    "EmbeddingError",
    "HashingEmbedder",
    "RetrievalResult",
    "TextEmbedder",
]
