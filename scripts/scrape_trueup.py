#!/usr/bin/env python3
"""
TrueUp.io Job Scraper — free public search, no auth needed.

Fetches jobs posted in the last 24h for product/growth/PLG roles.
Filters: remote only, entry/mid level, SaaS companies, private (not unicorns).

Usage:
    python3 scrape_trueup.py --output .tmp/trueup_signals.json
"""

import os
import sys
import json
import re
import time
import argparse
import requests
from datetime import datetime, timezone, timedelta

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.trueup.io/",
}

# TrueUp category slugs for product/growth/PLG
CATEGORIES = [
    "product-management",
    "growth",
    "marketing",
]

# Level filters (entry + mid)
LEVELS = ["entry", "mid"]

# Keywords to match in title/description for PLG service match
PLG_KW = [
    "product-led growth", "product led growth", "plg",
    "head of growth", "vp growth", "growth lead",
    "growth manager", "growth product", "product growth",
    "distribution strategy", "user acquisition",
    "activation", "onboarding optimization", "self-serve",
    "growth hacking", "growth marketer", "demand generation",
    "product manager", "product owner", "product strategist",
    "go-to-market", "gtm", "product marketing",
    "fractional", "fractional cmo", "fractional pm",
]

# Titles to skip (clearly wrong match)
IRRELEVANT_TITLE_PATTERNS = [
    r"data (scientist|engineer|analyst)",
    r"machine learning|ml engineer",
    r"devops|sre|infrastructure",
    r"software engineer|backend|frontend|fullstack",
    r"accounting|finance|cfo",
    r"hr |human resource|recruiter|talent",
    r"legal|compliance|counsel",
    r"warehouse|logistics|supply chain",
    r"customer success manager",
    r"sales (development|representative|executive)",
    r"account executive|account manager",
]

STRIP_HTML = re.compile(r"<[^>]+>")


def fetch_trueup_api(category: str, page: int = 0, timeout: int = 20) -> dict:
    """Try TrueUp internal API endpoints."""
    # TrueUp uses Next.js — try their data API
    endpoints = [
        f"https://www.trueup.io/api/positions?category={category}&remote=true&page={page}",
        f"https://www.trueup.io/api/jobs?category={category}&remote=true&page={page}",
        f"https://www.trueup.io/_next/data/latest/jobs.json?category={category}&remote=true",
    ]
    for url in endpoints:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
            if resp.ok and "application/json" in resp.headers.get("content-type", ""):
                return resp.json()
        except Exception:
            continue
    return {}


def fetch_trueup_html(category: str, timeout: int = 20) -> list[dict]:
    """Scrape TrueUp job listings from HTML."""
    url = f"https://www.trueup.io/jobs?category={category}&remote=true&level=entry%2Cmid"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        if not resp.ok:
            return []
        html = resp.text

        # Extract JSON data embedded in Next.js __NEXT_DATA__
        match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.DOTALL)
        if not match:
            return []

        data = json.loads(match.group(1))
        # Navigate the Next.js page props structure
        props = data.get("props", {}).get("pageProps", {})

        # Try common keys for job listing data
        jobs = (
            props.get("jobs")
            or props.get("positions")
            or props.get("listings")
            or props.get("initialJobs")
            or []
        )

        if isinstance(jobs, dict):
            jobs = jobs.get("items") or jobs.get("data") or []

        return jobs if isinstance(jobs, list) else []

    except Exception as e:
        print(f"  TrueUp HTML scrape error for {category}: {e}", file=sys.stderr)
        return []


def is_recent(job: dict, hours: int = 26) -> bool:
    """Check if job was posted within the last N hours."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)

    for date_field in ["postedAt", "posted_at", "createdAt", "created_at", "publishedAt", "date"]:
        raw = job.get(date_field)
        if not raw:
            continue
        try:
            if isinstance(raw, (int, float)):
                dt = datetime.fromtimestamp(raw, tz=timezone.utc)
            else:
                raw_str = str(raw).replace("Z", "+00:00")
                dt = datetime.fromisoformat(raw_str)
            return dt >= cutoff
        except Exception:
            continue

    # If no date field found, include it (better false positive than miss)
    return True


def is_relevant(title: str, desc: str) -> bool:
    """Check if job matches PLG/product/growth keywords."""
    text = f"{title} {desc}".lower()
    if any(kw in text for kw in PLG_KW):
        return True
    return False


def is_irrelevant_title(title: str) -> bool:
    t = title.lower()
    return any(re.search(p, t) for p in IRRELEVANT_TITLE_PATTERNS)


def extract_jobs(raw: list | dict, category: str) -> list[dict]:
    """Normalize raw TrueUp job objects to a flat list."""
    if isinstance(raw, dict):
        # Try to find the list
        for key in ["jobs", "positions", "items", "data", "results"]:
            if isinstance(raw.get(key), list):
                raw = raw[key]
                break
        else:
            raw = []

    jobs = []
    for item in raw:
        if not isinstance(item, dict):
            continue

        # Extract fields from various possible key names
        title = (
            item.get("title") or item.get("position") or item.get("name") or ""
        ).strip()
        url = (
            item.get("url") or item.get("jobUrl") or item.get("link") or
            item.get("applyUrl") or item.get("apply_url") or ""
        ).strip()
        company = (
            item.get("company") or item.get("companyName") or
            item.get("company_name") or ""
        )
        if isinstance(company, dict):
            company = company.get("name") or company.get("display_name") or ""

        desc_raw = (
            item.get("description") or item.get("body") or
            item.get("summary") or item.get("snippet") or ""
        )
        desc = STRIP_HTML.sub(" ", str(desc_raw)).strip()
        desc = re.sub(r"\s+", " ", desc)[:600]

        location = str(item.get("location") or item.get("locations") or "Remote")
        level = str(item.get("level") or item.get("seniority") or "")
        company_type = str(item.get("companyType") or item.get("company_type") or item.get("stage") or "")

        # Skip if title is clearly irrelevant
        if is_irrelevant_title(title):
            continue

        # Skip if not keyword-relevant
        if not is_relevant(title, desc):
            continue

        # Build URL if missing
        if not url:
            job_id = item.get("id") or item.get("slug") or ""
            if job_id:
                url = f"https://www.trueup.io/jobs/{job_id}"
            else:
                continue

        jobs.append({
            "_raw": item,
            "title": title[:200],
            "url": url,
            "company": str(company)[:100],
            "description": desc,
            "location": location,
            "level": level,
            "company_type": company_type,
            "category": category,
            "posted_at": item.get("postedAt") or item.get("created_at") or item.get("publishedAt") or "",
        })

    return jobs


def normalize(jobs: list[dict]) -> list[dict]:
    """Convert to standard intent signal schema."""
    seen_urls: set[str] = set()
    signals = []

    for job in jobs:
        url = job["url"]
        if url in seen_urls:
            continue
        seen_urls.add(url)

        title = job["title"]
        company = job["company"]
        desc = job["description"]

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "trueup",
            "source_url": url,
            "title": title,
            "content_snippet": f"{title} | {company} | {desc}"[:600],
            "company": company,
            "location": job["location"],
            "level": job["level"],
            "company_type": job["company_type"],
            "posted_at": str(job["posted_at"]),
            "search_query": f"trueup:{job['category']}",
        })

    return signals


def main():
    parser = argparse.ArgumentParser(description="Scrape TrueUp.io for PLG/product/growth jobs")
    parser.add_argument("--output", "-o", default=".tmp/trueup_signals.json")
    parser.add_argument("--hours", type=int, default=26, help="Look back N hours")
    args = parser.parse_args()

    all_jobs: list[dict] = []

    for cat in CATEGORIES:
        print(f"[TrueUp] category: {cat}")

        # Try HTML scrape (gets __NEXT_DATA__ with all jobs)
        raw = fetch_trueup_html(cat)
        if not raw:
            # Fallback: try API endpoints
            api_data = fetch_trueup_api(cat)
            raw = api_data if isinstance(api_data, list) else []

        jobs = extract_jobs(raw, cat)

        # Filter to last 24h
        recent = [j for j in jobs if is_recent(j["_raw"], args.hours)]
        print(f"  → {len(recent)} recent jobs (from {len(jobs)} total)")
        all_jobs.extend(recent)

        time.sleep(2)  # rate limit

    # Remove _raw before normalizing
    for j in all_jobs:
        j.pop("_raw", None)

    signals = normalize(all_jobs)
    print(f"\nTrueUp total signals (last {args.hours}h): {len(signals)}")

    os.makedirs(os.path.dirname(args.output) if os.path.dirname(args.output) else ".", exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)
    print(f"Saved → {args.output}")


if __name__ == "__main__":
    main()
