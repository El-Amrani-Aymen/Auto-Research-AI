"""HAL/TEL thesis search and extraction of user-provided thesis PDFs."""

from __future__ import annotations

import re
import unicodedata
from io import BytesIO
from typing import Any
from urllib.parse import urlencode, urlsplit

from pydantic import Field, HttpUrl, TypeAdapter
from pypdf import PdfReader

from autoresearch.http.client import HttpClient
from autoresearch.models import Chunk, ContractModel
from autoresearch.rag.chunking import chunk_text

HAL_SEARCH_URL = "https://api.hal.science/search/"
HAL_FIELDS = (
    "docid,halId_s,label_s,title_s,abstract_s,authFullName_s,producedDateY_i,"
    "doiId_s,uri_s,fileMain_s,docType_s"
)
MAX_PDF_BYTES = 50 * 1024 * 1024


class ThesisRecord(ContractModel):
    thesis_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    abstract: str | None = None
    authors: list[str] = Field(default_factory=list)
    year: int | None = Field(default=None, ge=1800, le=2100)
    repository: str = Field(min_length=1)
    record_url: HttpUrl | None = None
    pdf_url: HttpUrl | None = None
    doi: str | None = None
    document_type: str = "THESE"


class ThesisSearchResult(ContractModel):
    query: str = Field(min_length=1)
    total: int = Field(ge=0)
    theses: list[ThesisRecord]
    start: int = Field(ge=0)
    limit: int = Field(ge=1)


class ImportedThesis(ContractModel):
    thesis: ThesisRecord
    chunks: list[Chunk] = Field(min_length=1)
    page_count: int = Field(ge=1)


class CandidateThesisMetadata(ContractModel):
    """Title and keywords detected on the opening page of a candidate PDF."""

    title: str = Field(min_length=1, max_length=300)
    keywords: list[str] = Field(default_factory=list, max_length=12)
    topic: str = Field(min_length=1, max_length=1000)


class HalAPIError(RuntimeError):
    """HAL returned a response outside the documented/observed contract."""


class HalThesisConnector:
    """Search HAL records filtered to theses using HAL's public search API."""

    def __init__(self, http: HttpClient) -> None:
        self.http = http

    def search(self, query: str, *, limit: int = 20, start: int = 0) -> ThesisSearchResult:
        if not query.strip():
            raise ValueError("thesis query must not be empty")
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        if start < 0:
            raise ValueError("start must be non-negative")
        params = urlencode(
            {
                "q": query.strip(),
                "fq": "docType_s:THESE",
                "wt": "json",
                "rows": limit,
                "start": start,
                "fl": HAL_FIELDS,
            }
        )
        payload = self.http.request_json("GET", f"{HAL_SEARCH_URL}?{params}", cache_get=True)
        parsed = parse_hal_response(payload, query=query.strip(), start=start, limit=limit)
        return parsed

    def import_open_pdf(self, thesis: ThesisRecord) -> ImportedThesis:
        """Download one HAL-linked open PDF and extract its text with pypdf."""
        if thesis.repository != "HAL/TEL" or thesis.pdf_url is None:
            raise ValueError("thesis does not have a HAL/TEL PDF URL")
        pdf_url = str(thesis.pdf_url)
        parsed_url = urlsplit(pdf_url)
        if parsed_url.scheme != "https" or parsed_url.hostname not in {
            "hal.science",
            "theses.hal.science",
            "tel.archives-ouvertes.fr",
            "hal.archives-ouvertes.fr",
        }:
            raise ValueError("refusing to download a thesis PDF outside the HAL domains")
        response = self.http.request_bytes("GET", pdf_url, cache_get=True)
        return import_thesis_pdf(response.body, thesis)


def parse_hal_response(
    payload: object, *, query: str, start: int, limit: int
) -> ThesisSearchResult:
    """Validate and normalize the observed HAL Solr JSON response shape."""
    if not isinstance(payload, dict):
        raise HalAPIError("HAL response must be a JSON object")
    response = payload.get("response")
    if not isinstance(response, dict) or not isinstance(response.get("docs"), list):
        raise HalAPIError("HAL response is missing response.docs")
    total = response.get("numFound")
    if not isinstance(total, int) or total < 0:
        raise HalAPIError("HAL response has an invalid numFound")
    theses = [_parse_hal_record(doc) for doc in response["docs"]]
    return ThesisSearchResult(query=query, total=total, theses=theses, start=start, limit=limit)


def _parse_hal_record(raw: object) -> ThesisRecord:
    if not isinstance(raw, dict):
        raise HalAPIError("HAL response contains a non-object document")
    document_type = _scalar(raw.get("docType_s"))
    if document_type != "THESE":
        raise HalAPIError("HAL response contained a record that is not a thesis")
    hal_id = _scalar(raw.get("halId_s"))
    doc_id = _scalar(raw.get("docid"))
    title = _first(raw.get("title_s")) or _scalar(raw.get("label_s"))
    if not title or not (hal_id or doc_id):
        raise HalAPIError("HAL thesis is missing its identifier or title")
    year_value = raw.get("producedDateY_i")
    year = year_value if isinstance(year_value, int) else None
    return ThesisRecord(
        thesis_id=f"hal:{hal_id or doc_id}",
        title=title,
        abstract=_first(raw.get("abstract_s")),
        authors=_strings(raw.get("authFullName_s")),
        year=year,
        repository="HAL/TEL",
        record_url=_url(raw.get("uri_s")),
        pdf_url=_url(raw.get("fileMain_s")),
        doi=_scalar(raw.get("doiId_s")),
        document_type=document_type,
    )


def import_thesis_pdf(
    pdf_data: bytes,
    thesis: ThesisRecord,
    *,
    max_chars: int = 3500,
    overlap_chars: int = 400,
) -> ImportedThesis:
    """Extract text from a user-supplied PDF; image-only PDFs require OCR and are rejected."""
    if not pdf_data or len(pdf_data) > MAX_PDF_BYTES:
        raise ValueError("PDF must be non-empty and no larger than 50 MiB")
    if not pdf_data.startswith(b"%PDF-"):
        raise ValueError("input does not have a PDF file signature")
    try:
        reader = PdfReader(BytesIO(pdf_data), strict=True)
        if reader.is_encrypted:
            raise ValueError("password-protected PDFs are not supported")
        extracted_pages = [page.extract_text() or "" for page in reader.pages]
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("could not read the supplied PDF") from exc
    pages = [
        (number, re.sub(r"\s+", " ", text).strip())
        for number, text in enumerate(extracted_pages, start=1)
    ]
    pages = [(number, text) for number, text in pages if text]
    if not pages:
        raise ValueError("PDF has no extractable text; OCR is not enabled")
    chunks: list[Chunk] = []
    for page_number, text in pages:
        chunks.extend(
            chunk_text(
                thesis.thesis_id,
                f"page-{page_number}",
                text,
                max_chars=max_chars,
                overlap_chars=overlap_chars,
                metadata={"document_type": "thesis", "repository": thesis.repository},
            )
        )
    return ImportedThesis(thesis=thesis, chunks=chunks, page_count=len(extracted_pages))


def infer_candidate_thesis_metadata(
    pdf_data: bytes, *, fallback_title: str = "Candidate thesis"
) -> CandidateThesisMetadata:
    """Read a likely title and keyword line from the PDF's first page."""
    fallback = " ".join(fallback_title.replace("_", " ").split()) or "Candidate thesis"
    try:
        reader = PdfReader(BytesIO(pdf_data), strict=True)
        first_page = reader.pages[0].extract_text() if reader.pages else None
    except Exception:
        first_page = None
    page_text = first_page or ""
    title = _infer_first_page_title(page_text) or fallback
    keywords = _infer_first_page_keywords(page_text)
    topic = title
    if keywords:
        topic += "; keywords: " + ", ".join(keywords)
    return CandidateThesisMetadata(title=title[:300], keywords=keywords, topic=topic[:1000])


def _infer_first_page_title(page_text: str) -> str | None:
    lines = [_repair_pdf_text(" ".join(line.split())) for line in page_text.splitlines()]
    lines = [line for line in lines if line]
    normalized = [_ascii_normalize(line) for line in lines]
    header_index = next(
        (
            index
            for index, line in enumerate(normalized)
            if "annee" in line and re.search(r"these\s*n\s*\d+", line)
        ),
        None,
    )
    start = header_index + 1 if header_index is not None else 0
    stop = next(
        (
            index
            for index in range(start, len(lines))
            if normalized[index] in {"these", "jury", "mots cles"}
            or normalized[index].startswith("these presentee")
            or normalized[index].startswith("pour l obtention")
        ),
        len(lines),
    )
    excluded_prefixes = (
        "universite ",
        "faculte ",
        "annee ",
        "presentee ",
        "soutenue ",
        "par ",
        "pour l obtention ",
        "monsieur ",
        "madame ",
        "mr ",
        "mme ",
    )
    title_lines = [
        line
        for line, normalized_line in zip(lines[start:stop], normalized[start:stop], strict=True)
        if len(normalized_line) >= 8
        and not normalized_line.startswith(excluded_prefixes)
        and not re.fullmatch(r"(?:these\s*)?n\s*\d+", normalized_line)
    ]
    candidate = " ".join(title_lines).strip(" -–—:;.")
    return candidate if len(candidate) >= 12 else None


def _infer_first_page_keywords(page_text: str) -> list[str]:
    lines = [_repair_pdf_text(" ".join(line.split())) for line in page_text.splitlines()]
    normalized = [_ascii_normalize(line) for line in lines]
    marker = next((i for i, line in enumerate(normalized) if "mots cles" in line), None)
    if marker is None:
        return []
    values: list[str] = []
    first_line = lines[marker]
    if ":" in first_line:
        values.append(first_line.split(":", 1)[1])
    for line, normalized_line in zip(lines[marker + 1 :], normalized[marker + 1 :], strict=True):
        if normalized_line == "jury" or normalized_line.startswith("jury "):
            break
        values.append(line)
    text = " ".join(values)
    candidates = re.split(r"\s+[–—�-]\s+|[,;|/]+", text)
    keywords: list[str] = []
    seen: set[str] = set()
    for item in candidates:
        cleaned = " ".join(item.split()).strip(" -–—:.")
        normalized_item = _ascii_normalize(cleaned)
        if len(normalized_item) < 3 or normalized_item in {"jury", "mots cles"}:
            continue
        if normalized_item not in seen:
            keywords.append(cleaned)
            seen.add(normalized_item)
    return keywords[:12]


def _ascii_normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    without_marks = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    return " ".join(re.sub(r"[^a-z0-9]+", " ", without_marks).split())


def _repair_pdf_text(value: str) -> str:
    """Repair common French glyph-map losses produced by some thesis PDFs."""
    apostrophe_repaired = re.sub(r"(?<=[ld])�(?=[aeiouy])", "'", value, flags=re.IGNORECASE)
    return apostrophe_repaired.replace("�", "e")


def _scalar(value: Any) -> str | None:
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    if isinstance(value, int):
        return str(value)
    return None


def _first(value: Any) -> str | None:
    if isinstance(value, list):
        return next(
            (item.strip() for item in value if isinstance(item, str) and item.strip()),
            None,
        )
    return _scalar(value)


def _strings(value: Any) -> list[str]:
    if isinstance(value, list):
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]
    scalar = _scalar(value)
    return [scalar] if scalar else []


def _url(value: Any) -> HttpUrl | None:
    if value is None:
        return None
    try:
        return TypeAdapter(HttpUrl).validate_python(value)
    except ValueError as exc:
        raise HalAPIError("HAL record contains an invalid document URL") from exc
