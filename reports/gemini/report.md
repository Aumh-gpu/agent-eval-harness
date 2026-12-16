# Extraction eval report — `gemini: gemini-2.5-flash` backend

- Cases: **12**  ·  Runs per case: **3**  ·  Total runs: **36**
- Exact pass rate (every field correct): **75%**
- Lenient pass rate (format drift allowed): **81%**
- Safe pass rate (nothing invented or confidently wrong; gaps allowed): **89%**
- Flaky cases (passed some runs, failed others): **c04, c05, c09**

## Per-field accuracy

| Field | Accuracy | Missing | Hallucinated | Wrong value | Format drift |
|---|---|---|---|---|---|
| `order_id` | 100% | 0 | 0 | 0 | 0 |
| `customer_name` | 100% | 0 | 0 | 0 | 0 |
| `email` | 100% | 0 | 0 | 0 | 0 |
| `amount` | 86% | 3 | 0 | 0 | 2 |
| `currency` | 97% | 1 | 0 | 0 | 0 |
| `order_date` | 100% | 0 | 0 | 0 | 0 |
| `issue_type` | 89% | 0 | 0 | 4 | 0 |

## Example failures

_First run of each failing case (up to six shown)._

### Case `c05`
> Ticket: order GH-7788. Package is defective, screen cracked. Paid $300.00 on 2024-01-15. Refund please. Sincerely, Alice Wong alice.wong@corp.com…

| Field | Expected | Predicted | Category |
|---|---|---|---|
| `issue_type` | 'refund' | 'defect' | **wrong_value** |

### Case `c07`
> ORDER no. LM0099 (yes, no dash). Amount: twelve hundred dollars. Date ordered: Jan 3 2024. It's broken!! Refund NOW. — T. Nguyen, t.nguyen@fast.io…

| Field | Expected | Predicted | Category |
|---|---|---|---|
| `amount` | '1200.00' | None | **missing** |
