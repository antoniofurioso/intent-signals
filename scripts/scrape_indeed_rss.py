#!/usr/bin/env python3
"""
Indeed Intent Scraper — Free RSS feed, no API key needed.

Uses Indeed's public RSS endpoint to find jobs posted in the last 24 hours
that match ConfiguraThor + PLG consulting signals.

Usage:
    python3 scrape_indeed_rss.py --output .tmp/indeed_signals.json
"""

import os
import sys
import json
import time
import re
import argparse
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

# ── Search queries ─────────────────────────────────────────────────────────────
SEARCH_QUERIES = [
    # ConfiguraThor: companies building 3D configurator capability
    {"q": "3D product configurator", "l": ""},
    {"q": "product configurator developer", "l": ""},
    {"q": "ecommerce 3D visualization", "l": ""},
    {"q": "WebGL ecommerce developer", "l": ""},
    {"q": "Shopify 3D developer", "l": ""},
    # PLG / Distribution: companies hiring growth = need strategy
    {"q": "product-led growth manager", "l": ""},
    {"q": "head of growth SaaS", "l": ""},
    {"q": "fractional growth consultant", "l": ""},
    {"q": "SaaS distribution strategy", "l": ""},
    {"q": "growth product manager PLG", "l": ""},
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; IntentRadar/2.0)",
    "Accept": "application/rss+xml,application/xml",
}

STRIP_HTML = re.compile(r"<[^>]+>")


def fetch_indeed_rss(query: str, location: str = "", timeout: int = 15) -> list[dict]:
    """Fetch Indeed RSS for a query, return raw items."""
    encoded_q = quote_plus(query)
    encoded_l = quote_plus(location)
    url = (
        f"https://rss.indeed.com/rss"
        f"?q={encoded_q}"
        f"&l={encoded_l}"
        f"&sort=date"
        f"&fromage=1"   # Jobs from last 1 day
        f"&limit=25"
    )

    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  ⚠ Indeed RSS failed for '{query}': {e}", file=sys.stderr)
        return []

    try:
        root = ET.fromstring(resp.content)
    except ET.ParseError as e:
        print(f"  ⚠ XML parse error: {e}", file=sys.stderr)
        return []

    items = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = (item.findtext("description") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        source = (item.findtext("source") or "").strip()

        # Parse date
        posted_at = None
        try:
            if pub_date:
                dt = parsedate_to_datetime(pub_date)
                posted_at = dt.isoformat()
                age_hours = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
                if age_hours > 26:
                    continue
        except Exception:
            pass

        items.append({
            "title": title,
            "link": link,
            "description": STRIP_HTML.sub(" ", desc).strip(),
            "source": source,
            "posted_at": posted_at,
            "search_query": query,
        })

    return items


NOISE_PHRASES = [
    "for hire", "looking for job", "looking for work", "resume",
    "entry level", "internship", "apprentice",
]


def normalize(raw_items: list[dict]) -> list[dict]:
    seen_urls: set[str] = set()
    signals = []

    for item in raw_items:
        url = item["link"]
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        title = item["title"]
        desc = item["description"]
        text = f"{title} {desc}".lower()

        if any(p in text for p in NOISE_PHRASES):
            continue

        clean_desc = re.sub(r"\s+", " ", desc)[:500]

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "indeed",
            "source_url": url,
            "title": title[:200],
            "content_snippet": f"{title}. {clean_desc}"[:600],
            "search_query": item.get("search_query", ""),
            "posted_at": item.get("posted_at", ""),
            "company": item.get("source", ""),
        })

    return signals


def main():
    parser = argparse.ArgumentParser(description="Scrape Indeed RSS for intent signals")
    parser.add_argument("--output", "-o", default=".tmp/indeed_signals.json")
    args = parser.parse_args()

    all_raw: list[dict] = []

    for i, q in enumerate(SEARCH_QUERIES):
        print(f"[{i+1}/{len(SEARCH_QUERIES)}] Indeed RSS: {q['q']}")
        items = fetch_indeed_rss(q["q"], q.get("l", ""))
        all_raw.extend(items)
        print(f"  → {len(items)} items")
        time.sleep(2)

    signals = normalize(all_raw)
    print(f"\nTotal unique Indeed signals: {len(signals)}")

    os.makedirs(os.path.dirname(args.output) if os.path.dirname(args.output) else ".", exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)
    print(f"Saved → {args.output}")


if __name__ == "__main__":
    main()
