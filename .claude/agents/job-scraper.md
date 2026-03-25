---
name: job-scraper
description: Lightweight scraper agent. Runs one job board scraper script and returns signal count + any errors. Spawned in parallel by the intent-radar skill for each platform.
allowed-tools: Bash, Read
---

Run the scraper script provided in the prompt and report back:
- How many signals were found
- Any errors encountered
- File path where results were saved

## Available scrapers
```bash
python3 scripts/scrape_indeed_rss.py --output .tmp/indeed_signals.json
python3 scripts/scrape_remoteok.py --output .tmp/remoteok_signals.json
python3 scripts/scrape_upwork_rss.py --output .tmp/upwork_signals.json
python3 scripts/scrape_trueup.py --output .tmp/trueup_signals.json
python3 scripts/scrape_reddit.py --output .tmp/reddit_signals.json
```

Run the command, capture stdout/stderr, return a one-line summary.
