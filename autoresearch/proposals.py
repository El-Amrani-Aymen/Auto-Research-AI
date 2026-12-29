"""Generate thesis-question candidates anchored to verified research gaps."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import Field, model_validator

from autoresearch.llm.client import LLMClient
from autoresearch.models import ContractModel, Gap, Problematique

PROMPT_PATH = Path("prompts/proposals/v1.md")
PROMPT_VERSION = "proposals-v1"


class ProposalResult(ContractModel):
    proposals: list[Problematique] = Field(default_factory=list, max_length=5)
    insufficient_verified_gaps: bool = False
    reason: str | None = None
    expert_review_required: bool = True

    @model_validator(mode="after")
    def proposal_state_is_consistent(self) -> ProposalResult:
        if not self.proposals and not self.insufficient_verified_gaps:
            raise ValueError("empty proposal result must declare insufficient verified gaps")
        if self.proposals and self.insufficient_verified_gaps:
            raise ValueError("proposal result cannot both contain proposals and be insufficient")
        if self.proposals and len(self.proposals) < 3:
            raise ValueError("at least three thesis questions are required")
        return self


class ThesisQuestionAgent:
    def __init__(self, llm: LLMClient, prompt_template: str) -> None:
        self.llm = llm
        self.prompt_template = prompt_template

    def propose(self, *, candidate_title: str, gaps: list[Gap]) -> ProposalResult:
        if not candidate_title.strip():
            raise ValueError("candidate thesis title must not be empty")
        verified_gaps = [gap for gap in gaps if gap.status == "verified"]
        if not verified_gaps:
            return ProposalResult(
                insufficient_verified_gaps=True,
                reason="No verified evidence-backed research gap is available.",
            )
        payload = [gap.model_dump(mode="json") for gap in verified_gaps]
        prompt = self.prompt_template.format(
            candidate_title=json.dumps(candidate_title, ensure_ascii=False),
            gaps_json=json.dumps(payload, ensure_ascii=False),
        )
        result = self.llm.generate_json(prompt, ProposalResult)
        validate_proposals(result, verified_gaps)
        return result


def validate_proposals(result: ProposalResult, verified_gaps: list[Gap]) -> None:
    by_id = {gap.id: gap for gap in verified_gaps}
    for proposal in result.proposals:
        gap = by_id.get(proposal.gap_id)
        if gap is None:
            raise ValueError(f"proposal cites a missing or unverified gap: {proposal.gap_id}")
        allowed_refs = {item.chunk_id for item in gap.evidence}
        if not proposal.supporting_refs or not set(proposal.supporting_refs) <= allowed_refs:
            raise ValueError("proposal references must be evidence chunks from its verified gap")
        if not all(
            value and value.strip()
            for value in (proposal.pico.p, proposal.pico.i, proposal.pico.c, proposal.pico.o)
        ):
            raise ValueError("all PICO elements must be explicit before proposal is shown")
