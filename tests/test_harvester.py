import json
from datetime import date
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import harvester


class HarvesterTests(unittest.TestCase):
    def test_fresh_feed_timestamp_is_accepted(self):
        now = harvester.datetime(2026, 12, 8, 12, 0, tzinfo=harvester.timezone.utc)
        age = harvester.validate_feed_freshness(
            {"generatedAt": "2026-12-08T00:00:00Z"}, now=now
        )
        self.assertEqual(age, 12.0)

    def test_stale_feed_timestamp_is_rejected(self):
        now = harvester.datetime(2026, 12, 8, 12, 0, tzinfo=harvester.timezone.utc)
        with self.assertRaisesRegex(ValueError, "stale"):
            harvester.validate_feed_freshness(
                {"generatedAt": "2026-12-07T04:49:26.379Z"}, now=now
            )

    def test_missing_or_invalid_feed_timestamp_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing generatedAt"):
            harvester.validate_feed_freshness({})
        with self.assertRaisesRegex(ValueError, "valid ISO-8601"):
            harvester.validate_feed_freshness({"generatedAt": "yesterday"})

    def test_timezone_is_required_and_future_clock_skew_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "timezone"):
            harvester.validate_feed_freshness({"generatedAt": "2026-12-08T11:00:00"})
        now = harvester.datetime(2026, 12, 8, 12, 0, tzinfo=harvester.timezone.utc)
        with self.assertRaisesRegex(ValueError, "future"):
            harvester.validate_feed_freshness(
                {"generatedAt": "2026-12-08T12:30:00Z"}, now=now
            )

    def test_string_amount_is_unverified_not_sort_crash(self):
        row = harvester.normalize({"amountUsd": "250", "escrow": "funded"}, "now")
        self.assertEqual(row["status"], "UNVERIFIED")
        self.assertIsNone(row["amount_usd"])

    def test_manual_triage_overrides_live_classification(self):
        with tempfile.TemporaryDirectory() as directory:
            old_data = harvester.DATA
            try:
                harvester.DATA = Path(directory)
                harvester.DATA.mkdir(exist_ok=True)
                (harvester.DATA / "seed-triage.json").write_text(json.dumps({
                    "opportunities": [{
                        "status": "REJECT",
                        "reason": "AI coding agents are prohibited.",
                        "url": "https://github.com/example/project/issues/1",
                        "evidence_note": "Issue requires physical-device testing."
                    }]
                }), encoding="utf-8")
                rows = [harvester.normalize({
                    "title": "Example", "url": "https://github.com/example/project/issues/1",
                    "amountUsd": 500, "escrow": "funded"
                }, "now")]
                result = harvester.apply_manual_triage(rows, "now")
                self.assertEqual(result[0]["status"], "REJECT")
                self.assertTrue(result[0]["manual_triage"])
                self.assertIn("physical-device", result[0]["evidence_note"])
            finally:
                harvester.DATA = old_data


    def test_manual_only_record_is_retained_with_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            old_data = harvester.DATA
            try:
                harvester.DATA = Path(directory)
                harvester.DATA.mkdir(exist_ok=True)
                (harvester.DATA / "seed-triage.json").write_text(json.dumps({
                    "opportunities": [{
                        "status": "REJECT",
                        "reason": "Not eligible.",
                        "title": "Excluded issue",
                        "url": "https://github.com/example/project/issues/2",
                        "evidence_note": "The issue forbids automated contributions."
                    }]
                }), encoding="utf-8")
                rows = harvester.apply_manual_triage([], "now")
                self.assertEqual(len(rows), 1)
                self.assertTrue(rows[0]["manual_only"])
                self.assertIn("automated contributions", rows[0]["evidence_note"])
            finally:
                harvester.DATA = old_data

    def test_non_object_feed_items_are_skipped(self):
        payload = {"generatedAt": harvester.datetime.now(harvester.timezone.utc).isoformat(), "bounties": [None, {
            "title": "Valid", "amountUsd": 100, "escrow": "funded"
        }]}
        with tempfile.TemporaryDirectory() as directory:
            old_data = harvester.DATA
            try:
                harvester.DATA = Path(directory)
                harvester.DATA.mkdir(exist_ok=True)
                with patch.object(harvester, "fetch_feed", return_value=payload):
                    self.assertEqual(harvester.main(), 0)
                snapshot = json.loads((harvester.DATA / "latest.json").read_text())
                self.assertEqual(snapshot["count"], 1)
                self.assertEqual(len(snapshot["warnings"]), 1)
            finally:
                harvester.DATA = old_data


    def test_service_triage_prioritizes_clear_research_job(self):
        score, decision, reasons = __import__("service_triage").score_listing({
            "url": "https://example.com/job/1",
            "task_type": "web_research",
            "observed_at_utc": "2026-12-11",
            "remote": True,
            "fixed_price_usd": 80,
            "estimated_hours": 2,
            "clear_deliverable": True,
            "buyer_verified": True,
            "payment_protection_verified": True,
            "location_eligibility_confirmed": True,
        }, today=date(2026, 12, 11))
        self.assertEqual(decision, "READY_TO_TEST")
        self.assertGreaterEqual(score, 75)

    def test_service_triage_rejects_human_only_and_physical_work(self):
        triage = __import__("service_triage")
        for flag in ("requires_calls", "onsite", "physical_presence", "ai_prohibited", "human_only"):
            score, decision, _ = triage.score_listing({
                "url": "https://example.com/job/2", "task_type": "web_research", flag: True
            })
            self.assertEqual(decision, "REJECT", flag)

    def test_service_triage_requires_valid_source_and_supported_task(self):
        triage = __import__("service_triage")
        self.assertEqual(triage.score_listing({"task_type": "web_research"})[1], "REJECT")
        self.assertEqual(triage.score_listing({
            "url": "https://example.com/job/3", "task_type": "cold_calling"
        })[1], "LOW_PRIORITY")

if __name__ == "__main__":
    unittest.main()
