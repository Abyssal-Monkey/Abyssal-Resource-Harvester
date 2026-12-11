#!/usr/bin/env python3
"""Freshness-checked secondary discovery feed. Listings remain unverified candidates."""
from __future__ import annotations
import csv, json, math, os, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FEED_URL = os.environ.get("DAILY_BUG_BOUNTIES_URL", "https://raw.githubusercontent.com/krishi-shah/dailybugbounties/main/data/bounties.json")
COMMITS_URL = "https://api.github.com/repos/krishi-shah/dailybugbounties/commits?path=data/bounties.json&per_page=1"
DATA = Path(__file__).resolve().parent / "data"
MAX_SOURCE_AGE_HOURS = 48

def fetch_json(url: str, accept: str = "application/json") -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "AbyssalResourceHarvester/0.3", "Accept": accept})
    with urllib.request.urlopen(req, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status} from {url}")
        return json.loads(response.read().decode("utf-8"))

def parse_timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing source update timestamp.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"Invalid ISO-8601 timestamp: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError("Source update timestamp must include timezone.")
    return parsed.astimezone(timezone.utc)

def source_updated_at(payload: Any) -> datetime:
    if not isinstance(payload, list) or not payload:
        raise ValueError("Could not establish source file update time.")
    try:
        return parse_timestamp(payload[0]["commit"]["committer"]["date"])
    except (KeyError, TypeError) as exc:
        raise ValueError("Unexpected GitHub commit response schema.") from exc

def validate_source_age(updated: datetime, now: datetime | None = None) -> float:
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("Validation clock must include timezone.")
    age = (current.astimezone(timezone.utc) - updated).total_seconds() / 3600
    if age < -0.25:
        raise ValueError("Source update timestamp is more than 15 minutes in the future.")
    if age > MAX_SOURCE_AGE_HOURS:
        raise ValueError(f"Source repository data is stale ({age:.1f} hours old).")
    return max(0.0, age)

def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

def normalize_records(payload: Any, fetched_at: str) -> tuple[list[dict], list[str]]:
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object containing category arrays.")
    rows, warnings = [], []
    for category, records in payload.items():
        if not isinstance(records, list):
            warnings.append(f"Ignored non-list category: {category}")
            continue
        for index, item in enumerate(records):
            if not isinstance(item, dict):
                warnings.append(f"Skipped {category}[{index}]: expected object.")
                continue
            if str(item.get("state", "")).upper() != "OPEN" or item.get("archived") is True:
                continue
            url = str(item.get("url") or item.get("link") or "")
            if not url.startswith("https://"):
                warnings.append(f"Skipped {category}[{index}]: missing HTTPS listing URL.")
                continue
            amount = item.get("amount_usd")
            rows.append({
                "title": str(item.get("title") or ""), "organization": str(item.get("owner") or ""),
                "category": str(category), "kind": str(item.get("kind") or category), "url": url,
                "listed_amount_usd": amount if is_number(amount) and amount > 0 else None,
                "payout_type": str(item.get("payout") or "unspecified"),
                "source_platforms": item.get("sources") if isinstance(item.get("sources"), list) else [],
                "source_updated_at": item.get("updated_at"), "deadline": item.get("deadline"),
                "kyc_required_claim": item.get("kyc") if isinstance(item.get("kyc"), bool) else None,
                "verified_payer_claim": item.get("verified_payer") if isinstance(item.get("verified_payer"), bool) else None,
                "paid_before_claim": item.get("paid_before") if is_number(item.get("paid_before")) else None,
                "source_claims_verified": False, "payment_verified": False, "eligibility_verified": False,
                "manual_review_required": True, "fetched_at_utc": fetched_at, "source_url": FEED_URL,
            })
    rows.sort(key=lambda row: (row["payout_type"] != "fiat", -(row["listed_amount_usd"] or 0), row["title"].casefold()))
    return rows, warnings

def main() -> int:
    try:
        payload = fetch_json(FEED_URL)
        updated = source_updated_at(fetch_json(COMMITS_URL, "application/vnd.github+json"))
        age = validate_source_age(updated)
        fetched = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rows, warnings = normalize_records(payload, fetched)
    except Exception as exc:
        print(f"Secondary source collection failed: {exc}", file=sys.stderr)
        return 2
    DATA.mkdir(exist_ok=True)
    result = {
        "generated_at_utc": fetched, "source_url": FEED_URL,
        "source_repository_updated_at": updated.isoformat(), "source_repository_age_hours": round(age, 2),
        "count": len(rows), "warnings": warnings,
        "limitations": ["Listings are source claims, not independently verified opportunities.",
          "Listed amounts do not prove funded escrow or payment.",
          "Verify eligibility, scope, deadlines, AI rules, and payment terms manually.",
          "Security audit programs require specialist skills and are not general research gigs."],
        "candidates": rows,
    }
    (DATA / "secondary_bounty_candidates.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    fields = list(rows[0]) if rows else ["title", "organization", "category", "kind", "url", "listed_amount_usd", "payout_type", "source_updated_at", "manual_review_required"]
    with (DATA / "secondary_bounty_candidates.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v, list) else v for k, v in row.items()})
    print(json.dumps({"result": "success", "count": len(rows), "source_repository_age_hours": round(age, 2),
                      "warnings": warnings, "outputs": ["data/secondary_bounty_candidates.json", "data/secondary_bounty_candidates.csv"]}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
