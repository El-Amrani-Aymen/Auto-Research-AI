"""CLI entry point for a candidate-thesis literature-gap run."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from autoresearch.app_factory import create_candidate_workflow
from autoresearch.query_agent import QueryPlan
from autoresearch.reporting import export_research_run
from autoresearch.settings import Settings
from autoresearch.theses import ThesisRecord, import_thesis_pdf
from autoresearch.workflow import WorkflowApprovalPaused


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Search prior HAL/TEL theses and medical literature from a candidate thesis PDF. "
            "This research tool does not provide clinical advice."
        )
    )
    parser.add_argument("--thesis", required=True, type=Path, help="candidate thesis PDF")
    parser.add_argument("--title", help="candidate thesis title; defaults to the file name")
    parser.add_argument("--topic", help="optional, editable literature search topic")
    parser.add_argument("--theses-limit", type=int, default=10)
    parser.add_argument("--articles-per-source", type=int, default=30)
    parser.add_argument("--output-dir", type=Path, default=Path("data/runs"))
    parser.add_argument(
        "--resume-checkpoint",
        type=Path,
        help="resume an interrupted run from its checkpoint (provide the same thesis and options)",
    )
    parser.add_argument(
        "--interactive-approval",
        action="store_true",
        help="pause after source collection, extraction, and synthesis for human approval",
    )
    parser.add_argument(
        "--query-plan",
        type=Path,
        help="approved QueryPlan JSON from `python -m autoresearch.query`",
    )
    arguments = parser.parse_args(argv)
    if not arguments.thesis.is_file():
        parser.error(f"candidate PDF not found: {arguments.thesis}")
    if arguments.theses_limit < 1 or arguments.articles_per_source < 1:
        parser.error("result limits must be positive")

    settings = Settings()
    try:
        workflow = create_candidate_workflow(settings)
    except ValueError as exc:
        parser.error(str(exc))
    title = arguments.title or arguments.thesis.stem.replace("_", " ")
    digest = hashlib.sha256(arguments.thesis.read_bytes()).hexdigest()[:16]
    candidate = ThesisRecord(
        thesis_id=f"candidate:{digest}",
        title=title,
        repository="user-upload",
        document_type="CANDIDATE",
    )
    imported = import_thesis_pdf(arguments.thesis.read_bytes(), candidate)
    query_plan = None
    if arguments.query_plan is not None:
        try:
            query_plan = QueryPlan.model_validate_json(
                arguments.query_plan.read_text(encoding="utf-8")
            )
        except (OSError, ValueError, ValidationError) as exc:
            parser.error(f"invalid query plan: {exc}")
        resolved_topic = arguments.topic or title
        if (
            query_plan.review_status != "accepted"
            or query_plan.reviewed_at is None
            or query_plan.result_count < 1
            or query_plan.topic.casefold().strip() != resolved_topic.casefold().strip()
        ):
            parser.error(
                "query plan must be human-approved, have PubMed results, and match --topic/title"
            )
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    if arguments.resume_checkpoint is not None:
        checkpoint_path = arguments.resume_checkpoint
        if not checkpoint_path.is_file():
            parser.error(f"checkpoint not found: {checkpoint_path}")
        run_dir = checkpoint_path.parent
    else:
        run_dir = arguments.output_dir / f"{timestamp}-{uuid4().hex[:8]}"
        run_dir.mkdir(parents=True, exist_ok=False)
        checkpoint_path = run_dir / "workflow-checkpoint.json"
    try:
        result = workflow.run(
            candidate_thesis=imported,
            topic=arguments.topic,
            theses_limit=arguments.theses_limit,
            articles_per_source=arguments.articles_per_source,
            checkpoint_path=checkpoint_path,
            resume_from=(
                arguments.resume_checkpoint
                if arguments.resume_checkpoint is not None
                else None
            ),
            approval_callback=(
                _approve_phase if arguments.interactive_approval else None
            ),
            query_plan=query_plan,
        )
    except WorkflowApprovalPaused as exc:
        print(str(exc))
        print(
            "Resume with the same thesis, title, topic, and limits, adding "
            f"--resume-checkpoint {checkpoint_path}."
        )
        return 2
    except KeyboardInterrupt:
        if checkpoint_path.is_file():
            print(f"Run interrupted. Resume from checkpoint: {checkpoint_path}")
        else:
            print("Run interrupted before the first checkpoint; restart the run.")
        return 130
    except (OSError, RuntimeError, ValueError, ValidationError) as exc:
        print(f"Research run failed: {exc}", file=sys.stderr)
        print(f"Checkpoint: {checkpoint_path}", file=sys.stderr)
        return 1
    exported = export_research_run(result, run_dir)
    print(f"Research report: {exported['markdown']}")
    print(f"Word report: {exported['word']}")
    print(f"PDF report: {exported['pdf']}")
    print(f"Bibliography: {exported['bibtex']}")
    print(f"Run data: {exported['json']}")
    print(f"Sources with errors: {len(result.coverage.errors)}")
    return 0


def _approve_phase(phase: str, details: dict[str, object]) -> bool:
    print(f"\nReview phase: {phase}")
    print(json.dumps(details, ensure_ascii=False, indent=2))
    answer = input("Continue to the next phase? [y/N]: ").strip().casefold()
    return answer in {"y", "yes", "o", "oui"}


if __name__ == "__main__":
    raise SystemExit(main())
