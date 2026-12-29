"""Replaceable text embedding interface and deterministic offline baseline."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Protocol

from autoresearch.cache.disk import DiskCache

_TOKEN = re.compile(r"[^\w]+", re.UNICODE)


class EmbeddingError(ValueError):
    """An embedding is empty, malformed, or inconsistent with its model."""


class TextEmbedder(Protocol):
    @property
    def model_name(self) -> str: ...

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class HashingEmbedder:
    """Offline lexical hashing baseline; replace with a biomedical encoder later."""

    def __init__(self, dimensions: int = 384) -> None:
        if dimensions < 32:
            raise ValueError("embedding dimensions must be at least 32")
        self.dimensions = dimensions

    @property
    def model_name(self) -> str:
        return f"hashing-unigram-bigram-v1-{self.dimensions}d"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        tokens = [token.casefold() for token in _TOKEN.split(text) if token]
        if not tokens:
            raise EmbeddingError("cannot embed text without alphanumeric tokens")
        features = list(tokens)
        features.extend(
            f"{left}_{right}" for left, right in zip(tokens, tokens[1:], strict=False)
        )
        vector = [0.0] * self.dimensions
        for feature in features:
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            raise EmbeddingError("embedding unexpectedly has zero magnitude")
        return [value / norm for value in vector]


class CachedEmbedder:
    """Cache exact embeddings by text and encoder identity."""

    def __init__(self, embedder: TextEmbedder, cache: DiskCache) -> None:
        self.embedder = embedder
        self.cache = cache

    @property
    def model_name(self) -> str:
        return self.embedder.model_name

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float] | None] = []
        missing: list[str] = []
        missing_positions: list[int] = []
        for index, text in enumerate(texts):
            if not text.strip():
                raise EmbeddingError("cannot embed empty text")
            key = self.cache.key({"model": self.model_name, "text": text})
            stored = self.cache.get_json(key)
            if isinstance(stored, list) and all(
                isinstance(value, int | float) for value in stored
            ):
                vectors.append([float(value) for value in stored])
            else:
                vectors.append(None)
                missing.append(text)
                missing_positions.append(index)
        if missing:
            encoded = self.embedder.embed(missing)
            if len(encoded) != len(missing):
                raise EmbeddingError("encoder returned a different number of vectors than inputs")
            for position, text, vector in zip(missing_positions, missing, encoded, strict=True):
                self._validate_vector(vector)
                vectors[position] = vector
                self.cache.set_json(
                    self.cache.key({"model": self.model_name, "text": text}), vector
                )
        result = [vector for vector in vectors if vector is not None]
        if len(result) != len(texts):
            raise EmbeddingError("not all texts received an embedding")
        dimensions = {len(vector) for vector in result}
        if len(dimensions) > 1:
            raise EmbeddingError("encoder returned inconsistent embedding dimensions")
        return result

    @staticmethod
    def _validate_vector(vector: list[float]) -> None:
        if not vector or any(not math.isfinite(value) for value in vector):
            raise EmbeddingError("encoder returned an empty or non-finite vector")
