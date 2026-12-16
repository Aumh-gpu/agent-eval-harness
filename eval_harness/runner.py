"""Run an extractor over the dataset N times and aggregate the results.

Running each case more than once matters for non-deterministic backends: an
extractor that passes 3 runs out of 5 on identical input has a reliability
problem a single run would hide. Every run is recorded, and cases that pass
some runs but fail others are flagged as flaky.
"""
from __future__ import annotations

import json

from .scoring import CORRECT, FAILURE_CATEGORIES, score_case
from .task import FIELDS


def load_cases(path: str) -> list[dict]:
    """Load a JSONL dataset; each line is {id, text, expected:{...}}."""
    cases = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def run(extractor, cases: list[dict], runs: int = 1) -> dict:
    """Evaluate ``extractor`` over ``cases``, ``runs`` times each."""
    case_records = []
    for case in cases:
        run_outputs = []
        for _ in range(runs):
            predicted = extractor.extract(case["text"])
            run_outputs.append(
                {"predicted": predicted, "score": score_case(case.get("expected", {}), predicted)}
            )
        exact_passes = sum(1 for r in run_outputs if r["score"]["exact_pass"])
        case_records.append(
            {
                "id": case.get("id"),
                "text": case["text"],
                "expected": case.get("expected", {}),
                "runs": run_outputs,
                "exact_pass_rate": exact_passes / runs,
                "flaky": 0 < exact_passes < runs,
            }
        )
    return {"summary": _aggregate(case_records, runs), "cases": case_records}


def _aggregate(case_records: list[dict], runs: int) -> dict:
    n_cases = len(case_records)
    total_runs = n_cases * runs
    field_correct = {f: 0 for f in FIELDS}
    field_failures = {f: {c: 0 for c in FAILURE_CATEGORIES} for f in FIELDS}
    exact_pass_runs = 0
    lenient_pass_runs = 0
    safe_pass_runs = 0

    for record in case_records:
        for r in record["runs"]:
            score = r["score"]
            exact_pass_runs += score["exact_pass"]
            lenient_pass_runs += score["lenient_pass"]
            safe_pass_runs += score["safe_pass"]
            for field, category in score["fields"].items():
                if category == CORRECT:
                    field_correct[field] += 1
                else:
                    field_failures[field][category] += 1

    return {
        "n_cases": n_cases,
        "runs_per_case": runs,
        "total_runs": total_runs,
        "exact_pass_rate": exact_pass_runs / total_runs,
        "lenient_pass_rate": lenient_pass_runs / total_runs,
        "safe_pass_rate": safe_pass_runs / total_runs,
        "field_accuracy": {f: field_correct[f] / total_runs for f in FIELDS},
        "field_failures": field_failures,
        "flaky_case_ids": [r["id"] for r in case_records if r["flaky"]],
    }
