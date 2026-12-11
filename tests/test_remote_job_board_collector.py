import json
import unittest
from remote_job_board_collector import (
    clean, relevant, rss_records, jobicy_records, remotive_records, collect
)


class RemoteJobBoardCollectorTests(unittest.TestCase):
    def test_relevant_research_listing_is_kept(self):
        self.assertTrue(relevant("Market Research Analyst", "Competitor pricing and data analysis"))
        self.assertFalse(relevant("Warehouse Associate", "Physical work onsite"))

    def test_rss_parser_keeps_source_link_and_attribution(self):
        xml = b"""<?xml version="1.0"?><rss><channel><item>
        <title>Remote Research Analyst</title><link>https://example.org/job/1</link>
        <description>Market research and competitor analysis</description>
        <pubDate>Fri, 11 Dec 2026 09:00:00 GMT</pubDate>
        </item></channel></rss>"""
        rows = rss_records("Example RSS", xml)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_url"], "https://example.org/job/1")
        self.assertTrue(rows[0]["attribution_required"])
        self.assertIn("Unknown", rows[0]["eligibility"])

    def test_jobicy_parser_normalizes_public_record(self):
        payload = json.dumps({"jobs": [{
            "jobTitle": "Data Research Analyst", "url": "https://jobicy.com/jobs/1",
            "companyName": "Example", "jobGeo": "Anywhere", "jobDescription": "Research market data",
            "pubDate": "2026-12-11T09:00:00Z", "jobType": "contract", "annualSalary": "$50k"
        }]}).encode()
        rows = jobicy_records(payload)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_name"], "Jobicy")

    def test_remotive_parser_normalizes_location_restriction(self):
        payload = json.dumps({"jobs": [{
            "title": "Business Intelligence Analyst", "url": "https://remotive.com/remote-jobs/1",
            "company_name": "Example", "candidate_required_location": "Worldwide",
            "description": "Analyze market data and prepare research", "publication_date": "2026-12-11T09:00:00Z",
            "job_type": "contract", "salary": "$30/hour"
        }]}).encode()
        rows = remotive_records(payload)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["location_text"], "Worldwide")

    def test_collect_continues_when_one_source_fails(self):
        def fake(url):
            if "weworkremotely" in url:
                raise RuntimeError("temporary failure")
            if "himalayas" in url:
                return b"<rss><channel></channel></rss>"
            if "jobicy" in url:
                return b'{"jobs":[]}'
            return b'{"jobs":[]}'
        result = collect(fetcher=fake)
        self.assertEqual(result["sources"]["We Work Remotely"]["status"], "error")
        self.assertEqual(result["sources"]["Himalayas"]["status"], "success")
        self.assertEqual(result["source_count"], 4)


if __name__ == "__main__":
    unittest.main()
