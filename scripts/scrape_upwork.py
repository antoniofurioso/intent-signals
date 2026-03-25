#!/usr/bin/env python3
"""
Upwork Intent Scraper v2 — tight keywords matching ConfiguraThor + PLG consulting.

Usage:
    python3 scrape_upwork.py --output .tmp/upwork_signals.json
"""

import os
import sys
import json
import time
import argparse
import requests
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()


def scrape_upwork_jobs(limit=50, days=7):
    """Scrape Upwork jobs via Apify."""
    api_token = os.environ.get("APIFY_API_TOKEN")
    if not api_token:
        raise ValueError("APIFY_API_TOKEN not found")

    actor_id = "upwork-vibe~upwork-job-scraper"
    run_url = f"https://api.apify.com/v2/acts/{actor_id}/runs?token={api_token}"
    from_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    input_data = {
        "limit": limit,
        "fromDate": from_date,
    }

    print(f"Scraping Upwork (limit: {limit}, from: {from_date})")
    response = requests.post(run_url, json=input_data, timeout=30)
    if not response.ok:
        raise Exception(f"Failed: {response.text}")

    run_info = response.json()
    run_id = run_info.get("data", {}).get("id")
    dataset_id = run_info.get("data", {}).get("defaultDatasetId")

    status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={api_token}"
    for _ in range(60):
        time.sleep(3)
        sr = requests.get(status_url, timeout=15)
        if sr.ok:
            st = sr.json().get("data", {}).get("status")
            if st == "SUCCEEDED":
                break
            elif st in ("FAILED", "ABORTED", "TIMED-OUT"):
                raise Exception(f"Actor: {st}")

    dr = requests.get(f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={api_token}", timeout=15)
    return dr.json() if dr.ok else []


def filter_by_intent(jobs):
    """Filter with tight ConfiguraThor + PLG keywords."""

    # ConfiguraThor buyer keywords
    config_kw = [
        "3d configurator", "product configurator", "3d product viewer",
        "product customizer", "3d visualization", "ar try-on", "virtual try-on",
        "webgl ecommerce", "3d ecommerce", "360 product", "product viewer",
        "zakeke", "threekit", "customily", "salsita", "angle3d",
        "3d model shopify", "3d woocommerce", "configurator",
        "interactive product", "product customization ecommerce",
    ]

    # PLG consulting keywords
    plg_kw = [
        "product-led growth", "product led growth", "plg strategy",
        "distribution strategy", "saas growth consultant", "growth advisor",
        "activation optimization", "onboarding optimization",
        "self-serve monetization", "freemium strategy", "plg audit",
        "fractional growth", "saas distribution",
    ]

    matched = []
    for job in jobs:
        text = (job.get("title", "") + " " + job.get("description", "")).lower()

        config_match = any(kw in text for kw in config_kw)
        plg_match = any(kw in text for kw in plg_kw)

        if not config_match and not plg_match:
            continue

        if config_match and plg_match:
            job["_service"] = "both"
        elif config_match:
            job["_service"] = "configurathor"
        else:
            job["_service"] = "plg"

        matched.append(job)

    return matched


def normalize_results(jobs):
    """Normalize to standard signal format."""
    signals = []
    for job in jobs:
        budget = job.get("budget", {})
        if isinstance(budget, dict):
            fixed = budget.get("fixedBudget")
            hourly = budget.get("hourlyRate", {}) or {}
            if fixed:
                budget_str = f"${fixed} fixed"
            elif hourly.get("min") or hourly.get("max"):
                budget_str = f"${hourly.get('min', 0)}-${hourly.get('max', 0)}/hr"
            else:
                budget_str = "Not specified"
        else:
            budget_str = str(budget) if budget else "Not specified"

        client = job.get("client", {}) or {}
        stats = client.get("stats", {}) or {}

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "upwork",
            "source_url": job.get("externalLink", "") or job.get("url", ""),
            "title": job.get("title", "")[:200],
            "content_snippet": job.get("description", "")[:400],
            "service_match": job.get("_service", ""),
            "budget": budget_str,
            "skills": ", ".join(job.get("skills", [])[:8]),
            "client_country": client.get("countryCode", ""),
            "client_total_spent": stats.get("totalSpent", 0),
            "client_hires": stats.get("totalHires", 0),
            "posted_at": job.get("createdAt", ""),
            "company": "",  # Upwork doesn't expose company names
        })

    print(f"Normalized {len(signals)} Upwork signals")
    return signals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", "-o", default=".tmp/upwork_signals.json")
    parser.add_argument("--limit", "-l", type=int, default=50)
    parser.add_argument("--days", "-d", type=int, default=7)
    args = parser.parse_args()

    raw = scrape_upwork_jobs(limit=args.limit, days=args.days)
    filtered = filter_by_intent(raw)
    signals = normalize_results(filtered)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)

    print(f"Saved {len(signals)} signals to {args.output}")


if __name__ == "__main__":
    main()
