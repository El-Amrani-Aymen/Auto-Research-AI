"""Offline PICO proposal tests anchored to verified gaps."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from autoresearch.budget import TokenBudget
from autoresearch.cache.disk import DiskCache
from autoresearch.llm.client import LLMClient
from autoresearch.llm.providers import MockLLM
from autoresearch.models import Evidence, Gap, GapScores, NegativeSearch
from autoresearch.proposals import ThesisQuestionAgent, validate_proposals


def _gap() -> Gap:
    return Gap(
        id="gap-001",
        type="stated_limit",
        description="Long-term outcomes require further study.",
        evidence=[
            Evidence(chunk_id="thesis:page-1:1", quote="Long-term outcomes were not assessed."),
            Evidence(chunk_id="pmid:1:abstract:1", quote="Long-term follow-up is needed."),
        ],
        negative_search=NegativeSearch(
            query="long-term cardiology outcomes",
            hits=0,
            executed=True,
            complete=True,
            sources=["PubMed", "Europe PMC"],
            searched_at=datetime.now(UTC),
        ),
        scores=GapScores(novelty=1, feasibility=0.5, impact=0.5, evidence=0.5),
        status="verified",
    )


def _proposals(ref: str = "thesis:page-1:1") -> dict[str, object]:
    return {
        "proposals": [
            {
                "id": f"question-{index}",
                "gap_id": "gap-001",
                "statement": f"Question option {index}?",
                "pico": {
                    "p": "Adults with cardiac disease",
                    "i": f"Exposure {index}",
                    "c": "Usual care",
                    "o": f"Long-term outcome {index}",
                },
                "feasibility_notes": "Supervisor review required.",
                "supporting_refs": [ref],
            }
            for index in range(1, 4)
        ],
        "insufficient_verified_gaps": False,
    }


def _llm(tmp_path: Path, payload: dict[str, object]) -> LLMClient:
    return LLMClient(
        MockLLM([json.dumps(payload)]),
        model="mock-proposals-v1",
        cache=DiskCache(tmp_path, "proposal-llm"),
        budget=TokenBudget(50_000),
        max_retries=0,
    )


def test_proposals_include_three_pico_questions_with_gap_evidence(tmp_path: Path) -> None:
    agent = ThesisQuestionAgent(
        _llm(tmp_path, _proposals()), "Candidate {candidate_title}; {gaps_json}"
    )
    result = agent.propose(candidate_title="Candidate thesis", gaps=[_gap()])
    assert len(result.proposals) == 3
    assert result.expert_review_required
    assert all(item.gap_id == "gap-001" for item in result.proposals)


def test_unverified_gaps_do_not_trigger_llm_generation(tmp_path: Path) -> None:
    provider = MockLLM(["{}"])
    llm = LLMClient(
        provider,
        model="mock-proposals-v1",
        cache=DiskCache(tmp_path, "proposal-empty"),
        budget=TokenBudget(50_000),
        max_retries=0,
    )
    gap = _gap().model_copy(update={"status": "unverified"})
    result = ThesisQuestionAgent(llm, "{candidate_title} {gaps_json}").propose(
        candidate_title="Candidate thesis", gaps=[gap]
    )
    assert result.insufficient_verified_gaps
    assert provider.calls == 0


def test_proposal_cannot_reference_an_unrelated_chunk() -> None:
    from autoresearch.proposals import ProposalResult

    result = ProposalResult.model_validate(_proposals("unrelated:chunk:1"))
    with pytest.raises(ValueError, match="evidence chunks"):
        validate_proposals(result, [_gap()])


def test_proposal_cannot_reference_an_unverified_gap() -> None:
    from autoresearch.proposals import ProposalResult

    result = ProposalResult.model_validate(_proposals())
    with pytest.raises(ValueError, match="missing or unverified"):
        validate_proposals(result, [])
