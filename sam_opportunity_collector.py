#!/usr/bin/env python3
"""Collect recent SAM.gov research/data-related notices via the official API.

Requires SAM_API_KEY in the environment. The key is never written to output.
This collector does not bid, register, contact contracting officers, or assume
that a notice is remote or that an individual is eligible to respond.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUTPUT = DATA / "sam_opportunities.json"
API_URL = "https://api.sam.gov/opportunities/v2/search"
KEYWORDS = ("market research", "data analysis", "research", "survey", "evaluation", "information management")
ALLOWED_TYPES = {"solicitation", "combined synopsis/solicitation", "sources sought", "pre-solicitation", "special notice"}


def _date_param(value: datetime) -> str:
    return value.strftime("%m/%d/%Y")


def _iso_date(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    try:
        if len(value) == 10:
            return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc).isoformat(timespec="seconds")
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")
    except ValueError:
        return None


def normalize_notice(notice: Any, observed_at: datetime, keyword: str) -> dict[str, Any] | None:
    if not isinstance(notice, dict):
        return None
    notice_id = str(notice.get("noticeId") or "").strip()
    title = str(notice.get("title") or "").strip()
    url = str(notice.get("uiLink") or "").strip()
    if not notice_id or not title or not url.startswith("https://") or url.lower() == "null":
        return None
    status = "open" if str(notice.get("active", "")).strip().lower() == "yes" else "inactive"
    notice_type = str(notice.get("type") or notice.get("baseType") or "").strip()
    if status != "open" or notice_type.lower() not in ALLOWED_TYPES:
        return None
    deadline = notice.get("responseDeadLine") or notice.get("reponseDeadLine")
    deadline_iso = _iso_date(str(deadline)) if deadline else None
    if deadline_iso and datetime.fromisoformat(deadline_iso) < observed_at:
        return None
    place = notice.get("placeOfPerformance") or {}
    if not isinstance(place, dict):
        place = {}
    city = place.get("city") or {}
    state = place.get("state") or {}
    country = place.get("country") or {}
    if not isinstance(city, dict): city = {}
    if not isinstance(state, dict): state = {}
    if not isinstance(country, dict): country = {}
    return {
        "notice_id": notice_id, "title": title, "source_name": "SAM.gov",
        "source_url": url, "observed_at_utc": observed_at.isoformat(timespec="seconds"),
        "posted_at": _iso_date(notice.get("postedDate")), "response_deadline": deadline_iso,
        "status": status, "notice_type": notice_type,
        "solicitation_number": notice.get("solicitationNumber"),
        "agency": notice.get("fullParentPathName") or notice.get("department"),
        "naics_code": notice.get("naicsCode"), "set_aside": notice.get("typeOfSetAsideDescription"),
        "place_of_performance": {
            "city": city.get("name"), "state": state.get("name") or state.get("code"),
            "country": country.get("name") or country.get("code"), "zip": place.get("zip"),
        },
        "remote_status": "unknown; verify statement of work",
        "individual_eligibility": "unknown; verify solicitation and entity requirements",
        "budget_amount": None, "budget_currency": "USD", "search_keyword": keyword,
        "human_review_required": True,
        "evidence_note": "Official SAM.gov notice metadata. No assumption of remote delivery, individual eligibility, contract value, or payment.",
    }


def fetch_keyword(api_key: str, keyword: str, posted_from: str, posted_to: str, timeout: int = 30) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    limit, offset = 1000, 0
    while True:
        params = {"api_key": api_key, "title": keyword, "postedFrom": posted_from,
                  "postedTo": posted_to, "limit": str(limit), "offset": str(offset)}
        request = Request(API_URL + "?" + urlencode(params),
                          headers={"Accept": "application/json", "User-Agent": "AbyssalResourceHarvester/1.0"})
        try:
            with urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            # Report only the HTTP status; never expose the request URL or API key.
            raise RuntimeError(f"SAM.gov request failed for keyword {keyword!r}: HTTP {exc.code}") from None
        except (URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            # Do not print the request URL: the API key is a query parameter.
            raise RuntimeError(f"SAM.gov request failed for keyword {keyword!r}: {type(exc).__name__}") from None
        if not isinstance(payload, dict):
            raise RuntimeError(f"SAM.gov returned an invalid response for keyword {keyword!r}.")
        items = payload.get("opportunitiesData", [])
        if not isinstance(items, list):
            raise RuntimeError(f"SAM.gov response schema was unexpected for keyword {keyword!r}.")
        records.extend(items)
        total = payload.get("totalRecords", len(items))
        if len(items) < limit or offset + len(items) >= int(total or 0):
            break
        offset += len(items)
    return records


def collect(api_key: str | None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    if not api_key:
        return {"status": "skipped_missing_api_key", "generated_at_utc": now.isoformat(timespec="seconds"),
                "count": 0, "listings": [],
                "message": "Set SAM_API_KEY as a GitHub Actions secret to enable the official SAM.gov API collector."}
    posted_from, posted_to = _date_param(now - timedelta(days=30)), _date_param(now)
    found: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    for keyword in KEYWORDS:
        try:
            for raw in fetch_keyword(api_key, keyword, posted_from, posted_to):
                row = normalize_notice(raw, now, keyword)
                if row:
                    found[row["notice_id"]] = row
        except RuntimeError as exc:
            errors.append(str(exc))
    listings = sorted(found.values(), key=lambda row: (row.get("response_deadline") or "9999", row["title"].casefold()))
    return {"status": "partial" if errors and listings else "error" if errors else "success",
            "generated_at_utc": now.isoformat(timespec="seconds"), "source": API_URL,
            "search_window": {"posted_from": posted_from, "posted_to": posted_to},
            "keywords": list(KEYWORDS), "count": len(listings), "listings": listings, "errors": errors,
            "guardrails": ["SAM.gov metadata does not establish remote delivery or individual eligibility.",
                           "Read the complete solicitation and all amendments before considering a response.",
                           "No account creation, vendor registration, bid submission, or contracting is performed."]}


def main() -> int:
    DATA.mkdir(exist_ok=True)
    try:
        result = collect(os.environ.get("SAM_API_KEY"))
    except Exception as exc:
        print(f"SAM.gov collection failed: {exc}", file=sys.stderr)
        return 2
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "count": result["count"], "errors": result.get("errors", []), "output": "data/sam_opportunities.json"}, indent=2))
    return 0 if result["status"] != "error" else 2


if __name__ == "__main__":
    raise SystemExit(main())
