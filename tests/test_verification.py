"""Offline contracts for the independent output verifier."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from autoresearch.cache.disk import DiskCache
from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.http.client import HttpClient, HttpResponse, Transport
from autoresearch.identifiers import CrossrefLookup, PubMedLookup
from autoresearch.models import Article, Chunk
from autoresearch.synthesis import single_claim
from autoresearch.verification import verify_outputs


def _article() -> Article:
    return Article(
        id="pmid:123",
        pmid="123",
        doi="10.1000/example.1",
        title="Example cardiac study",
        abstract="The study enrolled 120 adults.",
        source="pubmed",
        fetched_at=datetime.now(UTC),
    )


def _chunk() -> Chunk:
    return Chunk(
        chunk_id="pmid:123:abstract:1",
        article_id="pmid:123",
        section="abstract",
        text="The study enrolled 120 adults.",
    )


def test_correct_output_has_no_integrity_issues() -> None:
    article, chunk = _article(), _chunk()
    result = verify_outputs(
        articles=[article],
        chunks=[chunk],
        synthesis=single_claim(
            "Population", "The study enrolled 120 adults.", chunk.chunk_id, chunk.text
        ),
        doi_lookup=lambda value: value == article.doi,
        pmid_lookup=lambda value: value == article.pmid,
    )
    assert result.valid
    assert result.checked_claims == 1
    assert result.semantic_review_required


def test_identifier_lookup_rejects_unknown_doi_and_pmid() -> None:
    article, chunk = _article(), _chunk()
    result = verify_outputs(
        articles=[article],
        chunks=[chunk],
        synthesis=single_claim("Population", "Supported", chunk.chunk_id, chunk.text),
        doi_lookup=lambda _: False,
        pmid_lookup=lambda _: False,
    )
    assert not result.valid
    assert {issue.code for issue in result.issues} == {"invalid_doi", "invalid_pmid"}


def test_twenty_corrupted_outputs_are_detected() -> None:
    article, chunk = _article(), _chunk()
    detected = 0
    for index in range(20):
        result = verify_outputs(
            articles=[article],
            chunks=[chunk],
            synthesis=single_claim(
                f"Theme {index}",
                "Unsupported claim",
                "missing-chunk",
                "Made up quotation",
            ),
        )
        detected += not result.valid
    assert detected / 20 >= 0.95


def test_extraction_card_for_unknown_article_is_rejected() -> None:
    article, chunk = _article(), _chunk()
    from autoresearch.models import ExtractionCard

    card = ExtractionCard(article_id="pmid:missing", status="partial")
    result = verify_outputs(
        articles=[article],
        chunks=[chunk],
        synthesis=single_claim("Population", "Supported", chunk.chunk_id, chunk.text),
        extraction_cards=[card],
    )
    assert not result.valid
    assert any(issue.code == "unknown_article" for issue in result.issues)


class _ResponseTransport:
    def __init__(self, body: bytes) -> None:
        self.body = body
        self.url = ""

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        self.url = url
        return HttpResponse(200, {}, self.body)


def _http(tmp_path: Path, transport: Transport) -> HttpClient:
    return HttpClient(
        user_agent="AutoResearch-tests/0.1",
        timeout_seconds=1,
        requests_per_second=100_000,
        retry_attempts=0,
        cache=DiskCache(tmp_path, "identifier-lookup"),
        transport=transport,
    )


def test_crossref_lookup_calls_documented_doi_work_route(tmp_path: Path) -> None:
    transport = _ResponseTransport(
        b'{"message":{"DOI":"10.1000/example.1"}}'
    )
    lookup = CrossrefLookup(_http(tmp_path, transport))
    assert lookup("10.1000/example.1")
    assert transport.url.endswith("/works/10.1000%2Fexample.1")


def test_pubmed_lookup_reuses_efetch_connector(tmp_path: Path) -> None:
    body = (
        b"<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID><Article>"
        b"<ArticleTitle>Example cardiac study</ArticleTitle></Article></MedlineCitation>"
        b"</PubmedArticle></PubmedArticleSet>"
    )
    connector = PubMedConnector(
        _http(tmp_path, _ResponseTransport(body)), email="dev@example.org"
    )
    assert PubMedLookup(connector)("123")
