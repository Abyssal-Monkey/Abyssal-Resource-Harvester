import unittest
from datetime import datetime, timezone, timedelta

from remote_opportunity_pipeline import assess, canonical_url, process

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)


def good_listing(**updates):
    item = {
        "title": "Remote competitor pricing research",
        "source_name": "Example marketplace",
        "source_url": "https://example.com/projects/123?utm_source=mail",
        "observed_at_utc": "2026-12-11T11:00:00Z",
        "posted_at": "2026-12-10T10:00:00Z",
        "status": "open",
        "budget_amount": 250,
        "budget_currency": "USD",
        "remote_status": "remote",
        "eligibility": "worldwide",
        "payment_terms": "escrow available; not yet verified",
        "score_dimensions": {
            "buyer_evidence": 16, "scope_clarity": 18, "budget_quality": 12,
            "freshness_activity": 14, "remote_eligibility": 10,
            "competition": 6, "repeat_potential": 7,
        },
    }
    item.update(updates)
    return item


class RemoteOpportunityPipelineTests(unittest.TestCase):
    def test_canonical_url_removes_tracking_parameters(self):
        self.assertEqual(canonical_url("https://EXAMPLE.com/x?utm_source=a&id=2"),
                         "https://example.com/x?id=2")

    def test_rejects_non_https_or_credentials(self):
        self.assertIsNone(canonical_url("http://example.com/x"))
        self.assertIsNone(canonical_url("https://user:pass@example.com/x"))

    def test_stale_observation_is_hard_stopped(self):
        item = good_listing(observed_at_utc=(NOW - timedelta(days=31)).isoformat())
        row = assess(item, now=NOW)
        self.assertEqual(row["decision"], "REJECT_OR_REFRESH")
        self.assertEqual(row["score"], 0)

    def test_old_posting_is_stopped_even_if_recently_observed(self):
        item = good_listing(posted_at=(NOW - timedelta(days=31)).isoformat())
        row = assess(item, now=NOW)
        self.assertEqual(row["decision"], "REJECT_OR_REFRESH")

    def test_invalid_budget_is_not_used_as_score_evidence(self):
        row = assess(good_listing(budget_amount="250"), now=NOW)
        self.assertIsNone(row["budget_amount"])
        self.assertTrue(any("Invalid budget_amount" in reason for reason in row["reasons"]))

    def test_physical_work_is_rejected(self):
        row = assess(good_listing(physical_work_required=True), now=NOW)
        self.assertEqual(row["decision"], "REJECT_OR_REFRESH")

    def test_unknown_payment_terms_prevent_priority(self):
        item = good_listing(payment_terms="unknown")
        item["score_dimensions"]["buyer_evidence"] = 20
        row = assess(item, now=NOW)
        self.assertEqual(row["decision"], "VERIFY")

    def test_duplicate_urls_are_removed_but_distinct_ids_retained(self):
        a = good_listing()
        b = good_listing(source_url="https://example.com/projects/123?utm_campaign=other")
        c = good_listing(title="Another job", source_url="https://example.com/projects/456")
        result = process({"listings": [a, b, c]}, now=NOW)
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["duplicates_removed"], 1)

    def test_missing_timezone_is_hard_stopped(self):
        row = assess(good_listing(observed_at_utc="2026-12-11T11:00:00"), now=NOW)
        self.assertEqual(row["decision"], "REJECT_OR_REFRESH")

    def test_invalid_inbox_shape_raises(self):
        with self.assertRaises(ValueError):
            process({"listings": {}}, now=NOW)


if __name__ == "__main__":
    unittest.main()
