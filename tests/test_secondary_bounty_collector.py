import unittest
from datetime import datetime, timezone
import secondary_bounty_collector as collector

class SecondaryCollectorTests(unittest.TestCase):
    def test_freshness_and_timezone(self):
        now = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
        self.assertEqual(collector.validate_source_age(datetime(2026, 12, 10, 0, tzinfo=timezone.utc), now), 12.0)
        with self.assertRaisesRegex(ValueError, "stale"):
            collector.validate_source_age(datetime(2026, 12, 7, 0, tzinfo=timezone.utc), now)
        with self.assertRaisesRegex(ValueError, "timezone"):
            collector.parse_timestamp("2026-12-10T10:00:00")

    def test_only_open_non_archived_https_records(self):
        payload = {"security": [
            {"state":"OPEN","url":"https://example.org/a","title":"Open","amount_usd":100,"payout":"crypto"},
            {"state":"CLOSED","url":"https://example.org/b"},
            {"state":"OPEN","archived":True,"url":"https://example.org/c"},
            {"state":"OPEN","url":"http://example.org/d"}]}
        rows, warnings = collector.normalize_records(payload, "now")
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["payment_verified"])
        self.assertFalse(rows[0]["source_claims_verified"])
        self.assertTrue(rows[0]["manual_review_required"])
        self.assertEqual(len(warnings), 1)

    def test_malformed_category_and_amount(self):
        rows, warnings = collector.normalize_records({
            "security":[{"state":"OPEN","url":"https://example.org/a","amount_usd":"500"}],
            "metadata":"not-a-list"}, "now")
        self.assertIsNone(rows[0]["listed_amount_usd"])
        self.assertTrue(warnings)

if __name__ == "__main__":
    unittest.main()
