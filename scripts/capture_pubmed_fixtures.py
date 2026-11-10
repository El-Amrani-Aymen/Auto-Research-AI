"""Download ten reproducible PubMed ESearch/EFetch fixtures for offline tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from autoresearch.cache.disk import DiskCache
from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.http.client import HttpClient, HttpResponse, Transport, UrllibTransport
from autoresearch.settings import Settings

FIXTURE_DIR = Path(__file__).parents[1] / "tests" / "fixtures" / "pubmed"
QUERIES = [
    ("heart_failure", "heart failure[Title/Abstract]"),
    (
        "atrial_fibrillation",
        "atrial fibrillation[Title/Abstract] AND anticoagulation[Title/Abstract]",
    ),
    ("acute_coronary_syndrome", "acute coronary syndrome[Title/Abstract]"),
    ("resistant_hypertension", "hypertension[Title/Abstract] AND resistant[Title/Abstract]"),
    (
        "coronary_artery_disease",
        "coronary artery disease[Title/Abstract] AND women[Title/Abstract]",
    ),
    ("valvular_heart_disease", "valvular heart disease[Title/Abstract]"),
    ("cardiomyopathy", "cardiomyopathy[Title/Abstract]"),
    ("cardiac_rehabilitation", "cardiac rehabilitation[Title/Abstract]"),
    ("congenital_heart_disease", "congenital heart disease[Title/Abstract]"),
    (
        "myocardial_infarction",
        "myocardial infarction[Title/Abstract] AND mortality[Title/Abstract]",
    ),
]


class RecordingTransport:
    def __init__(self) -> None:
        self.inner: Transport = UrllibTransport()
        self.case_name = ""
        self.files_written: list[str] = []

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        response = self.inner.request(method, url, headers, body, timeout)
        if "esearch.fcgi" in url:
            filename = f"esearch_{self.case_name}.xml"
        elif "efetch.fcgi" in url:
            filename = f"efetch_{self.case_name}.xml"
        else:
            return response
        (FIXTURE_DIR / filename).write_bytes(response.body)
        self.files_written.append(filename)
        return response


def main() -> int:
    settings = Settings()
    if settings.ncbi_email is None:
        raise SystemExit("Set NCBI_EMAIL in the ignored .env file before capturing fixtures.")
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    recorder = RecordingTransport()
    http = HttpClient(
        user_agent=settings.user_agent,
        contact_email=settings.ncbi_email,
        timeout_seconds=settings.http_timeout_seconds,
        requests_per_second=settings.http_requests_per_second,
        retry_attempts=settings.http_retry_attempts,
        cache=DiskCache(settings.cache_dir, "pubmed-fixture-http"),
        transport=recorder,
    )
    connector = PubMedConnector(
        http,
        email=settings.ncbi_email,
        tool=settings.ncbi_tool,
        api_key=settings.ncbi_api_key,
    )
    manifest: list[dict[str, Any]] = []
    for case_name, query in QUERIES:
        recorder.case_name = case_name
        result = connector.search(
            query,
            retmax=1,
            mindate="2015/01/01",
            maxdate="2026/11/10",
        )
        if not result.ids:
            raise RuntimeError(f"PubMed returned no PMID for fixture query {case_name}")
        articles = connector.fetch(result.ids[:1])
        if len(articles) != 1:
            raise RuntimeError(f"PubMed returned no article record for fixture query {case_name}")
        manifest.append(
            {
                "case": case_name,
                "query": query,
                "count": result.count,
                "pmid": articles[0].pmid,
                "esearch_fixture": f"esearch_{case_name}.xml",
                "efetch_fixture": f"efetch_{case_name}.xml",
            }
        )
    (FIXTURE_DIR / "queries.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Captured {len(manifest)} query cases and {len(recorder.files_written)} XML responses.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
