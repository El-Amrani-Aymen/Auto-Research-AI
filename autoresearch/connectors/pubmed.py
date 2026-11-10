"""PubMed E-utilities connector (ESearch and EFetch)."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from datetime import UTC, datetime
from urllib.parse import urlencode

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from autoresearch.http.client import HttpClient, HttpRequestError
from autoresearch.models import Article

EUTILS_BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
_YEAR_PATTERN = re.compile(r"\b(?:18|19|20|21)\d{2}\b")


class PubMedError(RuntimeError):
    """PubMed returned a response that could not be used safely."""


class PubMedSearchResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str
    count: int = Field(ge=0)
    ids: list[str]
    retstart: int = Field(ge=0)
    retmax: int = Field(ge=0)
    query_translation: str | None = None


class PubMedConnector:
    """Search PubMed and normalize EFetch XML into the shared Article contract."""

    def __init__(
        self,
        http: HttpClient,
        *,
        email: str,
        tool: str = "AutoResearch",
        api_key: SecretStr | None = None,
    ) -> None:
        if not email.strip() or "@" not in email:
            raise ValueError("a valid NCBI developer contact email is required")
        if not tool.strip() or any(character.isspace() for character in tool):
            raise ValueError("NCBI tool must be non-empty and contain no spaces")
        self.http = http
        self.email = email
        self.tool = tool
        self.api_key = api_key

    def search(
        self,
        query: str,
        *,
        retmax: int = 20,
        retstart: int = 0,
        mindate: str | None = None,
        maxdate: str | None = None,
        datetype: str = "pdat",
        sort: str = "relevance",
    ) -> PubMedSearchResult:
        if not query.strip():
            raise ValueError("query must not be empty")
        if not 1 <= retmax <= 10_000:
            raise ValueError("retmax must be between 1 and 10000")
        if retstart < 0:
            raise ValueError("retstart must be non-negative")
        if (mindate is None) != (maxdate is None):
            raise ValueError("mindate and maxdate must be provided together")
        params: dict[str, str | int] = {
            "db": "pubmed",
            "term": query,
            "retmode": "xml",
            "retmax": retmax,
            "retstart": retstart,
            "sort": sort,
        }
        if mindate is not None and maxdate is not None:
            params.update({"datetype": datetype, "mindate": mindate, "maxdate": maxdate})
        root = self._request_xml("esearch.fcgi", params)
        result = _find_esearch_result(root)
        if result is None:
            raise PubMedError("ESearch response has no eSearchResult element")
        count_text = result.findtext("Count")
        if count_text is None or not count_text.isdigit():
            raise PubMedError("ESearch response has no valid result count")
        ids = [node.text.strip() for node in result.findall("./IdList/Id") if node.text]
        if any(not pmid.isdigit() for pmid in ids):
            raise PubMedError("ESearch returned a non-numeric PMID")
        return PubMedSearchResult(
            query=query,
            count=int(count_text),
            ids=ids,
            retstart=retstart,
            retmax=retmax,
            query_translation=result.findtext("QueryTranslation"),
        )

    def search_all(
        self,
        query: str,
        *,
        max_records: int = 1000,
        page_size: int = 200,
    ) -> list[str]:
        if not 1 <= max_records <= 10_000:
            raise ValueError("max_records must be between 1 and 10000 for PubMed ESearch")
        if not 1 <= page_size <= 10_000:
            raise ValueError("page_size must be between 1 and 10000")
        first = self.search(query, retmax=min(page_size, max_records), retstart=0)
        ids = list(first.ids)
        target_count = min(first.count, max_records)
        while len(ids) < target_count:
            result = self.search(
                query,
                retmax=min(page_size, target_count - len(ids)),
                retstart=len(ids),
            )
            if not result.ids:
                break
            ids.extend(result.ids)
        return ids[:max_records]

    def fetch(self, pmids: Sequence[str]) -> list[Article]:
        if not pmids:
            return []
        normalized_ids = list(dict.fromkeys(pmids))
        if any(not pmid.isdigit() for pmid in normalized_ids):
            raise ValueError("all PubMed IDs must be numeric PMIDs")
        articles: list[Article] = []
        fetched_at = datetime.now(UTC)
        batch_size = 10_000 if len(normalized_ids) > 200 else 200
        for offset in range(0, len(normalized_ids), batch_size):
            batch = normalized_ids[offset : offset + batch_size]
            params: dict[str, str | int] = {
                "db": "pubmed",
                "id": ",".join(batch),
                "retmode": "xml",
            }
            root = self._request_xml(
                "efetch.fcgi",
                params,
                method="POST" if len(normalized_ids) > 200 else "GET",
            )
            records = root.findall("./PubmedArticle")
            articles.extend(
                parse_pubmed_article(record, fetched_at=fetched_at) for record in records
            )
        return articles

    def _request_xml(
        self,
        endpoint: str,
        params: dict[str, str | int],
        *,
        method: str = "GET",
    ) -> ET.Element:
        request_params = {
            **params,
            "tool": self.tool,
            "email": self.email,
        }
        if self.api_key is not None:
            request_params["api_key"] = self.api_key.get_secret_value()
        url = f"{EUTILS_BASE_URL}/{endpoint}"
        headers = {"Accept": "application/xml"}
        body: bytes | None = None
        if method == "GET":
            url = f"{url}?{urlencode(request_params)}"
        elif method == "POST":
            body = urlencode(request_params).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            raise ValueError(f"unsupported E-utilities method: {method}")
        try:
            response = self.http.request_bytes(
                method,
                url,
                headers=headers,
                body=body,
                cache_get=method == "GET",
            )
            return ET.fromstring(response.body)
        except (ET.ParseError, HttpRequestError) as exc:
            raise PubMedError(f"PubMed {endpoint} request failed: {exc}") from exc


def parse_esearch_xml(
    xml_data: bytes,
    query: str,
    *,
    retmax: int,
    retstart: int = 0,
) -> PubMedSearchResult:
    """Parse an ESearch XML response without performing network I/O."""
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as exc:
        raise PubMedError(f"invalid ESearch XML: {exc}") from exc
    result = _find_esearch_result(root)
    if result is None:
        raise PubMedError("ESearch response has no eSearchResult element")
    count_text = result.findtext("Count")
    if count_text is None or not count_text.isdigit():
        raise PubMedError("ESearch response has no valid result count")
    ids = [node.text.strip() for node in result.findall("./IdList/Id") if node.text]
    if any(not pmid.isdigit() for pmid in ids):
        raise PubMedError("ESearch returned a non-numeric PMID")
    return PubMedSearchResult(
        query=query,
        count=int(count_text),
        ids=ids,
        retstart=retstart,
        retmax=retmax,
        query_translation=result.findtext("QueryTranslation"),
    )


def parse_pubmed_xml(xml_data: bytes, *, fetched_at: datetime | None = None) -> list[Article]:
    """Parse a complete PubMed EFetch XML document into validated Article models."""
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as exc:
        raise PubMedError(f"invalid EFetch XML: {exc}") from exc
    timestamp = fetched_at or datetime.now(UTC)
    return [
        parse_pubmed_article(record, fetched_at=timestamp)
        for record in root.findall("./PubmedArticle")
    ]


def parse_pubmed_article(
    record: ET.Element,
    *,
    fetched_at: datetime | None = None,
) -> Article:
    """Normalize one PubMedArticle XML element into the shared Pydantic contract."""
    medline = record.find("./MedlineCitation")
    article_element = medline.find("./Article") if medline is not None else None
    pmid = medline.findtext("./PMID") if medline is not None else None
    title_element = article_element.find("./ArticleTitle") if article_element is not None else None
    title = "".join(title_element.itertext()).strip() if title_element is not None else ""
    if not pmid or not pmid.strip() or not title:
        raise PubMedError("PubMedArticle is missing its PMID or title")

    abstract_parts: list[str] = []
    abstract = article_element.find("./Abstract") if article_element is not None else None
    if abstract is not None:
        for section in abstract.findall("./AbstractText"):
            content = " ".join("".join(section.itertext()).split())
            if content:
                label = section.get("Label") or section.get("NlmCategory")
                abstract_parts.append(f"{label}: {content}" if label else content)
    abstract_text = "\n".join(abstract_parts) or None

    authors: list[str] = []
    author_list = article_element.find("./AuthorList") if article_element is not None else None
    if author_list is not None:
        for author in author_list.findall("./Author"):
            collective = author.findtext("./CollectiveName")
            last_name = author.findtext("./LastName")
            given_name = author.findtext("./ForeName") or author.findtext("./Initials")
            if collective and collective.strip():
                authors.append(collective.strip())
            elif last_name and last_name.strip():
                authors.append(" ".join(part.strip() for part in (given_name, last_name) if part))

    article_doi = None
    if article_element is not None:
        for location in article_element.findall("./ELocationID"):
            if location.get("EIdType", "").lower() == "doi" and location.text:
                article_doi = location.text.strip()
                break
    if article_doi is None:
        article_ids = record.find("./PubmedData/ArticleIdList")
        if article_ids is not None:
            for article_id in article_ids.findall("./ArticleId"):
                if article_id.get("IdType", "").lower() == "doi" and article_id.text:
                    article_doi = article_id.text.strip()
                    break

    journal = article_element.findtext("./Journal/Title") if article_element is not None else None
    country = medline.findtext("./MedlineJournalInfo/Country") if medline is not None else None
    year = _publication_year(article_element)
    publication_types = []
    if article_element is not None:
        publication_type_list = article_element.find("./PublicationTypeList")
        if publication_type_list is not None:
            publication_types = [
                " ".join("".join(item.itertext()).split())
                for item in publication_type_list.findall("./PublicationType")
            ]
    language = None
    if article_element is not None:
        language = article_element.findtext("./Language")

    return Article(
        id=f"PMID:{pmid.strip()}",
        pmid=pmid.strip(),
        doi=article_doi,
        title=title,
        abstract=abstract_text,
        authors=authors,
        year=year,
        journal=journal.strip() if journal and journal.strip() else None,
        study_type=publication_types[0] if publication_types else None,
        language=language.strip() if language and language.strip() else None,
        country=country.strip() if country and country.strip() else None,
        source="pubmed",
        fetched_at=fetched_at or datetime.now(UTC),
    )


def _find_esearch_result(root: ET.Element) -> ET.Element | None:
    return root if root.tag == "eSearchResult" else root.find(".//eSearchResult")


def _publication_year(article: ET.Element | None) -> int | None:
    if article is None:
        return None
    pub_date = article.find("./Journal/JournalIssue/PubDate")
    year_text = pub_date.findtext("./Year") if pub_date is not None else None
    article_date = article.find("./ArticleDate")
    year_text = year_text or (article_date.findtext("./Year") if article_date is not None else None)
    if year_text and year_text.isdigit() and 1800 <= int(year_text) <= 2100:
        return int(year_text)
    medline_date = pub_date.findtext("./MedlineDate") if pub_date is not None else None
    if medline_date:
        match = _YEAR_PATTERN.search(medline_date)
        if match:
            return int(match.group())
    return None
