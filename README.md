# Agent Reliability Eval Harness

A small, honest evaluation harness for an LLM agent that does one real task:
**extracting structured fields from messy customer emails.**

Most people ship the happy path. This project ships the *autopsy*: it runs the
agent over a labeled dataset, scores every field, and — the whole point —
**categorizes each failure** so you can see *why* the agent is wrong, not just
*that* it is wrong.

It runs out of the box with **zero setup and no API key**: an offline,
deterministic regex extractor stands in for the model, so the failure analysis
is real output, not a mock-up. Drop in a Gemini or Anthropic key to score a real
model against the same dataset and taxonomy. FINDINGS.md compares the regex
extractor with Gemini.

## Why this exists

A single pass/fail number hides the two most important questions about an
extraction agent:

- Did it **invent** a value that wasn't there? (dangerous — looks confident, is wrong)
- Did it have the value **right but in the wrong format**? (cheap to fix with a post-processor)

These are completely different problems with completely different fixes, and a
scalar accuracy metric buries both. This harness separates them.

## The failure taxonomy

Every predicted field falls into one of five buckets, compared against ground
truth after type-aware normalization (money, dates, currencies, ids, …):

| Category | Meaning |
|---|---|
| `correct` | Right value, right format. |
| `format_drift` | Right value, wrong surface form (`1,200.00` vs `1200.00`, `06/09/2024` vs `2024-06-09`). Passes *lenient* scoring. |
| `wrong_value` | Both present, genuinely different (grabbed the distractor email, mislabeled the issue). |
| `missing` | Ground truth had it; the agent returned null. |
| `hallucinated` | Ground truth had nothing; the agent invented a value. |

A case gets **exact pass** only if every field is `correct`, and **lenient
pass** if every field is `correct` or `format_drift`. The gap between the two
tells you how much of your failure is "truly wrong" vs. "just needs a formatter."

A case gets **safe pass** if no field is `hallucinated` or `wrong_value`:
nothing invented, nothing confidently wrong. Missing fields are allowed, because
a null is visible and a human can fill it in. This is the number to watch when
a wrong answer costs more than no answer.

## Quickstart

```powershell
# Offline, deterministic, no dependencies, no key:
python run.py

# Measure Gemini against the same dataset (no extra packages, needs a key):
$env:GEMINI_API_KEY = "..."
python run.py --model gemini --runs 3 --out reports/gemini

# Or an Anthropic model:
pip install -r requirements.txt
$env:ANTHROPIC_API_KEY = "sk-ant-..."
python run.py --model anthropic --runs 5

# Scorer tests (standard library only):
python -m unittest discover tests
```

Flags: `--model {stub,anthropic,gemini}` · `--runs N` (run each case N times to measure
flakiness) · `--cases PATH` · `--limit N` · `--temperature T` · `--out DIR`.
Set `GEMINI_MODEL` or `ANTHROPIC_MODEL` to choose the model id
(Gemini defaults to `gemini-2.5-flash`, which works on a free key).

Each run writes `reports/report.md` (human-readable) and `reports/results.json`
(every run of every case, for deeper analysis).

## Why `--runs` matters

A deterministic extractor passes or fails the same way every time. A real LLM
does not: it can pass a case 3 times out of 5 on identical input. That is a
reliability bug a single run would hide, so the harness runs each case `N` times
and flags the **flaky** cases — the ones that pass sometimes and fail others.

## Repo layout

```
agent-eval-harness/
  run.py                 # CLI entry point
  data/cases.jsonl       # 12 labeled messy-email cases
  eval_harness/
    task.py              # the task: field schema, prompt, output parsing
    models.py            # StubExtractor (offline) + Gemini and Anthropic backends
    scoring.py           # normalization + the five-way failure taxonomy
    runner.py            # orchestrate runs, aggregate, detect flakiness
    report.py            # render the Markdown report
  tests/test_scoring.py  # tests for the scorer, including the bugs FINDINGS.md found
  reports/               # report.md (stub) and gemini/report.md, committed as evidence
  FINDINGS.md            # the honest writeup: what broke, why, and what I'd fix
```

## Read this first

**[`FINDINGS.md`](FINDINGS.md)** is the real deliverable — an honest analysis of
where the regex extractor and Gemini fail (Gemini gave different answers to the
same email at temperature 0), including the cases where the *scorer itself*
made a defensible-but-wrong call. Finding the limits of your own evaluation is
the job.
