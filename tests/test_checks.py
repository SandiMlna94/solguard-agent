"""Basic tests: scoring logic, verdict bands, mock archetypes, error paths.
Run: python3 -m unittest discover -s tests -v
"""
import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from solguard.checks import TokenSnapshot, analyze, check_pool_age
from solguard.mock_data import MOCK_TOKENS
from solguard.providers import ProviderError, get_snapshot


class TestArchetypes(unittest.TestCase):
    def test_healthy_is_aman(self):
        r = analyze(MOCK_TOKENS["healthy"])
        self.assertEqual(r.verdict, "AMAN")
        self.assertGreaterEqual(r.score, 75)

    def test_suspicious_is_waspada(self):
        r = analyze(MOCK_TOKENS["suspicious"])
        self.assertEqual(r.verdict, "WASPADA")

    def test_dangerous_is_berbahaya(self):
        r = analyze(MOCK_TOKENS["dangerous"])
        self.assertEqual(r.verdict, "BERBAHAYA")
        self.assertLess(r.score, 45)

    def test_ordering(self):
        scores = [analyze(MOCK_TOKENS[k]).score
                  for k in ("healthy", "suspicious", "dangerous")]
        self.assertEqual(scores, sorted(scores, reverse=True))


class TestHonesty(unittest.TestCase):
    def test_missing_data_is_unknown_not_pass(self):
        r = analyze(TokenSnapshot(address="x"))
        self.assertTrue(all(c.status == "UNKNOWN" for c in r.checks))
        self.assertLess(r.score, 100)  # unknown still costs points

    def test_pool_age_fixed_now(self):
        t = TokenSnapshot(address="x", pool_created_at="2026-12-01T00:00:00Z")
        now = datetime(2026, 12, 11, tzinfo=timezone.utc)
        self.assertEqual(check_pool_age(t, now=now).status, "WARN")


class TestProviders(unittest.TestCase):
    def test_mock_unknown_address_errors(self):
        with self.assertRaises(ProviderError):
            get_snapshot("NotARealAddress", mode="mock")

    def test_live_without_key_errors(self):
        old = os.environ.pop("COINGECKO_API_KEY", None)
        try:
            with self.assertRaises(ProviderError):
                get_snapshot("Whatever", mode="live")
        finally:
            if old is not None:
                os.environ["COINGECKO_API_KEY"] = old


if __name__ == "__main__":
    unittest.main()
