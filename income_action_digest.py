#!/usr/bin/env python3
"""Build a single income-focused action digest from all collectors.

Reads existing data outputs and produces data/income_action_digest.md so the
highest-signal remote research and bounty items are visible in one place.
Does not apply, contact clients, or spend money.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = DATA / "income_action_digest.md"


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def section_remote(shortlist: dict[str, Any] | None) -> list[str]:
    lines = ["## Remote research / data opportunities (highest income path)", ""]
    if not shortlist or not isinstance(shortlist.get("listings"), list):
        lines.append("_No remote shortlist available. Run `python remote_opportunity_pipeline.py` after updating the inbox._")
        lines.append("")
        return lines

    priority = [r for r in shortlist["listings"] if r.get("decision") in ("PRIORITY_REVIEW", "VERIFY")]
    low = [r for r in shortlist["listings"] if r.get("decision") == "LOW_PRIORITY"]

    if not priority and not low:
        lines.append("_No ranked remote opportunities in the current shortlist._")
        lines.append("")
        return lines

    lines.append(f"- Generated: {shortlist.get('generated_at_utc', 'unknown')}")
    lines.append(f"- Decision counts: {shortlist.get('decision_counts', {})}")
    lines.append("")

    if priority:
        lines.append("### Act on these first (VERIFY / PRIORITY)")
        lines.append("")
        for row in priority[:12]:
            budget = row.get("budget_amount")
            budget_txt = f"${budget}" if isinstance(budget, (int, float)) else "budget unknown"
            lines += [
                f"#### {row.get('title', '(untitled)')}",
                f"- Decision: **{row.get('decision')}** | Score: {row.get('score')} | {budget_txt}",
                f"- Source: [{row.get('source_name')}]({row.get('source_url')})",
                f"- Remote / eligibility: {row.get('remote_status')} — {row.get('eligibility')}",
                f"- Payment note: {row.get('payment_terms')}",
                f"- Deliverable: {row.get('deliverable')}",
                f"- Next human step: open the live listing, confirm it is still open, check funded milestone / payment protection, and only then decide whether to apply.",
                "",
            ]
    if low:
        lines.append("### Lower priority (still worth a quick look)")
        lines.append("")
        for row in low[:6]:
            lines.append(f"- **{row.get('title')}** — score {row.get('score')} — [{row.get('source_name')}]({row.get('source_url')})")
        lines.append("")
    return lines


def section_bounties(latest: dict[str, Any] | None) -> list[str]:
    lines = ["## Open-source bounty signals", ""]
    if not latest or not isinstance(latest.get("opportunities"), list):
        lines.append("_No bounty snapshot available._")
        lines.append("")
        return lines

    counts = latest.get("status_counts", {})
    lines.append(f"- Collected: {latest.get('generated_at_utc')}")
    lines.append(f"- Status counts: {counts}")
    lines.append("")

    queue = [r for r in latest["opportunities"] if r.get("status") in ("REVIEW", "VERIFY", "STALE_CHECK")]
    if not queue:
        lines.append("No high-signal bounty items currently pass triage (most lack machine-readable amounts).")
        lines.append("Manual inspection of a few recent low-competition issues can still surface work.")
        lines.append("")
        return lines

    lines.append("### Review / Verify queue")
    lines.append("")
    for row in queue[:15]:
        amount = row.get("amount_usd")
        amount_txt = f"${amount:,.0f}" if isinstance(amount, (int, float)) else "amount unverified"
        lines += [
            f"- **[{row.get('title')}]({row.get('url')})** — {row.get('status')} | {amount_txt}",
            f"  - {row.get('organization')}/{row.get('repository')} | age {row.get('age_days')}d | competing PRs {row.get('open_competing_prs')}",
            f"  - {row.get('reason')}",
            "",
        ]
    return lines


def section_jobs(job_board: dict[str, Any] | None) -> list[str]:
    lines = ["## Remote research job-board candidates (discovery only)", ""]
    if not job_board or not isinstance(job_board.get("listings"), list):
        lines.append("_No job-board candidates available._")
        lines.append("")
        return lines

    lines.append(f"- Generated: {job_board.get('generated_at_utc')} | Count: {job_board.get('count')}")
    lines.append(f"- Source status: {job_board.get('sources')}")
    lines.append("")
    lines.append("These are public feed matches only. They are **not** applications. Promote the best ones into `data/remote_opportunity_inbox.json` with full evidence scores for formal triage.")
    lines.append("")
    for row in job_board["listings"][:10]:
        lines.append(
            f"- **{row.get('title')}** @ {row.get('company') or 'unknown'} — "
            f"[{row.get('source_name')}]({row.get('source_url')}) | {row.get('salary_text') or 'salary not stated'}"
        )
    lines.append("")
    return lines


def main() -> int:
    DATA.mkdir(exist_ok=True)
    remote = load_json(DATA / "remote_opportunity_shortlist.json")
    bounties = load_json(DATA / "latest.json")
    jobs = load_json(DATA / "remote_job_board_candidates.json")
    service = load_json(DATA / "service_shortlist.json")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = [
        "# Income action digest",
        "",
        f"Generated: {now}",
        "",
        "Purpose: one place to see the highest-signal **paid remote research / data** and bounty items so you can decide what to verify and bid on today.",
        "",
        "> This digest never applies, messages clients, or claims funds. Every listing still needs a live human check of status, payment protection, scope, and eligibility.",
        "",
    ]
    lines.extend(section_remote(remote))
    lines.extend(section_bounties(bounties))
    lines.extend(section_jobs(jobs))

    if service and isinstance(service.get("listings"), list) and service["listings"]:
        lines += ["## Service inbox triage", ""]
        for row in service["listings"][:8]:
            lines.append(
                f"- **{row.get('title')}** — {row.get('decision')} (score {row.get('score')}) — "
                f"[{row.get('platform', 'source')}]({row.get('url')})"
            )
        lines.append("")

    lines += [
        "## Recommended daily workflow for income",
        "",
        "1. Open this file and the top 3 VERIFY remote items.",
        "2. Open each live listing; confirm still open + funded milestone / payment method.",
        "3. Only if clear and eligible, prepare a short evidence-based proposal (use templates in `templates/`).",
        "4. Log outcomes (won / lost / no response) so scoring can improve over time.",
        "5. Keep adding strong public leads into `data/remote_opportunity_inbox.json` with honest dimension scores.",
        "",
        "Primary income path right now is **remote research & data work**, not open-source bounties (most current bounties lack machine-readable amounts).",
        "",
    ]

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"result": "success", "output": str(OUT.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
