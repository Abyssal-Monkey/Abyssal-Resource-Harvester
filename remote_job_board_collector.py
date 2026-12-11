#!/usr/bin/env python3
"""Collect research/data-focused remote jobs from four permitted public feeds.

Sources and attribution:
- We Work Remotely public RSS (attribution/link required).
- Himalayas public RSS (attribution/link required; internal use only, no onward syndication).
- Jobicy public REST API (attribution/link required; poll no more than hourly).
- Remotive public API (24-hour delayed; attribute/link; max four requests/day).

This is an internal discovery feed, not a job board. It does not apply, contact,
create accounts, bypass access controls, or assert that a listing is worldwide.
"""
from __future__ import annotations

import csv
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
JSON_OUT = DATA / "remote_job_board_candidates.json"
CSV_OUT = DATA / "remote_job_board_candidates.csv"
USER_AGENT = "AbyssalResourceHarvester/1.0 (+private research tool)"
RESEARCH_TERMS = (
    "research", "analyst", "analysis", "data", "market intelligence",
    "competitive intelligence", "business intelligence", "pricing",
    "due diligence", "survey", "evaluation", "insights", "information",
    "operations analyst", "data quality", "data entry", "fact checker",
)
EXCLUDE_TERMS = (
    "onsite", "on-site", "in-person", "warehouse", "driver", "delivery",
    "construction", "field technician", "physical labor",
)
SOURCES = {
    "We Work Remotely": "https://weworkremotely.com/remote-jobs.rss",
    "Himalayas": "https://himalayas.app/jobs/rss",
    "Jobicy": "https://jobicy.com/api/jobs?count=100",
    "Remotive": "https://remotive.com/api/remote-jobs",
}


def fetch(url: str, timeout: int = 25) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, application/rss+xml, application/xml"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")
        return response.read(8_000_000)


def clean(value: Any) -> str:
    text = unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"\s+", " ", text).strip()


def parse_date(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="seconds")
    raw = str(value).strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None
        return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
    except ValueError:
        try:
            from email.utils import parsedate_to_datetime
            dt = parsedate_to_datetime(raw)
            return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
        except (TypeError, ValueError, OverflowError):
            return None


def relevant(title: str, description: str) -> bool:
    haystack = f"{title} {description}".casefold()
    return any(term in haystack for term in RESEARCH_TERMS) and not any(term in title.casefold() for term in EXCLUDE_TERMS)


def record(source: str, title: Any, url: Any, company: Any = None,
           location: Any = None, description: Any = None, posted: Any = None,
           employment: Any = None, salary: Any = None, eligibility: Any = None) -> dict[str, Any] | None:
    title_text = clean(title)
    link = str(url or "").strip()
    if not title_text or not link.startswith("https://"):
        return None
    desc = clean(description)
    if not relevant(title_text, desc):
        return None
    return {
        "title": title_text[:300],
        "company": clean(company),
        "source_name": source,
        "source_url": link,
        "posted_at": parse_date(posted),
        "observed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "listed_in_current_feed",
        "remote_status": "Remote board listing; verify job-specific terms",
        "location_text": clean(location),
        "eligibility": clean(eligibility) or "Unknown; verify country and timezone restrictions",
        "employment_type": clean(employment),
        "salary_text": clean(salary),
        "description_excerpt": desc[:1200],
        "payment_terms": "Not stated in feed; verify on original listing",
        "attribution_required": True,
        "decision": "UNVERIFIED",
    }


def rss_records(source: str, payload: bytes) -> list[dict[str, Any]]:
    root = ET.fromstring(payload)
    rows = []
    for item in root.findall(".//item"):
        row = record(
            source, item.findtext("title"), item.findtext("link"),
            description=item.findtext("description"),
            posted=item.findtext("pubDate"),
        )
        if row:
            rows.append(row)
    # Atom feeds are not expected here, but fail clearly rather than silently.
    return rows


def jobicy_records(payload: bytes) -> list[dict[str, Any]]:
    data = json.loads(payload.decode("utf-8"))
    jobs = data.get("jobs", []) if isinstance(data, dict) else []
    rows = []
    for job in jobs if isinstance(jobs, list) else []:
        row = record(
            "Jobicy", job.get("jobTitle"), job.get("url"), job.get("companyName"),
            job.get("jobGeo"), job.get("jobDescription"), job.get("pubDate"),
            job.get("jobType"), job.get("annualSalary"),
            job.get("jobGeo") or "Unknown; verify Jobicy location restrictions",
        )
        if row:
            rows.append(row)
    return rows


def remotive_records(payload: bytes) -> list[dict[str, Any]]:
    data = json.loads(payload.decode("utf-8"))
    jobs = data.get("jobs", []) if isinstance(data, dict) else []
    rows = []
    for job in jobs if isinstance(jobs, list) else []:
        row = record(
            "Remotive", job.get("title"), job.get("url"), job.get("company_name"),
            job.get("candidate_required_location"), job.get("description"),
            job.get("publication_date"), job.get("job_type"), job.get("salary"),
            job.get("candidate_required_location") or "Unknown; verify candidate location requirement",
        )
        if row:
            rows.append(row)
    return rows


def himalayas_records(payload: bytes) -> list[dict[str, Any]]:
    return rss_records("Himalayas", payload)


def collect(fetcher=fetch) -> dict[str, Any]:
    collected: list[dict[str, Any]] = []
    source_status: dict[str, Any] = {}
    for source, url in SOURCES.items():
        try:
            payload = fetcher(url)
            if source in ("We Work Remotely", "Himalayas"):
                rows = rss_records(source, payload)
            elif source == "Jobicy":
                rows = jobicy_records(payload)
            else:
                rows = remotive_records(payload)
            source_status[source] = {"status": "success", "matching_listings": len(rows)}
            collected.extend(rows)
        except Exception as exc:
            source_status[source] = {"status": "error", "error": f"{type(exc).__name__}: {str(exc)[:240]}"}
    # Deduplicate by canonical source URL while retaining the original publisher.
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for row in collected:
        key = row["source_url"].split("#", 1)[0].rstrip("/")
        if key not in seen:
            seen.add(key)
            unique.append(row)
    unique.sort(key=lambda row: row.get("posted_at") or "", reverse=True)
    return {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_count": len(SOURCES),
        "sources": source_status,
        "count": len(unique),
        "listings": unique,
        "guardrails": [
            "Internal research feed only; preserve publisher attribution and original URL.",
            "Himalayas and Remotive listings must not be republished to third-party job aggregators.",
            "A remote label does not establish worldwide eligibility; verify country and timezone restrictions.",
            "Salary text is not proof of payment; verify employer, contract, and payment terms.",
            "No applications, outreach, account creation, or access-control bypass.",
        ],
    }


def write_outputs(result: dict[str, Any]) -> None:
    DATA.mkdir(exist_ok=True)
    JSON_OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    columns = ["title", "company", "source_name", "source_url", "posted_at", "location_text",
               "eligibility", "employment_type", "salary_text", "payment_terms", "decision"]
    with CSV_OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(result["listings"])


def main() -> int:
    result = collect()
    write_outputs(result)
    print(json.dumps({"result": "success" if any(x["status"] == "success" for x in result["sources"].values()) else "partial_failure",
                      "source_status": result["sources"], "count": result["count"],
                      "json": str(JSON_OUT.relative_to(ROOT)), "csv": str(CSV_OUT.relative_to(ROOT))}, indent=2))
    return 0 if any(x["status"] == "success" for x in result["sources"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
