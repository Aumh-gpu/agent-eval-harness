"""The extraction task: field schema, prompt, and output parsing.

Defining the task in one place keeps the dataset, the extractors, and the
scorer in agreement about exactly which fields exist and what they mean.
"""
from __future__ import annotations

import json
import re

FIELDS = [
    "order_id",
    "customer_name",
    "email",
    "amount",
    "currency",
    "order_date",
    "issue_type",
]

# Each field's "kind" drives type-aware normalization in scoring.py.
FIELD_KIND = {
    "order_id": "id",
    "customer_name": "name",
    "email": "email",
    "amount": "money",
    "currency": "currency",
    "order_date": "date",
    "issue_type": "enum",
}

ISSUE_TYPES = ["refund", "shipping", "defect", "billing", "cancellation", "other"]

PROMPT_TEMPLATE = """You extract structured data from a single customer email.

Return ONLY a JSON object (no prose, no code fence) with exactly these keys:
  order_id, customer_name, email, amount, currency, order_date, issue_type

Rules:
- Use null for any field the email does not contain. Do not guess.
- amount: digits only, no currency symbol or thousands separators (e.g. 1200.00).
- currency: 3-letter ISO code (USD, EUR, GBP).
- order_date: ISO format YYYY-MM-DD.
- issue_type: one of {issue_types}.

Email:
\"\"\"
{text}
\"\"\"
JSON:"""


def build_prompt(text: str) -> str:
    """Render the extraction prompt for a given email body."""
    return PROMPT_TEMPLATE.format(text=text, issue_types=", ".join(ISSUE_TYPES))


_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def parse_output(raw: str) -> dict:
    """Best-effort parse of raw model output into a field dict.

    Models often wrap JSON in prose or a code fence, so we grab the first
    ``{...}`` block. A parse failure returns ``{}`` rather than raising: an
    unparseable answer is a real failure mode (the scorer counts it as every
    field missing), not a crash.
    """
    if not raw:
        return {}
    match = _JSON_RE.search(raw)
    if not match:
        return {}
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {field: data.get(field) for field in FIELDS}
