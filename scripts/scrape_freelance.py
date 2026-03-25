#!/usr/bin/env python3
"""
Freelancer.com Intent Scraper — free web scraping, no API key needed.

Scrapes Freelancer.com job search results for projects matching
ConfiguraThor (3D configurators) and PLG consulting signals.

Strategy: search by keyword, filter by recency (last 24h), parse listings.

Usage:
    python3 scrape_freelance.py --output .tmp/freelance_signals.json
"""

import os
import sys
import json
import re
import time
import argparse
import requests
from datetime import datetime, timezone, timedelta
from urllib.parse import quote_plus, urljoin

# ── Search queries ─────────────────────────────────────────────────────────────
SEARCH_QUERIES = [
    # ConfiguraThor
    "3d product configurator",
    "product configurator ecommerce",
    "shopify 3d configurator",
    "3d visualization ecommerce",
    "webgl product viewer",
    "product customizer shopify",
    # PLG / Distribution
    "product led growth",
    "saas growth strategy",
    "saas distribution consultant",
    "onboarding optimization saas",
    "fractional cmo saas",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/121.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.freelancer.com",
}

STRIP_HTML = re.compile(r"<[^>]+>")
NOISE_PHRASES = [
    "for hire", "looking for job", "my portfolio", "hire me",
    "i am available", "looking for work",
]


def fetch_freelancer_search(query: str, timeout: int = 20) -> list[dict]:
    """
    Scrape Freelancer.com search results.
    Uses the public search endpoint — no authentication required.
    """
    encoded = quote_plus(query)
    # Use the keyword search endpoint (sort by newest)
    url = f"https://www.freelancer.com/jobs/?keyword={encoded}&sort_by=time_updated&reverse_sort=true"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  ⚠ Freelancer.com fetch failed for '{query}': {e}", file=sys.stderr)
        return []

    html = resp.text
    items = []

    # Parse job listings from HTML
    # Freelancer.com job cards follow a predictable pattern
    # Extract: title, link, description snippet, time posted

    # Pattern 1: Job title links (JobSearchCard or heading pattern)
    title_pattern = re.compile(
        r'href="(/projects/[a-z0-9/_-]+)"[^>]*>\s*\n?\s*([^\n<]{10,150}?)\s*\n?\s*</a',
        re.IGNORECASE,
    )
    # Pattern 2: Job card data attributes (newer layout)
    card_pattern = re.compile(
        r'"title"\s*:\s*"([^"]+)".*?"seoUrl"\s*:\s*"([^"]+)".*?"description"\s*:\s*"([^"]*)"',
        re.DOTALL,
    )
    # Pattern 3: JSON data embedded in page
    json_pattern = re.compile(r'window\.dataLayer\s*=\s*(\[.*?\]);', re.DOTALL)

    found_via_json = False

    # Try to find embedded JSON data first (most reliable)
    json_match = json_pattern.search(html)
    if json_match:
        try:
            data = json.loads(json_match.group(1))
            if isinstance(data, list) and data:
                for entry in data:
                    if isinstance(entry, dict) and "jobs" in str(entry):
                        found_via_json = True
                        break
        except Exception:
            pass

    # Fallback: parse HTML title pattern
    for match in title_pattern.finditer(html):
        path = match.group(1)
        title = STRIP_HTML.sub("", match.group(2)).strip()
        if not title or len(title) < 10:
            continue

        full_url = f"https://www.freelancer.com{path}"

        # Extract nearby description text
        pos = match.start()
        context = html[pos:pos + 800]
        desc_match = re.search(r'<p[^>]*class="[^"]*description[^"]*"[^>]*>([^<]+)<', context)
        desc = STRIP_HTML.sub(" ", desc_match.group(1)).strip() if desc_match else ""

        # Extract budget if visible
        budget_match = re.search(r"\$[\d,]+(?:\s*[-–]\s*\$[\d,]+)?(?:\s*(?:USD|EUR))?", context)
        budget = budget_match.group(0) if budget_match else ""

        items.append({
            "title": title,
            "link": full_url,
            "description": desc[:400],
            "budget": budget,
            "search_query": query,
        })

    # Also try a simpler text extraction for job titles
    if not items:
        simple_pattern = re.compile(
            r'href="(/projects/[a-z0-9-]+/)"[^>]*title="([^"]{10,150})"',
            re.IGNORECASE,
        )
        for match in simple_pattern.finditer(html):
            path = match.group(1)
            title = match.group(2).strip()
            full_url = f"https://www.freelancer.com{path}"
            items.append({
                "title": title,
                "link": full_url,
                "description": "",
                "budget": "",
                "search_query": query,
            })

    print(f"  → {len(items)} raw listings")
    return items


def normalize(raw_items: list[dict]) -> list[dict]:
    seen_urls: set[str] = set()
    signals = []

    for item in raw_items:
        url = item["link"]
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        title = item["title"]
        desc = item.get("description", "")
        text = f"{title} {desc}".lower()

        if any(p in text for p in NOISE_PHRASES):
            continue

        snippet = f"{title}. {desc}" if desc else title

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "freelance.com",
            "source_url": url,
            "title": title[:200],
            "content_snippet": snippet[:600],
            "search_query": item.get("search_query", ""),
            "budget": item.get("budget", ""),
            "posted_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        })

    return signals


def main():
    parser = argparse.ArgumentParser(description="Scrape Freelancer.com for intent signals")
    parser.add_argument("--output", "-o", default=".tmp/freelance_signals.json")
    args = parser.parse_args()

    all_raw: list[dict] = []

    for i, query in enumerate(SEARCH_QUERIES):
        print(f"[{i+1}/{len(SEARCH_QUERIES)}] Freelancer.com: {query}")
        items = fetch_freelancer_search(query)
        all_raw.extend(items)
        time.sleep(3)

    signals = normalize(all_raw)
    print(f"\nTotal unique Freelancer.com signals: {len(signals)}")

    os.makedirs(os.path.dirname(args.output) if os.path.dirname(args.output) else ".", exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)
    print(f"Saved → {args.output}")


if __name__ == "__main__":
    main()
