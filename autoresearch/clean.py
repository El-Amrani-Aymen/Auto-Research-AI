"""CLI for filtering, deduplicating, ranking, and exporting article JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from autoresearch.cleaning import ArticleCleaner, CleaningFilters, export_corpus_json
from autoresearch.models import Article


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Clean and rank collected literature records")
    parser.add_argument(
        "--input", type=Path, required=True, help="JSON article list or search output"
    )
    parser.add_argument("--query", required=True, help="Research query used for relevance ranking")
    parser.add_argument("--output", type=Path, default=Path("data/corpus.json"))
    parser.add_argument("--year-from", type=int)
    parser.add_argument("--year-to", type=int)
    parser.add_argument("--language", action="append", dest="languages")
    parser.add_argument("--study-type", action="append", dest="study_types")
    try:
        arguments = parser.parse_args(argv)
        raw = json.loads(arguments.input.read_text(encoding="utf-8"))
        records = raw.get("articles") if isinstance(raw, dict) else raw
        if not isinstance(records, list):
            raise ValueError("input must contain a JSON list of articles")
        articles = [Article.model_validate(record) for record in records]
        filters = CleaningFilters(
            year_from=arguments.year_from,
            year_to=arguments.year_to,
            languages=frozenset(arguments.languages) if arguments.languages else None,
            study_types=frozenset(arguments.study_types) if arguments.study_types else None,
        )
        corpus = ArticleCleaner().clean_and_rank(articles, query=arguments.query, filters=filters)
        export_corpus_json(corpus, arguments.output)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        print(f"Corpus cleaning failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"Exported {corpus.filtered_count} articles "
        f"({corpus.input_count} input, {corpus.deduplicated_count} after deduplication) "
        f"to {arguments.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
