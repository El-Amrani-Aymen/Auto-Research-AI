"""Deterministic article deduplication, filtering, ranking, and corpus export."""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Protocol

from pydantic import Field

from autoresearch.models import Article, ContractModel

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_SOURCE_PREFERENCE = {"pubmed": 0, "europepmc": 1, "openalex": 2}


class SimilarityEncoder(Protocol):
    """Produce a deterministic similarity in the inclusive range [0, 1]."""

    def similarity(self, query: str, text: str) -> float: ...


class HashedNgramEncoder:
    """A dependency-free sparse text embedding using stable hashed word n-grams."""

    dimensions: int = 4096

    def similarity(self, query: str, text: str) -> float:
        left = _vector(query, self.dimensions)
        right = _vector(text, self.dimensions)
        if not left or not right:
            return 0.0
        dot = sum(value * right.get(index, 0.0) for index, value in left.items())
        norm_left = math.sqrt(sum(value * value for value in left.values()))
        norm_right = math.sqrt(sum(value * value for value in right.values()))
        return min(1.0, max(0.0, dot / (norm_left * norm_right)))


@dataclass(frozen=True)
class CleaningFilters:
    year_from: int | None = None
    year_to: int | None = None
    languages: frozenset[str] | None = None
    study_types: frozenset[str] | None = None

    def __post_init__(self) -> None:
        if self.year_from is not None and not 1800 <= self.year_from <= 2100:
            raise ValueError("year_from must be between 1800 and 2100")
        if self.year_to is not None and not 1800 <= self.year_to <= 2100:
            raise ValueError("year_to must be between 1800 and 2100")
        if self.year_from and self.year_to and self.year_from > self.year_to:
            raise ValueError("year_from must not be later than year_to")
        if self.languages is not None and not self.languages:
            raise ValueError("languages must not be an empty set")
        if self.study_types is not None and not self.study_types:
            raise ValueError("study_types must not be an empty set")


@dataclass(frozen=True)
class CleaningConfig:
    title_similarity_threshold: float = 0.96
    minimum_title_tokens: int = 6
    embedding_weight: float = 0.70
    title_rule_weight: float = 0.20
    metadata_rule_weight: float = 0.10

    def __post_init__(self) -> None:
        if not 0.0 < self.title_similarity_threshold <= 1.0:
            raise ValueError("title_similarity_threshold must be in (0, 1]")
        if self.minimum_title_tokens < 1:
            raise ValueError("minimum_title_tokens must be positive")
        weights = (self.embedding_weight, self.title_rule_weight, self.metadata_rule_weight)
        if any(weight < 0 for weight in weights) or not math.isclose(sum(weights), 1.0):
            raise ValueError("ranking weights must be non-negative and sum to 1")


class RankedArticle(ContractModel):
    article: Article
    relevance_score: float = Field(ge=0.0, le=1.0)
    score_components: dict[str, float]


class CleanedCorpus(ContractModel):
    format_version: int = 1
    query: str = Field(min_length=1)
    input_count: int = Field(ge=0)
    deduplicated_count: int = Field(ge=0)
    filtered_count: int = Field(ge=0)
    articles: list[RankedArticle]


class ArticleCleaner:
    def __init__(
        self,
        *,
        config: CleaningConfig | None = None,
        encoder: SimilarityEncoder | None = None,
    ) -> None:
        self.config = config or CleaningConfig()
        self.encoder = encoder or HashedNgramEncoder()

    def clean_and_rank(
        self,
        articles: Iterable[Article],
        *,
        query: str,
        filters: CleaningFilters | None = None,
    ) -> CleanedCorpus:
        if not query.strip():
            raise ValueError("query must not be empty")
        source = list(articles)
        deduplicated = deduplicate_articles(
            source,
            title_threshold=self.config.title_similarity_threshold,
            minimum_title_tokens=self.config.minimum_title_tokens,
        )
        selected = [article for article in deduplicated if _matches_filters(article, filters)]
        ranked = [self._rank(article, query) for article in selected]
        ranked.sort(key=lambda item: (-item.relevance_score, item.article.id))
        return CleanedCorpus(
            query=query.strip(),
            input_count=len(source),
            deduplicated_count=len(deduplicated),
            filtered_count=len(selected),
            articles=ranked,
        )

    def _rank(self, article: Article, query: str) -> RankedArticle:
        content = " ".join(part for part in (article.title, article.abstract or "") if part)
        embedding = self.encoder.similarity(query, content)
        query_tokens = set(_tokens(query))
        title_tokens = set(_tokens(article.title))
        title_match = len(query_tokens & title_tokens) / len(query_tokens) if query_tokens else 0.0
        metadata = 1.0 if article.abstract else 0.5
        score = (
            self.config.embedding_weight * embedding
            + self.config.title_rule_weight * title_match
            + self.config.metadata_rule_weight * metadata
        )
        return RankedArticle(
            article=article,
            relevance_score=round(min(1.0, max(0.0, score)), 6),
            score_components={
                "embedding_similarity": round(embedding, 6),
                "title_term_coverage": round(title_match, 6),
                "abstract_metadata": metadata,
            },
        )


def deduplicate_articles(
    articles: Sequence[Article],
    *,
    title_threshold: float = 0.96,
    minimum_title_tokens: int = 6,
) -> list[Article]:
    """Merge duplicate records in DOI, PMID, then conservative title-similarity order."""
    if not 0.0 < title_threshold <= 1.0 or minimum_title_tokens < 1:
        raise ValueError("invalid title deduplication settings")
    count = len(articles)
    parents = list(range(count))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parents[max(root_left, root_right)] = min(root_left, root_right)

    # Strong identifiers take precedence and can bridge records across data sources.
    for identifier in (_normalized_doi, _normalized_pmid):
        buckets: dict[str, list[int]] = defaultdict(list)
        for index, article in enumerate(articles):
            value = identifier(article)
            if value:
                buckets[value].append(index)
        for matches in buckets.values():
            for index in matches[1:]:
                union(matches[0], index)

    clusters = _clusters(parents, articles)
    # Complete-link clustering avoids a chain of near-matches merging distinct studies.
    ordered = sorted(clusters, key=lambda group: _article_sort_key(_representative(group)))
    title_clusters: list[list[Article]] = []
    for cluster in ordered:
        destination = next(
            (
                candidate
                for candidate in title_clusters
                if _clusters_are_title_duplicates(
                    cluster,
                    candidate,
                    threshold=title_threshold,
                    minimum_tokens=minimum_title_tokens,
                )
            ),
            None,
        )
        if destination is None:
            title_clusters.append(cluster)
        else:
            destination.extend(cluster)
    merged = [_merge_cluster(cluster) for cluster in title_clusters]
    return sorted(merged, key=_article_sort_key)


def export_corpus_json(corpus: CleanedCorpus, path: Path) -> None:
    """Write a stable, UTF-8 JSON representation of a cleaned corpus."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(
        corpus.model_dump(mode="json"), ensure_ascii=False, indent=2, sort_keys=True
    )
    path.write_text(serialized + "\n", encoding="utf-8")


def _clusters(parents: list[int], articles: Sequence[Article]) -> list[list[Article]]:
    grouped: dict[int, list[Article]] = defaultdict(list)
    for index, article in enumerate(articles):
        root = index
        while parents[root] != root:
            root = parents[root]
        grouped[root].append(article)
    return list(grouped.values())


def _clusters_are_title_duplicates(
    left: Sequence[Article],
    right: Sequence[Article],
    *,
    threshold: float,
    minimum_tokens: int,
) -> bool:
    for first in left:
        first_title = _normalize_title(first.title)
        first_tokens = _tokens(first_title)
        for second in right:
            second_title = _normalize_title(second.title)
            second_tokens = _tokens(second_title)
            if len(first_tokens) < minimum_tokens or len(second_tokens) < minimum_tokens:
                return False
            if (
                first.year is not None
                and second.year is not None
                and abs(first.year - second.year) > 1
            ):
                return False
            if sorted(token for token in first_tokens if token.isdigit()) != sorted(
                token for token in second_tokens if token.isdigit()
            ):
                return False
            token_union = set(first_tokens) | set(second_tokens)
            token_overlap = len(set(first_tokens) & set(second_tokens)) / len(token_union)
            if token_overlap < 0.90:
                return False
            if SequenceMatcher(None, first_title, second_title).ratio() < threshold:
                return False
    return True


def _merge_cluster(cluster: Sequence[Article]) -> Article:
    ordered = sorted(cluster, key=_quality_sort_key)
    primary = ordered[0]
    return Article(
        id=primary.id,
        pmid=_normalized_pmid(primary) or _first_value(ordered, "pmid"),
        doi=_normalized_doi(primary) or _first_value(ordered, "doi"),
        title=primary.title,
        abstract=max(
            (article.abstract for article in ordered if article.abstract),
            key=lambda value: len(value or ""),
            default=None,
        ),
        authors=next((article.authors for article in ordered if article.authors), []),
        year=next((article.year for article in ordered if article.year is not None), None),
        journal=_first_value(ordered, "journal"),
        study_type=_first_value(ordered, "study_type"),
        language=_first_value(ordered, "language"),
        country=_first_value(ordered, "country"),
        source=primary.source,
        open_access_url=next(
            (article.open_access_url for article in ordered if article.open_access_url), None
        ),
        license=_first_value(ordered, "license"),
        fetched_at=max(article.fetched_at for article in ordered),
    )


def _first_value(articles: Sequence[Article], field_name: str) -> str | None:
    return next((value for article in articles if (value := getattr(article, field_name))), None)


def _quality_sort_key(article: Article) -> tuple[int, int, str, str]:
    completeness = sum(
        bool(value)
        for value in (
            article.doi,
            article.pmid,
            article.abstract,
            article.authors,
            article.year,
            article.journal,
            article.study_type,
            article.open_access_url,
            article.license,
        )
    )
    return (-completeness, _SOURCE_PREFERENCE[article.source], article.id, article.title)


def _representative(cluster: Sequence[Article]) -> Article:
    return min(cluster, key=_quality_sort_key)


def _article_sort_key(article: Article) -> tuple[str, str, str]:
    return (_normalized_doi(article) or "", _normalize_title(article.title), article.id)


def _normalized_doi(article: Article) -> str | None:
    value = (article.doi or "").strip().lower()
    value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", value)
    value = re.sub(r"^doi:\s*", "", value)
    return value.rstrip(". ") or None


def _normalized_pmid(article: Article) -> str | None:
    raw = (article.pmid or "").strip()
    match = re.fullmatch(r"(?:PMID:\s*)?(\d+)", raw, flags=re.IGNORECASE)
    if match:
        return match.group(1)
    url_match = re.search(r"/(\d+)/?$", raw)
    return url_match.group(1) if url_match else None


def _normalize_title(title: str) -> str:
    folded = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    return " ".join(_TOKEN_RE.findall(folded))


def _tokens(text: str) -> list[str]:
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return _TOKEN_RE.findall(folded)


def _matches_filters(article: Article, filters: CleaningFilters | None) -> bool:
    if filters is None:
        return True
    if filters.year_from is not None and (article.year is None or article.year < filters.year_from):
        return False
    if filters.year_to is not None and (article.year is None or article.year > filters.year_to):
        return False
    if filters.languages is not None:
        accepted = {_normalize_language(item) for item in filters.languages}
        if article.language is None or _normalize_language(article.language) not in accepted:
            return False
    if filters.study_types is not None:
        accepted_types = {_normalize_label(item) for item in filters.study_types}
        article_type = _normalize_label(article.study_type or "")
        if not article_type or not any(term in article_type for term in accepted_types):
            return False
    return True


def _normalize_language(language: str) -> str:
    language = language.strip().lower()
    return {"en": "eng", "fr": "fre", "de": "ger", "es": "spa"}.get(language, language)


def _normalize_label(value: str) -> str:
    return " ".join(_tokens(value))


def _vector(text: str, dimensions: int) -> dict[int, float]:
    tokens = _tokens(text)
    features = [(token, 1.0) for token in tokens]
    features.extend(
        (f"{left}_{right}", 0.5) for left, right in zip(tokens, tokens[1:], strict=False)
    )
    vector: dict[int, float] = defaultdict(float)
    for feature, weight in features:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        integer = int.from_bytes(digest, "big")
        vector[integer % dimensions] += weight if integer & (1 << 63) else -weight
    return dict(vector)
