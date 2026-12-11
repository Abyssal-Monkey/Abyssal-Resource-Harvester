#!/usr/bin/env python3
"""Conservative triage for remote, nonphysical paid-work opportunities.

Records are gathered manually or through permitted sources. This module does
not scrape marketplaces, create accounts, apply, contact buyers, or accept work.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
INBOX = DATA / "service_inbox.json"
OUTPUT = DATA / "service_shortlist.json"

TASK_TRACKS = {
    "web_research": "IMMEDIATE", "market_research": "IMMEDIATE",
    "data_collection": "IMMEDIATE", "data_cleanup": "IMMEDIATE",
    "fact_checking": "IMMEDIATE", "document_research": "IMMEDIATE",
    "spreadsheet": "IMMEDIATE", "lead_generation": "IMMEDIATE",
    "data_enrichment": "IMMEDIATE", "document_processing": "IMMEDIATE",
    "transcription": "IMMEDIATE", "ownership_research": "IMMEDIATE",
    "due_diligence_research": "IMMEDIATE", "competitive_intelligence": "IMMEDIATE",
    "supplier_research": "IMMEDIATE", "grant_research": "IMMEDIATE",
    "rfp_research": "IMMEDIATE", "database_building": "REPEATABLE",
    "recurring_monitoring": "REPEATABLE", "research_subscription": "REPEATABLE",
    "workflow_automation": "REPEATABLE", "business_process_automation": "REPEATABLE",
    "niche_database_product": "ASSET", "subscription_intelligence_product": "ASSET",
    "research_template_product": "ASSET", "curated_dataset_product": "ASSET",
}
BLOCK_FLAGS = (
    "requires_calls", "onsite", "physical_presence", "requires_private_account",
    "requires_credentials", "ai_prohibited", "human_only",
)


def _date(value: Any) -> date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def score_listing(item: dict[str, Any], today: date | None = None) -> tuple[int, str, list[str]]:
    """Return score, decision and auditable reasons. Today enables deterministic tests."""
    today = today or datetime.now(timezone.utc).date()
    if not isinstance(item, dict):
        return 0, "REJECT", ["Listing is not a structured object."]
    url = str(item.get("url", "")).strip()
    if not url.startswith("https://"):
        return 0, "REJECT", ["A source HTTPS URL is required."]

    status = str(item.get("status", "open")).strip().casefold()
    if status in {"closed", "cancelled", "canceled", "awarded", "withdrawn", "filled"}:
        return 0, "CLOSED", [f"Listing status is {status}."]

    observed = _date(item.get("observed_at_utc"))
    if observed is None:
        return 0, "VERIFY", ["Observation date is missing or invalid; freshness cannot be established."]
    age_days = (today - observed).days
    if age_days < 0:
        return 0, "VERIFY", ["Observation date is in the future; check source record."]
    if age_days > 3:
        return 0, "STALE_CHECK", [f"Last observed {age_days} days ago; reopen the source before treating it as active."]

    blocked = [flag for flag in BLOCK_FLAGS if item.get(flag) is True]
    if blocked:
        return 0, "REJECT", [f"Outside the remote/AI-assisted operating model: {', '.join(blocked)}."]

    task_type = str(item.get("task_type", "")).strip().lower()
    track = TASK_TRACKS.get(task_type)
    if not track:
        return 5, "LOW_PRIORITY", ["Task type is not mapped to the current remote research/data/automation scope."]

    reasons: list[str] = [f"Income track: {track}."]
    score = 10
    if item.get("remote") is True:
        score += 10
        reasons.append("Remote delivery is explicitly supported.")
    elif item.get("remote") is False:
        return 0, "REJECT", ["Listing explicitly requires non-remote delivery."]
    else:
        reasons.append("Remote eligibility is not explicitly confirmed.")

    price = item.get("fixed_price_usd")
    hourly = item.get("hourly_rate_usd")
    if isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0:
        score += 15
        reasons.append(f"Advertised fixed price: ${price:g}; not proof of funded payment.")
    elif isinstance(hourly, (int, float)) and not isinstance(hourly, bool) and hourly > 0:
        score += 15
        reasons.append(f"Advertised hourly rate: ${hourly:g}; not proof of paid hours.")
    else:
        reasons.append("No usable budget/rate disclosed.")

    hours = item.get("estimated_hours")
    if isinstance(hours, (int, float)) and not isinstance(hours, bool) and hours > 0:
        amount = price if isinstance(price, (int, float)) and not isinstance(price, bool) else (
            hourly * hours if isinstance(hourly, (int, float)) and not isinstance(hourly, bool) else None
        )
        if amount is not None:
            effective = amount / hours
            if effective >= 25:
                score += 15
                reasons.append(f"Estimated gross rate is about ${effective:.2f}/hour.")
            elif effective >= 12:
                score += 8
                reasons.append(f"Estimated gross rate is about ${effective:.2f}/hour.")
            else:
                score -= 5
                reasons.append(f"Estimated gross rate is low at about ${effective:.2f}/hour.")
    else:
        reasons.append("Effort estimate missing; effective rate is unknown.")

    scope_clear = item.get("clear_deliverable") is True
    if scope_clear:
        score += 20
        reasons.append("Deliverable and acceptance criteria are marked clear.")
    else:
        reasons.append("Deliverable/acceptance criteria are not clear.")

    buyer_verified = item.get("buyer_verified") is True
    if buyer_verified:
        score += 10
        reasons.append("Buyer identity has been independently checked.")
    else:
        reasons.append("Buyer identity is not independently verified.")

    payment_verified = item.get("payment_protection_verified") is True
    if payment_verified:
        score += 15
        reasons.append("Payment protection or funded payment mechanism has been checked.")
    else:
        reasons.append("Payment protection/funding is not verified.")

    eligibility = item.get("location_eligibility_confirmed") is True
    if eligibility:
        score += 10
        reasons.append("Location and contractor eligibility are confirmed.")
    else:
        reasons.append("Location/contractor eligibility is not confirmed.")

    competition = item.get("competition_count")
    if isinstance(competition, int) and not isinstance(competition, bool):
        if competition >= 20:
            score -= 10
            reasons.append("High competition (20+ applicants/proposals).")
        elif competition >= 5:
            score -= 5
            reasons.append("Some competition is already present.")

    if track == "REPEATABLE" and item.get("recurring_demand_evidence") is True:
        score += 10
        reasons.append("Evidence suggests recurring buyer demand.")
    if track == "ASSET":
        if item.get("buyer_demand_evidence") is True:
            score += 10
            reasons.append("Evidence of buyer demand is recorded for this digital asset.")
        else:
            reasons.append("Asset idea has no recorded buyer-demand evidence yet.")

    hard_gates = scope_clear and buyer_verified and payment_verified and eligibility
    if track == "ASSET":
        decision = "ASSET_SIGNAL" if item.get("buyer_demand_evidence") is True else "VERIFY"
    elif hard_gates and item.get("remote") is True and score >= 75:
        decision = "READY_TO_TEST"
    elif scope_clear and item.get("remote") is True:
        decision = "REVIEW"
    else:
        decision = "VERIFY"
    return max(0, min(100, score)), decision, reasons


def main() -> int:
    DATA.mkdir(exist_ok=True)
    if not INBOX.exists():
        INBOX.write_text('{"listings": []}\n', encoding="utf-8")
    try:
        payload = json.loads(INBOX.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Could not read service inbox: {exc}")
        return 2
    if not isinstance(payload, dict) or not isinstance(payload.get("listings"), list):
        print("Invalid service inbox: expected an object containing listings[].")
        return 2

    ranked = []
    for item in payload["listings"]:
        score, decision, reasons = score_listing(item)
        row = dict(item) if isinstance(item, dict) else {}
        row.update({"score": score, "decision": decision, "income_track": TASK_TRACKS.get(
            str(row.get("task_type", "")).strip().lower(), "UNMAPPED"),
            "triage_reasons": reasons})
        ranked.append(row)

    ranked.sort(key=lambda row: (-row["score"], str(row.get("title", "")).casefold()))
    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(ranked),
        "decision_counts": {name: sum(row.get("decision") == name for row in ranked)
                            for name in ("READY_TO_TEST", "REVIEW", "VERIFY", "STALE_CHECK",
                                         "ASSET_SIGNAL", "LOW_PRIORITY", "CLOSED", "REJECT")},
        "track_counts": {name: sum(row.get("income_track") == name for row in ranked)
                         for name in ("IMMEDIATE", "REPEATABLE", "ASSET", "UNMAPPED")},
        "listings": ranked,
        "limitations": [
            "Listings must be collected from sources in ways permitted by their terms.",
            "Advertised prices are not proof of funded payment or successful collection.",
            "A READY_TO_TEST label is a research triage result, not a guarantee of work or income.",
            "The system does not apply, contact buyers, accept contracts, or submit work.",
        ],
    }
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"result": "success", "count": len(ranked),
                      "decisions": result["decision_counts"], "tracks": result["track_counts"],
                      "output": "data/service_shortlist.json"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
