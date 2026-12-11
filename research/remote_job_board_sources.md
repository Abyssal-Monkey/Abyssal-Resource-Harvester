# Remote job-board source collector

## Purpose
Collect relevant research, data, analysis, pricing, and intelligence roles from four independent publishers into an internal JSON/CSV feed. This supplements the manually reviewed paid-project inbox; it does not replace it.

## Sources and permitted use
- **We Work Remotely:** public RSS at https://weworkremotely.com/remote-jobs.rss. Its publisher explicitly permits use of the feed with attribution and links back to original postings.
- **Himalayas:** public RSS at https://himalayas.app/jobs/rss. Credit Himalayas and preserve each job URL. Its terms prohibit onward distribution to other job boards/aggregators. This collector is for the repository owner's private internal research only.
- **Jobicy:** public API at https://jobicy.com/api/jobs?count=100. No key required. Preserve source attribution and original URL. Respect its minimum one-hour interval between polling passes.
- **Remotive:** public API at https://remotive.com/api/remote-jobs. Results are delayed by 24 hours. Credit Remotive and link to the original listing. Do not republish to third-party job aggregators or use the feed to collect signups. Keep requests to no more than four per day.

## Operation
Run:
```bash
python remote_job_board_collector.py
```

Outputs:
- `data/remote_job_board_candidates.json`
- `data/remote_job_board_candidates.csv`

The collector filters titles/descriptions for research, analyst, data, market intelligence, competitor intelligence, pricing, due diligence, evaluation, and related terms. It retains source, original URL, posting date, location text, employment type, salary text, and a short description. It deliberately does not convert a generic remote label into worldwide eligibility or treat salary text as guaranteed payment.

## Limits
- These are job-board leads, not verified contracts or paid client work.
- Original listing must be opened before relying on status, country eligibility, employer identity, payment, or scope.
- Feed errors are isolated per source; one unavailable publisher does not stop the others.
- No login automation, scraping of restricted pages, applications, outreach, or account creation.
- This is an internal private research tool. Do not expose or syndicate the collected records to third-party job boards.
