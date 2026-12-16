# Extraction eval report — `stub` backend

- Cases: **12**  ·  Runs per case: **1**  ·  Total runs: **12**
- Exact pass rate (every field correct): **25%**
- Lenient pass rate (format drift allowed): **25%**
- Safe pass rate (nothing invented or confidently wrong; gaps allowed): **58%**

## Per-field accuracy

| Field | Accuracy | Missing | Hallucinated | Wrong value | Format drift |
|---|---|---|---|---|---|
| `order_id` | 92% | 0 | 1 | 0 | 0 |
| `customer_name` | 58% | 5 | 0 | 0 | 0 |
| `email` | 92% | 0 | 0 | 1 | 0 |
| `amount` | 50% | 1 | 0 | 0 | 5 |
| `currency` | 92% | 1 | 0 | 0 | 0 |
| `order_date` | 67% | 2 | 0 | 1 | 1 |
| `issue_type` | 75% | 0 | 0 | 3 | 0 |

## Example failures

_First run of each failing case (up to six shown)._

### Case `c02`
> Order XY-9001 — item arrived damaged. I paid £1,200.00 on March 5, 2024. Please help. Regards, Mary Jane, mary@shop.co.uk…

| Field | Expected | Predicted | Category |
|---|---|---|---|
| `amount` | '1200.00' | '1,200.00' | **format_drift** |
| `order_date` | '2024-03-05' | None | **missing** |

### Case `c03`
> Hello, my package (tracking TRK-884512) never arrived. Where is it? - Dave, dave99@mail.com…

| Field | Expected | Predicted | Category |
|---|---|---|---|
| `order_id` | None | 'TRK-884512' | **hallucinated** |
| `customer_name` | 'Dave' | None | **missing** |
| `issue_type` | 'shipping' | 'other' | **wrong_value** |

### Case `c04`
> Rechnung for order DE-555: €89 charged on 05/18/2024. Need an invoice copy. Best, Hans Müller hans@firma.de…

| Field | Expected | Predicted | Category |
|---|---|---|---|
| `customer_name` | 'Hans Müller' | None | **missing** |
| `amount` | '89.00' | '89' | **format_drift** |
| `order_date` | '2024-05-18' | '05/18/2024' | **format_drift** |

### Case `c06`
> Hi team, I'm Robert Lee. My order RT-4521 is a cancellation — I changed my mind. No charge was taken yet. robert.lee@gmail.com…

| Field | Expected | Predicted | Category |
|---|---|---|---|
| `customer_name` | 'Robert Lee' | None | **missing** |
| `issue_type` | 'cancellation' | 'billing' | **wrong_value** |

### Case `c07`
> ORDER no. LM0099 (yes, no dash). Amount: twelve hundred dollars. Date ordered: Jan 3 2024. It's broken!! Refund NOW. — T. Nguyen, t.nguyen@fast.io…

| Field | Expected | Predicted | Category |
|---|---|---|---|
| `customer_name` | 'T. Nguyen' | None | **missing** |
| `amount` | '1200.00' | None | **missing** |
| `currency` | 'USD' | None | **missing** |
| `order_date` | '2024-01-03' | None | **missing** |

### Case `c08`
> Forwarded from support@company.com: customer order QW-3030, billed $75 on 2024-02-20, disputes the charge. Reply to jane.doe@client.org. Thanks, Jane …

| Field | Expected | Predicted | Category |
|---|---|---|---|
| `email` | 'jane.doe@client.org' | 'support@company.com' | **wrong_value** |
| `amount` | '75.00' | '75' | **format_drift** |
