"""OpenAlex Works connector and abstract inverted-index decoder."""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import UTC, datetime
from urllib.parse import urlencode

from pydantic import HttpUrl, ValidationError

from autoresearch.connectors.base import ConnectorSearchResult
from autoresearch.http.client import HttpClient, HttpRequestError
from autoresearch.models import Article

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
_YEAR_RE = re.compile(r"\b(?:18|19|20|21)\d{2}\b")


class OpenAlexError(RuntimeError):
    """OpenAlex returned a response that could not be normalized."""


class OpenAlexConnector:
    def __init__(self, http: HttpClient, *, email: str | None = None) -> None:
        self.http = http
        self.email = email

    def search(self, query: str, *, retmax: int = 20, retstart: int = 0) -> ConnectorSearchResult:
        if not query.strip():
            raise ValueError("query must not be empty")
        if not 1 <= retmax <= 100 or retstart < 0:
            raise ValueError("retmax must be 1..100 and retstart non-negative")
        offset = retstart % retmax
        params: dict[str, str | int] = {
            "search.title_abstract_keywords": query,
            "per-page": min(retmax + offset, 100),
            "page": retstart // retmax + 1,
        }
        if self.email:
            params["mailto"] = self.email
        payload = _request_json(self.http, f"{OPENALEX_WORKS_URL}?{urlencode(params)}")
        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            raise OpenAlexError("OpenAlex response has no results list")
        ids = [
            item["id"]
            for item in payload["results"]
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        ]
        meta = payload.get("meta")
        count = meta.get("count") if isinstance(meta, dict) else None
        if not isinstance(count, int) or count < 0:
            raise OpenAlexError("OpenAlex response has no valid result count")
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
            openalex_id = identifier.rsplit("/", 1)[-1]
            if not re.fullmatch(r"W\d+", openalex_id):
                raise ValueError("OpenAlex IDs must identify a Work (W followed by digits)")
            params = {"mailto": self.email} if self.email else {}
            url = f"{OPENALEX_WORKS_URL}/{openalex_id}"
            if params:
                url += f"?{urlencode(params)}"
            payload = _request_json(self.http, url)
            if not isinstance(payload, dict):
                raise OpenAlexError("OpenAlex work response is malformed")
            articles.append(parse_openalex_work(payload, fetched_at=fetched_at))
        return articles


def parse_openalex_work(work: dict[str, object], *, fetched_at: datetime | None = None) -> Article:
    openalex_id = work.get("id")
    title = work.get("title") or work.get("display_name")
    if not isinstance(openalex_id, str) or not isinstance(title, str) or not title.strip():
        raise OpenAlexError("OpenAlex work is missing id or title")
    external_ids = work.get("ids")
    doi = None
    if isinstance(external_ids, dict) and isinstance(external_ids.get("doi"), str):
        doi = external_ids["doi"].removeprefix("https://doi.org/").removeprefix("http://doi.org/")
    pmid = None
    if isinstance(external_ids, dict) and isinstance(external_ids.get("pmid"), str):
        pmid = external_ids["pmid"].rsplit("/", 1)[-1]
    authors: list[str] = []
    authorships = work.get("authorships")
    if isinstance(authorships, list):
        for authorship in authorships:
            author = authorship.get("author") if isinstance(authorship, dict) else None
            name = author.get("display_name") if isinstance(author, dict) else None
            if isinstance(name, str) and name.strip():
                authors.append(name.strip())
    primary_location = work.get("primary_location")
    source = primary_location.get("source") if isinstance(primary_location, dict) else None
    journal = source.get("display_name") if isinstance(source, dict) else None
    best_oa = work.get("best_oa_location")
    oa_url: HttpUrl | None = None
    license_name: str | None = None
    if isinstance(best_oa, dict) and best_oa.get("is_oa") is True:
        raw_oa_url = _text(best_oa.get("pdf_url")) or _text(best_oa.get("landing_page_url"))
        oa_url = HttpUrl(raw_oa_url) if raw_oa_url else None
        license_name = _text(best_oa.get("license"))
    year_value = work.get("publication_year")
    year = year_value if isinstance(year_value, int) and 1800 <= year_value <= 2100 else None
    abstract = decode_abstract(work.get("abstract_inverted_index"))
    try:
        return Article(
            id=f"OPENALEX:{openalex_id.rsplit('/', 1)[-1]}",
            pmid=pmid,
            doi=doi,
            title=title.strip(),
            abstract=abstract,
            authors=authors,
            year=year,
            journal=journal if isinstance(journal, str) else None,
            source="openalex",
            open_access_url=oa_url,
            license=license_name,
            fetched_at=fetched_at or datetime.now(UTC),
        )
    except ValidationError as exc:
        raise OpenAlexError(f"OpenAlex work violates Article schema: {exc}") from exc


def decode_abstract(index: object) -> str | None:
    if not isinstance(index, dict):
        return None
    positions: dict[int, str] = {}
    for token, offsets in index.items():
        if not isinstance(token, str) or not isinstance(offsets, list):
            continue
        for offset in offsets:
            if isinstance(offset, int) and offset >= 0:
                positions[offset] = token
    if not positions:
        return None
    return " ".join(positions[position] for position in sorted(positions))


def _request_json(http: HttpClient, url: str) -> object:
    try:
        return http.request_json("GET", url, cache_get=True)
    except HttpRequestError as exc:
        raise OpenAlexError(f"OpenAlex request failed: {exc}") from exc


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None
