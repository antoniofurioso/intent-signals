# Intent Radar — Project Rules

## What this does
Daily intent signal finder for Antonio's two offers:
- **ConfiguraThor** (`configurathor.com`): 3D product configurator for SMB ecommerce (Shopify, WooCommerce)
- **PLG Consulting** (`antoniofurioso.com/distribution-plg`): fractional PM/CPO, distribution strategy, PLG advisory for early-stage SaaS

## Run
```bash
python3 scripts/orchestrator.py              # full run (parallel scrapers)
python3 scripts/orchestrator.py --dry-run    # no sheet push
python3 scripts/orchestrator.py --platforms remoteok trueup  # specific only
python3 scripts/orchestrator.py --skip-scrape  # rescore existing signals
```

## Scripts
| Script | Source | Auth |
|--------|--------|------|
| `scrape_reddit.py` | Reddit buying signals | none |
| `scrape_upwork_rss.py` | Upwork job postings | none (RSS) |
| `scrape_indeed_rss.py` | Indeed jobs | none (RSS) |
| `scrape_remoteok.py` | RemoteOK jobs | none (public API) |
| `scrape_trueup.py` | TrueUp.io jobs | none (public) |
| `score_intent.py` | Rule-based scorer | none |
| `update_sheet.py` | Google Sheet push | GOOGLE_APPLICATION_CREDENTIALS |
| `notify_slack.py` | Slack alerts | SLACK_WEBHOOK_URL |
| `orchestrator.py` | Parallel runner | — |

## PLG Job Hard Filters
Apply to all job board signals (linkedin, indeed, remoteok, trueup) for PLG service match:

1. **English only** — skip if description is German, French, Spanish, Dutch, etc.
   - Disqualifiers: "m/w/d", "nous recherchons", "se busca", "wir suchen", "wij zoeken"
2. **SaaS only** — must have SaaS/software/B2B company signals
   - Required: "saas", "software", "b2b", "platform", "subscription", "cloud", "startup", "app"
3. **No second language required** — skip if job requires German/French/Spanish/Dutch (Italian OK)
   - Disqualifiers: "fluent in German", "French required", "native German", "Dutch proficiency"
4. **No country-specific remote** — skip if remote is restricted to one country (Poland is OK)
   - Disqualifiers: "US only", "must be based in US", "UK residents only", "Canada only"
   - OK: "Europe", "Poland", "worldwide", "global", no location restriction

## Scoring thresholds
- Sheet: score ≥ 40
- Slack alert: score ≥ 70

## Output
- Google Sheet: "Intent Radar"
- HTML: `intent_signals.html` (appended daily, newest first)
- Results dir: `results/`
