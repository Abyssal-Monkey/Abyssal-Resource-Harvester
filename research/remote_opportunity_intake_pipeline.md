# Remote opportunity intake pipeline

## What this adds

`remote_opportunity_pipeline.py` turns a permitted, manually collected lead into a normalized record and a conservative shortlist. It writes both JSON and CSV outputs.

Run:

```bash
python remote_opportunity_pipeline.py
```

Input: `data/remote_opportunity_inbox.json`  
Outputs: `data/remote_opportunity_shortlist.json` and `data/remote_opportunity_shortlist.csv`

## Required record fields

- `title`
- `source_name`
- `source_url` (HTTPS only)
- `observed_at_utc` (ISO-8601 timestamp with timezone)

Recommended fields include `posted_at`, `status`, `budget_amount`, `budget_currency`, `remote_status`, `eligibility`, `payment_terms`, and the seven `score_dimensions`.

The score dimensions are buyer evidence (20), scope clarity (20), budget quality (15), freshness/activity (15), remote eligibility (10), competition (10), and repeat potential (10). Missing or malformed dimension scores default to zero, not an optimistic estimate.

## Hard stops and limits

- A record older than 30 days at observation time must be refreshed.
- A listing posted more than 30 days ago is rejected for refresh even if recently copied into the inbox.
- Expired, closed, cancelled, awarded, onsite, physical, AI-prohibited, or credential-sharing listings are rejected.
- Tracking parameters are removed for duplicate detection; meaningful query parameters are retained.
- Payment terms and applicant eligibility remain human verification gates.
- This is a triage pipeline, not an automated marketplace collector. It does not scrape, log in, bypass CAPTCHA, apply, contact buyers, or accept work.

## Source strategy notes

- SAM.gov's official Get Opportunities API is a possible future source for US federal notices, but GSA documentation says it requires an API key. No key is stored or requested by this code. The feed may contain procurements requiring a registered entity, specialist credentials, or non-remote delivery, so each notice needs human eligibility and scope review.
- UNDP directs suppliers to its Procurement Notices portal and UNGM. Its procurement FAQ says most notices are publicly available and payment terms are normally net 30 after invoice and performance. This does not establish that a particular notice is remote, open to an individual US-based contractor, or suitable for this project. Check the specific notice and its eligibility before intake.
- Marketplaces such as Upwork and Freelancer remain manual-review sources only unless a permitted API/feed is confirmed. No login automation or scraping is included.

## Validation

The unit tests cover URL normalization, duplicate removal, stale observations, old postings, malformed budgets, physical-work hard stops, unknown payment terms, missing timezone, and invalid inbox structure.
