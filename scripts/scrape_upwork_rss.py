#!/usr/bin/env python3
"""
Upwork Intent Scraper — Free RSS feed, no API key needed.

Searches Upwork's public RSS feed for jobs matching ConfiguraThor + PLG keywords.
Looks at jobs posted in the last 24 hours.

Usage:
    python3 scrape_upwork_rss.py --output .tmp/upwork_signals.json
"""

import os
import sys
import json
import time
import argparse
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

# ── Tight search queries for both services ─────────────────────────────────────
SEARCH_QUERIES = [
    # ConfiguraThor
    "3d product configurator",
    "product configurator ecommerce",
    "3d visualization ecommerce",
    "shopify 3d configurator",
    "woocommerce product customizer",
    "webgl ecommerce developer",
    "zakeke alternative",
    "product customizer shopify",
    # PLG / Distribution
    "product-led growth consultant",
    "saas growth strategy",
    "fractional head of growth",
    "distribution strategy saas",
    "onboarding optimization saas",
    "plg advisor",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; IntentRadar/2.0; +https://eyedex.co)",
    "Accept": "application/rss+xml,application/xml,text/xml",
}

NOISE_PHRASES = [
    "for hire", "hire me", "my services", "looking for job", "looking for work",
    "resume", "i am available", "i built", "open source", "tutorial",
]


def fetch_rss(query: str, timeout: int = 15) -> list[dict]:
    """Fetch and parse a single Upwork RSS query."""
    encoded = quote_plus(query)
    url = f"https://www.upwork.com/ab/feed/jobs/rss?q={encoded}&sort=recency&paging=0%3B25"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  ⚠ RSS fetch failed for '{query}': {e}", file=sys.stderr)
        return []

    try:
        root = ET.fromstring(resp.content)
    except ET.ParseError as e:
        print(f"  ⚠ XML parse error for '{query}': {e}", file=sys.stderr)
        return []

    items = []
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = (item.findtext("description") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()

        # Parse publish date — skip if older than 24h
        posted_at = None
        age_hours = None
        if pub_date:
            try:
                dt = parsedate_to_datetime(pub_date)
                posted_at = dt.isoformat()
                age_hours = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
            except Exception:
                pass

        if age_hours is not None and age_hours > 26:
            continue  # Outside 24h window

        items.append({
            "title": title,
            "link": link,
            "description": desc,
            "pub_date": pub_date,
            "posted_at": posted_at,
            "search_query": query,
        })

    return items


def is_noise(title: str, desc: str) -> bool:
    text = f"{title} {desc}".lower()
    return any(p in text for p in NOISE_PHRASES)


def normalize(raw_items: list[dict]) -> list[dict]:
    """Deduplicate + normalize to standard signal format."""
    seen_urls: set[str] = set()
    signals = []

    for item in raw_items:
        url = item["link"]
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        title = item["title"]
        desc = item["description"]

        if is_noise(title, desc):
            continue

        # Strip HTML tags from description
        import re
        clean_desc = re.sub(r"<[^>]+>", " ", desc).strip()
        clean_desc = re.sub(r"\s+", " ", clean_desc)[:500]

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "upwork",
            "source_url": url,
            "title": title[:200],
            "content_snippet": f"{title} {clean_desc}"[:600],
            "search_query": item.get("search_query", ""),
            "posted_at": item.get("posted_at", ""),
        })

    return signals


def main():
    parser = argparse.ArgumentParser(description="Scrape Upwork RSS for intent signals")
    parser.add_argument("--output", "-o", default=".tmp/upwork_signals.json")
    parser.add_argument("--queries", "-q", nargs="*", help="Override default queries")
    args = parser.parse_args()

    queries = args.queries or SEARCH_QUERIES
    all_raw: list[dict] = []

    for i, query in enumerate(queries):
        print(f"[{i+1}/{len(queries)}] Upwork RSS: {query}")
        items = fetch_rss(query)
        all_raw.extend(items)
        print(f"  → {len(items)} items (last 24h)")
        time.sleep(2)  # Be polite

    signals = normalize(all_raw)
    print(f"\nTotal unique Upwork signals: {len(signals)}")

    os.makedirs(os.path.dirname(args.output) if os.path.dirname(args.output) else ".", exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)
    print(f"Saved → {args.output}")


if __name__ == "__main__":
    main()
