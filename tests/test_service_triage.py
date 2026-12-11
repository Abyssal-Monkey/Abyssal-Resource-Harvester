import unittest
from datetime import date

from service_triage import score_listing


class RemoteIncomeTriageTests(unittest.TestCase):
    def base_listing(self):
        return {
            "url": "https://example.com/job",
            "task_type": "data_collection",
            "observed_at_utc": "2026-12-11",
            "remote": True,
            "fixed_price_usd": 100,
            "estimated_hours": 2,
            "clear_deliverable": True,
            "buyer_verified": True,
            "payment_protection_verified": True,
            "location_eligibility_confirmed": True,
        }

    def test_fully_supported_remote_job_is_ready_to_test(self):
        score, decision, reasons = score_listing(self.base_listing(), date(2026, 12, 11))
        self.assertEqual(decision, "READY_TO_TEST")
        self.assertGreaterEqual(score, 75)

    def test_missing_payment_protection_blocks_ready_status(self):
        listing = self.base_listing()
        listing["payment_protection_verified"] = False
        _, decision, _ = score_listing(listing, date(2026, 12, 11))
        self.assertEqual(decision, "REVIEW")

    def test_unclear_deliverable_blocks_ready_status(self):
        listing = self.base_listing()
        listing["clear_deliverable"] = False
        _, decision, reasons = score_listing(listing, date(2026, 12, 11))
        self.assertEqual(decision, "VERIFY")
        self.assertTrue(any("not clear" in reason for reason in reasons))

    def test_stale_listing_is_not_presented_as_active(self):
        listing = self.base_listing()
        listing["observed_at_utc"] = "2026-12-07"
        _, decision, _ = score_listing(listing, date(2026, 12, 11))
        self.assertEqual(decision, "STALE_CHECK")

    def test_physical_presence_is_rejected(self):
        listing = self.base_listing()
        listing["physical_presence"] = True
        _, decision, _ = score_listing(listing, date(2026, 12, 11))
        self.assertEqual(decision, "REJECT")

    def test_closed_listing_is_closed(self):
        listing = self.base_listing()
        listing["status"] = "filled"
        _, decision, _ = score_listing(listing, date(2026, 12, 11))
        self.assertEqual(decision, "CLOSED")

    def test_recurring_work_maps_to_repeatable_track(self):
        listing = self.base_listing()
        listing["task_type"] = "recurring_monitoring"
        listing["recurring_demand_evidence"] = True
        _, decision, reasons = score_listing(listing, date(2026, 12, 11))
        self.assertEqual(decision, "READY_TO_TEST")
        self.assertTrue(any("recurring buyer demand" in reason for reason in reasons))

    def test_digital_asset_requires_demand_evidence(self):
        listing = self.base_listing()
        listing["task_type"] = "niche_database_product"
        listing["buyer_demand_evidence"] = True
        _, decision, _ = score_listing(listing, date(2026, 12, 11))
        self.assertEqual(decision, "ASSET_SIGNAL")

    def test_non_https_source_is_rejected(self):
        listing = self.base_listing()
        listing["url"] = "http://example.com/job"
        _, decision, _ = score_listing(listing, date(2026, 12, 11))
        self.assertEqual(decision, "REJECT")


if __name__ == "__main__":
    unittest.main()
