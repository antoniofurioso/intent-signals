---
name: intent-radar
description: Monitor Reddit, Upwork, Indeed, RemoteOK, and TrueUp for buying-intent signals for ConfiguraThor (3D configurators) and PLG consulting. Scores leads, deduplicates, pushes to Google Sheet, sends Slack alerts. Use when user asks to find leads, run the intent radar, scrape job boards, or monitor for prospects.
allowed-tools: Bash, Read, Write, Edit, Glob, Grep
---

# Intent Radar

See `.claude/CLAUDE.md` for full project rules and PLG job filter documentation.

## Quick run
```bash
python3 scripts/orchestrator.py              # parallel scrape all platforms
python3 scripts/orchestrator.py --dry-run    # no sheet push
python3 scripts/orchestrator.py --platforms remoteok trueup indeed
python3 scripts/orchestrator.py --skip-scrape  # rescore existing signals
```

## Platforms
| Platform | Script | Method |
|----------|--------|--------|
| Reddit | `scrape_reddit.py` | Keyword search |
| Upwork | `scrape_upwork_rss.py` | RSS feed |
| Indeed | `scrape_indeed_rss.py` | RSS feed |
| RemoteOK | `scrape_remoteok.py` | Public API |
| TrueUp | `scrape_trueup.py` | HTML + Next.js data |

## Parallel agent execution
When running, spawn one `job-scraper` agent per platform in parallel (see `.claude/agents/job-scraper.md`), then collect results into `.tmp/` and run scorer.

## PLG job hard filters (applied automatically in score_intent.py)
1. English descriptions only
2. SaaS companies only
3. No second language required (Italian OK)
4. No country-restricted remote (Poland OK, Europe OK, worldwide OK)
