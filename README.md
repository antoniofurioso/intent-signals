# Intent Radar

**Daily lead finder that monitors 6 platforms for buyers of ConfiguraThor and PLG consulting.**

Runs every morning at 8am. Finds 15-20 intent signals from the last 24 hours.
Scores and deduplicates them, pushes hot leads to Google Sheets.

---

## What it finds

### ConfiguraThor (`configurathor.com`)
People and companies that need a 3D product configurator:
- Job posts for "3D product configurator developer" → company needs the capability, might outsource
- Reddit/LinkedIn posts asking "what's the best configurator for Shopify?"
- Upwork/Freelancer jobs: "build a product customizer for our furniture brand"
- Competitor mentions: "looking for Zakeke alternative", "Threekit is too expensive"

### PLG Consulting (`antoniofurioso.com/distribution-plg`)
SaaS founders struggling with distribution and growth:
- Reddit: "How do I get my first 100 customers?", "our activation rate is terrible"
- Job posts for "Head of Growth" or "Fractional CMO" → they're trying to solve growth
- LinkedIn: founders posting about distribution struggles, activation problems
- Upwork: "need PLG consultant for early-stage SaaS"

---

## Platforms covered

| Platform | Method | Auth needed |
|---|---|---|
| Reddit | Public JSON API | No |
| Upwork | RSS feed | No |
| Indeed | RSS feed | No |
| Freelancer.com | Web scraping | No |
| LinkedIn Jobs | Browser automation (Chrome) | Your LinkedIn login |
| LinkedIn Posts | Browser automation (Chrome) | Your LinkedIn login |
| LinkedIn Comments | Browser automation (Chrome) | Your LinkedIn login |

---

## Daily run (how Claude does it)

When the daily schedule triggers, Claude:

1. Runs Reddit, Upwork, Indeed, Freelancer.com scrapers (Python)
2. Uses Chrome to open LinkedIn job searches and content searches
3. Extracts all signals from the last 24 hours
4. Scores everything with `score_intent.py` (0-100, deterministic)
5. Deduplicates against all previously seen signals
6. Pushes leads scoring ≥40 to Google Sheets
7. Sends Slack alert for leads scoring ≥70

**Total runtime:** ~15-20 minutes

---

## Manual run

```bash
cd "intent signals"

# Install dependencies (first time only)
pip install -r requirements.txt --break-system-packages

# Full run (Python platforms only)
python3 scripts/orchestrator.py

# Full run including pre-scraped LinkedIn file
python3 scripts/orchestrator.py --linkedin-file .tmp/linkedin_signals.json

# Dry run (no sheet push, just print results)
python3 scripts/orchestrator.py --dry-run

# Run specific platforms only
python3 scripts/orchestrator.py --platforms reddit upwork

# Individual scrapers (for testing)
python3 scripts/scrape_reddit.py --output .tmp/reddit_signals.json
python3 scripts/scrape_upwork_rss.py --output .tmp/upwork_signals.json
python3 scripts/scrape_indeed_rss.py --output .tmp/indeed_signals.json
python3 scripts/scrape_freelance.py --output .tmp/freelance_signals.json

# Score existing signals
python3 scripts/score_intent.py .tmp/all_signals.json --output .tmp/scored.json

# Push to sheet manually
python3 scripts/update_sheet.py .tmp/scored.json --sheet-name "Intent Radar"

# See LinkedIn URLs to visit manually
python3 scripts/linkedin_browser.py
```

---

## Output schema (Google Sheets columns)

| Column | Description |
|---|---|
| `date` | When the signal was found (YYYY-MM-DD) |
| `platform` | reddit / upwork / indeed / freelance.com / linkedin_job / linkedin_post / linkedin_comment |
| `source_url` | Direct link to post or job listing |
| `title` | Post title or first line |
| `content_snippet` | First ~300 chars of content |
| `service_match` | configurathor / plg / both |
| `relevance_score` | 0-100 intent score |
| `urgency` | now (≥75) / soon (50-74) / exploring (40-49) |
| `author_name` | Poster's name (if available) |
| `author_title` | Job title / role |
| `author_company` | Company name |
| `author_linkedin` | LinkedIn profile URL |
| `recommended_action` | comment / dm / pitch / apply / skip |
| `status` | new / contacted / converted / skipped (you update this) |
| `search_query` | Query that found this signal |

---

## Scoring logic (score_intent.py)

Signals are scored across 7 dimensions (0-100):

1. **Keyword specificity** — "3d configurator shopify" (30pts) vs "product customization" (6pts)
2. **Intent language** — "looking for", "budget ready", "need help with", "comparing X vs Y"
3. **Platform base** — Upwork job (25pts) > LinkedIn post (15pts) > Reddit discussion (3pts)
4. **Engagement** — 100+ likes/comments adds 15pts (real pain gets traction)
5. **Work type** — "fractional", "contractor", "consulting" adds 12pts
6. **Negative filters** — "for hire", "job seeker", "tutorial" removes 25-50pts
7. **Context requirements** — broad PLG terms ("plg", "activation") need SaaS context to count

**Only scores ≥40 reach the sheet. Scores ≥70 trigger Slack alert.**

---

## Google Sheets setup

### Option A: Service account (automated)

1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Create a project → Enable "Google Sheets API" and "Google Drive API"
3. Create a Service Account → Download JSON credentials → save as `credentials.json` in this folder
4. Open your Google Sheet → Share it with the service account email (Editor access)
5. Copy the Sheet ID from the URL: `https://docs.google.com/spreadsheets/d/**SHEET_ID**/edit`
6. Add to `.env`:
   ```
   GOOGLE_SHEET_ID=your_sheet_id_here
   GOOGLE_CREDENTIALS=credentials.json
   ```

### Option B: CSV import (manual)

Every run generates a dated CSV in `results/intent_radar_YYYY-MM-DD.csv`.
Import this into Google Sheets manually.

---

## Environment variables (.env)

Copy `.env.example` to `.env` and fill in:

```bash
# Required for Google Sheets (Option A)
GOOGLE_SHEET_ID=1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms
GOOGLE_CREDENTIALS=credentials.json

# Optional: Slack alerts for hot leads
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...

# Optional: if you want to use Apify for LinkedIn instead of Chrome
APIFY_API_TOKEN=
```

---

## Files

```
intent signals/
├── README.md                    ← This file
├── config.yaml                  ← Central config (keywords, queries, thresholds)
├── requirements.txt             ← Python dependencies
├── .env.example                 ← Environment template
├── .env                         ← Your secrets (never commit this)
├── .seen_ids.json               ← Cross-run deduplication cache
├── scripts/
│   ├── orchestrator.py          ← Main coordinator
│   ├── scrape_reddit.py         ← Reddit (public JSON API)
│   ├── scrape_upwork_rss.py     ← Upwork (RSS feed)
│   ├── scrape_indeed_rss.py     ← Indeed (RSS feed)
│   ├── scrape_freelance.py      ← Freelancer.com (web scraping)
│   ├── linkedin_browser.py      ← LinkedIn URLs + browser automation guide
│   ├── score_intent.py          ← Scoring engine (deterministic, no AI)
│   ├── update_sheet.py          ← Google Sheets writer
│   └── notify_slack.py          ← Slack digest
├── .tmp/                        ← Temporary scraper output (gitignored)
└── results/                     ← Daily results archive (JSON + CSV)
```

---

## Tuning the system

Edit `config.yaml` to:
- Add new search queries (add to `reddit.search_queries`, `upwork.queries`, etc.)
- Add new competitor names to the scoring keywords in `scripts/score_intent.py`
- Change scoring thresholds (`scoring.min_score_for_sheet`, `scoring.min_score_for_alert`)
- Add new subreddits to monitor

---

## Troubleshooting

**Reddit returns 0 results:** Normal, some queries return nothing on a given day. Try wider time filters with `--days 3`.

**Upwork/Indeed RSS empty:** RSS feeds can be slow. If consistently empty, check the query — too specific = no matches.

**Freelancer.com returns 0:** Their HTML layout changes periodically. Open the search URL manually and inspect the page structure, then update the regex patterns in `scrape_freelance.py`.

**LinkedIn needs login:** Browser automation opens LinkedIn in your Chrome. Make sure you're logged in before the daily run starts.

**Low scores across the board:** Check that your signals have actual text. Some platforms truncate descriptions. Review `.tmp/all_signals.json` to inspect raw content.
