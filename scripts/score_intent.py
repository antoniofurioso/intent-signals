#!/usr/bin/env python3
"""
Intent Scorer v2 — Multi-factor weighted scoring engine.
No AI API needed. Deterministic, fast, free.

Scores across 5 dimensions:
1. Keyword specificity weight (how close to our exact offer)
2. Intent language patterns (buying signals in the text)
3. Platform base score (job post > discussion)
4. Engagement signal (upvotes/comments = real pain)
5. Negative filters (freelancers, self-promo, job seekers)

Two services:
- ConfiguraThor: 3D product configurators for SMB ecommerce (Shopify, WooCommerce)
  Competitors: Zakeke, Salsita, Angle3D, Threekit, Customily, Vectary
- PLG Consulting: Distribution, discoverability, onboarding, activation for SaaS founders

Usage:
    python3 score_intent.py .tmp/all_signals.json --output .tmp/scored_leads.json
"""

import os
import sys
import json
import re
import argparse
from dotenv import load_dotenv

load_dotenv()

# ============================================================
# 1. KEYWORD WEIGHTS — specificity determines points
#    Higher = more specific to our exact offer
# ============================================================

CONFIGURATHOR_KEYWORDS = {
    # Tier 1: Exact match to our offer (25-30 pts)
    "3d product configurator": 30,
    "product configurator ecommerce": 30,
    "3d configurator shopify": 30,
    "3d configurator woocommerce": 30,
    "product configurator shopify": 28,
    "product configurator woocommerce": 28,
    "custom product configurator": 28,
    "3d product customizer": 27,
    "configurator for ecommerce": 27,

    # Tier 2: Competitor mentions (20-25 pts) — someone evaluating = hot lead
    "zakeke": 25,
    "zakeke alternative": 30,
    "salsita": 25,
    "salsita configurator": 28,
    "angle3d": 25,
    "threekit": 22,
    "threekit alternative": 28,
    "customily": 22,
    "customily alternative": 28,
    "vectary configurator": 22,
    "kitkonfigurator": 22,
    "readymaker": 20,

    # Tier 3: Adjacent need (12-18 pts)
    "3d viewer ecommerce": 18,
    "3d visualization ecommerce": 18,
    "product customization tool": 16,
    "product customizer": 15,
    "360 product viewer": 14,
    "ar try-on": 14,
    "virtual try-on": 14,
    "interactive product display": 14,
    "3d model shopify": 14,
    "webgl ecommerce": 12,
    "3d commerce": 12,

    # Tier 4: Broad but relevant (5-10 pts) — only counts with other signals
    "product visualization": 8,
    "3d for ecommerce": 8,
    "reduce cart abandonment": 6,
    "product customization": 6,
}

PLG_KEYWORDS = {
    # Tier 1: Exact match (25-30 pts)
    "plg consultant": 30,
    "product-led growth consultant": 30,
    "product led growth consultant": 30,
    "distribution strategy saas": 28,
    "plg advisor": 28,
    "growth consultant saas": 27,
    "fractional growth": 25,
    "fractional head of growth": 28,
    "distribution strategy consultant": 28,

    # Tier 2: Active need signals (15-22 pts)
    "improve activation rate": 22,
    "onboarding optimization": 20,
    "improve user activation": 20,
    "self-serve monetization": 20,
    "plg strategy": 18,
    "product-led growth strategy": 18,
    "distribution strategy": 16,
    "saas distribution": 16,
    "improve discoverability": 16,
    "freemium vs trial": 15,
    "freemium strategy": 15,
    "conversion funnel optimization": 15,

    # Tier 3: Related discussion (8-14 pts)
    "product-led growth": 12,
    "product led growth": 12,
    "plg": 10,  # Careful, "plg" alone is ambiguous
    "activation rate": 10,
    "time to value": 10,
    "user onboarding saas": 10,
    "saas growth strategy": 10,
    "go-to-market saas": 8,
    "product qualified lead": 8,

    # Tier 4: Broad (3-6 pts)
    "saas growth": 5,
    "user activation": 5,
    "conversion funnel": 4,
}

# ============================================================
# 2. INTENT LANGUAGE PATTERNS — buying signals (regex)
#    Scored independently from keywords
# ============================================================

BUYING_PATTERNS = [
    # High intent — actively seeking a solution (18-25 pts)
    (r"looking for.{0,30}(configurator|3d|customiz|plg|growth|consultant)", 25),
    (r"need.{0,20}(configurator|3d viewer|product custom|growth|distribution)", 22),
    (r"(budget|willing to pay|ready to invest).{0,30}(3d|configurator|growth|plg)", 25),
    (r"(recommend|suggest).{0,20}(configurator|3d|customiz|plg|growth tool)", 20),
    (r"(evaluate|comparing|alternative).{0,20}(zakeke|threekit|salsita|customily|angle3d)", 25),
    (r"(switch|migrate|replace).{0,20}(zakeke|threekit|customily|salsita)", 28),
    (r"anyone.{0,20}(used|tried|recommend).{0,20}(configurator|3d|plg|growth)", 18),
    (r"how (to|do i|can i).{0,20}(add 3d|implement.{0,10}configurator|improve activation|grow saas)", 15),

    # Medium intent — researching (10-15 pts)
    (r"what.{0,15}(best|good).{0,20}(configurator|3d|product custom|plg|growth)", 15),
    (r"(help|advice|tips).{0,20}(ecommerce|saas|growth|activation|onboarding)", 10),
    (r"(struggling|stuck).{0,20}(conversion|activation|onboarding|cart abandon)", 12),
    (r"(freelancer|agency|vendor).{0,15}(for|to build).{0,15}(3d|configurator)", 15),
]

# ============================================================
# 3. PLATFORM BASE SCORES — job platforms > discussions
# ============================================================

PLATFORM_SCORES = {
    "upwork": 25,     # Actively posted a paying job
    "indeed": 22,     # Actively hiring = has budget
    "linkedin": 20,   # Job posting = budget exists
    "linkedin_post": 15,  # Discussing topic = thinking about it
    "reddit": 3,      # Discussion forum, low base intent
}

# ============================================================
# 4. ENGAGEMENT SCORING — real pain gets engagement
# ============================================================

def engagement_score(signal):
    """Score based on community engagement (Reddit, LinkedIn posts)."""
    upvotes = signal.get("upvotes", 0) or 0
    comments = signal.get("comments", 0) or 0
    likes = signal.get("likes", 0) or 0

    platform = signal.get("platform", "")
    signal_type = signal.get("signal_type", "")

    # LinkedIn posts — engagement = people care about the topic
    if signal_type == "post" or platform == "linkedin_post":
        total = likes + comments
        if total > 100: return 15
        if total > 20: return 10
        if total > 5: return 5
        return 0

    if platform == "reddit":
        if upvotes > 50 or comments > 20: return 15
        if upvotes > 10 or comments > 5: return 10
    if upvotes > 3 or comments > 2: return 5
    return 0

# ============================================================
# 5. NEGATIVE SIGNALS — aggressively filter noise
# ============================================================

NEGATIVE_PATTERNS = [
    # Freelancers offering their services (NOT buyers)
    (r"\[for hire\]", -50),
    (r"\[hiring\]", 5),  # This is actually positive — someone hiring
    (r"(i am|i'm) (a |an )?(freelanc|developer|designer|available)", -45),
    (r"(hire me|my portfolio|my services|my work|check out my)", -45),
    (r"(i (built|created|made|designed|developed) (a|an|this|my))", -25),
    (r"(launching|just launched|i launched|we launched)", -20),
    (r"(show hn|showoff|self.promo|shameless plug)", -30),

    # Job seekers (NOT buyers)
    (r"(looking for.{0,10}(job|work|position|role|internship|gig))", -50),
    (r"(resume|cv|cover letter|job hunt)", -40),
    (r"(entry.level|junior|intern|apprentice)", -30),

    # Generic dev discussion (NOT buying intent)
    (r"(tutorial|how i built|my project|open source|side project)", -20),
    (r"(learning|beginner|started learning|new to)", -25),

    # Wrong 3D context (games, art, not ecommerce)
    (r"(game dev|unity|unreal|blender render|3d print|3d animation)", -35),
    (r"(character model|game asset|vfx|film|movie)", -35),
]

# ============================================================
# 6. SEARCH QUERY BOOST — job platforms matching our exact queries
#    get a boost even without description keywords
# ============================================================

# Queries that are highly specific to our services
HIGH_SPECIFICITY_QUERIES = {
    # ConfiguraThor — if someone searched these, they need configurators
    "3d product configurator": ("configurathor", 20),
    "product configurator ecommerce": ("configurathor", 20),
    "product configurator developer": ("configurathor", 18),
    "ecommerce 3d visualization": ("configurathor", 15),
    "3d configurator shopify": ("configurathor", 20),
    "3d configurator woocommerce": ("configurathor", 20),
    "3d visualization ecommerce": ("configurathor", 15),
    "webgl developer ecommerce": ("configurathor", 12),
    # PLG — hiring for these = they need strategy help
    "product-led growth": ("plg", 12),
    "product-led growth manager": ("plg", 15),
    "head of growth saas": ("plg", 15),
    "growth product manager plg": ("plg", 15),
}

# ============================================================
# 7. CONTEXT REQUIREMENTS — broad keywords need SaaS/tech context
# ============================================================

CONTEXT_REQUIRED_KEYWORDS = {
    # These PLG keywords are too broad alone, need SaaS/software context
    "activation rate", "plg", "conversion funnel", "user activation",
    "saas growth", "time to value",
}
CONTEXT_TERMS = [
    "saas", "software", "app", "platform", "startup", "b2b",
    "subscription", "freemium", "trial", "user onboarding",
    "product-led", "self-serve", "cloud", "api",
]

# ============================================================
# 8. PLG JOB HARD FILTERS — applied before final score
#    These are binary: fail any one → score set to 0
#    Only applied to PLG service match on job platforms
# ============================================================

# Non-English description signals
NON_ENGLISH_PATTERNS = [
    r"\bm/w/d\b",                              # German job ads
    r"nous recherchons|nous sommes",            # French
    r"wir suchen|wir sind|wir bieten",         # German
    r"se busca|buscamos|se requiere",          # Spanish
    r"wij zoeken|je bent|je hebt",             # Dutch
    r"cerchiamo|ricerchiamo|offriamo",         # Italian company ads (keep if English)
    r"[^\x00-\x7F]{10,}",                      # 10+ non-ASCII chars in a row
]

# Language requirements (other than English/Italian)
SECOND_LANGUAGE_PATTERNS = [
    r"(fluent|native|proficient|proficiency)\s+in\s+(german|french|spanish|dutch|portuguese|mandarin|japanese|korean)",
    r"(german|french|spanish|dutch|portuguese)\s+(required|mandatory|is\s+required|is\s+a\s+must|native)",
    r"must\s+speak\s+(german|french|spanish|dutch|portuguese)",
    r"(german|french|spanish|dutch)\s+language\s+(skills|proficiency|required)",
    r"bilingual\s+(german|french|spanish|dutch)",
]

# Country-restricted remote (exclude these — Poland is fine)
COUNTRY_RESTRICTED_PATTERNS = [
    r"remote\s+(us|usa|united\s+states|u\.s\.)\s+only",
    r"(us|usa|united\s+states)\s+only\s+remote",
    r"must\s+be\s+(based|located|residing|residing)\s+in\s+the\s+(us|usa|united\s+states|uk|united\s+kingdom|canada|australia)",
    r"(uk|united\s+kingdom)\s+residents?\s+only",
    r"only\s+candidates?\s+in\s+(the\s+)?(us|usa|united\s+states|uk|canada|australia)",
    r"authorized\s+to\s+work\s+in\s+the\s+(us|usa|united\s+states|uk)",
    r"(canada|australia|new\s+zealand)\s+only",
    r"must\s+have\s+(us|uk)\s+(work\s+)?(authorization|visa|right\s+to\s+work)",
]

# SaaS/software company signals (at least one required for PLG match)
SAAS_TERMS = [
    "saas", "software", "b2b software", "b2b platform", "platform",
    "subscription", "cloud", "startup", "api", "app", "product",
    "tech company", "technology company", "software company",
    "developer tool", "dev tool", "productivity tool",
    "workflow", "automation", "enterprise software",
]

JOB_PLATFORMS = {"linkedin", "indeed", "remoteok", "trueup", "upwork"}


def is_english(text: str) -> bool:
    """Returns False if description is clearly not English."""
    text_lower = text.lower()
    for pattern in NON_ENGLISH_PATTERNS:
        if re.search(pattern, text_lower):
            return False
    return True


def requires_second_language(text: str) -> bool:
    """Returns True if job requires a language other than English/Italian."""
    text_lower = text.lower()
    return any(re.search(p, text_lower) for p in SECOND_LANGUAGE_PATTERNS)


def is_country_restricted(text: str) -> bool:
    """Returns True if remote is restricted to a single country (Poland OK)."""
    text_lower = text.lower()
    # Poland is always fine — if Poland is mentioned, not restricted for Antonio
    if "poland" in text_lower:
        return False
    return any(re.search(p, text_lower) for p in COUNTRY_RESTRICTED_PATTERNS)


def is_saas_context(text: str) -> bool:
    """Returns True if there are SaaS/software company signals."""
    text_lower = text.lower()
    return any(term in text_lower for term in SAAS_TERMS)


def plg_job_hard_filter(signal, service_match: str) -> bool:
    """
    Returns True if the signal PASSES all hard filters (should be kept).
    Returns False if it fails any filter (should be scored 0).
    Only applies to PLG service match on job platforms.
    """
    platform = signal.get("platform", "")
    if platform not in JOB_PLATFORMS:
        return True  # Reddit/other — no hard filter
    if service_match not in ("plg", "both"):
        return True  # ConfiguraThor signals — no PLG filter

    text = f"{signal.get('title', '')} {signal.get('content_snippet', '')}".lower()

    if not is_english(text):
        return False
    if requires_second_language(text):
        return False
    if is_country_restricted(text):
        return False
    if not is_saas_context(text):
        return False

    return True


# ============================================================
# 9. WORK TYPE SCORING — remote/fractional/contractor > full-time
# ============================================================

WORK_TYPE_BOOST = [
    # High boost: exactly our delivery model
    (r"(fractional|fractional head of|fractional vp)", 15),
    (r"(contractor|contract|freelance|outsourc)", 12),
    (r"(part.time|part time)", 10),
    (r"(consultant|consulting|advisory)", 12),
    (r"(remote|fully remote|100% remote)", 8),
    (r"(project.based|fixed.term|temporary)", 8),
]

WORK_TYPE_PENALTY = [
    # Penalty: full-time in-house = less likely to outsource
    (r"(full.time|full time)", -8),
    (r"(on.site|onsite|in.office|hybrid)", -5),
    (r"(permanent|staff|employee)", -5),
    (r"(w-2|w2|benefits|401k|health insurance)", -5),
]

# ============================================================
# MAIN SCORING FUNCTION
# ============================================================

def score_signal(signal):
    """Score a single signal across all 7+ dimensions."""
    title = signal.get("title", "").lower()
    body = signal.get("content_snippet", "").lower()
    text = f"{title} {body}"
    platform = signal.get("platform", "")
    search_query = signal.get("search_query", "").lower()

    score = 0
    service_match = None
    matched_keywords = []
    has_tech_context = any(t in text for t in CONTEXT_TERMS)

    # --- Dimension 1: Keyword specificity ---
    config_score = 0
    plg_score = 0

    for kw, pts in CONFIGURATHOR_KEYWORDS.items():
        if kw in title:
            config_score += pts * 1.5  # Title match = 1.5x
            matched_keywords.append(f"CT:{kw}")
        elif kw in text:
            config_score += pts
            matched_keywords.append(f"CT:{kw}")

    for kw, pts in PLG_KEYWORDS.items():
        # Context check: broad keywords need SaaS/tech context
        if kw in CONTEXT_REQUIRED_KEYWORDS and not has_tech_context:
            continue
        if kw in title:
            plg_score += pts * 1.5
            matched_keywords.append(f"PLG:{kw}")
        elif kw in text:
            plg_score += pts
            matched_keywords.append(f"PLG:{kw}")

    # Take the best keyword score (capped at 35)
    keyword_score = min(35, max(config_score, plg_score))
    score += keyword_score

    # Determine service match
    if config_score > 0 and plg_score > 0:
        service_match = "both"
    elif config_score > plg_score:
        service_match = "configurathor"
    elif plg_score > 0:
        service_match = "plg"
    else:
        service_match = "none"

    # --- Dimension 2: Intent language ---
    intent_pts = 0
    for pattern, pts in BUYING_PATTERNS:
        if re.search(pattern, text):
            intent_pts = max(intent_pts, pts)  # Take strongest match only
    score += min(25, intent_pts)

    # --- Dimension 3: Platform base ---
    score += PLATFORM_SCORES.get(platform, 0)

    # --- Dimension 4: Engagement ---
    score += engagement_score(signal)

    # --- Dimension 5: Negative filters ---
    for pattern, pts in NEGATIVE_PATTERNS:
        if re.search(pattern, text):
            score += pts  # pts are negative

    # --- Dimension 6: Work type boost/penalty ---
    if platform in ("linkedin", "indeed", "upwork"):
        for pattern, pts in WORK_TYPE_BOOST:
            if re.search(pattern, text):
                score += pts
                break  # Take first (strongest) match
        for pattern, pts in WORK_TYPE_PENALTY:
            if re.search(pattern, text):
                score += pts
                break

    # --- Dimension 7: Search query specificity boost ---
    # Job platforms that matched our exact queries get a boost
    # BUT only if title/description contains a relevance signal
    if platform in ("linkedin", "indeed", "upwork") and search_query:
        # Title-level relevance check: does the title actually relate?
        config_title_terms = ["configurator", "3d", "webgl", "three.js", "visualization",
                              "customiz", "ecommerce", "shopify", "woocommerce", "ar ",
                              "virtual try", "product viewer"]
        plg_title_terms = ["growth", "plg", "product-led", "activation", "onboarding",
                           "distribution", "saas", "freemium", "monetization"]

        for q, (svc, boost) in HIGH_SPECIFICITY_QUERIES.items():
            if q in search_query or search_query in q:
                # Check if title/text has any relevant term
                relevance_terms = config_title_terms if svc == "configurathor" else plg_title_terms
                has_relevance = any(t in text for t in relevance_terms)
                if has_relevance:
                    score += boost
                    if service_match == "none":
                        service_match = svc
                    matched_keywords.append(f"Q:{q[:30]}")
                break

    # --- Dimension 8: Irrelevant job title penalty ---
    # Penalize job titles that are clearly wrong even if search matched
    if platform in ("linkedin", "indeed"):
        irrelevant_titles = [
            r"(data (scientist|engineer|analyst))", r"(machine learning|ml engineer)",
            r"(devops|sre|infrastructure)", r"(qa |quality assurance)",
            r"(accounting|finance|cfo|controller)", r"(hr |human resource|recruiter)",
            r"(legal|compliance|counsel)", r"(nurse|doctor|clinical|medical)",
            r"(teacher|professor|instructor)", r"(warehouse|logistics|supply chain)",
            r"(mdm developer|analytics developer|ibm|sap )",
        ]
        for pattern in irrelevant_titles:
            if re.search(pattern, title):
                score -= 25
                break

    # --- PLG hard filters — zero out score if any filter fails ---
    if not plg_job_hard_filter(signal, service_match):
        score = 0

    # Clamp to 0-100
    score = max(0, min(100, int(score)))

    # Determine urgency from final score
    if score >= 70:
        urgency = "now"
        action = "dm" if platform in ("reddit", "linkedin") else "apply"
    elif score >= 45:
        urgency = "soon"
        action = "comment" if platform == "reddit" else "pitch"
    else:
        urgency = "exploring"
        action = "skip"

    # Build reasoning
    reasoning_parts = []
    if matched_keywords:
        reasoning_parts.append(f"Keywords: {', '.join(matched_keywords[:3])}")
    if intent_pts > 0:
        reasoning_parts.append(f"Intent: +{intent_pts}")
    reasoning = " | ".join(reasoning_parts) if reasoning_parts else "low relevance"

    return {
        "relevance_score": score,
        "urgency": urgency,
        "service_match": service_match,
        "recommended_action": action,
        "reasoning": reasoning,
        "decision_maker_name": signal.get("company", "") or "",
        "decision_maker_title": "",
        "decision_maker_linkedin": "",
        "status": "new",
    }


def score_all(signals):
    """Score all signals."""
    print(f"Scoring {len(signals)} signals with weighted rule engine...")

    for signal in signals:
        result = score_signal(signal)
        signal.update(result)

    return signals


def main():
    parser = argparse.ArgumentParser(description="Score intent signals (rule-based)")
    parser.add_argument("input_file", help="JSON file with signals")
    parser.add_argument("--output", "-o", default=".tmp/scored_leads.json")
    parser.add_argument("--min-score", type=int, default=40, help="Min score to keep")
    parser.add_argument("--max-results", type=int, default=20, help="Max results to output")
    args = parser.parse_args()

    with open(args.input_file) as f:
        signals = json.load(f)

    print(f"Loaded {len(signals)} signals to score")

    scored = score_all(signals)

    # Filter by min score
    filtered = [s for s in scored if s.get("relevance_score", 0) >= args.min_score]
    filtered.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)

    # Filter out "none" service match
    filtered = [s for s in filtered if s.get("service_match") != "none"]

    # Cap at max results — keep only the top N
    total_above = len(filtered)
    filtered = filtered[:args.max_results]

    print(f"\nScoring summary:")
    print(f"  Total signals: {len(scored)}")
    print(f"  Above threshold ({args.min_score}): {total_above}")
    print(f"  After top-{args.max_results} cap: {len(filtered)}")
    print(f"  High intent (70+): {sum(1 for s in filtered if s.get('relevance_score', 0) >= 70)}")
    print(f"  Medium intent (45-69): {sum(1 for s in filtered if 45 <= s.get('relevance_score', 0) < 70)}")

    # Show service breakdown
    svc_count = {}
    for s in filtered:
        m = s.get("service_match", "?")
        svc_count[m] = svc_count.get(m, 0) + 1
    print(f"  By service: {svc_count}")

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(filtered, f, indent=2)

    print(f"Saved {len(filtered)} scored leads to {args.output}")


if __name__ == "__main__":
    main()
