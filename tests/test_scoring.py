"""Tests for the scorer bugs found in FINDINGS.md. Run: python -m unittest discover tests"""
import unittest

from eval_harness.scoring import (
    FORMAT_DRIFT,
    WRONG_VALUE,
    compare_field,
    score_case,
)


class MoneyNormalization(unittest.TestCase):
    def test_european_decimal_comma_is_drift_not_wrong(self):
        # c12: "€250,00" is 250.00, not 25000.00.
        self.assertEqual(compare_field("250.00", "250,00", "money"), FORMAT_DRIFT)

    def test_european_thousands_and_decimal(self):
        self.assertEqual(compare_field("1200.00", "1.200,00", "money"), FORMAT_DRIFT)

    def test_us_thousands_comma_still_drift(self):
        self.assertEqual(compare_field("1200.00", "1,200.00", "money"), FORMAT_DRIFT)
        self.assertEqual(compare_field("1200.00", "1,200", "money"), FORMAT_DRIFT)

    def test_different_amounts_still_wrong(self):
        self.assertEqual(compare_field("250.00", "25000.00", "money"), WRONG_VALUE)


class DateNormalization(unittest.TestCase):
    def test_unambiguous_month_first(self):
        self.assertEqual(compare_field("2024-05-18", "05/18/2024", "date"), FORMAT_DRIFT)

    def test_unambiguous_day_first(self):
        self.assertEqual(compare_field("2024-05-18", "18/05/2024", "date"), FORMAT_DRIFT)

    def test_ambiguous_slash_date_is_not_accepted(self):
        # c10: 06/09/2024 is June 9 (US) or 6 September (most of Europe).
        # The scorer can't confirm which, so it must not count as a match.
        self.assertEqual(compare_field("2024-06-09", "06/09/2024", "date"), WRONG_VALUE)

    def test_same_day_both_ways_is_not_ambiguous(self):
        self.assertEqual(compare_field("2024-05-05", "05/05/2024", "date"), FORMAT_DRIFT)


class SafePass(unittest.TestCase):
    EXPECTED = {"order_id": "AB-1", "email": "a@b.com"}

    def test_missing_field_is_still_safe(self):
        score = score_case(self.EXPECTED, {"order_id": "AB-1"})
        self.assertFalse(score["exact_pass"])
        self.assertTrue(score["safe_pass"])

    def test_hallucinated_field_is_not_safe(self):
        score = score_case({}, {"order_id": "TRK-884512"})
        self.assertFalse(score["safe_pass"])

    def test_wrong_value_is_not_safe(self):
        score = score_case(self.EXPECTED, {"order_id": "AB-1", "email": "support@x.com"})
        self.assertFalse(score["safe_pass"])


if __name__ == "__main__":
    unittest.main()
