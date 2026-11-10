# Stage 3 - Europe PMC and OpenAlex connectors

## Done

- Added a shared structural Connector contract and common search result model.
- Added EuropePMCConnector with search, source-qualified IDs, core-record retrieval, Article normalization, open-access URL, and license mapping when supplied.
- Added OpenAlexConnector with Works search/retrieval, abstract inverted-index decoding, Article normalization, and best open-access location/license mapping.
- Extended the shared CLI to all three sources. Each connector implementation is in one source file.
- Verified API behavior against the official Europe PMC REST documentation and official OpenAlex API reference.

## Acceptance criteria

- **OK** - PubMed, Europe PMC, and OpenAlex pass the same parameterized search/fetch contract test (`tests/test_connectors_contract.py`).
- **OK** - All connectors normalize records to the validated Article model; tests cover IDs, title, authors, date, abstract, source, and open-access metadata where present.
- **OK** - Both connector implementations are each contained in one new connector file (`europepmc.py`, `openalex.py`); the shared contract lives in `base.py`.
- **OK** - CLI exposes `--source {pubmed,europepmc,openalex}`; verified with `python -m autoresearch.search --help`.
- **OK** - Tests run offline using an injected transport and local response data.

## Tests

- `python -m pytest`: **26 passed**.
- `ruff check .`: **OK**.
- `mypy .`: **OK**, no issues in 31 source files.
- Coverage: not measured.

## Decisions

- Both connectors share the existing HTTP client, disk cache, retries, rate limiting, and Article schema. No dependency was added.
- OpenAlex abstracts are reconstructed by their indexed token positions. Open-access URL and license use `best_oa_location` when marked open access.
- Europe PMC open-access data uses its returned full-text links and license field when available; a PMCID link is a fallback when the record marks itself open access.
- The MVP subdomain remains heart failure. The connectors can search other cardiology topics as requested.

## Open questions

- None blocking for this connector stage.

## Risks

- Provider metadata is not identical or complete across records; absent fields remain null or empty under the Article schema.
- The Europe PMC license field is not guaranteed for every record; access status and license must not be inferred when absent.
- Remote CI remains unchecked because this repository has no configured Git remote.

## Proposed next step

Stage 4 - cleaning, deduplication, filtering, and ranking, pending human validation.
