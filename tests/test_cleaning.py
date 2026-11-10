"""Known duplicate benchmark and deterministic cleaning pipeline tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from autoresearch.cleaning import (
    ArticleCleaner,
    CleaningFilters,
    deduplicate_articles,
    export_corpus_json,
)
from autoresearch.models import Article

FIXTURE = Path(__file__).parent / "fixtures" / "cleaning" / "known_duplicates.json"


def load_known_articles() -> list[Article]:
    records = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return [Article.model_validate(record) for record in records]


def test_known_duplicate_benchmark_removes_duplicates_without_merging_distinct_studies() -> None:
    articles = load_known_articles()
    cleaned = deduplicate_articles(articles)

    assert len(articles) == 8
    assert len(cleaned) == 5
    assert len({article.id for article in cleaned}) == 5
    assert sum(article.doi == "10.1000/doi-duplicate" for article in cleaned) == 1
    assert sum(article.pmid == "22222222" for article in cleaned) == 1
    assert (
        sum(article.title.startswith("Sacubitril valsartan and mortality") for article in cleaned)
        == 1
    )
    assert {article.title for article in cleaned if "reduces hospitalization" in article.title} == {
        "Dapagliflozin reduces hospitalization among patients with chronic heart failure",
        "Empagliflozin reduces hospitalization among patients with chronic heart failure",
    }


def test_filters_and_relevance_ranking_are_deterministic(tmp_path: Path) -> None:
    articles = load_known_articles()
    cleaner = ArticleCleaner()
    filters = CleaningFilters(
        year_from=2020,
        year_to=2025,
        languages=frozenset({"en"}),
        study_types=frozenset({"randomized controlled trial"}),
    )
    first = cleaner.clean_and_rank(
        articles, query="sacubitril valsartan chronic heart failure", filters=filters
    )
    second = cleaner.clean_and_rank(
        list(reversed(articles)),
        query="sacubitril valsartan chronic heart failure",
        filters=filters,
    )

    assert first.input_count == 8
    assert first.deduplicated_count == 5
    assert first.filtered_count == len(first.articles) == 4
    assert all(article.article.language in {"en", "eng"} for article in first.articles)
    assert all(
        "Randomized Controlled Trial" in (article.article.study_type or "")
        for article in first.articles
    )
    assert first.articles[0].article.year == 2022
    assert first.articles[0].article.doi == "10.1000/doi-duplicate"
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    export_corpus_json(first, tmp_path / "one" / "corpus.json")
    export_corpus_json(second, tmp_path / "two" / "corpus.json")
    assert (tmp_path / "one" / "corpus.json").read_bytes() == (
        tmp_path / "two" / "corpus.json"
    ).read_bytes()


def test_cleaner_rejects_blank_queries_and_invalid_filter_ranges() -> None:
    import pytest

    with pytest.raises(ValueError, match="query"):
        ArticleCleaner().clean_and_rank([], query=" ")
    with pytest.raises(ValueError, match="year_from"):
        CleaningFilters(year_from=2025, year_to=2020)


def test_clean_cli_exports_a_corpus(tmp_path: Path) -> None:
    from autoresearch.clean import main

    output_path = tmp_path / "corpus.json"
    result = main(
        [
            "--input",
            str(FIXTURE),
            "--query",
            "heart failure",
            "--output",
            str(output_path),
        ]
    )
    exported = json.loads(output_path.read_text(encoding="utf-8"))

    assert result == 0
    assert exported["input_count"] == 8
    assert exported["deduplicated_count"] == 5


def _article(
    identifier: str,
    title: str,
    *,
    source: str = "pubmed",
    doi: str | None = None,
    pmid: str | None = None,
    year: int | None = 2022,
    abstract: str | None = "A study abstract about chronic heart failure.",
    language: str | None = "eng",
    study_type: str | None = "Randomized Controlled Trial",
) -> Article:
    return Article(
        id=identifier,
        doi=doi,
        pmid=pmid,
        title=title,
        abstract=abstract,
        year=year,
        language=language,
        study_type=study_type,
        source=source,  # type: ignore[arg-type]
        fetched_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
