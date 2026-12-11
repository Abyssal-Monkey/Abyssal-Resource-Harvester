#!/usr/bin/env python3
"""Promote the strongest public job-board research candidates into the remote inbox.

This closes the gap between discovery (remote_job_board_collector) and triage
(remote_opportunity_pipeline). It does not scrape login walls, apply, or contact
anyone. It only converts public feed matches into inbox records with conservative
default scores so a human can still verify before any proposal.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CANDIDATES = DATA / "remote_job_board_candidates.json"
INBOX = DATA / "remote_opportunity_inbox.json"

# Strong research/data signals that justify inbox promotion.
STRONG_TERMS = (
    "market research", "competitive intelligence", "pricing research",
    "pricing analysis", "competitor analysis", "due diligence",
    "data collection", "data analyst", "research analyst",
    "research assistant", "business intelligence", "insights analyst",
    "research specialist", "secondary research", "desk research",
)
# Soft signals still useful but scored more conservatively.
SOFT_TERMS = (
    "research", "analyst", "analysis", "data", "pricing",
    "intelligence", "survey", "evaluation", "insights",
)
# Hard excludes even if title matches research terms.
EXCLUDE_TERMS = (
    "sales", "account executive", "business development", "bdr",
    "recruiter", "talent", "engineer", "developer", "software",
    "devops", "sre", "manager", "director", "vp ", "chief",
    "nurse", "driver", "warehouse", "onsite", "on-site",
)

MAX_PROMOTE = 12
MAX_AGE_DAYS = 14


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_date(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def canonical_key(url: str) -> str:
    try:
        parts = urlsplit(url.strip())
        path = re.sub(r"/{2,}", "/", parts.path or "/").rstrip("/") or "/"
        return f"{parts.scheme.lower()}://{parts.hostname.lower()}{path}"
    except Exception:
        return url.strip().rstrip("/")


def text_blob(item: dict[str, Any]) -> str:
    return " ".join(
        str(item.get(k) or "") for k in
        ("title", "description_excerpt", "company", "salary_text", "location_text")
    ).casefold()


def is_excluded(blob: str) -> bool:
    return any(term in blob for term in EXCLUDE_TERMS)


def strength(item: dict[str, Any]) -> tuple[int, str]:
    """Return (priority_score, reason). Higher is better."""
    title = str(item.get("title") or "").casefold()
    blob = text_blob(item)
    if is_excluded(blob):
        return -1, "excluded role type"

    score = 0
    reasons: list[str] = []

    strong_hits = [t for t in STRONG_TERMS if t in blob]
    soft_hits = [t for t in SOFT_TERMS if t in blob]
    if strong_hits:
        score += 40 + min(20, 5 * len(strong_hits))
        reasons.append(f"strong terms: {', '.join(strong_hits[:3])}")
    elif soft_hits:
        score += 15 + min(15, 3 * len(soft_hits))
        reasons.append(f"soft terms: {', '.join(soft_hits[:3])}")
    else:
        return -1, "no research/data signal"

    # Prefer fresher postings.
    posted = parse_date(item.get("posted_at"))
    observed = parse_date(item.get("observed_at_utc")) or utc_now()
    age_days = None
    if posted:
        age_days = max(0.0, (observed - posted).total_seconds() / 86400)
        if age_days > MAX_AGE_DAYS:
            return -1, f"older than {MAX_AGE_DAYS} days"
        if age_days <= 2:
            score += 20
            reasons.append("very fresh")
        elif age_days <= 7:
            score += 12
            reasons.append("fresh")
        else:
            score += 5
            reasons.append("acceptable age")
    else:
        score += 3
        reasons.append("posted_at unknown")

    salary = str(item.get("salary_text") or "").strip()
    if salary and salary.lower() not in {"", "not stated", "n/a"}:
        score += 10
        reasons.append("salary signal present")

    # Light preference for titles that look like research deliverables.
    if any(k in title for k in ("research", "analyst", "pricing", "intelligence", "data")):
        score += 8
        reasons.append("title match")

    return score, "; ".join(reasons)


def default_dimensions(priority: int) -> dict[str, int]:
    """Conservative dimension scores so the pipeline still requires human verify."""
    # Keep most dimensions modest; freshness and remote get a bit more credit.
    base = {
        "buyer_evidence": 6,
        "scope_clarity": 10 if priority >= 50 else 7,
        "budget_quality": 5,
        "freshness_activity": 12 if priority >= 50 else 8,
        "remote_eligibility": 8,
        "competition": 4,
        "repeat_potential": 5,
    }
    return base


def to_inbox_record(item: dict[str, Any], priority: int, reason: str) -> dict[str, Any]:
    title = str(item.get("title") or "").strip()
    url = str(item.get("source_url") or "").strip()
    company = str(item.get("company") or "").strip()
    observed = item.get("observed_at_utc") or utc_now().isoformat(timespec="seconds")
    posted = item.get("posted_at")
    salary = str(item.get("salary_text") or "").strip()
    location = str(item.get("location_text") or "").strip()
    eligibility = str(item.get("eligibility") or "Unknown; verify country and timezone restrictions")
    excerpt = str(item.get("description_excerpt") or "").strip()

    deliverable = excerpt[:400] if excerpt else (
        f"Research/data role: {title}" + (f" at {company}" if company else "")
    )

    return {
        "title": title,
        "source_name": str(item.get("source_name") or "job-board"),
        "source_url": url,
        "observed_at_utc": observed,
        "posted_at": posted,
        "status": "unknown",
        "budget_amount": None,
        "budget_currency": "USD",
        "remote_status": str(item.get("remote_status") or "Remote board listing; verify job-specific terms"),
        "eligibility": eligibility,
        "payment_terms": str(item.get("payment_terms") or "Not stated in feed; verify on original listing"),
        "buyer_evidence": (
            f"Public job-board listing from {item.get('source_name')}. "
            f"Company shown as '{company or 'unknown'}'. Salary text: '{salary or 'none'}'. "
            "This is not proof of funded payment."
        ),
        "deliverable": deliverable,
        "buyer_activity": f"Promoted from job-board feed. Location text: {location or 'none'}.",
        "score_dimensions": default_dimensions(priority),
        "onsite_required": False,
        "physical_work_required": False,
        "ai_prohibited": False,
        "credential_sharing_required": False,
        "evidence_note": (
            f"Auto-promoted from public job-board feed. Priority score {priority}. "
            f"Signals: {reason}. Human must open the live listing, confirm remote terms, "
            f"payment method, and scope before any proposal."
        ),
        "promoted_from_job_board": True,
        "promotion_priority": priority,
    }


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": 1, "listings": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a JSON object")
    if not isinstance(data.get("listings"), list):
        data["listings"] = []
    return data


def main() -> int:
    DATA.mkdir(exist_ok=True)
    if not CANDIDATES.exists():
        print(json.dumps({
            "result": "skipped",
            "reason": "no job-board candidates file; run remote_job_board_collector.py first",
        }, indent=2))
        return 0

    candidates = load_json(CANDIDATES)
    inbox = load_json(INBOX)

    existing_keys: set[str] = set()
    for row in inbox.get("listings", []):
        url = str(row.get("source_url") or "")
        if url:
            existing_keys.add(canonical_key(url))

    ranked: list[tuple[int, str, dict[str, Any]]] = []
    for item in candidates.get("listings", []):
        if not isinstance(item, dict):
            continue
        url = str(item.get("source_url") or "")
        if not url.startswith("https://"):
            continue
        key = canonical_key(url)
        if key in existing_keys:
            continue
        priority, reason = strength(item)
        if priority < 25:
            continue
        ranked.append((priority, reason, item))

    ranked.sort(key=lambda x: (-x[0], str(x[2].get("title") or "").casefold()))
    promoted: list[dict[str, Any]] = []
    for priority, reason, item in ranked[:MAX_PROMOTE]:
        record = to_inbox_record(item, priority, reason)
        key = canonical_key(record["source_url"])
        if key in existing_keys:
            continue
        existing_keys.add(key)
        promoted.append(record)

    if promoted:
        inbox.setdefault("listings", [])
        # Prepend so newest promotions are visible first.
        inbox["listings"] = promoted + list(inbox["listings"])
        inbox["schema_version"] = 1
        inbox["last_promotion_utc"] = utc_now().isoformat(timespec="seconds")
        inbox["last_promotion_count"] = len(promoted)
        INBOX.write_text(json.dumps(inbox, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(json.dumps({
        "result": "success",
        "candidates_scanned": len(candidates.get("listings", [])),
        "eligible_after_filters": len(ranked),
        "promoted": len(promoted),
        "inbox_total": len(inbox.get("listings", [])),
        "titles": [r["title"] for r in promoted],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
