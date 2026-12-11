import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from sam_opportunity_collector import collect, normalize_notice

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)


class SamOpportunityCollectorTests(unittest.TestCase):
    def notice(self, **updates):
        row = {
            "noticeId": "abc123", "title": "Market research and data analysis support",
            "uiLink": "https://sam.gov/opp/abc123/view", "active": "Yes",
            "type": "Solicitation", "postedDate": "2026-12-10",
            "responseDeadLine": "2026-12-20T17:00:00+00:00",
            "fullParentPathName": "AGENCY.OFFICE", "naicsCode": "541720",
            "placeOfPerformance": {"city": {"name": "Washington"}, "state": {"code": "DC"}, "country": {"code": "USA"}},
        }
        row.update(updates)
        return row

    def test_normalizes_active_notice_without_assuming_remote(self):
        row = normalize_notice(self.notice(), NOW, "market research")
        self.assertEqual(row["notice_id"], "abc123")
        self.assertEqual(row["remote_status"], "unknown; verify statement of work")
        self.assertTrue(row["human_review_required"])
        self.assertIsNone(row["budget_amount"])

    def test_inactive_and_award_notices_are_excluded(self):
        self.assertIsNone(normalize_notice(self.notice(active="No"), NOW, "research"))
        self.assertIsNone(normalize_notice(self.notice(type="Award Notice"), NOW, "research"))

    def test_expired_deadline_is_excluded(self):
        self.assertIsNone(normalize_notice(self.notice(responseDeadLine="2026-12-01T00:00:00Z"), NOW, "research"))

    def test_missing_api_key_skips_without_failing(self):
        result = collect(None, now=NOW)
        self.assertEqual(result["status"], "skipped_missing_api_key")
        self.assertEqual(result["count"], 0)

    def test_api_key_never_appears_in_output(self):
        fake = [self.notice()]
        with patch("sam_opportunity_collector.fetch_keyword", return_value=fake) as mocked:
            result = collect("secret-test-key", now=NOW)
        self.assertEqual(result["count"], 1)
        self.assertNotIn("secret-test-key", str(result))
        self.assertEqual(mocked.call_count, 6)


if __name__ == "__main__":
    unittest.main()
