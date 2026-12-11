#!/usr/bin/env python3
"""
Abyssal Resource Harvester
Collects public opportunity listings, applies conservative evidence triage,
and writes JSON, CSV, and Markdown reports.

No API keys, paid services, browser cookies, or third-party Python packages.
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FEED_URL = os.environ.get(
    "BOUNTY_FEED_URL",
    "https://muhib-karim.github.io/bounty-radar/bounties.json",
)
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
STATUSES = ("REVIEW", "VERIFY", "STALE_CHECK", "LOW_PRIORITY", "UNVERIFIED", "REJECT")
STATUS_ORDER = {status: index for index, status in enumerate(STATUSES)}


def is_number(value: Any) -> bool:
    """Accept finite JSON numbers, but not booleans or numeric-looking strings."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def fetch_feed() -> dict:
    request = urllib.request.Request(
        FEED_URL,
        headers={"User-Agent": "AbyssalResourceHarvester/0.3 (+public opportunity monitoring)"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"Feed returned HTTP {response.status}")
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("bounties"), list):
        raise ValueError("Unexpected feed schema: expected object with bounties[]")
    return payload


def validate_feed_freshness(feed: dict, now: datetime | None = None, max_age_hours: int = 48) -> float:
    """Reject feeds without a valid, recent generatedAt timestamp; return age in hours.

    Max age relaxed to 48h so short upstream outages do not zero the entire pipeline.
    """
    raw_timestamp = feed.get("generatedAt")
    if not isinstance(raw_timestamp, str) or not raw_timestamp.strip():
        raise ValueError("Feed is missing generatedAt; refusing to treat undated data as current.")
    try:
        generated = datetime.fromisoformat(raw_timestamp.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"Feed generatedAt is not a valid ISO-8601 timestamp: {raw_timestamp!r}") from exc
    if generated.tzinfo is None:
        raise ValueError("Feed generatedAt must include a timezone.")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("Validation clock must include a timezone.")
    age_hours = (current.astimezone(timezone.utc) - generated.astimezone(timezone.utc)).total_seconds() / 3600
    if age_hours < -0.25:
        raise ValueError(f"Feed timestamp is more than 15 minutes in the future ({age_hours:.1f} hours).")
    if age_hours > max_age_hours:
        raise ValueError(f"Feed is stale ({age_hours:.1f} hours old; maximum is {max_age_hours} hours).")
    return max(0.0, age_hours)


def classify(item: dict) -> tuple[str, str]:
    """Conservative triage that still surfaces actionable signals when amount is missing."""
    amount = item.get("amountUsd")
    escrow = str(item.get("escrow") or "").lower()
    competition = item.get("openCompetingPrs")
    age = item.get("ageDays")
    repo_pushed = item.get("repoPushedDaysAgo")

    if "platform down" in escrow or "502" in escrow:
        return "REJECT", "Payout platform reported down; do not invest time until resolved."

    has_amount = is_number(amount) and amount > 0
    high_competition = isinstance(competition, int) and not isinstance(competition, bool) and competition >= 10
    old_listing = isinstance(age, int) and not isinstance(age, bool) and age > 30
    recent_repo = isinstance(repo_pushed, int) and not isinstance(repo_pushed, bool) and repo_pushed <= 7
    low_competition = isinstance(competition, int) and not isinstance(competition, bool) and competition <= 2
    young = isinstance(age, int) and not isinstance(age, bool) and age <= 14

    if not has_amount:
        # Still surface promising activity even without a machine-readable dollar amount.
        if high_competition:
            return "LOW_PRIORITY", "No machine-readable amount + high competing PRs; only inspect if highly relevant."
        if old_listing:
            return "STALE_CHECK", "No machine-readable amount and listing is old; re-check issue and maintainer activity."
        if recent_repo and low_competition and young:
            return "VERIFY", "No machine-readable amount, but recent repo activity, low competition, and young listing — verify reward and terms on the issue."
        if recent_repo or young:
            return "UNVERIFIED", "No valid machine-readable cash amount; recent signals exist — confirm reward and terms on the issue before any work."
        return "UNVERIFIED", "No valid machine-readable cash amount; confirm reward and terms on the issue."

    if "unknown" in escrow or "verify" in escrow:
        return "VERIFY", "Cash amount is listed, but escrow/payment terms need independent confirmation."
    if high_competition:
        return "LOW_PRIORITY", "High competing-PR count; inspect current activity before attempting."
    if old_listing:
        return "STALE_CHECK", "Listing is old; re-check issue status and maintainer activity."
    return "REVIEW", "Potential opportunity; inspect issue, acceptance criteria, and payout before work."


def normalize(item: dict, fetched_at: str) -> dict:
    status, reason = classify(item)
    return {
        "status": status,
        "reason": reason,
        "title": str(item.get("title") or ""),
        "organization": str(item.get("org") or ""),
        "repository": str(item.get("repo") or ""),
        "issue": item.get("issue", ""),
        "url": str(item.get("url") or ""),
        "amount_usd": item.get("amountUsd") if is_number(item.get("amountUsd")) else None,
        "age_days": item.get("ageDays") if isinstance(item.get("ageDays"), int) and not isinstance(item.get("ageDays"), bool) else None,
        "open_competing_prs": item.get("openCompetingPrs") if isinstance(item.get("openCompetingPrs"), int) and not isinstance(item.get("openCompetingPrs"), bool) else None,
        "escrow_evidence": str(item.get("escrow") or ""),
        "source": str(item.get("source") or ""),
        "repo_pushed_days_ago": item.get("repoPushedDaysAgo") if isinstance(item.get("repoPushedDaysAgo"), int) and not isinstance(item.get("repoPushedDaysAgo"), bool) else None,
        "fetched_at_utc": fetched_at,
    }


def apply_manual_triage(rows: list[dict], fetched_at: str) -> list[dict]:
    """Apply reviewed safety/eligibility decisions from data/seed-triage.json."""
    path = DATA / "seed-triage.json"
    if not path.exists():
        return rows
    try:
        seed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read manual triage file {path}: {exc}") from exc
    if not isinstance(seed, dict) or not isinstance(seed.get("opportunities", []), list):
        raise ValueError("Manual triage schema must contain opportunities[]")

    by_url = {row.get("url"): row for row in rows if row.get("url")}
    for manual in seed.get("opportunities", []):
        if not isinstance(manual, dict):
            continue
        url = str(manual.get("url") or "")
        status = manual.get("status")
        if not url or status not in STATUSES:
            continue
        target = by_url.get(url)
        if target is None:
            target = {
                "status": status,
                "reason": str(manual.get("reason") or "Manually triaged record."),
                "title": str(manual.get("title") or ""),
                "organization": str(manual.get("organization") or ""),
                "repository": str(manual.get("repository") or ""),
                "issue": manual.get("issue", ""),
                "url": url,
                "amount_usd": manual.get("amount_usd") if is_number(manual.get("amount_usd")) else None,
                "age_days": manual.get("age_days") if isinstance(manual.get("age_days"), int) else None,
                "open_competing_prs": manual.get("open_competing_prs") if isinstance(manual.get("open_competing_prs"), int) else None,
                "escrow_evidence": str(manual.get("escrow_evidence") or ""),
                "source": str(manual.get("source") or "manual-triage"),
                "repo_pushed_days_ago": manual.get("repo_pushed_days_ago"),
                "fetched_at_utc": fetched_at,
                "manual_only": True,
            }
            rows.append(target)
            by_url[url] = target
        else:
            target["status"] = status
            target["reason"] = str(manual.get("reason") or "Manually triaged record.")
            target["manual_only"] = False
        if manual.get("evidence_note"):
            target["evidence_note"] = str(manual["evidence_note"])
        target["manual_triage"] = True
    return rows


def sort_key(row: dict) -> tuple:
    amount = row.get("amount_usd")
    age = row.get("age_days")
    return (
        STATUS_ORDER.get(row.get("status"), len(STATUS_ORDER)),
        -amount if is_number(amount) else 0,
        age if isinstance(age, int) and not isinstance(age, bool) else 9999,
        str(row.get("title") or "").casefold(),
    )


def main() -> int:
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        feed = fetch_feed()
    except Exception as exc:
        print(f"Collection failed: {exc}", file=sys.stderr)
        return 2

    try:
        feed_age_hours = validate_feed_freshness(feed)
    except ValueError as exc:
        print(f"Collection rejected: {exc}", file=sys.stderr)
        return 4

    warnings = []
    rows = []
    for index, item in enumerate(feed["bounties"]):
        if not isinstance(item, dict):
            warnings.append(f"Skipped bounty at index {index}: expected an object.")
            continue
        rows.append(normalize(item, fetched_at))

    try:
        rows = apply_manual_triage(rows, fetched_at)
    except ValueError as exc:
        print(f"Manual triage failed: {exc}", file=sys.stderr)
        return 3

    rows.sort(key=sort_key)
    counts = {status: sum(1 for row in rows if row["status"] == status) for status in STATUSES}
    snapshot = {
        "generated_at_utc": fetched_at,
        "feed_generated_at": feed.get("generatedAt"),
        "feed_age_hours_at_collection": round(feed_age_hours, 2),
        "feed_url": FEED_URL,
        "count": len(rows),
        "status_counts": counts,
        "warnings": warnings,
        "opportunities": rows,
    }
    (DATA / "latest.json").write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    fields = list(dict.fromkeys(key for row in rows for key in row)) if rows else [
        "status", "reason", "title", "organization", "repository", "issue", "url",
        "amount_usd", "age_days", "open_competing_prs", "escrow_evidence", "source",
        "repo_pushed_days_ago", "fetched_at_utc", "manual_triage", "manual_only", "evidence_note",
    ]
    with (DATA / "opportunities.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# Public opportunity digest", "",
        f"- Collected: {fetched_at}",
        f"- Feed: {FEED_URL}",
        f"- Listings: {len(rows)}", "",
        "## Triage", "",
        f"- Review: {counts['REVIEW']}",
        f"- Verify payment terms: {counts['VERIFY']}",
        f"- Re-check stale listings: {counts['STALE_CHECK']}",
        f"- High competition: {counts['LOW_PRIORITY']}",
        f"- No confirmed cash amount: {counts['UNVERIFIED']}",
        f"- Rejected: {counts['REJECT']}", "",
        "> A listing is not proof of available funds. Confirm issue status, maintainer acceptance,",
        "> achievable criteria, and funded payout terms before committing effort.", "",
        "## Highest-priority review queue", "",
    ]
    queue = [row for row in rows if row["status"] in ("REVIEW", "VERIFY", "STALE_CHECK")]
    if not queue:
        lines.append("No listings currently meet the review queue rules.")
    else:
        for row in queue[:20]:
            amount = f"${row['amount_usd']:,.0f}" if is_number(row.get("amount_usd")) else "amount unverified"
            lines += [
                f"### [{row['title']}]({row['url']})",
                f"- Status: **{row['status']}** | Listed amount: {amount}",
                f"- Repository: `{row['organization']}/{row['repository']}` | Issue: {row['issue']}",
                f"- Age: {row['age_days']} days | Competing PRs: {row['open_competing_prs']}",
                f"- Evidence: {row['reason']} Escrow note: {row['escrow_evidence']}",
            ]
            if row.get("evidence_note"):
                lines.append(f"- Manual evidence: {row['evidence_note']}")
            lines.append("")
    if warnings:
        lines += ["## Collection warnings", ""] + [f"- {warning}" for warning in warnings] + [""]

    (DATA / "digest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    date_tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    (DATA / f"snapshot-{date_tag}.json").write_text(
        json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(json.dumps({
        "result": "success",
        "listings_collected": len(rows),
        "status_counts": counts,
        "feed_age_hours_at_collection": round(feed_age_hours, 2),
        "warnings": warnings,
        "outputs": ["data/latest.json", "data/opportunities.csv", "data/digest.md",
                    f"data/snapshot-{date_tag}.json"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
