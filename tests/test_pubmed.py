"""Offline PubMed parsing and connector tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from autoresearch.cache.disk import DiskCache
from autoresearch.connectors.pubmed import (
    PubMedConnector,
    PubMedError,
    parse_esearch_xml,
    parse_pubmed_xml,
)
from autoresearch.http.client import HttpClient, HttpResponse, Transport

FIXTURES = Path(__file__).parent / "fixtures" / "pubmed"


class FixtureTransport:
    def __init__(self, responses: list[bytes]) -> None:
        self.responses = list(responses)
        self.requests: list[tuple[str, str, dict[str, str], bytes | None, float]] = []

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        self.requests.append((method, url, headers, body, timeout))
        return HttpResponse(200, {"content-type": "application/xml"}, self.responses.pop(0))


def make_connector(tmp_path: Path, transport: Transport) -> PubMedConnector:
    http = HttpClient(
        user_agent="AutoResearch-test/0.1",
        contact_email="developer@example.org",
        timeout_seconds=1,
        requests_per_second=100_000,
        retry_attempts=0,
        cache=DiskCache(tmp_path, "pubmed-http"),
        transport=transport,
    )
    return PubMedConnector(http, email="developer@example.org", tool="AutoResearchTest")


def test_esearch_fixture_parses_count_pmids_and_query_translation() -> None:
    result = parse_esearch_xml(
        (FIXTURES / "esearch_sample.xml").read_bytes(),
        "heart failure[Title/Abstract]",
        retmax=2,
    )
    assert result.count == 2
    assert result.ids == ["12345678", "87654321"]
    assert result.query_translation == "heart failure[Title/Abstract]"


def test_efetch_fixture_normalizes_article_and_handles_missing_optional_fields() -> None:
    fetched_at = datetime(2026, 11, 10, tzinfo=UTC)
    articles = parse_pubmed_xml(
        (FIXTURES / "efetch_sample.xml").read_bytes(), fetched_at=fetched_at
    )
    assert len(articles) == 1
    article = articles[0]
    assert article.id == "PMID:12345678"
    assert article.pmid == "12345678"
    assert article.title == "Cardiac outcomes in adults"
    assert article.abstract == "BACKGROUND: A sample background.\nMETHODS: A sample method."
    assert article.authors == ["Jamie Example", "Cardiology Study Group"]
    assert article.year == 2022
    assert article.doi == "10.1000/example.1"
    assert article.study_type == "Randomized Controlled Trial"
    assert article.language == "eng"
    assert article.country == "United States"
    assert article.open_access_url is None
    assert article.fetched_at == fetched_at


def test_connector_uses_encoded_esearch_then_efetch_and_contact_parameters(tmp_path: Path) -> None:
    transport = FixtureTransport(
        [
            (FIXTURES / "esearch_sample.xml").read_bytes(),
            (FIXTURES / "efetch_sample.xml").read_bytes(),
        ]
    )
    connector = make_connector(tmp_path, transport)
    result = connector.search(
        "heart failure[Title/Abstract]",
        retmax=1,
        mindate="2015/01/01",
        maxdate="2026/11/10",
    )
    articles = connector.fetch(result.ids[:1])
    assert result.ids[0] == "12345678"
    assert articles[0].pmid == "12345678"
    search_method, search_url, search_headers, _, _ = transport.requests[0]
    fetch_method, fetch_url, _, _, _ = transport.requests[1]
    assert search_method == "GET"
    assert "tool=AutoResearchTest" in search_url
    assert "email=developer%40example.org" in search_url
    assert "term=heart+failure%5BTitle%2FAbstract%5D" in search_url
    assert "datetype=pdat" in search_url
    assert "mindate=2015%2F01%2F01" in search_url
    assert search_headers["User-Agent"] == "AutoResearch-test/0.1"
    assert "db=pubmed" in fetch_url and "id=12345678" in fetch_url
    assert fetch_method == "GET"


def test_search_all_pages_and_fetch_batches_over_two_hundred_ids(tmp_path: Path) -> None:
    second_page = b"""<eSearchResult><Count>3</Count><IdList><Id>3</Id></IdList></eSearchResult>"""
    first_page = (
        b"<eSearchResult><Count>3</Count><IdList><Id>1</Id><Id>2</Id></IdList></eSearchResult>"
    )
    transport = FixtureTransport(
        [
            first_page,
            second_page,
            (FIXTURES / "efetch_sample.xml").read_bytes(),
        ]
    )
    connector = make_connector(tmp_path, transport)
    assert connector.search_all("heart failure", max_records=3, page_size=2) == [
        "1",
        "2",
        "3",
    ]
    many_ids = [str(10_000_000 + index) for index in range(201)]
    connector.fetch(many_ids)
    method, url, headers, body, _ = transport.requests[-1]
    assert method == "POST"
    assert url.endswith("efetch.fcgi")
    assert headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert body is not None and b"id=" in body


def test_connector_rejects_invalid_queries_dates_and_pmid_values(tmp_path: Path) -> None:
    connector = make_connector(tmp_path, FixtureTransport([]))
    with pytest.raises(ValueError, match="query"):
        connector.search("  ")
    with pytest.raises(ValueError, match="together"):
        connector.search("heart failure", mindate="2015/01/01")
    with pytest.raises(ValueError, match="numeric"):
        connector.fetch(["PMID:123"])
    with pytest.raises(ValueError, match="email"):
        PubMedConnector(connector.http, email="not-an-email")


def test_xml_parser_rejects_malformed_or_incomplete_records() -> None:
    with pytest.raises(PubMedError, match="invalid ESearch XML"):
        parse_esearch_xml(b"<eSearchResult>", "example", retmax=10)
    incomplete_record = (
        b"<PubmedArticleSet><PubmedArticle><MedlineCitation>"
        b"<PMID>1</PMID></MedlineCitation></PubmedArticle></PubmedArticleSet>"
    )
    with pytest.raises(PubMedError, match="missing its PMID or title"):
        parse_pubmed_xml(incomplete_record)


def test_ten_captured_live_pubmed_queries_have_valid_search_and_article_fixtures() -> None:
    manifest_path = FIXTURES / "queries.json"
    if not manifest_path.exists():
        pytest.skip("live PubMed fixtures have not been captured yet")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(manifest) == 10
    for case in manifest:
        search_result = parse_esearch_xml(
            (FIXTURES / case["esearch_fixture"]).read_bytes(),
            case["query"],
            retmax=1,
        )
        articles = parse_pubmed_xml((FIXTURES / case["efetch_fixture"]).read_bytes())
        assert search_result.count == case["count"]
        assert case["pmid"] in search_result.ids
        assert len(articles) == 1
        assert articles[0].pmid == case["pmid"]
        assert articles[0].source == "pubmed"
