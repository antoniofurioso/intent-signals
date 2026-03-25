#!/usr/bin/env python3
"""
RemoteOK Intent Scraper — free public API, no auth needed.

RemoteOK provides a completely open JSON API with remote job listings.
Used as a supplement to Indeed (which blocks bots) for job signals.

API: https://remoteok.com/api  (returns last ~30 days of jobs)
We filter to last 24 hours + our keywords.

Usage:
    python3 scrape_remoteok.py --output .tmp/remoteok_signals.json
"""

import os
import sys
import json
import time
import re
import argparse
import requests
from datetime import datetime, timezone, timedelta

# ── Keyword groups ─────────────────────────────────────────────────────────────
# RemoteOK tags: search by job tags or scan all recent jobs for keywords

# Tags to query via the API
REMOTEOK_TAG_QUERIES = [
    # PLG / Growth
    "growth",
    "growth-hacking",
    "saas",
    # ConfiguraThor: 3D/ecommerce talent signals
    "ecommerce",
    "shopify",
    "3d",
]

# Keywords to match in job title/description (for non-tagged results)
CONFIGURATHOR_KW = [
    "3d configurator", "product configurator", "3d visualization",
    "webgl", "3d product", "product customizer", "ecommerce 3d",
    "shopify 3d", "zakeke", "threekit", "customily",
]

PLG_KW = [
    "product-led growth", "product led growth", "plg",
    "head of growth", "vp growth", "growth consultant",
    "distribution strategy", "activation", "saas growth",
    "fractional growth", "fractional cmo", "growth advisor",
    "user activation", "onboarding optimization",
    "growth hacking", "growth marketer", "growth manager",
    "chief growth", "vp marketing saas", "demand generation",
]

# Also match if the job has these TAGS on RemoteOK
PLG_TAGS = {"growth", "growth-hacking", "marketing", "seo", "conversion"}
CONFIG_TAGS = {"ecommerce", "shopify", "woocommerce", "3d", "webgl", "threejs"}

HEADERS = {
    "User-Agent": "IntentRadar/2.0 (lead research tool)",
    "Accept": "application/json",
}

NOISE_PHRASES = [
    "for hire", "looking for job", "resume", "my portfolio",
    "3d artist", "3d modeling", "3d animation", "game dev",
]


def fetch_remoteok(tag: str, timeout: int = 15) -> list[dict]:
    """Fetch jobs from RemoteOK for a given tag."""
    url = f"https://remoteok.com/api?tag={tag}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        # First item is legal disclaimer object, skip it
        return [j for j in data if isinstance(j, dict) and "position" in j]
    except Exception as e:
        print(f"  RemoteOK fetch failed for tag '{tag}': {e}", file=sys.stderr)
        return []


def classify_signal(title: str, desc: str, tags: list) -> str:
    """Determine service match. Returns 'configurathor', 'plg', 'both', or ''."""
    text = f"{title} {desc}".lower()
    tags_set = {t.lower() for t in tags}

    is_config = (
        any(kw in text for kw in CONFIGURATHOR_KW)
        or bool(tags_set & CONFIG_TAGS)
    )
    is_plg = (
        any(kw in text for kw in PLG_KW)
        or bool(tags_set & PLG_TAGS)
    )
    if is_config and is_plg:
        return "both"
    if is_config:
        return "configurathor"
    if is_plg:
        return "plg"
    return ""


def normalize(raw_jobs: list[dict], hours_window: int = 26) -> list[dict]:
    """Filter to last N hours + keyword match + normalize schema."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_window)
    seen_urls: set[str] = set()
    signals = []

    for job in raw_jobs:
        # Parse date
        epoch = job.get("epoch")
        if epoch:
            try:
                job_dt = datetime.fromtimestamp(int(epoch), tz=timezone.utc)
                if job_dt < cutoff:
                    continue
                posted_at = job_dt.isoformat()
            except Exception:
                posted_at = ""
        else:
            posted_at = ""

        url = job.get("url", "")
        if not url:
            url = f"https://remoteok.com/remote-jobs/{job.get('id', '')}"
        if url in seen_urls:
            continue
        seen_urls.add(url)

        title = job.get("position", "") or ""
        company = job.get("company", "") or ""
        # Strip HTML from description
        desc_raw = job.get("description", "") or ""
        desc = re.sub(r"<[^>]+>", " ", desc_raw).strip()
        desc = re.sub(r"\s+", " ", desc)[:500]

        text = f"{title} {desc}".lower()
        if any(p in text for p in NOISE_PHRASES):
            continue

        tags_list = job.get("tags", []) or []
        service_match = classify_signal(title, desc, tags_list)
        if not service_match:
            continue  # Doesn't match either service

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "remoteok",
            "source_url": url,
            "title": title[:200],
            "content_snippet": f"{title} | {company} | {desc}"[:600],
            "company": company,
            "service_match": service_match,
            "tags": ", ".join(job.get("tags", [])[:8]),
            "posted_at": posted_at,
            "search_query": "remoteok",
        })

    return signals


def main():
    parser = argparse.ArgumentParser(description="Scrape RemoteOK for intent signals")
    parser.add_argument("--output", "-o", default=".tmp/remoteok_signals.json")
    parser.add_argument("--hours", type=int, default=26, help="Look back N hours")
    args = parser.parse_args()

    all_raw: list[dict] = []

    for i, tag in enumerate(REMOTEOK_TAG_QUERIES):
        print(f"[{i+1}/{len(REMOTEOK_TAG_QUERIES)}] RemoteOK tag: {tag}")
        jobs = fetch_remoteok(tag)
        all_raw.extend(jobs)
        print(f"  -> {len(jobs)} jobs")
        time.sleep(1.5)

    signals = normalize(all_raw, hours_window=args.hours)
    print(f"\nTotal RemoteOK signals (last {args.hours}h, keyword-matched): {len(signals)}")

    os.makedirs(os.path.dirname(args.output) if os.path.dirname(args.output) else ".", exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)
    print(f"Saved -> {args.output}")


if __name__ == "__main__":
    main()
