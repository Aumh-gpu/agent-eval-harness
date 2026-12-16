"""Extractors: things that turn one messy email into a field dict.

All backends share the same ``.extract(text) -> dict`` interface:

- ``StubExtractor``  -- offline, deterministic, regex-based. Deliberately
  imperfect so the harness has real failures to analyze with no API key.
- ``LLMExtractor``   -- wraps an Anthropic or Gemini model via the task prompt.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

from . import task


class StubExtractor:
    """A naive, rule-based extractor. Its failures are the point, not a bug.

    It is strong on well-formatted fields (ISO dates, symbol-prefixed money,
    letter-prefixed order ids) and weak everywhere real emails get messy:
    non-ASCII names, spelled-out amounts, European decimal commas, signoffs
    it does not recognize, negation. That spread is what makes the failure
    taxonomy worth reading.
    """

    name = "stub"

    def extract(self, text: str) -> dict:
        return {
            "order_id": self._order_id(text),
            "customer_name": self._name(text),
            "email": self._email(text),
            "amount": self._amount(text),
            "currency": self._currency(text),
            "order_date": self._date(text),
            "issue_type": self._issue(text),
        }

    def _order_id(self, text):
        m = re.search(r"\b([A-Z]{2,4}-?\d{3,6})\b", text)
        return m.group(1) if m else None

    def _name(self, text):
        # Only recognizes an English signoff followed by a Capitalized name.
        m = re.search(
            r"(?:regards|thanks|sincerely|best),?\s*\n?\s*([A-Z][a-z]+ [A-Z][a-z]+)",
            text,
            re.I,
        )
        return m.group(1) if m else None

    def _email(self, text):
        m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
        return m.group(0) if m else None

    def _amount(self, text):
        m = re.search(r"[$€£]\s?([\d,]+(?:\.\d{2})?)", text)
        if m:
            return m.group(1)
        m = re.search(r"\b(\d+(?:\.\d{2})?)\s?(?:USD|EUR|GBP)\b", text)
        return m.group(1) if m else None

    def _currency(self, text):
        for sym, code in (("$", "USD"), ("€", "EUR"), ("£", "GBP")):
            if sym in text:
                return code
        m = re.search(r"\b(USD|EUR|GBP)\b", text)
        return m.group(1) if m else None

    def _date(self, text):
        m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
        if m:
            return m.group(1)
        m = re.search(r"\b(\d{1,2}/\d{1,2}/\d{4})\b", text)
        return m.group(1) if m else None

    def _issue(self, text):
        low = text.lower()
        for keyword, label in (
            ("refund", "refund"),
            ("ship", "shipping"),
            ("deliver", "shipping"),
            ("broken", "defect"),
            ("defect", "defect"),
            ("damaged", "defect"),
            ("charge", "billing"),
            ("bill", "billing"),
            ("cancel", "cancellation"),
        ):
            if keyword in low:
                return label
        return "other"


class AnthropicModel:
    """Thin wrapper over the Anthropic Messages API returning completion text."""

    name = "anthropic"

    def __init__(self, model=None, temperature=0.0, max_tokens=512):
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError(
                "The 'anthropic' package is required for the LLM backend: "
                "pip install anthropic"
            ) from exc
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("Set ANTHROPIC_API_KEY to use the Anthropic backend.")
        self._client = anthropic.Anthropic()
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
        self.temperature = temperature
        self.max_tokens = max_tokens

    def complete(self, prompt: str) -> str:
        message = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(b.text for b in message.content if getattr(b, "type", None) == "text")


class GeminiModel:
    """Thin wrapper over the Gemini generateContent REST API (standard library only)."""

    name = "gemini"
    _URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self, model=None, temperature=0.0):
        self.api_key = os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            raise RuntimeError("Set GEMINI_API_KEY to use the Gemini backend.")
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        self.temperature = temperature

    def complete(self, prompt: str) -> str:
        body = json.dumps({
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            # No output-token cap: the model's thinking tokens count against it.
            "generationConfig": {"temperature": self.temperature, "responseMimeType": "application/json"},
        }).encode("utf-8")
        request = urllib.request.Request(
            self._URL.format(model=self.model),
            data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
        )
        # Retry rate limits, server errors and timeouts; anything else is a real failure.
        for attempt in range(5):
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    data = json.load(response)
                break
            except urllib.error.HTTPError as exc:
                if exc.code not in (429, 500, 503) or attempt == 4:
                    raise
            except (TimeoutError, urllib.error.URLError):
                if attempt == 4:
                    raise
            time.sleep(5 * 2 ** attempt)
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))


class LLMExtractor:
    """Adapts any object with ``.complete(prompt) -> str`` to the task."""

    def __init__(self, model):
        self.model = model
        self.name = getattr(model, "name", "llm")

    def extract(self, text: str) -> dict:
        raw = self.model.complete(task.build_prompt(text))
        return task.parse_output(raw)


def get_extractor(name: str, **kwargs):
    """Factory: ``'stub'`` -> offline extractor; ``'anthropic'`` / ``'gemini'`` -> LLM-backed."""
    if name == "stub":
        return StubExtractor()
    if name == "anthropic":
        return LLMExtractor(AnthropicModel(**kwargs))
    if name == "gemini":
        return LLMExtractor(GeminiModel(**kwargs))
    raise ValueError(f"Unknown model backend: {name!r} (use 'stub', 'anthropic' or 'gemini')")
