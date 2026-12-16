"""CLI entry point for the extraction reliability eval harness."""
from __future__ import annotations

import argparse
import json
import os

from eval_harness.models import get_extractor
from eval_harness.report import render_markdown
from eval_harness.runner import load_cases, run


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reliability eval harness for a field-extraction agent."
    )
    parser.add_argument(
        "--model", default="stub", choices=["stub", "anthropic", "gemini"],
        help="Extraction backend (default: stub, runs offline with no key).",
    )
    parser.add_argument("--cases", default="data/cases.jsonl", help="Path to the JSONL dataset.")
    parser.add_argument(
        "--runs", type=int, default=1,
        help="Runs per case; use >1 to measure flakiness on non-deterministic backends.",
    )
    parser.add_argument("--limit", type=int, default=None, help="Only evaluate the first N cases.")
    parser.add_argument("--temperature", type=float, default=0.0, help="LLM sampling temperature.")
    parser.add_argument("--out", default="reports", help="Output directory for the report.")
    args = parser.parse_args()

    cases = load_cases(args.cases)
    if args.limit:
        cases = cases[: args.limit]

    extractor_kwargs = {"temperature": args.temperature} if args.model != "stub" else {}
    extractor = get_extractor(args.model, **extractor_kwargs)
    # Name the exact model in the report, so results can be traced to it.
    backend = args.model if args.model == "stub" else f"{args.model}: {extractor.model.model}"

    results = run(extractor, cases, runs=args.runs)
    report_md = render_markdown(results, backend=backend)

    os.makedirs(args.out, exist_ok=True)
    report_path = os.path.join(args.out, "report.md")
    results_path = os.path.join(args.out, "results.json")
    with open(report_path, "w", encoding="utf-8") as handle:
        handle.write(report_md)
    with open(results_path, "w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=2)

    summary = results["summary"]
    print(f"[{args.model}] cases={summary['n_cases']} runs/case={summary['runs_per_case']}")
    print(f"  exact pass rate   : {100 * summary['exact_pass_rate']:.0f}%")
    print(f"  lenient pass rate : {100 * summary['lenient_pass_rate']:.0f}%")
    print(f"  safe pass rate    : {100 * summary['safe_pass_rate']:.0f}%")
    if summary["flaky_case_ids"]:
        print(f"  flaky cases       : {', '.join(summary['flaky_case_ids'])}")
    print(f"  report -> {report_path}")


if __name__ == "__main__":
    main()
