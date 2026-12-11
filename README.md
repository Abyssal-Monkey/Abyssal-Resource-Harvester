# Abyssal Resource Harvester

A small, auditable first step toward a self-sustaining resource-discovery system.

## What it does now

- Fetches a public JSON feed of open-source bounty listings.
- Rejects missing, invalid, timezone-free, future-dated, or more-than-24-hour-old feed timestamps before publishing a new snapshot.
- Captures amount, issue URL, age, competing PR count, repository activity, and escrow notes.
- Separates opportunities into `REVIEW`, `VERIFY`, `STALE_CHECK`, `LOW_PRIORITY`, `UNVERIFIED`, and `REJECT`.
- Applies explicit human-reviewed decisions in `data/seed-triage.json` after feed classification. These overrides prevent a listing from being reconsidered merely because a feed's payout metadata changes.
- Writes JSON, CSV, and a Markdown digest.
- Can run manually or daily through GitHub Actions.

## What it deliberately does not do

- It does not claim bounties, comment on GitHub, submit code, or contact maintainers.
- It does not treat an advertised amount as guaranteed money.
- It does not spend money, use paid APIs, or require credentials.
- It does not run code from the repositories it monitors.

## Run it

Requires Python 3.10+ and network access. No third-party Python packages are required.

```bash
python harvester.py
```

Outputs appear in `data/`:
- `latest.json`: full machine-readable snapshot
- `opportunities.csv`: spreadsheet-friendly records
- `digest.md`: triage report
- `snapshot-YYYY-MM-DD.json`: dated archive

Run the local tests with:

```bash
python -m unittest discover -s tests -v
```

## Run it automatically on GitHub

1. Create a new public or private GitHub repository.
2. Upload the contents of this folder, including `.github/workflows/harvest.yml`.
3. In repository Settings → Actions → General, allow GitHub Actions to run.
4. Start the workflow manually from Actions. It is also scheduled daily at 13:17 UTC.
5. The workflow writes collected outputs back to the repository using the workflow's `GITHUB_TOKEN`.

The scheduled job is not active until the files are uploaded to a repository and Actions are enabled. GitHub Actions usage is subject to GitHub's current plan limits and policies.

## Current source

`https://muhib-karim.github.io/bounty-radar/bounties.json`

The feed reports its own generated timestamp. Always open the linked issue and verify:
- the issue remains open;
- the maintainer accepts the proposed contribution;
- acceptance criteria are clear and achievable;
- payout terms and escrow are real and available;
- no rule prohibits AI assistance or requires hardware testing.

The harvester is a triage aid, not a substitute for checking the issue itself. Manual decisions in `data/seed-triage.json` take precedence over the feed's automated classification.

## Secondary bounty discovery source\n\n`secondary_bounty_collector.py` adds a separately stored discovery feed from the Daily Bug Bounties public dataset. It checks the dataset repository's latest commit timestamp (maximum age 48 hours), retains only open, non-archived HTTPS listings, and writes `data/secondary_bounty_candidates.json` plus a CSV. Source-reported payout type, payer verification, and prior-payment fields are explicitly labeled as claims; payment and eligibility remain unverified. Security audit programs are separated as specialist opportunities and must not be confused with ordinary research/data-service work. The secondary source does not overwrite the primary harvester snapshot.\n\n## Next modules

The intended design is modular. Future collectors can add:
- paid research and data-collection contracts;
- grants and infrastructure credits;
- public procurement and contract notices;
- paid bug bounties and OSS contribution rewards;
- customer/problem signals for a productized research service.

Each new source should have its own parser, provenance, freshness timestamp, and confidence rules.


## Research and data-service experiment

The first earning experiment focuses on web research, market research, fact-checking, document research, data collection, data cleanup, and spreadsheet work.

- Add permitted, publicly sourced candidate listings to `data/service_inbox.json`.
- Run `python service_triage.py` to rank them into `PRIORITY`, `REVIEW`, `VERIFY`, `LOW_PRIORITY`, or `REJECT`.
- Results are written to `data/service_shortlist.json`.
- Human-only tasks, calls, physical presence, private-account access, credentials, and explicit AI prohibitions are rejected.
- A listed price is not proof of payment. Client identity, payment protection, scope, and acceptance criteria must be checked before work begins.

Initial public discovery starting points (open and inspect listings manually; no marketplace scraping or applications are automated):

- Upwork web research: https://www.upwork.com/freelance-jobs/web-research/
- Upwork data collection: https://www.upwork.com/freelance-jobs/data-collection/

The scanner does not scrape those marketplaces or bypass login, bot controls, or terms. Candidate records must be gathered through permitted means and reviewed before entering the inbox. No accounts, applications, client contact, purchases, or contracts are created by this system.


## Remote paid-demand research

The remote-income research workstream is separate from the software-bounty collector. It focuses on non-physical, remotely deliverable research and data services.

- `research/remote_paid_demand_scan_2026-12-11.md`: dated scan of buyer-posted remote research opportunities, including scope, budget, competition, buyer-history signals, and unresolved payment/eligibility questions.
- `research/demo_us_remote_bookkeeping_pricing_2026-12-11.md`: completed example of a sourced competitor-pricing report using five providers' own public pricing pages.
- `research/remote_opportunity_scoring_model.md`: evidence-weighted 100-point triage rubric, hard-stop rules, and worked scores for the observed buyer listings.
- `templates/competitor_pricing_intelligence_brief.md`: reusable report structure for future client work.

The demonstration is not a claim of client experience or a market-wide price survey. It records public prices, separates facts from unknowns, and explicitly limits the conclusions. No applications, buyer outreach, purchases, or contracts are made by this workflow.


## Remote opportunity intake pipeline

`remote_opportunity_pipeline.py` normalizes and triages permitted, manually collected remote research/data leads. It retains source provenance, rejects stale or ineligible records, removes URL-tracking duplicates, applies a conservative evidence score, and writes JSON plus CSV outputs.

Run it with:

```bash
python remote_opportunity_pipeline.py
```

Input: `data/remote_opportunity_inbox.json`. Outputs: `data/remote_opportunity_shortlist.json` and `data/remote_opportunity_shortlist.csv`. See `research/remote_opportunity_intake_pipeline.md` for the schema, hard stops, source strategy, and limitations. This is not an automated marketplace scraper and never applies or contacts buyers.


## SAM.gov research/data notice discovery

`sam_opportunity_collector.py` searches the official SAM.gov API for recent research/data-related federal notices. It requires the repository Actions secret `SAM_API_KEY`; without it, the collector safely records a skipped state. See `research/sam_gov_collector.md`. SAM notices are not assumed to be remote or suitable for an individual.
