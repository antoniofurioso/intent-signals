#!/usr/bin/env python3
"""
Job Board Intent Scraper v2 — tightly scoped for ConfiguraThor + PLG.

Indeed jobs that signal a company NEEDS a configurator (vs hiring in-house)
or needs PLG/growth strategy help.

Usage:
    python3 scrape_job_boards.py --output .tmp/jobboard_signals.json
"""

import os
import sys
import json
import time
import argparse
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Tight search queries — focus on what ConfiguraThor/PLG actually solves
INDEED_QUERIES = [
    # ConfiguraThor: companies looking for 3D/configurator capability
    # (if they're hiring for it, they might also outsource it)
    {"query": "3D product configurator", "location": ""},
    {"query": "product configurator developer", "location": ""},
    {"query": "ecommerce 3D visualization", "location": ""},

    # PLG: companies hiring growth roles = they need strategy
    # (fractional/consulting is an alternative to full-time hire)
    {"query": "product-led growth manager", "location": ""},
    {"query": "head of growth SaaS", "location": ""},
]


def scrape_indeed(queries, limit_per_query=10):
    """Scrape Indeed jobs via Apify."""
    api_token = os.environ.get("APIFY_API_TOKEN")
    if not api_token:
        raise ValueError("APIFY_API_TOKEN not found")

    actor_id = "misceres~indeed-scraper"
    run_url = f"https://api.apify.com/v2/acts/{actor_id}/runs?token={api_token}"
    all_results = []

    for i, q in enumerate(queries):
        print(f"[{i+1}/{len(queries)}] {q['query']}")

        input_data = {
            "position": q["query"],
            "country": "US",
            "location": q.get("location", ""),
            "maxItems": min(limit_per_query, 10),
            "parseCompanyDetails": False,
            "saveOnlyUniqueItems": True,
            "followApplyRedirects": False,
        }

        try:
            response = requests.post(run_url, json=input_data, timeout=30)
            if not response.ok:
                print(f"  Error: {response.status_code}", file=sys.stderr)
                continue

            run_info = response.json()
            run_id = run_info.get("data", {}).get("id")
            dataset_id = run_info.get("data", {}).get("defaultDatasetId")

            status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={api_token}"
            for _ in range(40):
                time.sleep(3)
                sr = requests.get(status_url, timeout=15)
                if sr.ok:
                    st = sr.json().get("data", {}).get("status")
                    if st == "SUCCEEDED": break
                    elif st in ("FAILED", "ABORTED", "TIMED-OUT"):
                        print(f"  Failed: {st}", file=sys.stderr)
                        break

            dr = requests.get(f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={api_token}", timeout=15)
            if dr.ok:
                jobs = dr.json()
                for job in jobs:
                    job["_search_query"] = q["query"]
                all_results.extend(jobs)
                print(f"  {len(jobs)} jobs")

        except Exception as e:
            print(f"  Error: {e}", file=sys.stderr)
        time.sleep(2)

    return all_results


def normalize_results(raw_jobs):
    """Normalize Indeed jobs."""
    signals = []
    seen = set()

    for job in raw_jobs:
        url = job.get("url") or job.get("externalApplyLink", "")
        if not url or url in seen:
            continue
        seen.add(url)

        title = job.get("positionName", "") or job.get("title", "")
        description = job.get("description", "")
        company = job.get("company", "")
        location = job.get("location", "")
        query = job.get("_search_query", "")
        salary = job.get("salary", "")

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "indeed",
            "source_url": url,
            "title": title[:200],
            "content_snippet": description[:400],
            "company": company,
            "location": location,
            "salary": salary,
            "search_query": query,
            "posted_at": job.get("postedAt", "") or job.get("scrapedAt", ""),
        })

    print(f"Normalized {len(signals)} Indeed signals")
    return signals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", "-o", default=".tmp/jobboard_signals.json")
    parser.add_argument("--limit", "-l", type=int, default=10)
    args = parser.parse_args()

    raw = scrape_indeed(INDEED_QUERIES, limit_per_query=args.limit)
    signals = normalize_results(raw)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)

    print(f"Saved {len(signals)} signals to {args.output}")


if __name__ == "__main__":
    main()
