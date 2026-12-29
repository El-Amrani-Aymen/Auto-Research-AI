# Evaluation results

`summary.json` records the current provisional comparison. Only retrieval on the synthetic RAG fixture, deterministic verifier corruption tests, and source-code test coverage are measured. LLM-only quality, real-corpus extraction scores, citation semantic faithfulness, latency/cost, expert ratings and user satisfaction are explicitly unavailable.

The project has no human-annotated set of 30 thesis/article documents. Synthetic fixtures verify software contracts and must not be presented as medical-domain performance. Before claiming research-gap novelty, a cardiology supervisor must review the sources and proposals.

`summary.json` also records a completed local Qwen3/Ollama end-to-end smoke test. Its candidate PDF is explicitly synthetic; the run used 20 real PubMed/OpenAlex records, had a Europe PMC HTTP 503 and no HAL/TEL theses. The deterministic verifier accepted all 8 exact chunk quotations, but manual inspection found a semantic mismatch (a 30-day claim supported by a 180-day quotation). The run produced no verified research gap or thesis proposal. This is a workflow demonstration, not an accuracy evaluation.

A second end-to-end run used the real 257-page cardiology thesis `these387-25.pdf`. Text was extractable on 254 pages. The targeted Qwen3 extraction retained six fields with exact quotations from pages 50, 55 and 56; the candidate card remains partial because only three passages were selected. Explicit future-work passages now produce nine unverified gap candidates. One treatment-evidence candidate is supported by two independent sources, but its complete negative search returned 33,039 records across PubMed, Europe PMC and OpenAlex; novelty is not established. No PICO proposal was generated. The original collection had a Europe PMC HTTP 404. Four synthesis claims passed exact-citation checks, but one still requires semantic review. This run is a software exercise, not scientific validation.

To fit Qwen3's local context, the real-thesis synthesis considered at most 12 lexically selected passages and 30,000 characters. It is a targeted sample, not an exhaustive review of the 257-page thesis.

Regenerate critical-module coverage from the repository root:

```powershell
uv run pytest --cov=autoresearch.cleaning --cov=autoresearch.extraction --cov=autoresearch.verification --cov-report=term-missing --cov-report=json:evaluation/results/coverage.json --cov-fail-under=70
```


## PFA scope decision (2026-12-29)

The user has explicitly waived the 30-document human-annotation benchmark for this
software demonstration. The synthetic metric fixture verifies the JSONL contract and
scoring code only. Real extraction F1 remains unmeasured; no model-accuracy or expert-
validation claim may be based on the synthetic score. Research-gap candidates remain
unverified unless their evidence and negative search meet the existing workflow rules.
