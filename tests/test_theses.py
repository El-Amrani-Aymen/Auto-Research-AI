"""HAL/TEL connector and thesis-PDF import tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autoresearch.cache.disk import DiskCache
from autoresearch.http.client import HttpClient, HttpResponse, Transport
from autoresearch.models import Chunk
from autoresearch.theses import (
    HalAPIError,
    HalThesisConnector,
    ThesisRecord,
    import_thesis_pdf,
    parse_hal_response,
)


class _JSONTransport:
    def __init__(self, payload: object) -> None:
        self.payload = payload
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
        return HttpResponse(200, {}, json.dumps(self.payload).encode())


def _http(tmp_path: Path, transport: Transport) -> HttpClient:
    return HttpClient(
        user_agent="AutoResearch-tests/0.1",
        timeout_seconds=1,
        requests_per_second=100_000,
        retry_attempts=0,
        cache=DiskCache(tmp_path, "hal-tests"),
        transport=transport,
    )


def _capture() -> object:
    return json.loads(
        Path("tests/fixtures/hal/search_cardiologie.json").read_text(encoding="utf-8")
    )


def test_hal_response_capture_normalizes_thesis_record() -> None:
    result = parse_hal_response(_capture(), query="cardiologie", start=0, limit=1)
    thesis = result.theses[0]
    assert result.total == 101
    assert thesis.thesis_id == "hal:tel-02499104"
    assert thesis.title == "Qualitativ research in cardiology"
    assert thesis.year == 2019
    assert thesis.authors == ["Fiona Caulfield"]
    assert str(thesis.pdf_url) == "https://theses.hal.science/tel-02499104/document"


def test_hal_connector_uses_documented_thesis_filter_and_metadata_fields(
    tmp_path: Path,
) -> None:
    transport = _JSONTransport(_capture())
    result = HalThesisConnector(_http(tmp_path, transport)).search("cardiologie", limit=1)
    assert len(result.theses) == 1
    assert "fq=docType_s%3ATHESE" in transport.url
    assert "title_s" in transport.url


def test_hal_parser_rejects_non_thesis_document() -> None:
    payload = {
        "response": {
            "numFound": 1,
            "docs": [{"docid": "1", "title_s": ["HDR"], "docType_s": "HDR"}],
        }
    }
    with pytest.raises(HalAPIError, match="not a thesis"):
        parse_hal_response(payload, query="cardiology", start=0, limit=1)


def _text_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
        b"<< /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode())
        output.extend(obj + b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF".encode()
    )
    return bytes(output)


def test_user_candidate_pdf_is_extracted_to_traceable_page_chunks() -> None:
    thesis = ThesisRecord(
        thesis_id="candidate:1", title="Candidate thesis", repository="user-upload"
    )
    imported = import_thesis_pdf(_text_pdf("Candidate thesis methodology and findings."), thesis)
    assert imported.page_count == 1
    assert imported.chunks
    assert all(isinstance(chunk, Chunk) for chunk in imported.chunks)
    assert "Candidate thesis methodology" in imported.chunks[0].text
    assert imported.chunks[0].metadata["document_type"] == "thesis"


def test_scanned_or_non_pdf_upload_is_not_silently_accepted() -> None:
    thesis = ThesisRecord(
        thesis_id="candidate:scan", title="Scanned thesis", repository="user-upload"
    )
    with pytest.raises(ValueError, match="PDF file signature"):
        import_thesis_pdf(b"not a pdf", thesis)


def test_empty_text_pdf_reports_ocr_requirement() -> None:
    thesis = ThesisRecord(
        thesis_id="candidate:empty", title="Image-only thesis", repository="user-upload"
    )
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    output = __import__("io").BytesIO()
    writer.write(output)
    with pytest.raises(ValueError, match="OCR is not enabled"):
        import_thesis_pdf(output.getvalue(), thesis)


class _BinaryTransport:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        return HttpResponse(200, {"content-type": "application/pdf"}, self.body)


def test_hal_open_pdf_download_uses_allowlisted_host(tmp_path: Path) -> None:
    thesis = parse_hal_response(
        _capture(), query="cardiologie", start=0, limit=1
    ).theses[0]
    connector = HalThesisConnector(
        _http(tmp_path, _BinaryTransport(_text_pdf("Prior thesis evidence and limitations.")))
    )
    imported = connector.import_open_pdf(thesis)
    assert imported.thesis.thesis_id == thesis.thesis_id
    assert "Prior thesis evidence" in imported.chunks[0].text


def test_hal_pdf_downloader_refuses_non_hal_hosts(tmp_path: Path) -> None:
    thesis = ThesisRecord.model_validate(
        {
            "thesis_id": "hal:bad",
            "title": "Bad URL",
            "repository": "HAL/TEL",
            "pdf_url": "https://example.org/private.pdf",
        }
    )
    connector = HalThesisConnector(_http(tmp_path, _BinaryTransport(b"%PDF-1.4")))
    with pytest.raises(ValueError, match="outside the HAL domains"):
        connector.import_open_pdf(thesis)
