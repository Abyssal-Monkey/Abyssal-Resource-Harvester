#!/usr/bin/env python3
"""Conservative triage for manually verified public procurement notices.

This module does not scrape portals, register suppliers, bid, contact buyers,
or imply that a notice is suitable for an individual contractor. Notices enter
through data/procurement_inbox.json after a human checks the official source.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
INBOX = DATA / "procurement_inbox.json"
OUTPUT = DATA / "procurement_shortlist.json"

FIT_TERMS = {
    "marine": ("marine", "vessel", "ship", "boat", "port", "harbor", "harbour", "dock", "drydock", "diving", "underwater", "subsea", "hull", "mooring"),
    "mechanical": ("engine", "mechanical", "pump", "shaft", "hydraulic", "generator", "equipment maintenance", "repair"),
    "inspection": ("inspection", "survey", "condition assessment", "testing", "integrity"),
    "operations": ("maintenance", "readiness", "operational support", "technical services"),
}
REGION_TERMS = ("washington", "pacific northwest", "caribbean", "jamaica", "trinidad", "tobago", "sint maarten", "st maarten", "eastern caribbean")


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def triage_notice(item: dict[str, Any], today: date | None = None) -> tuple[int, str, list[str]]:
    """Return a conservative score, decision, and auditable reasons."""
    today = today or datetime.now(timezone.utc).date()
    if not isinstance(item, dict):
        return 0, "REJECT", ["Notice is not a structured object."]

    reasons: list[str] = []
    url = str(item.get("url", "")).strip()
    if not url.startswith("https://"):
        return 0, "REJECT", ["An official HTTPS notice URL is required."]

    status = str(item.get("status", "")).strip().casefold()
    if status in {"closed", "cancelled", "canceled", "awarded", "withdrawn"}:
        return 0, "CLOSED", [f"Notice status is {status}; do not pursue as an open opportunity."]

    deadline = _parse_date(item.get("deadline"))
    if item.get("deadline") and deadline is None:
        reasons.append("Deadline format is invalid; verify the official notice.")
    elif deadline is None:
        reasons.append("No machine-readable deadline supplied; verify current status.")
    elif deadline < today:
        return 0, "EXPIRED", [f"Submission deadline {deadline.isoformat()} has passed."]
    elif (deadline - today).days <= 7:
        reasons.append("Deadline is within seven days; feasibility and addenda need immediate review.")

    title = str(item.get("title", ""))
    summary = str(item.get("summary", ""))
    text = f"{title} {summary}".casefold()
    matched = [group for group, terms in FIT_TERMS.items() if any(term in text for term in terms)]
    score = min(40, len(matched) * 10)
    if matched:
        reasons.append("Relevant capability signals: " + ", ".join(matched) + ".")
    else:
        reasons.append("No strong match to the initial marine/mechanical/inspection service profile.")

    region = str(item.get("location", "")).casefold()
    if any(term in region for term in REGION_TERMS):
        score += 10
        reasons.append("Geography matches a current target region.")
    elif region:
        reasons.append("Geography is outside the initial target regions or needs review.")
    else:
        reasons.append("Performance location is missing.")

    if item.get("official_source") is True:
        score += 15
        reasons.append("Source is marked as an official buyer/procurement portal; still verify the notice.")
    else:
        reasons.append("Official-source status is not confirmed.")

    if item.get("scope_document_reviewed") is True:
        score += 10
        reasons.append("Scope document has been reviewed.")
    else:
        reasons.append("Full scope/specifications have not been reviewed.")

    if item.get("vendor_registration_required") is True:
        reasons.append("Supplier registration is required; eligibility and lead time must be checked.")
    if item.get("bonding_or_insurance_required") is True:
        reasons.append("Bonding/insurance requirements may be a barrier; verify before investing effort.")
    if item.get("requires_prime_contractor") is True:
        score += 5
        decision = "TEAMING_LEAD"
        reasons.append("Likely prime-contractor/shipyard scale; assess subcontracting rather than solo bidding.")
    else:
        decision = "DIRECT_REVIEW"

    if item.get("individual_eligibility_confirmed") is not True:
        reasons.append("Individual/small-vendor eligibility is not confirmed.")
        if decision == "DIRECT_REVIEW":
            decision = "VERIFY"

    if score < 25 and decision != "TEAMING_LEAD":
        decision = "LOW_PRIORITY"
    return max(0, min(100, score)), decision, reasons


def main() -> int:
    DATA.mkdir(exist_ok=True)
    if not INBOX.exists():
        INBOX.write_text('{"notices": []}\\n', encoding="utf-8")
    try:
        payload = json.loads(INBOX.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Could not read procurement inbox: {exc}")
        return 2
    if not isinstance(payload, dict) or not isinstance(payload.get("notices"), list):
        print("Invalid procurement inbox: expected an object containing notices[].")
        return 2

    ranked = []
    for item in payload["notices"]:
        score, decision, reasons = triage_notice(item)
        if isinstance(item, dict):
            ranked.append({**item, "score": score, "decision": decision, "triage_reasons": reasons})
        else:
            ranked.append({"score": score, "decision": decision, "triage_reasons": reasons})
    ranked.sort(key=lambda row: (-row["score"], str(row.get("deadline", "9999-99-99"))))
    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(ranked),
        "decision_counts": {name: sum(row.get("decision") == name for row in ranked)
                            for name in ("DIRECT_REVIEW", "TEAMING_LEAD", "VERIFY", "LOW_PRIORITY", "CLOSED", "EXPIRED", "REJECT")},
        "notices": ranked,
        "limitations": [
            "This is a triage aid, not a bid/no-bid decision or legal/eligibility determination.",
            "Public notice does not establish that a solo contractor can qualify or that subcontracting is permitted.",
            "Check the official notice, addenda, deadlines, insurance, bonding, registration, geography, and scope before action.",
            "The collector does not register suppliers, bid, contact buyers, or commit funds.",
        ],
    }
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8")
    print(json.dumps({"result": "success", "count": len(ranked), "decisions": result["decision_counts"],
                      "output": "data/procurement_shortlist.json"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
