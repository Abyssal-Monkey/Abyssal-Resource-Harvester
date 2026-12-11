# Abyssal Resource Harvester

A small, auditable first step toward a self-sustaining resource-discovery system aimed at **paid remote research and data work** plus open-source bounties.

## What it does now

- Fetches a public JSON feed of open-source bounty listings.
- Rejects missing, invalid, timezone-free, future-dated, or excessively old feed timestamps before publishing a new snapshot (48h max age).
- Captures amount, issue URL, age, competing PR count, repository activity, and escrow notes.
- Separates opportunities into `REVIEW`, `VERIFY`, `STALE_CHECK`, `LOW_PRIORITY`, `UNVERIFIED`, and `REJECT`.
- When dollar amounts are missing, still promotes recent low-competition active repos to `VERIFY` so they are not invisible.
- Applies explicit human-reviewed decisions in `data/seed-triage.json` after feed classification.
- Collects secondary bounty sources, remote job-board research/data matches, and ranks manually collected remote leads.
- **Promotes the strongest job-board research candidates into the remote inbox** so discovery feeds triage instead of dying in a dump file.
- Writes JSON, CSV, Markdown digests, and a single **income action digest**.
- Runs manually or daily through GitHub Actions.

## Income focus (what actually matters)

Right now the highest-probability path to cash is **remote research / data / pricing / market intelligence work**, not open-source bounties (most current bounty listings lack machine-readable amounts).

1. Job boards are collected → strongest research matches are auto-promoted into `data/remote_opportunity_inbox.json`.
2. Run the pipeline (or let Actions do it) → read `data/income_action_digest.md`.
3. Open the top VERIFY items on the live platform, confirm funded payment + scope, then apply only when clean.
4. Use the demo reports in `research/` and the template in `templates/` as proof of work samples.
5. Keep adding strong public leads you personally inspect into the inbox with honest dimension scores.

## What it deliberately does not do

- It does not claim bounties, comment on GitHub, submit code, or contact maintainers.
- It does not treat an advertised amount as guaranteed money.
- It does not spend money, use paid APIs (except optional SAM.gov key), or require credentials for the core path.
- It does not run code from the repositories it monitors.
- It does not scrape login-walled marketplaces or auto-apply.

## Run it

Requires Python 3.10+ and network access. No third-party Python packages are required.

```bash
python harvester.py
python secondary_bounty_collector.py
python service_triage.py
python remote_job_board_collector.py
python promote_job_board_candidates.py
python remote_opportunity_pipeline.py
python income_action_digest.py
```

Outputs appear in `data/`:
- `latest.json` / `opportunities.csv` / `digest.md` — primary bounty snapshot
- `remote_opportunity_shortlist.json` / `.csv` — ranked remote leads
- `remote_job_board_candidates.json` / `.csv` — public job-board research matches
- `remote_opportunity_inbox.json` — scored inbox (manual + auto-promoted)
- `income_action_digest.md` — **start here each day**
- dated snapshots and secondary sources

Run the local tests with:

```bash
python -m unittest discover -s tests -v
```

## Run it automatically on GitHub

1. Repository Settings → Actions → General: allow GitHub Actions to run.
2. Start the workflow manually from Actions, or wait for the daily 13:17 UTC schedule.
3. Optional: add repository secret `SAM_API_KEY` to enable the SAM.gov collector.
4. The workflow writes collected outputs back to the repository.

## Make the repo public (recommended)

Settings → General → Danger Zone → Change visibility → Public.  
This makes Actions logs and digests easier to share and review.

## Current primary bounty source

`https://muhib-karim.github.io/bounty-radar/bounties.json`

Always open the linked issue and verify status, acceptance criteria, and real payout terms. The harvester is a triage aid only.

## Secondary and remote sources

- Secondary bounty collector (Daily Bug Bounties style public dataset)
- Remote job boards: We Work Remotely, Himalayas, Jobicy, Remotive (attribution required; internal discovery only)
- Auto-promotion of strongest job-board research matches into the scored inbox
- Manual remote opportunity inbox + scoring model
- Optional SAM.gov research/data notices

## Next modules (roadmap)

- Outcome logging (applied / won / paid) to improve scoring weights
- Lightweight proposal templates tuned to the demo reports already in `research/`
- Stronger signal extraction from bounty issue bodies when amountUsd is absent
- More high-quality remote research sources with strict rate limits and attribution
