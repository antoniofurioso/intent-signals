#!/usr/bin/env python3
"""
Intent Radar Orchestrator v3 — no Apify required.

Runs all scrapers, scores, deduplicates, pushes to Google Sheet.
LinkedIn requires Claude in Chrome (browser automation) — see linkedin_browser.py.

Usage:
    # Full run (all platforms except LinkedIn — LinkedIn is done by Claude via Chrome)
    python3 orchestrator.py

    # Include a pre-scraped LinkedIn signals file
    python3 orchestrator.py --linkedin-file .tmp/linkedin_signals.json

    # Dry run (no sheet push)
    python3 orchestrator.py --dry-run

    # Specific platforms only
    python3 orchestrator.py --platforms reddit upwork indeed freelance
"""

import os
import sys
import json
import hashlib
import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────────
SCRIPTS_DIR = Path(__file__).parent.absolute()
BASE_DIR    = SCRIPTS_DIR.parent
TMP_DIR     = BASE_DIR / ".tmp"
RESULTS_DIR = BASE_DIR / "results"
SEEN_IDS_FILE = BASE_DIR / ".seen_ids.json"

SCRAPERS = {
    "reddit":    "scrape_reddit.py",
    "upwork":    "scrape_upwork_rss.py",    # RSS (requires no auth)
    "indeed":    "scrape_indeed_rss.py",    # RSS (requires no auth)
    "freelance": "scrape_freelance.py",     # Web scraping
    "remoteok":  "scrape_remoteok.py",      # Public JSON API
    "trueup":    "scrape_trueup.py",        # TrueUp.io (PLG/product/growth)
}

ALL_PLATFORMS = list(SCRAPERS.keys()) + ["linkedin"]


def ensure_dirs():
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def load_seen_ids() -> set:
    if SEEN_IDS_FILE.exists():
        try:
            return set(json.loads(SEEN_IDS_FILE.read_text()))
        except Exception:
            pass
    return set()


def save_seen_ids(seen):
    # Keep only last 10k IDs to avoid unbounded growth
    ids = list(seen)[-10_000:]
    SEEN_IDS_FILE.write_text(json.dumps(ids, indent=2))


def signal_id(signal):
    url = signal.get("source_url", "")
    if url:
        return hashlib.md5(url.encode()).hexdigest()
    return hashlib.md5(json.dumps(signal, sort_keys=True).encode()).hexdigest()


def run_scraper(script_name, output_file):
    script_path = SCRIPTS_DIR / script_name
    if not script_path.exists():
        print("  Warning: Script not found: {}".format(script_path), file=sys.stderr)
        return []

    cmd = [sys.executable, str(script_path), "--output", str(output_file)]
    print("\n" + "-"*60)
    print("Running: " + script_name)
    print("-"*60)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        print(result.stdout)
        if result.returncode != 0 and result.stderr:
            print("STDERR: " + result.stderr[:500], file=sys.stderr)
        if output_file.exists():
            return json.loads(output_file.read_text())
        return []
    except subprocess.TimeoutExpired:
        print("  Timeout (5min): " + script_name, file=sys.stderr)
        return []
    except Exception as e:
        print("  Error: " + str(e), file=sys.stderr)
        return []


def dedup_signals(signals, seen):
    """Remove duplicates by URL. Returns (new_unique_signals, updated_seen_set)."""
    unique = []
    for s in signals:
        sid = signal_id(s)
        if sid not in seen:
            seen.add(sid)
            unique.append(s)
    return unique, seen


def run_scorer(signals_file, output_file, min_score=40):
    script_path = SCRIPTS_DIR / "score_intent.py"
    signals_count = len(json.loads(signals_file.read_text()))
    cmd = [
        sys.executable, str(script_path), str(signals_file),
        "--output", str(output_file),
        "--min-score", str(min_score),
    ]

    print("\n" + "-"*60)
    print("Scoring {} signals (min score: {})".format(signals_count, min_score))
    print("-"*60)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        print(result.stdout)
        if output_file.exists():
            return json.loads(output_file.read_text())
        return []
    except Exception as e:
        print("  Scoring error: " + str(e), file=sys.stderr)
        return []


def push_to_sheet(scored_file, sheet_name):
    script_path = SCRIPTS_DIR / "update_sheet.py"
    cmd = [sys.executable, str(script_path), str(scored_file), "--sheet-name", sheet_name]

    print("\n" + "-"*60)
    print("Pushing to Google Sheet: " + sheet_name)
    print("-"*60)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        print(result.stdout)
        if result.returncode != 0:
            print(result.stderr[:300], file=sys.stderr)
        for line in result.stdout.split("\n"):
            if "spreadsheets" in line:
                return line.strip().split()[-1]
    except Exception as e:
        print("  Sheet push error: " + str(e), file=sys.stderr)
    return None


def send_slack(scored_file, min_score=70):
    script_path = SCRIPTS_DIR / "notify_slack.py"
    if not script_path.exists():
        return
    cmd = [sys.executable, str(script_path), str(scored_file), "--min-score", str(min_score)]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        print(result.stdout)
    except Exception as e:
        print("  Slack error: " + str(e), file=sys.stderr)


def print_linkedin_instructions():
    """Print instructions for Claude to scrape LinkedIn via Chrome."""
    print("\n" + "="*60)
    print("LINKEDIN -- Browser Automation Required")
    print("="*60)
    print("""
Claude should now use Chrome to scrape LinkedIn:

JOBS (last 24h):
  https://www.linkedin.com/jobs/search/?keywords=3D+product+configurator&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=product+configurator+ecommerce&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=product-led+growth&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=head+of+growth+SaaS&f_TPR=r86400&sortBy=DD
  https://www.linkedin.com/jobs/search/?keywords=fractional+growth+consultant&f_TPR=r86400&sortBy=DD

POSTS (last 24h):
  https://www.linkedin.com/search/results/content/?keywords=%22product+configurator%22&datePosted=%22past-24h%22&sortBy=%22date_posted%22
  https://www.linkedin.com/search/results/content/?keywords=%22product-led+growth%22+struggling&datePosted=%22past-24h%22&sortBy=%22date_posted%22
  https://www.linkedin.com/search/results/content/?keywords=%22distribution+strategy%22+saas&datePosted=%22past-24h%22&sortBy=%22date_posted%22

For each result, extract: title, URL, author, snippet, engagement.
Save to: .tmp/linkedin_signals.json
Run: python3 scripts/linkedin_browser.py (to see all URLs)
""")


def main():
    parser = argparse.ArgumentParser(description="Intent Radar Orchestrator v3")
    parser.add_argument("--platforms", nargs="+", choices=ALL_PLATFORMS,
                        default=["reddit", "upwork", "indeed", "remoteok", "trueup"],
                        help="Platforms to scrape (LinkedIn handled separately via Chrome)")
    parser.add_argument("--linkedin-file", default=None,
                        help="Pre-scraped LinkedIn signals JSON file")
    parser.add_argument("--dry-run", action="store_true",
                        help="Don't push to sheet or send Slack")
    parser.add_argument("--min-score", type=int, default=40,
                        help="Minimum relevance score to include (0-100)")
    parser.add_argument("--alert-score", type=int, default=70,
                        help="Score threshold for Slack hot-lead alert")
    parser.add_argument("--sheet-name", default="Intent Radar",
                        help="Google Sheet worksheet name")
    parser.add_argument("--skip-scrape", action="store_true",
                        help="Skip scraping, rescore existing combined file")
    args = parser.parse_args()

    ensure_dirs()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    date_str  = datetime.now().strftime("%Y-%m-%d")

    print("\n" + "="*60)
    print("  Intent Radar  --  " + date_str)
    print("  Platforms: " + ", ".join(args.platforms))
    print("  Min score: {}  |  Alert: {}".format(args.min_score, args.alert_score))
    print("="*60)

    # Load persistent seen IDs for cross-run deduplication
    seen_ids = load_seen_ids()
    print("\nKnown signals from previous runs: " + str(len(seen_ids)))

    all_signals = []

    # Step 1: Run scrapers in parallel
    if not args.skip_scrape:
        platforms_to_scrape = [p for p in args.platforms if p != "linkedin"]
        linkedin_in_platforms = "linkedin" in args.platforms

        if linkedin_in_platforms:
            print_linkedin_instructions()

        def _scrape(platform):
            script = SCRAPERS.get(platform)
            if not script:
                return platform, []
            out_file = TMP_DIR / "{}_signals.json".format(platform)
            signals = run_scraper(script, out_file)
            return platform, signals

        max_workers = min(len(platforms_to_scrape), 5)
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(_scrape, p): p for p in platforms_to_scrape}
            for fut in as_completed(futures):
                platform, signals = fut.result()
                print("  {}: {} signals".format(platform, len(signals)))
                all_signals.extend(signals)

    # Step 2: Load LinkedIn signals (if provided)
    if args.linkedin_file:
        li_path = Path(args.linkedin_file)
        if li_path.exists():
            li_signals = json.loads(li_path.read_text())
            print("\n  LinkedIn (from file): {} signals".format(len(li_signals)))
            all_signals.extend(li_signals)
        else:
            print("  Warning: LinkedIn file not found: " + args.linkedin_file)
    else:
        # Check if there's a fresh LinkedIn file in .tmp
        default_li = TMP_DIR / "linkedin_signals.json"
        if default_li.exists():
            li_signals = json.loads(default_li.read_text())
            print("\n  LinkedIn (.tmp): {} signals".format(len(li_signals)))
            all_signals.extend(li_signals)

    # Step 3: Load existing combined file (if --skip-scrape)
    if args.skip_scrape:
        combined_existing = TMP_DIR / "all_signals.json"
        if combined_existing.exists():
            all_signals = json.loads(combined_existing.read_text())
            print("\nLoaded {} existing signals for rescoring".format(len(all_signals)))
        else:
            print("No existing signals file found. Run without --skip-scrape first.")
            sys.exit(1)

    # Step 4: Deduplicate
    unique_signals, seen_ids = dedup_signals(all_signals, seen_ids)
    skipped = len(all_signals) - len(unique_signals)
    print("\n  Unique new signals: {}  (skipped {} duplicates)".format(len(unique_signals), skipped))

    if not unique_signals:
        print("\nNo new signals found today. Done.")
        save_seen_ids(seen_ids)
        return

    # Save combined signals
    combined_file = TMP_DIR / "all_signals.json"
    combined_file.write_text(json.dumps(unique_signals, indent=2))

    # Step 5: Score
    scored_file = TMP_DIR / "scored_{}.json".format(timestamp)
    scored = run_scorer(combined_file, scored_file, min_score=args.min_score)
    print("\n  Leads above {}: {}".format(args.min_score, len(scored)))

    if not scored:
        print("No leads above threshold.")
        save_seen_ids(seen_ids)
        return

    # Save seen IDs (only after successful scoring)
    save_seen_ids(seen_ids)

    # Copy results to persistent results dir
    results_file = RESULTS_DIR / "intent_radar_{}.json".format(date_str)
    results_file.write_text(json.dumps(scored, indent=2))

    # Step 6: Push to Sheet
    if not args.dry_run:
        push_to_sheet(scored_file, sheet_name=args.sheet_name)
    else:
        print("\n[DRY RUN] Skipping sheet push")

    # Step 7: Slack Alert
    if not args.dry_run:
        send_slack(scored_file, min_score=args.alert_score)
    else:
        print("[DRY RUN] Skipping Slack")

    # Summary
    print("\n" + "="*60)
    print("  INTENT RADAR COMPLETE  --  " + datetime.now().strftime("%H:%M"))
    print("="*60)
    print("  Total signals scraped : " + str(len(all_signals)))
    print("  Unique (new)          : " + str(len(unique_signals)))
    print("  Leads >= {}           : {}".format(args.min_score, len(scored)))
    hot = sum(1 for s in scored if s.get("relevance_score", 0) >= args.alert_score)
    print("  Hot leads >= {}      : {}".format(args.alert_score, hot))
    print()

    if scored:
        print("  TOP LEADS:")
        for i, lead in enumerate(scored[:10], 1):
            score    = lead.get("relevance_score", 0)
            platform = lead.get("platform", "")
            title    = (lead.get("title", "") or "")[:55]
            service  = lead.get("service_match", "")
            print("  {:2}. [{:3}] [{:12}] {:15} {}".format(i, score, service, platform, title))
            if lead.get("author_name"):
                print("      -> {} ({})".format(lead["author_name"], lead.get("author_title", "")))


if __name__ == "__main__":
    main()
