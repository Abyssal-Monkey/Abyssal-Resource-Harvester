# Remote opportunity scoring model

Version: 1.0  
Scope: remote, non-physical research, data, intelligence, and information-management work.

## Purpose

Rank buyer-posted opportunities by evidence quality and practical fit. The score is a triage aid, not a prediction of winning or payment.

## Scorecard (100 points)

| Dimension | Max | Scoring guidance |
|---|---:|---|
| Buyer evidence | 20 | 0: anonymous/unverifiable; 10: established platform profile; 15: visible prior spend/hiring; 20: relevant recent completed contracts or independently corroborated buyer |
| Scope clarity | 20 | 0: vague; 10: task and rough output stated; 15: deliverable, quantity and acceptance criteria; 20: all of those plus inputs and exclusions |
| Budget quality | 15 | 0: no budget; 5: budget present but implausible/ambiguous; 10: plausible fixed/hourly budget; 15: budget, milestones and payment protection clearly described |
| Freshness/activity | 15 | 0: closed/stale; 5: age uncertain; 10: recent and still open; 15: recent, active buyer, deadline/status corroborated |
| Eligibility and remote fit | 10 | 0: hard conflict; 5: unclear geography/credentials; 10: explicitly remote and applicant eligibility compatible |
| Competition | 10 | 0: extreme crowding; 5: moderate or unknown; 10: low competition or clear niche advantage |
| Repeat potential | 10 | 0: one-off with no adjacent work; 5: repeatable task; 10: recurring need or explicit ongoing relationship |

For competition, award fewer points as proposal count rises. If the platform does not disclose proposal count, mark it unknown and use 5 rather than guessing.

## Decision bands

- **80–100: PRIORITY_REVIEW** — strong enough to inspect in depth; still verify payment and fit.
- **65–79: VERIFY** — promising signal, material unknowns remain.
- **45–64: LOW_PRIORITY** — weak economics, competition, scope or buyer evidence.
- **0–44: REJECT_OR_STALE** — poor fit, closed, or insufficient evidence.

## Hard-stop rules

Regardless of score, do not mark an opportunity ready to apply if:
- it is closed, expired, or current availability cannot be established;
- the buyer requires onsite/physical work when the target is remote-only;
- location, work authorization, licensing, or other eligibility is incompatible or unresolved;
- the payment mechanism or contract terms cannot be understood;
- scope requires regulated professional work outside demonstrated qualifications;
- it requests unpaid speculative work beyond a small, bounded sample;
- it asks for prohibited conduct, deceptive reviews, spam, credential sharing, or platform-rule violations.

A score never overrides a hard stop.

## Evidence states

Every field must be one of:
- **Observed:** directly visible in the source, with URL and date checked.
- **Corroborated:** supported by an independent reliable source.
- **Inferred:** reasoned interpretation; explain the basis.
- **Unknown:** not established.

Do not transform an unknown into a positive assumption. Record the original source and the date checked.

## Example application to the 2026-12-11 scan

These are provisional scores from the public listing snapshots, not verified current application opportunities.

| Opportunity | Buyer /20 | Scope /20 | Budget /15 | Freshness /15 | Fit /10 | Competition /10 | Repeat /10 | Total | Triage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Upwork pricing comparison, $150 fixed | 15 | 13 | 10 | 15 | 10 | 3 | 5 | 71 | VERIFY |
| Freelancer local competitor research, AUD $250–750 | 5 | 17 | 10 | 14 | 10 | 1 | 5 | 62 | LOW_PRIORITY |
| Upwork investment research, $250 fixed | 8 | 18 | 10 | 0 | 10 | 3 | 7 | 56 | REJECT_OR_STALE |

### Why these scores are provisional

- Upwork pricing comparison: listing showed client history of $12K spent and 53 hires, recent activity, worldwide remote eligibility, 20–50 proposals, but ambiguity around calls/transcription and detailed scope.
- Freelancer competitor research: scope and budget were explicit, but 82 proposals were shown and buyer payment history was not established in the retrieved listing.
- Investment research: detailed scope and budget, but structured listing metadata showed a November 9 posting date, so current availability was not established on December 11.

## Required fields for future records

`source_url`, `source_name`, `observed_at`, `posted_at`, `status`, `buyer_name_or_id`, `buyer_evidence`, `problem`, `deliverable`, `scope_quantity`, `budget_amount`, `budget_currency`, `payment_terms`, `proposal_count`, `remote_status`, `eligibility`, `human_only_requirements`, `repeat_potential`, `score_dimensions`, `hard_stops`, `decision`, `unknowns`, `evidence_state`.

## Operational rule

A high score earns deeper review, not an application. The final gate is a human check of current listing status, platform payment protection, exact scope, location eligibility, and whether the work can be delivered honestly with the tools and evidence available.
