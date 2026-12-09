import unittest

from service_triage import score_listing


class ServiceTriageEvidenceGateTests(unittest.TestCase):
    def base_listing(self):
        return {
            "url": "https://example.com/job",
            "task_type": "data_collection",
            "fixed_price_usd": 30,
            "estimated_hours": None,
            "clear_deliverable": False,
            "client_payment_verified": False,
        }

    def test_price_alone_does_not_qualify_for_review(self):
        score, decision, reasons = score_listing(self.base_listing())
        self.assertEqual(decision, "VERIFY")
        self.assertTrue(any("Deliverable needs clarification" in reason for reason in reasons))
        self.assertTrue(any("payment history not independently verified" in reason for reason in reasons))

    def test_unclear_scope_blocks_review_even_if_client_is_verified(self):
        listing = self.base_listing()
        listing["client_payment_verified"] = True
        listing["estimated_hours"] = 2
        score, decision, reasons = score_listing(listing)
        self.assertEqual(decision, "VERIFY")

    def test_unverified_client_blocks_review_even_if_scope_is_clear(self):
        listing = self.base_listing()
        listing["clear_deliverable"] = True
        listing["estimated_hours"] = 2
        score, decision, reasons = score_listing(listing)
        self.assertEqual(decision, "VERIFY")

    def test_fully_supported_high_value_listing_can_be_priority(self):
        listing = self.base_listing()
        listing.update({
            "fixed_price_usd": 100,
            "estimated_hours": 2,
            "clear_deliverable": True,
            "client_payment_verified": True,
        })
        score, decision, reasons = score_listing(listing)
        self.assertEqual(decision, "PRIORITY")
        self.assertGreaterEqual(score, 75)

    def test_ai_prohibition_is_rejected(self):
        listing = self.base_listing()
        listing["ai_prohibited"] = True
        score, decision, reasons = score_listing(listing)
        self.assertEqual(decision, "REJECT")


if __name__ == "__main__":
    unittest.main()
