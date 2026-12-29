"""Shared search/fetch contract checks for all literature connectors."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autoresearch.cache.disk import DiskCache
from autoresearch.connectors.base import Connector
from autoresearch.connectors.europepmc import EuropePMCConnector
from autoresearch.connectors.openalex import OpenAlexConnector
from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.http.client import HttpClient, HttpResponse, Transport


class JsonTransport:
    def __init__(self, responses: list[object]) -> None:
        self.responses = list(responses)
        self.urls: list[str] = []

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        self.urls.append(url)
        payload = self.responses.pop(0)
        if isinstance(payload, bytes):
            content = payload
        else:
            content = json.dumps(payload).encode()
        return HttpResponse(200, {"content-type": "application/json"}, content)


def make_http(tmp_path: Path, transport: Transport) -> HttpClient:
    return HttpClient(
        user_agent="AutoResearch-tests/0.1",
        timeout_seconds=1,
        requests_per_second=100_000,
        retry_attempts=0,
        cache=DiskCache(tmp_path, "connector-contract"),
        transport=transport,
    )


def europepmc_transport() -> JsonTransport:
    return JsonTransport(
        [
            {"hitCount": 1, "resultList": {"result": [{"source": "MED", "id": "123"}]}},
            {
                "source": "MED",
                "id": "123",
                "pmid": "123",
                "doi": "10.1000/example",
                "title": "Heart failure outcomes",
                "abstractText": "A study abstract.",
                "pubYear": "2024",
                "isOpenAccess": "Y",
                "pmcid": "PMC123",
                "license": "CC BY",
                "authorList": {"author": [{"fullName": "A. Author"}]},
                "journalInfo": {"journal": {"title": "Heart Journal"}},
            },
        ]
    )


def openalex_transport() -> JsonTransport:
    return JsonTransport(
        [
            {
                "meta": {"count": 1},
                "results": [{"id": "https://openalex.org/W123"}],
            },
            {
                "id": "https://openalex.org/W123",
                "ids": {
                    "doi": "https://doi.org/10.1000/example",
                    "pmid": "https://pubmed.ncbi.nlm.nih.gov/123",
                },
                "title": "Heart failure outcomes",
                "abstract_inverted_index": {"A": [0], "study": [1], "abstract.": [2]},
                "publication_year": 2024,
                "authorships": [{"author": {"display_name": "A. Author"}}],
                "primary_location": {"source": {"display_name": "Heart Journal"}},
                "best_oa_location": {
                    "is_oa": True,
                    "pdf_url": "https://example.org/article.pdf",
                    "license": "cc-by",
                },
            },
        ]
    )


@pytest.mark.parametrize("connector_name", ["pubmed", "europepmc", "openalex"])
def test_all_connectors_obey_search_fetch_contract(connector_name: str, tmp_path: Path) -> None:
    connector: Connector
    if connector_name == "pubmed":
        transport = JsonTransport(
            [
                b"<eSearchResult><Count>1</Count><IdList><Id>123</Id></IdList></eSearchResult>",
                (
                    b"<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID><Article>"
                    b"<ArticleTitle>Heart failure outcomes</ArticleTitle><AuthorList><Author>"
                    b"<LastName>Author</LastName></Author></AuthorList></Article></MedlineCitation>"
                    b"</PubmedArticle></PubmedArticleSet>"
                ),
            ]
        )
        connector = PubMedConnector(
            make_http(tmp_path, transport), email="dev@example.org", tool="AutoResearch"
        )
    elif connector_name == "europepmc":
        transport = europepmc_transport()
        connector = EuropePMCConnector(make_http(tmp_path, transport))
    else:
        transport = openalex_transport()
        connector = OpenAlexConnector(make_http(tmp_path, transport))

    result = connector.search("heart failure", retmax=5)
    articles = connector.fetch(result.ids)
    assert result.count == 1
    assert len(result.ids) == 1
    assert len(articles) == 1
    assert articles[0].source == connector_name
    assert articles[0].title == "Heart failure outcomes"
    assert articles[0].fetched_at.tzinfo is not None
    assert articles[0].model_dump(mode="json")
    if connector_name == "europepmc":
        assert str(articles[0].open_access_url) == "https://pmc.ncbi.nlm.nih.gov/articles/PMC123/"
        assert articles[0].license == "CC BY"
    if connector_name == "openalex":
        assert articles[0].abstract == "A study abstract."
        assert articles[0].license == "cc-by"
        assert "search.title_abstract_keywords=" in transport.urls[0]
    assert len(transport.urls) == 2


def test_openalex_abstract_decoder_handles_sparse_and_invalid_positions() -> None:
    from autoresearch.connectors.openalex import decode_abstract

    assert decode_abstract({"word": [1], "first": [0], "ignored": [-1]}) == "first word"
    assert decode_abstract(None) is None


def test_europepmc_rejects_malformed_connector_ids(tmp_path: Path) -> None:
    connector = EuropePMCConnector(make_http(tmp_path, JsonTransport([])))
    with pytest.raises(ValueError, match="SOURCE:accession"):
        connector.fetch(["123"])
