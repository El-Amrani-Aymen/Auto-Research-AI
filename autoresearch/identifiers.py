"""Online DOI and PMID existence lookups for final citation verification."""

from __future__ import annotations

from urllib.parse import quote

from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.http.client import HttpClient


class CrossrefLookup:
    """Resolve DOI records through Crossref's documented `/works/{doi}` route."""

    def __init__(self, http: HttpClient) -> None:
        self.http = http

    def __call__(self, doi: str) -> bool:
        normalized = doi.removeprefix("https://doi.org/").removeprefix("http://doi.org/")
        url = f"https://api.crossref.org/works/{quote(normalized, safe='')}"
        payload = self.http.request_json("GET", url, cache_get=True)
        if not isinstance(payload, dict):
            return False
        message = payload.get("message")
        return isinstance(message, dict) and str(message.get("DOI", "")).casefold() == (
            normalized.casefold()
        )


class PubMedLookup:
    """Check PMID existence through the configured PubMed EFetch connector."""

    def __init__(self, connector: PubMedConnector) -> None:
        self.connector = connector

    def __call__(self, pmid: str) -> bool:
        records = self.connector.fetch([pmid])
        return any(record.pmid == pmid for record in records)
