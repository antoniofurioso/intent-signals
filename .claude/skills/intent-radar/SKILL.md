---
name: intent-radar
description: Monitor Reddit, Upwork, Indeed, RemoteOK, and TrueUp for buying-intent signals for ConfiguraThor (3D configurators) and PLG consulting. Scores leads, deduplicates, pushes to Google Sheet, sends Slack alerts. Use when user asks to find leads, run the intent radar, or scrape job boards.
allowed-tools: Bash, Read, Write, Edit, Glob, Grep
---

# Intent Radar

## Quick run
```bash
python3 scripts/orchestrator.py
python3 scripts/orchestrator.py --dry-run
python3 scripts/orchestrator.py --platforms remoteok trueup indeed
```

## Individual scrapers (for testing)
```bash
python3 scripts/scrape_reddit.py --output .tmp/reddit_signals.json
python3 scripts/scrape_upwork_rss.py --output .tmp/upwork_signals.json
python3 scripts/scrape_indeed_rss.py --output .tmp/indeed_signals.json
python3 scripts/scrape_remoteok.py --output .tmp/remoteok_signals.json
python3 scripts/scrape_trueup.py --output .tmp/trueup_signals.json
```

## When running intent radar:
1. Run `python3 scripts/orchestrator.py` — it spawns parallel scrapers automatically
2. Check `.tmp/` for intermediate files
3. Results saved to `results/intent_radar_YYYY-MM-DD.json` and pushed to Google Sheet
4. Slack alert fires for leads with score ≥ 70

## PLG job filters (hard rules, see .claude/CLAUDE.md)
- English descriptions only
- SaaS companies only
- No second language required (Italian OK)
- No country-restricted remote (Poland OK)
