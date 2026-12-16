# Findings

What the harness found on 12 labeled emails, for two extractors:

- **`stub`**: an offline regex extractor (`python run.py`), report in
  [`reports/report.md`](reports/report.md).
- **Gemini** (`gemini-2.5-flash`, temperature 0, every email run 3 times):
  `python run.py --model gemini --runs 3 --out reports/gemini`, report in
  [`reports/gemini/report.md`](reports/gemini/report.md).

## Side by side

| Metric | Regex stub | Gemini 2.5 Flash |
|---|---|---|
| Exact pass (every field correct) | 25% | **75%** |
| Lenient pass (format drift allowed) | 25% | **81%** |
| Safe pass (nothing invented or confidently wrong) | 58% | **89%** |
| Flaky cases (same email, different answers) | 0 of 12 | **3 of 12** |

Gemini fixes nearly everything the regex got wrong: names, the forwarded
email (c08), negation (c06), and the tracking number it no longer passes off
as an order id (c03). Its name, email, order id and date fields are 100%
correct. But it brings a problem the regex never had.

## Gemini: what it still gets wrong

All 9 failing runs, out of 36:

| Case | Runs failed | What happened | Category |
|---|---|---|---|
| c07 | 3 of 3 | "twelve hundred dollars" left as null (once the currency too) | `missing` |
| c05 | 2 of 3 | Labeled `defect` instead of `refund` | `wrong_value` |
| c09 | 2 of 3 | Praise ("shipping was super fast") labeled a `shipping` issue | `wrong_value` |
| c04 | 2 of 3 | `89` instead of `89.00` | `format_drift` |

### 1. Same input, different answer, at temperature 0

c04, c05 and c09 each got different answers on identical runs, even at
temperature 0, the setting that is supposed to make output repeatable. In
practice it doesn't guarantee that. **A single run would have reported
c09 as a pass, or as a fail, depending on luck.** This is exactly what
`--runs` exists to catch, and why a one-shot eval of an LLM can't be trusted.

### 2. Its failures are mostly the honest kind

The one consistent miss, c07, is a null, not a guess. The prompt asks for
digits and the email spells the amount out in words, so the model declined
rather than invent. That counts against accuracy but not against safety,
which is why safe pass (89%) is well above exact pass (75%).

### 3. Half the unsafe runs come from a label I had already doubted

Of the 4 unsafe runs, 2 are c05: a cracked screen *and* a refund request,
labeled `refund`. The stub section below already calls this label a judgment
call presented as ground truth, and Gemini split 2 to 1 on it. The fair
reading is that the dataset, not the model, is wrong there. The other 2 are
c09, which is a real model error: it took praise for a complaint.

## The regex stub in detail

The rest of this file is the analysis of the offline extractor, which is
where the failure categories were first worked out.

### Headline

| Metric | Result |
|---|---|
| Field-level accuracy (63 of 84 fields correct) | **75%** |
| Safe pass (nothing invented or confidently wrong; gaps allowed) | **58%** (7 / 12) |
| Lenient pass (every field correct or format drift) | **25%** (3 / 12) |
| Exact pass (every field correct) | **25%** (3 / 12) |
| Flaky cases over 3 runs | 0 (expected: the stub is deterministic) |

**The most important number is the gap between 75% and 25%.** Field accuracy
looks respectable. Record accuracy does not, because one bad field spoils a
whole record, and errors spread across cases instead of piling up in a few.
A dashboard that reported "75% accurate" would be telling the truth and still
misleading anyone who has to act on whole records.

**The second most important is safe pass, 58%.** It asks a different
question: if a human reviews every null, could this record be trusted? In 5 of
12 cases the answer is no, because the extractor gave a confident answer that
is wrong.

### Failures by category

21 field-level failures:

| Category | Count | Where |
|---|---|---|
| `missing` | 9 | names ×5, dates ×2, amount, currency |
| `format_drift` | 6 | amounts ×5, date |
| `wrong_value` | 5 | issue type ×3, email, date |
| `hallucinated` | 1 | order id |

### 1. Frequency is not severity

The most common failure (`missing`) is the safest: a null is visible, so a
downstream system can ask a human. The failures that matter most are rare and
silent:

- **c03, hallucinated order id.** The email contains a tracking number,
  `TRK-884512`, and no order number. The extractor reports the tracking number
  as the order id. Anything that acts on that id (a refund, a lookup) acts on
  the wrong thing, confidently.
- **c08, wrong customer email.** A forwarded message starts with
  `support@company.com`. The extractor takes the first address it sees and
  would reply to the company's own support inbox instead of the customer.

This is why the harness reports a **safe pass rate**: a case passes only if no
field is `hallucinated` or `wrong_value`. Missing fields and format drift are
allowed, because they are visible or cheap to fix. Safe pass is deliberately
not a weighted score: any weights would be made up, while "did it say
something false?" has a clear answer.

### 2. Names are the weakest field (58%)

All five name misses come from one brittle assumption, that a name follows an
English signoff and is two Capitalized ASCII words. Each miss breaks that
assumption differently:

| Case | Why the rule missed |
|---|---|
| c03 | Single name (`- Dave`) |
| c04 | Non-ASCII letter (`Müller`) |
| c06 | Self-introduction (`I'm Robert Lee`), not a signoff |
| c07 | Initial (`T. Nguyen`) |
| c12 | Non-English signoff (`Vielen Dank`) |

This is the textbook case for an LLM over rules: each fix is another regex,
and the long tail never ends.

### 3. Keyword classification ignores meaning

`issue_type` fails 3 times, and two of them are about meaning, not syntax:

- **c06:** "No charge was taken yet" contains `charge`, so a cancellation
  is labeled `billing`. Negation is invisible to keyword matching.
- **c09:** "the shipping was super fast" is praise, labeled as a `shipping`
  complaint.

### 4. Format drift is cheap to fix but never the only problem

6 of 21 failures are format drift (`1,500.00` vs `1500.00`, `05/18/2024`
vs `2024-05-18`). A small post-processor would fix all six, yet it would flip
**zero** cases to a pass: every case with drift also has a real error. Fixing
formats is worth doing; it does not fix reliability.

## The scorer had bugs too

An eval is only as trustworthy as its scorer. The first version of this one
made wrong calls, and two are now fixed, each with a test in
[`tests/test_scoring.py`](tests/test_scoring.py):

- **Fixed: c12, European decimal comma.** The email says `€250,00`. The
  extractor returned `250,00`, the right value in European notation, but the
  scorer stripped the comma, read it as `25000.00` and scored `wrong_value`.
  The scorer now treats a final comma with two digits as a decimal point, and
  c12's amount scores as `format_drift`.
- **Fixed: c10, ambiguous date.** `06/09/2024` is June 9 in the US and 6
  September in most of Europe. The scorer silently assumed the US reading, so
  c10 got a lenient pass it hadn't earned. It now accepts a slash date only
  when just one reading is a real date (`05/18/2024` can only be May 18). An
  ambiguous date can't be confirmed, so it scores `wrong_value`. That is why
  the lenient pass rate fell from 33% to 25%: the old number was too generous.

Still open:

- **Single-label issue types.** c05 says the product is defective *and* asks
  for a refund. It is labeled `refund`, which is a judgment call presented as
  ground truth.
- **Strict name matching.** `T Nguyen` vs `T. Nguyen` would score as
  `wrong_value`, though most people would call it correct.

## Next

In priority order:

1. **Fix the c05 label.** Allow both `refund` and `defect`, then rerun Gemini
   to see how much of its unsafe rate was really the dataset's fault.
2. **More runs, more models.** 3 runs found 3 flaky cases; 10 would show how
   often each one flips. Comparing another model (Gemini Pro, Claude) on the
   same cases is one flag away.
3. **Grow the dataset.** 12 cases show the categories; ~100 would make the
   rates mean something. Add the hard kinds deliberately: forwarded threads,
   several orders in one email, non-English messages, negation.
4. **Spelled-out amounts.** Decide whether "twelve hundred dollars" should be
   extracted, then say so in the prompt; right now the model and the label
   disagree about the task.
