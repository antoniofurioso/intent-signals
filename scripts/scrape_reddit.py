#!/usr/bin/env python3
"""
Reddit Intent Scraper v2 — tightly scoped to ConfiguraThor + PLG consulting.
Uses Reddit's free public JSON API. Deprioritized vs LinkedIn/Indeed.

Searches specific subreddits for high-intent posts only.
Aggressive negative filtering built in.

Usage:
    python3 scrape_reddit.py --output .tmp/reddit_signals.json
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

# Tight keyword groups — each is a Reddit search query
# Fewer, more specific queries = less noise
SEARCH_QUERIES = [
    # ConfiguraThor — ecommerce buyers looking for configurators
    '"product configurator" ecommerce',
    '"3d configurator" (shopify OR woocommerce)',
    '(zakeke OR threekit OR customily OR salsita) (alternative OR review OR pricing OR issues)',
    '"product customizer" (shopify OR woocommerce OR ecommerce)',
    '"3d product viewer" ecommerce',
    '"ar try-on" OR "virtual try-on" ecommerce',

    # PLG Consulting — SaaS founders with distribution/activation pain
    '"product-led growth" (help OR consultant OR advisor OR strategy)',
    '"activation rate" (improve OR low OR struggling OR optimize)',
    '"distribution strategy" saas',
    '"onboarding optimization" saas',
    '(freemium OR "free trial") (strategy OR conversion OR advice) saas',
]

# Subreddits to search within (restrict to relevant communities)
TARGET_SUBREDDITS = {
    "ecommerce", "shopify", "WooCommerce", "webdev", "Entrepreneur",
    "SaaS", "startups", "ProductManagement", "growthhacking",
    "EntrepreneurRideAlong", "indiehackers", "smallbusiness",
    "ecommercesolutions",
}


def scrape_reddit(queries, limit=15, days=1):
    """Search Reddit with tight queries."""
    headers = {"User-Agent": "IntentRadar/2.0 (lead research)"}
    time_filter = "day" if days <= 1 else "week" if days <= 7 else "month"
    all_results = []

    for i, query in enumerate(queries):
        print(f"[{i+1}/{len(queries)}] {query[:70]}...")

        url = "https://www.reddit.com/search.json"
        params = {
            "q": query,
            "sort": "new",
            "t": time_filter,
            "limit": min(limit, 20),
            "type": "link",
        }

        try:
            resp = requests.get(url, params=params, headers=headers, timeout=15)
            if resp.status_code == 429:
                time.sleep(10)
                resp = requests.get(url, params=params, headers=headers, timeout=15)
            if not resp.ok:
                print(f"  Error: {resp.status_code}", file=sys.stderr)
                continue

            posts = resp.json().get("data", {}).get("children", [])
            all_results.extend([p.get("data", {}) for p in posts])
            print(f"  {len(posts)} posts")

        except Exception as e:
            print(f"  Error: {e}", file=sys.stderr)

        time.sleep(3)  # Rate limit

    return all_results


def is_noise(title, body):
    """Pre-filter obvious noise before scoring."""
    text = f"{title} {body}".lower()

    noise_patterns = [
        "[for hire]", "hire me", "my portfolio", "my services",
        "i am available", "looking for job", "looking for work",
        "looking for internship", "resume", "cover letter",
        "i built", "i created", "i made", "just launched",
        "show hn", "shameless plug", "self promo",
        "game dev", "unity", "unreal engine", "blender",
        "3d print", "3d animation", "character model",
        "tutorial", "learning", "beginner", "new to",
    ]
    return any(p in text for p in noise_patterns)


def normalize_results(raw_posts):
    """Normalize and pre-filter Reddit posts."""
    signals = []
    seen_urls = set()

    for post in raw_posts:
        permalink = post.get("permalink", "")
        url = f"https://www.reddit.com{permalink}" if permalink else ""
        if url in seen_urls or not url:
            continue
        seen_urls.add(url)

        title = post.get("title", "")
        body = post.get("selftext", "") or ""
        subreddit = post.get("subreddit", "")

        # Pre-filter noise
        if is_noise(title, body):
            continue

        author = post.get("author", "unknown")

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "reddit",
            "source_url": url,
            "subreddit": subreddit,
            "author": author,
            "author_profile": f"https://www.reddit.com/user/{author}",
            "title": title[:200],
            "content_snippet": (title + " " + body)[:400],
            "upvotes": post.get("score", 0),
            "comments": post.get("num_comments", 0),
            "posted_at": post.get("created_utc", ""),
        })

    print(f"Normalized {len(signals)} Reddit signals (after noise filter)")
    return signals


def main():
    parser = argparse.ArgumentParser(description="Scrape Reddit for intent signals")
    parser.add_argument("--output", "-o", default=".tmp/reddit_signals.json")
    parser.add_argument("--limit", "-l", type=int, default=15, help="Max per query")
    parser.add_argument("--days", "-d", type=int, default=1, help="Look back N days")
    args = parser.parse_args()

    raw = scrape_reddit(SEARCH_QUERIES, limit=args.limit, days=args.days)
    signals = normalize_results(raw)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)

    print(f"Saved {len(signals)} signals to {args.output}")


if __name__ == "__main__":
    main()
