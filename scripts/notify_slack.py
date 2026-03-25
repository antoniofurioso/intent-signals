#!/usr/bin/env python3
"""
Slack Notification — sends daily intent radar digest via webhook.

Usage:
    python3 notify_slack.py .tmp/scored_leads.json --min-score 70
"""

import os
import sys
import json
import argparse
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()


def send_slack_digest(leads, min_score=70):
    """Send formatted digest to Slack webhook."""
    webhook_url = os.getenv("SLACK_WEBHOOK_URL")
    if not webhook_url:
        print("Warning: SLACK_WEBHOOK_URL not set, skipping notification", file=sys.stderr)
        return False

    # Filter to high-intent leads
    hot_leads = [l for l in leads if l.get("relevance_score", 0) >= min_score]

    if not hot_leads:
        # Still send a "no leads" message so you know it ran
        payload = {
            "text": f":satellite: *Intent Radar — {datetime.now().strftime('%Y-%m-%d')}*\nNo high-intent leads found today (threshold: {min_score}+). Total signals scanned: {len(leads)}"
        }
        requests.post(webhook_url, json=payload, timeout=10)
        print("Sent 'no leads' notification to Slack")
        return True

    # Build message blocks
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"Intent Radar — {datetime.now().strftime('%Y-%m-%d')}",
            },
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*{len(hot_leads)} hot leads* found (score {min_score}+) from {len(leads)} total signals",
            },
        },
        {"type": "divider"},
    ]

    # Add top leads (max 10 to avoid message size limits)
    for i, lead in enumerate(hot_leads[:10], 1):
        platform_emoji = {
            "reddit": ":reddit:",
            "upwork": ":briefcase:",
            "linkedin": ":linkedin:",
            "indeed": ":mag:",
        }.get(lead.get("platform", ""), ":signal_strength:")

        urgency_emoji = {
            "now": ":fire:",
            "soon": ":hourglass_flowing_sand:",
            "exploring": ":eyes:",
        }.get(lead.get("urgency", ""), "")

        service = lead.get("service_match", "")
        service_tag = f"`{service}`" if service else ""

        dm_name = lead.get("decision_maker_name", "")
        dm_title = lead.get("decision_maker_title", "")
        dm_linkedin = lead.get("decision_maker_linkedin", "")
        dm_line = ""
        if dm_name:
            dm_line = f"\n:bust_in_silhouette: *{dm_name}*"
            if dm_title:
                dm_line += f" — {dm_title}"
            if dm_linkedin:
                dm_line += f" | <{dm_linkedin}|LinkedIn>"

        title = lead.get("title", "")[:80]
        url = lead.get("source_url", "")
        action = lead.get("recommended_action", "skip")
        score = lead.get("relevance_score", 0)

        text = (
            f"{platform_emoji} *<{url}|{title}>*\n"
            f"Score: *{score}* {urgency_emoji} {service_tag} → `{action}`"
            f"{dm_line}"
        )

        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": text},
        })

    if len(hot_leads) > 10:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"_...and {len(hot_leads) - 10} more leads in the Google Sheet_",
            },
        })

    payload = {
        "text": f"Intent Radar: {len(hot_leads)} hot leads found",
        "blocks": blocks,
    }

    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        if resp.ok:
            print(f"Sent Slack digest with {len(hot_leads)} leads")
            return True
        else:
            print(f"Slack error: {resp.status_code} {resp.text}", file=sys.stderr)
            return False
    except Exception as e:
        print(f"Slack error: {e}", file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(description="Send intent radar digest to Slack")
    parser.add_argument("input_file", help="JSON file with scored leads")
    parser.add_argument("--min-score", type=int, default=70, help="Min score to include in alert")
    args = parser.parse_args()

    with open(args.input_file) as f:
        leads = json.load(f)

    send_slack_digest(leads, min_score=args.min_score)


if __name__ == "__main__":
    main()
