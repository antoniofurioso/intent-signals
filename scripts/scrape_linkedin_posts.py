#!/usr/bin/env python3
"""
LinkedIn Posts/Comments Intent Scraper — finds people discussing
configurators, PLG, and related topics on LinkedIn.

Uses Apify LinkedIn Posts Search actors (no cookies/login needed).
Falls back to DuckDuckGo if no Apify token.

Usage:
    python3 scrape_linkedin_posts.py --output .tmp/linkedin_posts_signals.json
"""

import os
import sys
import json
import re
import time
import argparse
import requests
from datetime import datetime
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()

# LinkedIn search keywords — each becomes a LinkedIn content search
# Keep tight to conserve Apify budget (~$5/mo)
SEARCH_QUERIES = [
    # ConfiguraThor — 3 focused queries
    '"product configurator"',
    '"3d configurator" OR "3d product" ecommerce',
    'zakeke OR threekit OR customily',

    # PLG Consulting — 3 focused queries
    '"product-led growth" saas',
    '"activation rate" OR "onboarding optimization" saas',
    'fractional "head of growth"',
]

# Apify actors to try, in order of preference (slug format)
APIFY_ACTORS = [
    "apimaestro~linkedin-posts-search-scraper-no-cookies",
    "supreme_coder~linkedin-post",
    "curious_coder~linkedin-post-search-scraper",
]


def build_linkedin_search_url(query):
    """Build a LinkedIn content search URL from keywords."""
    encoded = quote_plus(query)
    # datePosted=past-24h filter, sortBy=date_posted
    return (
        f"https://www.linkedin.com/search/results/content/"
        f"?keywords={encoded}&datePosted=%22past-24h%22&sortBy=%22date_posted%22"
    )


def scrape_via_apify(queries, limit_per_query=5):
    """Search LinkedIn posts via Apify actors."""
    api_token = os.environ.get("APIFY_API_TOKEN")
    if not api_token:
        print("No APIFY_API_TOKEN, skipping Apify LinkedIn posts", file=sys.stderr)
        return []

    all_results = []

    for i, query in enumerate(queries):
        print(f"[{i+1}/{len(queries)}] {query[:60]}...")
        found = False

        # Build LinkedIn search URL for this query
        search_url = build_linkedin_search_url(query)

        for actor_slug in APIFY_ACTORS:
            if found:
                break

            # Different actors expect different input formats
            # Try common patterns
            input_variants = [
                # Pattern 1: searchUrl (most common)
                {"searchUrl": search_url, "maxResults": limit_per_query},
                # Pattern 2: url/urls
                {"urls": [search_url], "maxResults": limit_per_query},
                # Pattern 3: keyword-based
                {"keyword": query, "maxResults": limit_per_query, "datePosted": "past-24h"},
                # Pattern 4: search keywords
                {"searchKeywords": query, "limit": limit_per_query},
            ]

            for input_data in input_variants:
                if found:
                    break

                run_url = f"https://api.apify.com/v2/acts/{actor_slug}/runs?token={api_token}"

                try:
                    resp = requests.post(
                        run_url,
                        json=input_data,
                        timeout=30,
                        headers={"Content-Type": "application/json"},
                    )

                    if resp.status_code == 404:
                        # Actor not found, try next
                        break
                    if not resp.ok:
                        continue

                    run_info = resp.json()
                    run_id = run_info.get("data", {}).get("id")
                    ds_id = run_info.get("data", {}).get("defaultDatasetId")

                    if not run_id or not ds_id:
                        continue

                    # Poll for completion (max ~2 min)
                    status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={api_token}"
                    final_status = None
                    for _ in range(40):
                        time.sleep(3)
                        try:
                            sr = requests.get(status_url, timeout=15)
                            if sr.ok:
                                st = sr.json().get("data", {}).get("status")
                                if st == "SUCCEEDED":
                                    final_status = st
                                    break
                                elif st in ("FAILED", "ABORTED", "TIMED-OUT"):
                                    final_status = st
                                    break
                        except Exception:
                            pass

                    if final_status != "SUCCEEDED":
                        continue

                    # Fetch results
                    dr = requests.get(
                        f"https://api.apify.com/v2/datasets/{ds_id}/items?token={api_token}",
                        timeout=15,
                    )
                    if not dr.ok:
                        continue

                    posts = dr.json()
                    valid = [p for p in posts if isinstance(p, dict) and not p.get("error")]

                    if valid:
                        for p in valid:
                            p["_search_query"] = query
                        all_results.extend(valid[:limit_per_query])
                        print(f"  {len(valid[:limit_per_query])} posts (actor: {actor_slug.split('~')[0]})")
                        found = True

                except requests.exceptions.Timeout:
                    continue
                except Exception as e:
                    print(f"  Apify error: {e}", file=sys.stderr)
                    continue

        if not found:
            print(f"  0 posts (all actors failed)")

        time.sleep(2)  # Rate limit between queries

    return all_results


def scrape_via_duckduckgo(queries, num_results=5):
    """Fallback: search DuckDuckGo for LinkedIn posts."""
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        print("  duckduckgo_search not installed, skipping fallback", file=sys.stderr)
        return []

    results = []
    for i, query in enumerate(queries):
        ddg_query = f"site:linkedin.com {query}"
        print(f"[DDG {i+1}/{len(queries)}] {query[:50]}...")

        try:
            with DDGS() as ddgs:
                for r in ddgs.text(ddg_query, timelimit="w", max_results=num_results * 2):
                    url = r.get("href", "")
                    if "linkedin.com" not in url:
                        continue

                    results.append({
                        "url": url,
                        "author": "",
                        "title": r.get("title", "")[:200],
                        "snippet": r.get("body", "")[:400],
                        "_search_query": query,
                    })

                    if len(results) >= num_results:
                        break
        except Exception as e:
            print(f"  DDG error: {e}", file=sys.stderr)

        time.sleep(3)

    return results


def is_noise_post(text):
    """Filter out obvious noise that LinkedIn search returns."""
    if not text:
        return True
    text_lower = text.lower()

    noise_patterns = [
        "linkedin games", "tango no.", "queens no.", "crossclimb",
        "i'm hiring", "we're hiring", "#opentowork",
        "happy birthday", "congratulations on",
        "just completed a course", "earned a badge",
    ]
    return any(p in text_lower for p in noise_patterns)


def normalize_results(raw_results):
    """Normalize LinkedIn post results from Apify or DDG into standard signal format."""
    signals = []
    seen = set()

    for r in raw_results:
        # Handle nested Apify format (author is dict) or flat DDG format
        author_obj = r.get("author", {})
        stats_obj = r.get("stats", {})
        posted_obj = r.get("posted_at", {})

        # URL — Apify uses post_url, DDG uses url
        url = r.get("post_url") or r.get("postUrl") or r.get("url") or r.get("link") or ""
        if not url or url in seen:
            continue
        seen.add(url)

        # Author info — handle both nested dict and flat string
        if isinstance(author_obj, dict):
            author = author_obj.get("name", "")
            author_title = author_obj.get("headline", "")
            author_profile = author_obj.get("profile_url", "")
        else:
            author = str(author_obj) if author_obj else ""
            author_title = r.get("authorTitle") or r.get("authorHeadline") or ""
            author_profile = r.get("authorProfileUrl") or r.get("authorUrl") or ""

        if not author_profile and author:
            author_profile = f"https://www.linkedin.com/in/{author.lower().replace(' ', '-')}/"

        # Post content — Apify uses "text", DDG uses "snippet"
        text = r.get("text") or r.get("postText") or r.get("snippet") or r.get("title") or ""
        if isinstance(text, dict):
            text = ""

        query = r.get("_search_query", "")

        # Filter obvious noise (LinkedIn games, hiring posts, etc.)
        if is_noise_post(text):
            continue

        snippet = text[:400] if text else ""
        title = text[:100] if text else f"LinkedIn post about {query}"

        # Company from content object or flat fields
        content_obj = r.get("content", {})
        company = ""
        if isinstance(content_obj, dict):
            company = content_obj.get("subtitle", "").replace("Job by ", "") or ""
        if not company:
            company = r.get("companyName") or r.get("company") or ""

        # Engagement — handle nested stats or flat
        if isinstance(stats_obj, dict):
            likes = stats_obj.get("total_reactions", 0)
            comments_count = stats_obj.get("comments", 0)
        else:
            likes = r.get("likes") or r.get("numLikes") or 0
            comments_count = r.get("comments") or r.get("numComments") or 0

        # Posted date — handle nested or flat
        if isinstance(posted_obj, dict):
            posted_at = posted_obj.get("date", "") or posted_obj.get("display_text", "")
        else:
            posted_at = r.get("postedAt") or r.get("publishedAt") or r.get("date") or ""

        signals.append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "platform": "linkedin",
            "source_url": url,
            "title": title,
            "content_snippet": snippet,
            "company": company,
            "author": author,
            "author_title": author_title,
            "author_profile": author_profile,
            "search_query": query,
            "signal_type": "post",
            "likes": likes,
            "comments": comments_count,
            "posted_at": posted_at,
        })

    print(f"Normalized {len(signals)} LinkedIn post signals (from {len(raw_results)} raw)")
    return signals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", "-o", default=".tmp/linkedin_posts_signals.json")
    parser.add_argument("--limit", "-l", type=int, default=5, help="Max posts per query")
    args = parser.parse_args()

    all_results = []

    # Try Apify first (much better results)
    apify_results = scrape_via_apify(SEARCH_QUERIES, limit_per_query=args.limit)
    all_results.extend(apify_results)

    # If Apify returned nothing, try DuckDuckGo fallback
    if not apify_results:
        print("\nApify returned 0 posts, trying DuckDuckGo fallback...")
        ddg_results = scrape_via_duckduckgo(SEARCH_QUERIES, num_results=args.limit)
        all_results.extend(ddg_results)

    signals = normalize_results(all_results)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(signals, f, indent=2)

    print(f"Saved {len(signals)} signals to {args.output}")


if __name__ == "__main__":
    main()
