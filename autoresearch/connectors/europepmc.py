"""Europe PMC REST connector for article search and normalized metadata."""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import UTC, datetime
from urllib.parse import quote, urlencode

from pydantic import HttpUrl, ValidationError

from autoresearch.connectors.base import ConnectorSearchResult
from autoresearch.http.client import HttpClient, HttpRequestError
from autoresearch.models import Article

EUROPE_PMC_BASE_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest"
_YEAR_RE = re.compile(r"\b(?:18|19|20|21)\d{2}\b")


class EuropePMCError(RuntimeError):
    """Europe PMC returned a response that could not be normalized."""


class EuropePMCConnector:
    def __init__(self, http: HttpClient) -> None:
        self.http = http

    def search(self, query: str, *, retmax: int = 20, retstart: int = 0) -> ConnectorSearchResult:
        if not query.strip():
            raise ValueError("query must not be empty")
        if not 1 <= retmax <= 1000 or retstart < 0:
            raise ValueError("retmax must be 1..1000 and retstart non-negative")
        offset = retstart % retmax
        page_size = min(retmax + offset, 1000)
        params = {
            "query": query,
            "format": "json",
            "resultType": "lite",
            "pageSize": page_size,
            "page": retstart // retmax + 1,
        }
        url = f"{EUROPE_PMC_BASE_URL}/search?{urlencode(params)}"
        payload = _request_json(self.http, url)
        if not isinstance(payload, dict) or not isinstance(payload.get("resultList"), dict):
            raise EuropePMCError("Europe PMC search response has no resultList")
        results = payload["resultList"].get("result", [])
        if not isinstance(results, list):
            raise EuropePMCError("Europe PMC search results are malformed")
        ids: list[str] = []
        for record in results:
            if isinstance(record, dict) and record.get("source") and record.get("id"):
                ids.append(f"{record['source']}:{record['id']}")
        count = payload.get("hitCount")
        if not isinstance(count, int) or count < 0:
            raise EuropePMCError("Europe PMC response has no valid hitCount")
        return ConnectorSearchResult(
            query=query,
            count=count,
            ids=ids[offset : offset + retmax],
            retstart=retstart,
            retmax=retmax,
        )

    def fetch(self, ids: Sequence[str]) -> list[Article]:
        articles: list[Article] = []
        fetched_at = datetime.now(UTC)
        for identifier in dict.fromkeys(ids):
            try:
                source, accession = identifier.split(":", 1)
            except ValueError as exc:
                raise ValueError("Europe PMC IDs must use SOURCE:accession format") from exc
            if not source or not accession:
                raise ValueError("Europe PMC IDs must use SOURCE:accession format")
            url = (
                f"{EUROPE_PMC_BASE_URL}/{quote(source, safe='')}/"
                f"{quote(accession, safe='')}?format=json"
            )
            payload = _request_json(self.http, url)
            if not isinstance(payload, dict):
                raise EuropePMCError("Europe PMC article response is malformed")
            articles.append(parse_europepmc_record(payload, fetched_at=fetched_at))
        return articles


def parse_europepmc_record(
    record: dict[str, object], *, fetched_at: datetime | None = None
) -> Article:
    title = _string(record.get("title"))
    source = _string(record.get("source"))
    accession = _string(record.get("id"))
    if not title or not source or not accession:
        raise EuropePMCError("Europe PMC record is missing source, id, or title")
    authors: list[str] = []
    author_list = record.get("authorList")
    if isinstance(author_list, dict) and isinstance(author_list.get("author"), list):
        authors = [
            name
            for item in author_list["author"]
            if isinstance(item, dict) and (name := _string(item.get("fullName")))
        ]
    journal_info = record.get("journalInfo")
    journal: str | None = None
    if isinstance(journal_info, dict) and isinstance(journal_info.get("journal"), dict):
        journal = _string(journal_info["journal"].get("title"))
    oa_url, license_name = _open_access_info(record)
    pmid = _string(record.get("pmid"))
    doi = _string(record.get("doi"))
    year = _year(record.get("pubYear") or record.get("firstPublicationDate"))
    try:
        return Article(
            id=f"EPMC:{source}:{accession}",
            pmid=pmid,
            doi=doi,
            title=title,
            abstract=_string(record.get("abstractText")),
            authors=authors,
            year=year,
            journal=journal,
            study_type=_string(record.get("pubType")),
            language=_string(record.get("language")),
            source="europepmc",
            open_access_url=oa_url,
            license=license_name,
            fetched_at=fetched_at or datetime.now(UTC),
        )
    except ValidationError as exc:
        raise EuropePMCError(f"Europe PMC record violates Article schema: {exc}") from exc


def _open_access_info(record: dict[str, object]) -> tuple[HttpUrl | None, str | None]:
    is_oa = str(record.get("isOpenAccess", "")).lower() == "y"
    full_text = record.get("fullTextUrlList")
    if isinstance(full_text, dict) and isinstance(full_text.get("fullTextUrl"), list):
        for item in full_text["fullTextUrl"]:
            if not isinstance(item, dict):
                continue
            url = _string(item.get("url"))
            availability = str(item.get("availability", "")).lower()
            if url and (is_oa or "open access" in availability):
                return HttpUrl(url), _string(record.get("license"))
    if is_oa and (pmcid := _string(record.get("pmcid"))):
        url = f"https://pmc.ncbi.nlm.nih.gov/articles/{quote(pmcid, safe='')}/"
        return HttpUrl(url), _string(record.get("license"))
    return None, _string(record.get("license"))


def _request_json(http: HttpClient, url: str) -> object:
    try:
        return http.request_json("GET", url, cache_get=True)
    except HttpRequestError as exc:
        raise EuropePMCError(f"Europe PMC request failed: {exc}") from exc


def _string(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _year(value: object) -> int | None:
    match = _YEAR_RE.search(str(value or ""))
    return int(match.group()) if match else None
