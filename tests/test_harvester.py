import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import harvester


class HarvesterTests(unittest.TestCase):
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
        payload = {"generatedAt": "test", "bounties": [None, {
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


if __name__ == "__main__":
    unittest.main()
