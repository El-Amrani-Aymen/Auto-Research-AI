"""Command-line entry point for a PubMed search and metadata fetch."""

from __future__ import annotations

import argparse
import json
import sys

from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.http.factory import create_http_client
from autoresearch.settings import Settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Search PubMed and print normalized article metadata"
    )
    parser.add_argument("--source", choices=["pubmed"], required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--retmax", type=int, default=20)
    arguments = parser.parse_args(argv)
    settings = Settings()
    if settings.ncbi_email is None:
        parser.error("set NCBI_EMAIL in .env to identify the developer contact to NCBI")
    connector = PubMedConnector(
        create_http_client(settings),
        email=settings.ncbi_email,
        tool=settings.ncbi_tool,
        api_key=settings.ncbi_api_key,
    )
    try:
        result = connector.search(
            arguments.query,
            retmax=min(arguments.retmax, settings.max_articles),
        )
        articles = connector.fetch(result.ids)
    except (ValueError, RuntimeError) as exc:
        print(f"PubMed search failed: {exc}", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "query": result.query,
                "count": result.count,
                "query_translation": result.query_translation,
                "articles": [article.model_dump(mode="json") for article in articles],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
