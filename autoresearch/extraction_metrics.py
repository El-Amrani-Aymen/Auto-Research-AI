"""Field-level precision, recall, and F1 for annotated extraction JSONL."""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from autoresearch.models import ExtractionCard

FIELDS = tuple(
    name for name in ExtractionCard.model_fields if name not in {"article_id", "evidence", "status"}
)


def _items(value: Any) -> set[str]:
    if value is None:
        return set()
    values = value if isinstance(value, list) else [value]
    result: set[str] = set()
    for item in values:
        normalized = unicodedata.normalize("NFKC", str(item)).casefold()
        normalized = re.sub(r"\s+", " ", normalized).strip()
        if normalized:
            result.add(normalized)
    return result


def score_records(
    references: list[ExtractionCard], predictions: list[ExtractionCard]
) -> dict[str, Any]:
    expected = {card.article_id: card for card in references}
    predicted = {card.article_id: card for card in predictions}
    if len(expected) != len(references) or len(predicted) != len(predictions):
        raise ValueError("article_id values must be unique within each file")
    if expected.keys() != predicted.keys():
        raise ValueError("reference and prediction article_id sets must match exactly")
    report: dict[str, Any] = {"articles": len(references), "fields": {}}
    totals = [0, 0, 0]
    for field in FIELDS:
        tp = fp = fn = 0
        for article_id, reference in expected.items():
            gold = _items(getattr(reference, field))
            guess = _items(getattr(predicted[article_id], field))
            tp += len(gold & guess)
            fp += len(guess - gold)
            fn += len(gold - guess)
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision is not None and recall is not None and precision + recall
            else None
        )
        report["fields"][field] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "tp": tp,
            "fp": fp,
            "fn": fn,
        }
        totals[0] += tp
        totals[1] += fp
        totals[2] += fn
    tp, fp, fn = totals
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    report["micro"] = {
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and precision + recall
        else None,
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }
    return report


def load_cards(path: Path) -> list[ExtractionCard]:
    return [
        ExtractionCard.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True, help="Expert-annotated JSONL")
    parser.add_argument("--predictions", type=Path, required=True, help="Model output JSONL")
    parser.add_argument("--output", type=Path, required=True, help="Metrics JSON output")
    args = parser.parse_args()
    report = score_records(load_cards(args.reference), load_cards(args.predictions))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
