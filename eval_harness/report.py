"""Render aggregated run results as a human-readable Markdown report."""
from __future__ import annotations

from .scoring import CORRECT
from .task import FIELDS

_MAX_EXAMPLES = 6


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def render_markdown(results: dict, backend: str) -> str:
    """Build the full Markdown report string from a runner result."""
    summary = results["summary"]
    out: list[str] = []

    out.append(f"# Extraction eval report — `{backend}` backend")
    out.append("")
    out.append(
        f"- Cases: **{summary['n_cases']}**  ·  "
        f"Runs per case: **{summary['runs_per_case']}**  ·  "
        f"Total runs: **{summary['total_runs']}**"
    )
    out.append(f"- Exact pass rate (every field correct): **{_pct(summary['exact_pass_rate'])}**")
    out.append(f"- Lenient pass rate (format drift allowed): **{_pct(summary['lenient_pass_rate'])}**")
    out.append(
        "- Safe pass rate (nothing invented or confidently wrong; gaps allowed): "
        f"**{_pct(summary['safe_pass_rate'])}**"
    )
    if summary["flaky_case_ids"]:
        out.append(
            "- Flaky cases (passed some runs, failed others): "
            f"**{', '.join(summary['flaky_case_ids'])}**"
        )
    out.append("")

    out.append("## Per-field accuracy")
    out.append("")
    out.append("| Field | Accuracy | Missing | Hallucinated | Wrong value | Format drift |")
    out.append("|---|---|---|---|---|---|")
    for field in FIELDS:
        fails = summary["field_failures"][field]
        out.append(
            f"| `{field}` | {_pct(summary['field_accuracy'][field])} | "
            f"{fails['missing']} | {fails['hallucinated']} | "
            f"{fails['wrong_value']} | {fails['format_drift']} |"
        )
    out.append("")

    out.append("## Example failures")
    out.append("")
    out.append("_First run of each failing case (up to six shown)._")
    out.append("")
    shown = 0
    for record in results["cases"]:
        first_run = record["runs"][0]
        bad = {f: c for f, c in first_run["score"]["fields"].items() if c != CORRECT}
        if not bad:
            continue
        shown += 1
        if shown > _MAX_EXAMPLES:
            break
        snippet = " ".join(record["text"].split())[:150]
        out.append(f"### Case `{record['id']}`")
        out.append(f"> {snippet}…")
        out.append("")
        out.append("| Field | Expected | Predicted | Category |")
        out.append("|---|---|---|---|")
        for field, category in bad.items():
            expected = record["expected"].get(field)
            predicted = first_run["predicted"].get(field)
            out.append(f"| `{field}` | {expected!r} | {predicted!r} | **{category}** |")
        out.append("")

    return "\n".join(out)
