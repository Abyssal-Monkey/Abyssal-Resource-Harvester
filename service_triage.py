#!/usr/bin/env python3
"""Rank manually collected public research/data-service listings.

This module deliberately does not scrape marketplaces, create accounts, apply,
contact clients, or accept work. Listings enter through data/service_inbox.json
after a human or permitted connector has checked the source.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
INBOX = DATA / "service_inbox.json"
OUTPUT = DATA / "service_shortlist.json"

GOOD_TYPES = {"web_research", "market_research", "data_collection", "data_cleanup", "fact_checking", "document_research", "spreadsheet"}
BLOCK_FLAGS = ("requires_calls", "onsite", "physical_presence", "requires_private_account", "requires_credentials", "ai_prohibited", "human_only")


def score_listing(item: dict[str, Any]) -> tuple[int, str, list[str]]:
    """Return score, decision and reasons. Conservative by design."""
    reasons: list[str] = []
    if not isinstance(item, dict):
        return 0, "REJECT", ["Listing is not a structured object."]
    if not item.get("url") or not str(item.get("url")).startswith(("https://", "http://")):
        return 0, "REJECT", ["Missing valid source URL."]
    for flag in BLOCK_FLAGS:
        if item.get(flag) is True:
            reasons.append(f"Requires human-only or unavailable capability: {flag}.")
    if reasons:
        return 0, "REJECT", reasons

    task_type = str(item.get("task_type", "")).strip().lower()
    if task_type not in GOOD_TYPES:
        reasons.append("Task type is outside the initial research/data-service focus.")
        return 10, "LOW_PRIORITY", reasons

    price = item.get("fixed_price_usd")
    if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
        reasons.append("No valid fixed price; clarify budget and payment terms.")
        score = 15
    else:
        score = 25
        reasons.append(f"Advertised fixed price: ${price:g}; this is not proof of funded payment.")

    hours = item.get("estimated_hours")
    if isinstance(hours, (int, float)) and not isinstance(hours, bool) and hours > 0:
        effective = price / hours if isinstance(price, (int, float)) and not isinstance(price, bool) else 0
        if effective >= 25:
            score += 20
            reasons.append(f"Estimated gross rate is about ${effective:.2f}/hour.")
        elif effective >= 12:
            score += 10
            reasons.append(f"Estimated gross rate is about ${effective:.2f}/hour.")
        else:
            score -= 15
            reasons.append(f"Estimated gross rate is low at about ${effective:.2f}/hour.")
    else:
        score -= 5
        reasons.append("Time estimate missing; effort and effective rate are unknown.")

    deliverable_clear = item.get("clear_deliverable") is True
    if deliverable_clear:
        score += 20
        reasons.append("Deliverable is clearly defined.")
    else:
        reasons.append("Deliverable needs clarification; do not treat this as ready for work.")

    payment_verified = item.get("client_payment_verified") is True
    if payment_verified:
        score += 20
        reasons.append("Client/payment history has been independently checked.")
    else:
        reasons.append("Client/payment history not independently verified; verify before committing effort.")

    proposals = item.get("proposals_count")
    if isinstance(proposals, int) and not isinstance(proposals, bool):
        if proposals >= 20:
            score -= 15
            reasons.append("Crowded proposal pool (20+ proposals).")
        elif proposals >= 5:
            score -= 5
            reasons.append("Some proposal competition is already present.")

    if item.get("deadline_days") is not None:
        deadline = item.get("deadline_days")
        if isinstance(deadline, (int, float)) and not isinstance(deadline, bool) and deadline < 1:
            score -= 10
            reasons.append("Very short deadline increases delivery risk.")

    # Scope and client/payment evidence are hard gates for REVIEW or PRIORITY.
    if not deliverable_clear or not payment_verified:
        decision = "VERIFY"
    elif score >= 75:
        decision = "PRIORITY"
    elif score >= 50:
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
        if isinstance(item, dict):
            ranked.append({
                **item,
                "score": score,
                "decision": decision,
                "triage_reasons": reasons,
                "triaged_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })
        else:
            ranked.append({"decision": decision, "score": score, "triage_reasons": reasons})

    ranked.sort(key=lambda row: (-row["score"], str(row.get("title", "")).casefold()))
    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(ranked),
        "decision_counts": {name: sum(row.get("decision") == name for row in ranked)
                            for name in ("PRIORITY", "REVIEW", "VERIFY", "LOW_PRIORITY", "REJECT")},
        "listings": ranked,
        "limitations": [
            "Inbox records must be collected from sources in ways permitted by their terms.",
            "Advertised prices are not proof of client legitimacy, funded escrow, or payment.",
            "The system does not apply, contact clients, accept contracts, or submit work.",
        ],
    }
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"result": "success", "count": len(ranked), "decisions": result["decision_counts"],
                      "output": "data/service_shortlist.json"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
