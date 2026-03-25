# Intent Signals — Run Config & Memory
_Last updated: 2026-03-24_

## Output file
`intent signals/intent_signals.html` — single persistent HTML file.
Each daily run **appends** new leads to the top (newest date first). Never overwrites previous days.
Leads are ordered by **score descending** within each date group.

## Antonio's offerings (scoring anchor)
- **antoniofurioso.com/distribution-plg** — PLG advisory, distribution strategy, fractional PM / CPO
- **configurathor.com** — 3D product configurator SaaS

## Scoring rubric (1–9)
| Score | Criteria |
|-------|----------|
| 9 | Fractional/part-time/contract + core PLG or 3D configurator match + remote EU |
| 8 | Contract/advisory framing + strong PLG/GTM/configurator alignment + remote |
| 7 | Strong role-skill fit (PMM, GTM lead, product strategist) + EU remote + fresh |
| 6 | Good SaaS PM / growth role, EU remote, adjacent PLG signal |
| 5 | Decent PM/PO role, EU remote, weaker advisory fit |
| 4 | Tangential — EU remote but niche mismatch or full-time corp |

## Filters to apply
- **Language**: English listings only. Skip Italian ("Stage"), German-only ("m/w/d" with no English), Spanish-only.
- **Location**: Europe (LinkedIn geoId=100506914) + remote. Include UK.
- **Time**: Priority = last 24h. Still include older if highly relevant (score ≥ 7).
- **Work type**: Remote only. No traveling. Contract / fractional / part-time preferred.
- **Volume**: No hard cap. Include all relevant leads (score ≥ 4). Typical: 20–30/day.

## Search sources & URLs

### LinkedIn (geoId=100506914 = Europe, f_WT=2 = remote, f_TPR=r86400 = last 24h)
Add `&sortBy=DD` to all URLs. Replace geoId if testing other regions.
- product manager
- growth marketing manager
- head of growth
- product strategist
- growth lead
- growth product manager
- growth marketing lead
- product marketing manager
- product owner
- product manager (duplicate — intentional for volume)

### Upwork (sort=recency, proposals=0-4,5-9,10-14,15-19)
- `"3D configurator" OR "product configurator" OR "Zakeke" OR "VividWorks" OR "Salsita"`
- `"product configurator" NOT configuration`
- `"Fractional PM" OR "Product Market Fit" OR "GTM Strategy" OR "Go-to-Market" OR "Product Strategist"`
- `"Technical Product Manager" OR "MVP Strategy" OR "Product Roadmap" OR "Fractional CPO"`
- `"augmented reality" OR "webar" OR "Web AR" OR "3D configurator"`

### Indeed (last 24h, remote)
- `fractional product manager` — remote, sort=date
- `growth position` — remote, sort=date
- `product manager` — remote, sort=date

### WorkingNomads (Python API — no browser needed)
- `https://www.workingnomads.com/api/exposed_jobs/?tags=product,growth&location=europe,north-america&positionType=contract,part-time`
- Filter client-side for product/growth/GTM/configurator/AR keywords

## Scraping notes
- **LinkedIn**: Needs Chrome session (auth required). Use `[data-job-id]` cards.
- **Upwork**: Needs Chrome session (Cloudflare). Use `article` elements.
- **Indeed**: Needs Chrome session (blocks Python requests after first hit).
- **WorkingNomads**: Python requests work fine (clean JSON API).

## HTML output columns
date | score | company (linked to LinkedIn company page) | job title (linked to job post) | location | source | description | why it fits Antonio | compensation

## HTML output rules
- Single file: `intent_signals.html`
- Newest date section on top, older dates below (collapsed or just stacked)
- Within each date: sorted by score descending
- Filters: by source, min score, 24h only, contract only
- White background (#F5F4F0), Instrument Serif + DM Sans + IBM Plex Mono
- Score badges: 9-8=green, 7-6=amber, 5=blue, 4=grey
- "Contract/Fractional" tag in blue on eligible rows
- "Xh ago" fresh tag in green when within 24h
- Stats row: total / high match / good match / within 24h / contract count
