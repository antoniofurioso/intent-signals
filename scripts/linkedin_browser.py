#!/usr/bin/env python3
"""
Browser Automation Script — instructions for Claude to run via Chrome.

This file serves two purposes:
  1. Documents the Chrome automation workflow Claude follows during each daily run
  2. Can be run to print all search URLs for manual use

Covers all platforms that require browser access (bot-protected):
  - LinkedIn Jobs
  - LinkedIn Posts
  - LinkedIn Comments
  - Upwork Jobs
  - Indeed Jobs
  - Freelancer.com Projects

=== CLAUDE'S DAILY BROWSER WORKFLOW ===

Before starting, ensure you are logged into LinkedIn and Upwork in Chrome.

────────────────────────────────────────────────────────────
PHASE 1: LINKEDIN JOBS (5-8 listings expected)
────────────────────────────────────────────────────────────
Navigate to each URL. Extract jobs posted "within 24 hours" or "today".
For each job, capture: job title, company, location, job URL, description snippet (first 200 chars).

SEARCH URLS — ConfiguraThor:
  https://www.linkedin.com/jobs/search/?keywords=3D%20product%20configurator&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=product%20configurator%20ecommerce&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=3D%20visualization%20ecommerce&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=WebGL%20ecommerce%20developer&f_TPR=r86400&sortBy=DD

SEARCH URLS — PLG:
  https://www.linkedin.com/jobs/search/?keywords=product-led%20growth&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=head%20of%20growth%20SaaS&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=fractional%20growth%20consultant&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=distribution%20strategy%20SaaS&f_TPR=r86400&sortBy=DD

────────────────────────────────────────────────────────────
PHASE 2: LINKEDIN CONTENT POSTS (3-5 posts expected)
────────────────────────────────────────────────────────────
Navigate to each URL. Select filter "Past 24 hours" if visible.
For each post, capture: author name, author title/company, post text (first 300 chars),
post URL (click ... > Copy link), likes + comments count.

SEARCH URLS — ConfiguraThor:
  https://www.linkedin.com/search/results/content/?keywords=%22product%20configurator%22&datePosted=%22past-24h%22&sortBy=%22date_posted%22
  https://www.linkedin.com/search/results/content/?keywords=%223d%20configurator%22%20ecommerce&datePosted=%22past-24h%22&sortBy=%22date_posted%22
  https://www.linkedin.com/search/results/content/?keywords=zakeke%20OR%20threekit%20OR%20customily&datePosted=%22past-24h%22&sortBy=%22date_posted%22

SEARCH URLS — PLG:
  https://www.linkedin.com/search/results/content/?keywords=%22product-led%20growth%22%20struggling&datePosted=%22past-24h%22&sortBy=%22date_posted%22
  https://www.linkedin.com/search/results/content/?keywords=%22distribution%20strategy%22%20saas&datePosted=%22past-24h%22&sortBy=%22date_posted%22
  https://www.linkedin.com/search/results/content/?keywords=%22activation%20rate%22%20saas%20help&datePosted=%22past-24h%22&sortBy=%22date_posted%22
  https://www.linkedin.com/search/results/content/?keywords=%22first%20customers%22%20saas%20founder&datePosted=%22past-24h%22&sortBy=%22date_posted%22

────────────────────────────────────────────────────────────
PHASE 3: LINKEDIN COMMENTS (check top posts from Phase 2)
────────────────────────────────────────────────────────────
For the 3 posts with the most comments from Phase 2:
  - Click to open the post
  - Scroll through comments
  - Extract comments where someone asks a question, mentions a pain point,
    or asks for vendor recommendations
  - Capture: commenter name, commenter title, commenter profile URL, comment text

────────────────────────────────────────────────────────────
PHASE 4: UPWORK JOBS (3-5 jobs expected)
────────────────────────────────────────────────────────────
Navigate to Upwork job search. Filter by: "Any time" → "Last 24 hours".
For each relevant job, capture: title, client description, budget, skills, job URL.

SEARCH URLS:
  https://www.upwork.com/nx/jobs/search/?q=3d+product+configurator&sort=recency
  https://www.upwork.com/nx/jobs/search/?q=product+configurator+ecommerce&sort=recency
  https://www.upwork.com/nx/jobs/search/?q=product-led+growth+consultant&sort=recency
  https://www.upwork.com/nx/jobs/search/?q=saas+growth+strategy&sort=recency
  https://www.upwork.com/nx/jobs/search/?q=fractional+head+of+growth&sort=recency

────────────────────────────────────────────────────────────
PHASE 5: INDEED JOBS (3-5 jobs expected)
────────────────────────────────────────────────────────────
Navigate to Indeed. Sort by: "Date" (newest first). Filter "Last 24 hours".
For each job, capture: title, company, location, description snippet, job URL.

SEARCH URLS:
  https://www.indeed.com/jobs?q=3d+product+configurator&sort=date&fromage=1
  https://www.indeed.com/jobs?q=product+configurator+ecommerce&sort=date&fromage=1
  https://www.indeed.com/jobs?q=product-led+growth+manager&sort=date&fromage=1
  https://www.indeed.com/jobs?q=head+of+growth+SaaS&sort=date&fromage=1
  https://www.indeed.com/jobs?q=fractional+growth+consultant&sort=date&fromage=1

────────────────────────────────────────────────────────────
PHASE 6: FREELANCER.COM PROJECTS (2-4 projects expected)
────────────────────────────────────────────────────────────
Navigate to Freelancer.com search. Sort by "Latest". Look for projects
posted in the last 24 hours (visible as "X hours ago").
For each project, capture: title, description snippet, budget, project URL.

SEARCH URLS:
  https://www.freelancer.com/jobs/?keyword=3d+product+configurator&sort_by=time_updated
  https://www.freelancer.com/jobs/?keyword=product+configurator+ecommerce&sort_by=time_updated
  https://www.freelancer.com/jobs/?keyword=product-led+growth+consultant&sort_by=time_updated
  https://www.freelancer.com/jobs/?keyword=saas+growth+strategy&sort_by=time_updated

────────────────────────────────────────────────────────────
OUTPUT FORMAT
────────────────────────────────────────────────────────────
Save all extracted signals to: .tmp/browser_signals.json

Each signal must follow this schema:
{
  "date": "YYYY-MM-DD",
  "platform": "linkedin_job" | "linkedin_post" | "linkedin_comment" | "upwork" | "indeed" | "freelance.com",
  "source_url": "https://...",
  "title": "First line / job title",
  "content_snippet": "Up to 400 chars of description/post text",
  "author_name": "Full Name (for posts/comments)",
  "author_title": "Job title",
  "author_company": "Company name",
  "author_linkedin": "LinkedIn profile URL",
  "company": "Company name (for job posts)",
  "budget": "$ amount if visible (Upwork/Freelancer)",
  "engagement": 0,
  "posted_at": "YYYY-MM-DDTHH:MM:SS",
  "search_query": "query used"
}

After saving, run:
  python3 scripts/orchestrator.py --linkedin-file .tmp/browser_signals.json --platforms reddit remoteok --dry-run
"""

import json
import os
import sys

# All search URLs organized by platform and service
SEARCH_URLS = {
    "linkedin_jobs": {
        "configurathor": [
            ("3D product configurator", "https://www.linkedin.com/jobs/search/?keywords=3D%20product%20configurator&f_TPR=r86400&sortBy=DD"),
            ("product configurator ecommerce", "https://www.linkedin.com/jobs/search/?keywords=product%20configurator%20ecommerce&f_TPR=r86400&sortBy=DD"),
            ("3D visualization ecommerce", "https://www.linkedin.com/jobs/search/?keywords=3D%20visualization%20ecommerce&f_TPR=r86400&sortBy=DD"),
            ("WebGL ecommerce developer", "https://www.linkedin.com/jobs/search/?keywords=WebGL%20ecommerce%20developer&f_TPR=r86400&sortBy=DD"),
        ],
        "plg": [
            ("product-led growth", "https://www.linkedin.com/jobs/search/?keywords=product-led%20growth&f_TPR=r86400&sortBy=DD"),
            ("head of growth SaaS", "https://www.linkedin.com/jobs/search/?keywords=head%20of%20growth%20SaaS&f_TPR=r86400&sortBy=DD"),
            ("fractional growth consultant", "https://www.linkedin.com/jobs/search/?keywords=fractional%20growth%20consultant&f_TPR=r86400&sortBy=DD"),
            ("distribution strategy SaaS", "https://www.linkedin.com/jobs/search/?keywords=distribution%20strategy%20SaaS&f_TPR=r86400&sortBy=DD"),
        ],
    },
    "linkedin_posts": {
        "configurathor": [
            ('"product configurator"', "https://www.linkedin.com/search/results/content/?keywords=%22product%20configurator%22&datePosted=%22past-24h%22&sortBy=%22date_posted%22"),
            ('"3d configurator" ecommerce', "https://www.linkedin.com/search/results/content/?keywords=%223d%20configurator%22%20ecommerce&datePosted=%22past-24h%22&sortBy=%22date_posted%22"),
            ("zakeke OR threekit OR customily", "https://www.linkedin.com/search/results/content/?keywords=zakeke%20OR%20threekit%20OR%20customily&datePosted=%22past-24h%22&sortBy=%22date_posted%22"),
        ],
        "plg": [
            ('"product-led growth" struggling', "https://www.linkedin.com/search/results/content/?keywords=%22product-led%20growth%22%20struggling&datePosted=%22past-24h%22&sortBy=%22date_posted%22"),
            ('"distribution strategy" saas', "https://www.linkedin.com/search/results/content/?keywords=%22distribution%20strategy%22%20saas&datePosted=%22past-24h%22&sortBy=%22date_posted%22"),
            ('"activation rate" saas help', "https://www.linkedin.com/search/results/content/?keywords=%22activation%20rate%22%20saas%20help&datePosted=%22past-24h%22&sortBy=%22date_posted%22"),
            ('"first customers" saas founder', "https://www.linkedin.com/search/results/content/?keywords=%22first%20customers%22%20saas%20founder&datePosted=%22past-24h%22&sortBy=%22date_posted%22"),
        ],
    },
    "upwork": [
        ("3d product configurator", "https://www.upwork.com/nx/jobs/search/?q=3d+product+configurator&sort=recency"),
        ("product configurator ecommerce", "https://www.upwork.com/nx/jobs/search/?q=product+configurator+ecommerce&sort=recency"),
        ("product-led growth consultant", "https://www.upwork.com/nx/jobs/search/?q=product-led+growth+consultant&sort=recency"),
        ("saas growth strategy", "https://www.upwork.com/nx/jobs/search/?q=saas+growth+strategy&sort=recency"),
        ("fractional head of growth", "https://www.upwork.com/nx/jobs/search/?q=fractional+head+of+growth&sort=recency"),
    ],
    "indeed": [
        ("3d product configurator", "https://www.indeed.com/jobs?q=3d+product+configurator&sort=date&fromage=1"),
        ("product configurator ecommerce", "https://www.indeed.com/jobs?q=product+configurator+ecommerce&sort=date&fromage=1"),
        ("product-led growth manager", "https://www.indeed.com/jobs?q=product-led+growth+manager&sort=date&fromage=1"),
        ("head of growth SaaS", "https://www.indeed.com/jobs?q=head+of+growth+SaaS&sort=date&fromage=1"),
        ("fractional growth consultant", "https://www.indeed.com/jobs?q=fractional+growth+consultant&sort=date&fromage=1"),
    ],
    "freelance": [
        ("3d product configurator", "https://www.freelancer.com/jobs/?keyword=3d+product+configurator&sort_by=time_updated"),
        ("product configurator ecommerce", "https://www.freelancer.com/jobs/?keyword=product+configurator+ecommerce&sort_by=time_updated"),
        ("product-led growth consultant", "https://www.freelancer.com/jobs/?keyword=product-led+growth+consultant&sort_by=time_updated"),
        ("saas growth strategy", "https://www.freelancer.com/jobs/?keyword=saas+growth+strategy&sort_by=time_updated"),
    ],
}


def print_all_urls():
    print("\n" + "="*60)
    print("INTENT RADAR — All Browser Search URLs")
    print("="*60)
    for platform, data in SEARCH_URLS.items():
        print(f"\n── {platform.upper()} ──")
        if isinstance(data, dict):
            for service, queries in data.items():
                print(f"  [{service}]")
                for query, url in queries:
                    print(f"    {query}")
                    print(f"    {url}")
        else:
            for query, url in data:
                print(f"  {query}")
                print(f"  {url}")


def get_urls():
    return SEARCH_URLS


if __name__ == "__main__":
    print_all_urls()
    print("\nNote: These URLs require Claude in Chrome (browser automation).")
    print("Claude uses these during the daily run to scrape job posts and content.")
