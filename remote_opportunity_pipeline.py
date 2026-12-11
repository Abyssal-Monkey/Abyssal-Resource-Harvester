#!/usr/bin/env python3
"""Normalize and triage permitted, manually collected remote-service leads.

No marketplace scraping, login automation, applications, outreach, or contracting.
Records must be collected through a source's permitted public interface and
must retain their original source URL and observation timestamp.
"""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
INBOX = DATA / "remote_opportunity_inbox.json"
JSON_OUT = DATA / "remote_opportunity_shortlist.json"
CSV_OUT = DATA / "remote_opportunity_shortlist.csv"
MAX_AGE_DAYS = 30
TRACKING_KEYS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "ref", "source"}
DIMENSIONS = {
    "buyer_evidence": 20,
    "scope_clarity": 20,
    "budget_quality": 15,
    "freshness_activity": 15,
    "remote_eligibility": 10,
    "competition": 10,
    "repeat_potential": 10,
}
HARD_STOP_FIELDS = ("onsite_required", "physical_work_required", "ai_prohibited", "credential_sharing_required")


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


def canonical_url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.scheme.lower() != "https" or not parts.netloc or not parts.hostname:
        return None
    if parts.username or parts.password:
        return None
    host = parts.hostname.lower()
    if parts.port and parts.port != 443:
        host = f"{host}:{parts.port}"
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if k.lower() not in TRACKING_KEYS]
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    return urlunsplit(("https", host, path.rstrip("/") or "/", urlencode(query), ""))


def _dimension_scores(item: dict[str, Any]) -> tuple[int, list[str]]:
    total = 0
    reasons: list[str] = []
    supplied = item.get("score_dimensions", {})
    if not isinstance(supplied, dict):
        supplied = {}
    for name, maximum in DIMENSIONS.items():
        value = supplied.get(name)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= maximum:
            value = 0
            reasons.append(f"{name}: no valid evidence-backed score supplied; defaulted to 0/{maximum}.")
        else:
            reasons.append(f"{name}: {value}/{maximum}.")
        total += value
    return total, reasons


def assess(item: Any, now: datetime | None = None) -> dict[str, Any]:
    now = now or utc_now()
    if not isinstance(item, dict):
        return {"decision": "REJECT", "score": 0, "hard_stops": ["Record is not an object."],
                "reasons": ["Invalid record shape."]}

    result = dict(item)
    url = canonical_url(item.get("source_url"))
    hard_stops: list[str] = []
    reasons: list[str] = []
    if not url:
        hard_stops.append("A valid HTTPS source_url is required.")
    else:
        result["canonical_url"] = url
    if not str(item.get("title", "")).strip():
        hard_stops.append("A non-empty title is required.")
    observed = parse_date(item.get("observed_at_utc"))
    if observed is None:
        hard_stops.append("observed_at_utc must be an ISO-8601 timestamp with timezone.")
    else:
        age_hours = max(0.0, (now - observed).total_seconds() / 3600)
        result["observed_age_hours"] = round(age_hours, 1)
        if observed > now:
            hard_stops.append("Observation timestamp is in the future.")
        elif age_hours > MAX_AGE_DAYS * 24:
            hard_stops.append(f"Record observation is older than {MAX_AGE_DAYS} days; refresh from source.")

    posted = parse_date(item.get("posted_at"))
    if item.get("posted_at") and posted is None:
        reasons.append("posted_at is malformed or lacks timezone; posting age remains unknown.")
    elif posted:
        result["posted_age_days"] = round(max(0.0, (now - posted).total_seconds() / 86400), 1)
        if posted > now:
            hard_stops.append("Posting date is in the future.")
        elif (now - posted).days > MAX_AGE_DAYS:
            hard_stops.append(f"Listing is older than {MAX_AGE_DAYS} days; verify that it remains open.")

    budget = item.get("budget_amount")
    if budget is not None and (isinstance(budget, bool) or not isinstance(budget, (int, float)) or budget < 0):
        reasons.append("Invalid budget_amount ignored; budget is unknown until corrected.")
        result["budget_amount"] = None
    if budget == 0:
        reasons.append("Zero budget is not treated as paid work.")

    for field in HARD_STOP_FIELDS:
        if item.get(field) is True:
            hard_stops.append(f"Hard stop: {field} is true.")
    if str(item.get("status", "unknown")).lower() in {"closed", "expired", "cancelled", "canceled", "awarded"}:
        hard_stops.append(f"Listing status is {item.get('status')}.")

    score, score_reasons = _dimension_scores(item)
    reasons.extend(score_reasons)
    if hard_stops:
        decision = "REJECT_OR_REFRESH"
        score = 0
    else:
        decision = ("PRIORITY_REVIEW" if score >= 80 else
                    "VERIFY" if score >= 65 else
                    "LOW_PRIORITY" if score >= 45 else "REJECT_OR_STALE")
        if item.get("eligibility") in (None, "", "unknown"):
            reasons.append("Applicant/location eligibility is unknown; human verification required.")
            if decision == "PRIORITY_REVIEW":
                decision = "VERIFY"
        if item.get("payment_terms") in (None, "", "unknown"):
            reasons.append("Payment terms are unknown; do not commit effort until verified.")
            if decision == "PRIORITY_REVIEW":
                decision = "VERIFY"
    result.update({"score": score, "decision": decision, "hard_stops": hard_stops,
                   "reasons": reasons, "triaged_at_utc": now.isoformat(timespec="seconds")})
    return result


def process(payload: Any, now: datetime | None = None) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("listings"), list):
        raise ValueError("Inbox must be an object containing a listings array.")
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    duplicates = 0
    for raw in payload["listings"]:
        row = assess(raw, now=now)
        key = row.get("canonical_url")
        if key and key in seen:
            duplicates += 1
            continue
        if key:
            seen.add(key)
        rows.append(row)
    rows.sort(key=lambda row: (-row.get("score", 0), str(row.get("title", "")).casefold()))
    counts = {name: sum(row.get("decision") == name for row in rows) for name in
              ("PRIORITY_REVIEW", "VERIFY", "LOW_PRIORITY", "REJECT_OR_STALE", "REJECT_OR_REFRESH")}
    return {"schema_version": 1, "generated_at_utc": (now or utc_now()).isoformat(timespec="seconds"),
            "count": len(rows), "duplicates_removed": duplicates, "decision_counts": counts,
            "listings": rows,
            "guardrails": ["Source terms and permitted collection method must be checked before intake.",
                           "A score is triage, not proof of buyer legitimacy, payment, or eligibility.",
                           "No scraping of login-only marketplaces, CAPTCHA bypass, applications, outreach, or contracting."]}


def write_outputs(result: dict[str, Any]) -> None:
    DATA.mkdir(exist_ok=True)
    JSON_OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    columns = ["title", "source_name", "source_url", "posted_at", "observed_at_utc", "status",
               "budget_amount", "budget_currency", "remote_status", "eligibility", "payment_terms",
               "score", "decision", "hard_stops"]
    with CSV_OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in result["listings"]:
            flat = dict(row)
            flat["hard_stops"] = "; ".join(row.get("hard_stops", []))
            writer.writerow(flat)


def main() -> int:
    DATA.mkdir(exist_ok=True)
    if not INBOX.exists():
        INBOX.write_text('{"schema_version": 1, "listings": []}\n', encoding="utf-8")
    try:
        payload = json.loads(INBOX.read_text(encoding="utf-8"))
        result = process(payload)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Remote opportunity intake failed: {exc}")
        return 2
    write_outputs(result)
    print(json.dumps({"result": "success", "count": result["count"],
                      "duplicates_removed": result["duplicates_removed"],
                      "decision_counts": result["decision_counts"],
                      "json": str(JSON_OUT.relative_to(ROOT)), "csv": str(CSV_OUT.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
