"""Interactive CLI for proposing and reviewing a cardiology search plan."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.http.factory import create_http_client
from autoresearch.llm.factory import create_llm_client
from autoresearch.models import PICO
from autoresearch.query_agent import (
    MeshResolver,
    QueryDraft,
    QueryPlan,
    QueryPlanner,
    accept_plan,
    save_plan,
)
from autoresearch.settings import Settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Propose a literature query and require human review before saving"
    )
    parser.add_argument("--topic", required=True)
    parser.add_argument("--output", type=Path, default=Path("data/approved-query-plan.json"))
    arguments = parser.parse_args(argv)
    settings = Settings()
    if not settings.ncbi_email:
        parser.error("set NCBI_EMAIL in .env to identify the developer contact to NCBI")
    http = create_http_client(settings)
    planner = QueryPlanner(
        create_llm_client(settings),
        MeshResolver(http),
        PubMedConnector(
            http,
            email=settings.ncbi_email,
            tool=settings.ncbi_tool,
            api_key=settings.ncbi_api_key,
        ),
    )
    try:
        plan = planner.finalize(arguments.topic, planner.draft(arguments.topic))
        while True:
            _display(plan)
            choice = input("Decision: [a]ccept / [m]odify / [r]eject: ").strip().lower()
            if choice in {"r", "reject", "rejeter"}:
                print("Plan rejected; nothing was saved.")
                return 0
            if choice in {"m", "modify", "modifier"}:
                draft = _read_edits(plan)
                plan = planner.finalize(arguments.topic, draft)
                continue
            if choice not in {"a", "accept", "accepter"}:
                print("Choose accept, modify, or reject.", file=sys.stderr)
                continue
            if plan.result_count == 0:
                print("This query returns no PubMed results. Modify or reject it.", file=sys.stderr)
                continue
            if arguments.output.exists():
                confirm = input(f"Overwrite {arguments.output}? [y/N]: ").strip().lower()
                if confirm not in {"y", "yes", "o", "oui"}:
                    print("Nothing was saved.")
                    return 0
            save_plan(accept_plan(plan), arguments.output)
            print(f"Accepted query plan saved to {arguments.output}")
            return 0
    except (OSError, ValueError, RuntimeError, ValidationError) as exc:
        print(f"Query planning failed: {exc}", file=sys.stderr)
        return 1


def _display(plan: QueryPlan) -> None:
    print(json.dumps(plan.model_dump(mode="json"), ensure_ascii=False, indent=2))


def _read_edits(plan: QueryPlan) -> QueryDraft:
    print("Leave an answer empty to keep the current value.")
    keywords_text = input(f"Keywords [{', '.join(plan.keywords)}]: ").strip()
    keywords = [part.strip() for part in keywords_text.split(",") if part.strip()]
    mesh_text = input(
        f"MeSH candidates [{', '.join(item.label for item in plan.mesh_terms)}]: "
    ).strip()
    mesh_candidates = (
        []
        if mesh_text.casefold() in {"-", "none", "aucun"}
        else (
            [part.strip() for part in mesh_text.split(",") if part.strip()]
            if mesh_text
            else [item.label for item in plan.mesh_terms]
        )
    )
    pico_values: dict[str, str | None] = {}
    for field_name in ("p", "i", "c", "o"):
        current = getattr(plan.pico, field_name) or ""
        value = input(f"PICO {field_name.upper()} [{current}]: ").strip()
        pico_values[field_name] = (
            None if value.casefold() in {"-", "none", "aucun"} else value or current or None
        )
    return QueryDraft(
        keywords=keywords or plan.keywords,
        mesh_candidates=mesh_candidates,
        pico=PICO(**pico_values),
    )


if __name__ == "__main__":
    raise SystemExit(main())
