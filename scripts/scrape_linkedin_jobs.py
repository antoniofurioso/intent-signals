#!/usr/bin/env python3
"""
LinkedIn Jobs Intent Scraper v2 — tight queries for ConfiguraThor + PLG.

Logic: if a company is hiring for a 3D/configurator role, they NEED the capability.
ConfiguraThor is the outsource alternative. Same for PLG — hiring = they need strategy.

Uses Apify LinkedIn scraper. Falls back to free LinkedIn public search if actor fails.

Usage:
    python3 scrape_linkedin_jobs.py --output .tmp/linkedin_signals.json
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

# ConfiguraThor queries — companies hiring for configurator/3D capability
# = they need the capability, might outsource instead of hiring
SEARCH_QUERIES = [
    "3D product configurator",
    "product configurator ecommerce",
    "3D visualization ecommerce",
    "WebGL developer ecommerce",
    # PLG queries — companies hiring growth = need strategy help
    "product-led growth",
    "head of growth SaaS",
    "growth product manager PLG",
]


def scrape_linkedin_jobs(queries, limit_per_query=10):
    """Try Apify first, fall back to free LinkedIn search."""
    api_token = os.environ.get("APIFY_API_TOKEN")

    # Try multiple actors in order of preference
    actors = [
        "hMvNSpz3JnHgl5jkh",          # apidojo/linkedin-jobs-scraper
        "BHzefUZlZRKWxkTck",          # anchor/linkedin-scraper
        "gdbRh1JpCfmMRnoMN",          # bebity/linkedin-jobs-scraper
    ]

    all_results = []

    for i, query in enumerate(queries):
        print(f"[{i+1}/{len(queries)}] {query}")
        found = False

        for actor_id in actors:
            if found:
                break

            run_url = f"https://api.apify.com/v2/acts/{actor_id}/runs?token={api_token}"
            input_data = {
                "title": query,
                "publishedAt": "r86400",  # Last 24 hours
                "rows": min(limit_per_query, 10),
                "proxy": {"useApifyProxy": True},
            }

            try:
                resp = requests.post(run_url, json=input_data, timeout=30)
                if not resp.ok:
                    continue

                run_info = resp.json()
                run_id = run_info.get("data", {}).get("id")
                ds_id = run_info.get("data", {}).get("defaultDatasetId")

                status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={api_token}"
                for _ in range(40):
                    time.sleep(3)
                    sr = requests.get(status_url, timeout=15)
                    if sr.ok:
                        st = sr.json().get("data", {}).get("status")
                        if st == "SUCCEEDED":
                            break
                        elif st in ("FAILED", "ABORTED", "TIMED-OUT"):
                            break

                dr = requests.get(f"https://api.apify.com/v2/datasets/{ds_id}/items?token={api_token}", timeout=15)
                if dr.ok:
                    jobs = dr.json()
                    # Filter out error responses
                    valid = [j for j in jobs if not j.get("error")]
                    if valid:
                        for j in valid:
                            j["_search_query"] = query
                        all_results.extend(valid)
                        print(f"  {len(valid)} jobs (actor: {actor_id[:8]})")
                        found = True
            except Exception as e:
                continue

        if not found:
            # Fallback: LinkedIn public search (limited but free)
            fallback = scrape_linkedin_free(query, limit_per_query)
            if fallback:
                all_results.extend(fallback)
                print(f"  {len(fallback)} jobs (free fallback)")

        time.sleep(2)

    return all_results


def fetch_job_description(job_url, headers):
    """Fetch individual LinkedIn job page to extract description."""
    try:
        resp = requests.get(job_url, headers=headers, timeout=10)
        if not resp.ok:
            return ""
        import re
        html = resp.text
        # LinkedIn public job pages have description in show-more-less-html
        desc_match = re.search(
            r'class="show-more-less-html__markup[^"]*"[^>]*>(.*?)</div>',
            html, re.DOTALL
        )
        if desc_match:
            # Strip HTML tags
            desc = re.sub(r'<[^>]+>', ' ', desc_match.group(1))
            desc = re.sub(r'\s+', ' ', desc).strip()
            return desc[:800]
        # Fallback: description__text
        desc_match = re.search(
            r'class="description__text[^"]*"[^>]*>(.*?)</section>',
            html, re.DOTALL
        )
        if desc_match:
            desc = re.sub(r'<[^>]+>', ' ', desc_match.group(1))
            desc = re.sub(r'\s+', ' ', desc).strip()
            return desc[:800]
        return ""
    except Exception:
        return ""


def scrape_linkedin_free(query, limit=10):
    """Fallback: scrape LinkedIn's public job search (no login needed)."""
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
    url = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    params = {
        "keywords": query,
        "location": "United States",
        "f_TPR": "r86400",  # Past 24 hours
        "start": 0,
    }

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        if not resp.ok:
            return []

        # Parse the HTML response for job cards
        import re
        jobs = []
        html = resp.text

        # Extract job card data
        titles = re.findall(r'class="base-search-card__title"[^>]*>([^<]+)', html)
        companies = re.findall(r'class="base-search-card__subtitle"[^>]*>([^<]+)', html)
        locations = re.findall(r'class="job-search-card__location"[^>]*>([^<]+)', html)
        links = re.findall(r'href="(https://www\.linkedin\.com/jobs/view/[^"?]+)', html)

        for j in range(min(len(titles), limit)):
            job_url = links[j] if j < len(links) else ""
            job = {
                "title": titles[j].strip() if j < len(titles) else "",
                "companyName": companies[j].strip() if j < len(companies) else "",
                "location": locations[j].strip() if j < len(locations) else "",
                "jobUrl": job_url,
                "_search_query": query,
            }

            # Fetch description from individual job page (top 5 only to avoid rate limits)
            if job_url and j < 5:
                desc = fetch_job_description(job_url, headers)
                if desc:
                    job["description"] = desc
                time.sleep(1)  # Rate limit

            jobs.append(job)

        return jobs

    except Exception as e:
        print(f"  Fallback error: {e}", file=sys.stderr)
        return []


def normalize_results(raw_jobs):
    """Normalize LinkedIn jobs."""
    signals = []
    seen = set()

    for job in raw_jobs:
        url = job.get("jobUrl") or job.get("link") or job.get("url", "")
        if not url or url in seen:
            continue
        seen.add(url)

        title = job.get("title", "")
        description = job.get("description", "") or job.get("descriptionText", "") or ""
        company = job.get("companyName", "") or job.get("company", "")
        location = job.get("location", "") or job.get("formattedLocation", "")
        query = job.get("_search_query", "")

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "linkedin",
            "source_url": url,
            "title": title[:200],
            "content_snippet": description[:400],
            "company": company,
            "location": location,
            "search_query": query,
            "posted_at": job.get("postedAt", "") or job.get("publishedAt", ""),
        })

    print(f"Normalized {len(signals)} LinkedIn signals")
    return signals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", "-o", default=".tmp/linkedin_signals.json")
    parser.add_argument("--limit", "-l", type=int, default=10)
    args = parser.parse_args()

    raw = scrape_linkedin_jobs(SEARCH_QUERIES, limit_per_query=args.limit)
    signals = normalize_results(raw)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)

    print(f"Saved {len(signals)} signals to {args.output}")


if __name__ == "__main__":
    main()
