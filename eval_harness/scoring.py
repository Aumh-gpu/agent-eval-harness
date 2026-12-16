"""Compare predicted fields to ground truth and categorize every outcome.

The five-way taxonomy is the heart of the project. A scalar accuracy number
hides the difference between an agent that *invents* data and one that has the
value right but in the wrong format -- very different problems. Normalization
is type-aware so "right value, wrong surface form" is detected as drift rather
than counted as a hard error.
"""
from __future__ import annotations

import re
from datetime import date, datetime

from .task import FIELDS, FIELD_KIND

CORRECT = "correct"
FORMAT_DRIFT = "format_drift"
WRONG_VALUE = "wrong_value"
MISSING = "missing"
HALLUCINATED = "hallucinated"

# The non-correct outcomes, in report order.
FAILURE_CATEGORIES = [MISSING, HALLUCINATED, WRONG_VALUE, FORMAT_DRIFT]

_DATE_FORMATS = [
    "%Y-%m-%d",
    "%B %d, %Y",
    "%b %d, %Y",
    "%B %d %Y",
    "%b %d %Y",
    "%d %B %Y",
    "%d %b %Y",
]
_CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP"}


def _present(value) -> bool:
    """A field counts as present if it is a non-empty, non-"null" value."""
    if value is None:
        return False
    s = str(value).strip()
    return s != "" and s.lower() != "null"


def _money_number(s: str) -> str:
    """Turn '1,200.00', '1.200,00' or '250,00' into a plain '1200.00'-style number."""
    num = re.sub(r"[^\d.,]", "", s)
    if "," in num and "." in num:
        # Whichever separator comes last is the decimal point.
        if num.rfind(",") > num.rfind("."):
            num = num.replace(".", "").replace(",", ".")
        else:
            num = num.replace(",", "")
    elif "," in num:
        # A comma followed by exactly two final digits is a decimal comma.
        num = num.replace(",", ".") if re.search(r",\d{2}$", num) else num.replace(",", "")
    return num


def _slash_date(s: str) -> str:
    """Read a d/m/Y or m/d/Y date, but only when just one reading is a real date.

    06/09/2024 could be June 9 or 6 September, so it is left as-is and can't be
    confirmed as a match. 05/18/2024 can only be May 18.
    """
    a, b, year = (int(x) for x in s.split("/"))
    readings = set()
    for month, day in ((a, b), (b, a)):
        try:
            readings.add(date(year, month, day).isoformat())
        except ValueError:
            pass
    return readings.pop() if len(readings) == 1 else s.lower()


def normalize(value, kind: str):
    """Reduce a raw value to a canonical form for its type, or None if absent."""
    if not _present(value):
        return None
    s = str(value).strip()
    if kind == "money":
        try:
            return f"{float(_money_number(s)):.2f}"
        except ValueError:
            return s.lower()
    if kind == "currency":
        return _CURRENCY_SYMBOLS.get(s, s.upper())
    if kind == "date":
        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", s):
            return _slash_date(s)
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        return s.lower()
    if kind in ("email", "id"):
        return s.lower().replace(" ", "")
    # name, enum, and any fallback: collapse whitespace, case-insensitive.
    return re.sub(r"\s+", " ", s).strip().lower()


def compare_field(expected, predicted, kind: str) -> str:
    """Classify one predicted field against ground truth into the taxonomy."""
    exp_present = _present(expected)
    pred_present = _present(predicted)

    if not exp_present and not pred_present:
        return CORRECT
    if not exp_present and pred_present:
        return HALLUCINATED
    if exp_present and not pred_present:
        return MISSING

    norm_exp = normalize(expected, kind)
    norm_pred = normalize(predicted, kind)
    if norm_exp == norm_pred:
        # Same meaning. Correct only if the raw surface form also matches.
        if str(expected).strip() == str(predicted).strip():
            return CORRECT
        return FORMAT_DRIFT
    return WRONG_VALUE


def score_case(expected: dict, predicted: dict) -> dict:
    """Score a single case: per-field categories plus pass flags."""
    expected = expected or {}
    predicted = predicted or {}
    fields = {
        f: compare_field(expected.get(f), predicted.get(f), FIELD_KIND[f])
        for f in FIELDS
    }
    categories = set(fields.values())
    return {
        "fields": fields,
        "exact_pass": categories <= {CORRECT},
        "lenient_pass": categories <= {CORRECT, FORMAT_DRIFT},
        # No silent errors: nothing invented, nothing confidently wrong.
        # Missing fields and format drift are visible or cheap to fix.
        "safe_pass": not categories & {HALLUCINATED, WRONG_VALUE},
    }
