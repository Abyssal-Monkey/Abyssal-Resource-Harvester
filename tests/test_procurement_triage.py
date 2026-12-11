import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from procurement_triage import triage_notice


class ProcurementTriageTests(unittest.TestCase):
    def setUp(self):
        self.base = {
            "title": "M.V. Chimacum drydocking and vessel inspections",
            "summary": "Hull, sea valve and tank inspections; mechanical repair.",
            "url": "https://wsdot.wa.gov/business-wsdot/contracts/search-contracting-opportunities",
            "status": "Open",
            "deadline": "2027-01-12",
            "location": "Washington, Pacific Northwest",
            "official_source": True,
            "scope_document_reviewed": False,
            "requires_prime_contractor": True,
            "individual_eligibility_confirmed": False,
        }

    def test_relevant_large_notice_is_teaming_lead(self):
        score, decision, reasons = triage_notice(self.base, date(2026, 12, 10))
        self.assertEqual(decision, "TEAMING_LEAD")
        self.assertGreaterEqual(score, 40)
        self.assertTrue(any("subcontracting" in reason for reason in reasons))

    def test_expired_notice_is_not_pursued(self):
        item = {**self.base, "deadline": "2026-12-09"}
        score, decision, _ = triage_notice(item, date(2026, 12, 10))
        self.assertEqual((score, decision), (0, "EXPIRED"))

    def test_closed_notice_is_not_pursued(self):
        item = {**self.base, "status": "Awarded"}
        score, decision, _ = triage_notice(item, date(2026, 12, 10))
        self.assertEqual((score, decision), (0, "CLOSED"))

    def test_unofficial_or_non_https_source_rejected(self):
        item = {**self.base, "url": "http://example.com"}
        score, decision, _ = triage_notice(item, date(2026, 12, 10))
        self.assertEqual((score, decision), (0, "REJECT"))

    def test_solo_eligibility_not_assumed(self):
        item = {**self.base, "requires_prime_contractor": False}
        _, decision, reasons = triage_notice(item, date(2026, 12, 10))
        self.assertEqual(decision, "VERIFY")
        self.assertTrue(any("eligibility is not confirmed" in reason for reason in reasons))


if __name__ == "__main__":
    unittest.main()
