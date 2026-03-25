#!/usr/bin/env python3
"""
Google Sheets Output Writer — pushes scored intent signals to a Google Sheet.

Supports two modes:
  1. gspread (service account credentials) — fully automated
  2. CSV fallback — always works, you import manually

The sheet maintains a running log. New signals are appended daily.
Duplicate URLs are skipped automatically.

Usage:
    python3 update_sheet.py .tmp/scored_leads.json --sheet-name "Intent Radar"
    python3 update_sheet.py .tmp/scored_leads.json --csv-only
    python3 update_sheet.py .tmp/scored_leads.json --sheet-id SHEET_ID

Environment variables:
    GOOGLE_SHEET_ID       — Google Spreadsheet ID (from URL)
    GOOGLE_CREDENTIALS    — Path to service account JSON (default: credentials.json)
"""

import os
import sys
import json
import csv
import argparse
from datetime import datetime
from pathlib import Path

# Sheet columns (must match SKILL.md schema)
COLUMNS = [
    "date",
    "platform",
    "source_url",
    "title",
    "content_snippet",
    "service_match",
    "relevance_score",
    "urgency",
    "author_name",
    "author_title",
    "author_company",
    "author_linkedin",
    "recommended_action",
    "status",
    "search_query",
]

SHEET_NAME_LEADS = "Leads"
SHEET_NAME_LOG = "Run Log"


def load_signals(path: str) -> list[dict]:
    with open(path) as f:
        data = json.load(f)
    if not isinstance(data, list):
        data = [data]
    return data


def to_row(signal: dict) -> list:
    """Convert a signal dict to a sheet row in column order."""
    return [str(signal.get(col, "") or "") for col in COLUMNS]


def write_csv(signals: list[dict], output_path: str):
    """Write signals to CSV file."""
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        for s in signals:
            writer.writerow(to_row(s))
    print(f"CSV saved → {output_path}")


def push_to_gspread(signals: list[dict], sheet_id: str, credentials_path: str, sheet_name: str = "Intent Radar"):
    """Push signals to Google Sheets via gspread (service account)."""
    try:
        import gspread
        from google.oauth2.service_account import Credentials
    except ImportError:
        print("gspread not installed. Run: pip install gspread google-auth", file=sys.stderr)
        return False

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]

    try:
        creds = Credentials.from_service_account_file(credentials_path, scopes=scopes)
        client = gspread.authorize(creds)
    except Exception as e:
        print(f"Failed to authenticate with Google: {e}", file=sys.stderr)
        return False

    try:
        spreadsheet = client.open_by_key(sheet_id)
    except Exception as e:
        print(f"Failed to open spreadsheet {sheet_id}: {e}", file=sys.stderr)
        return False

    # Get or create the Leads worksheet
    try:
        ws = spreadsheet.worksheet(sheet_name)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=sheet_name, rows="1000", cols=str(len(COLUMNS)))
        ws.append_row(COLUMNS)
        print(f"Created new worksheet: {sheet_name}")

    # Get existing URLs to avoid duplicates
    try:
        existing = ws.col_values(COLUMNS.index("source_url") + 1)
        existing_urls = set(existing[1:])  # Skip header
    except Exception:
        existing_urls = set()

    # Append new rows
    new_rows = []
    for signal in signals:
        url = signal.get("source_url", "")
        if url and url in existing_urls:
            continue
        new_rows.append(to_row(signal))
        existing_urls.add(url)

    if new_rows:
        ws.append_rows(new_rows, value_input_option="USER_ENTERED")
        print(f"Appended {len(new_rows)} new rows to '{sheet_name}'")
    else:
        print("No new signals to append (all duplicates)")

    # Update run log
    try:
        log_ws = spreadsheet.worksheet(SHEET_NAME_LOG)
    except gspread.WorksheetNotFound:
        log_ws = spreadsheet.add_worksheet(title=SHEET_NAME_LOG, rows="100", cols="5")
        log_ws.append_row(["run_date", "total_signals", "new_rows", "sheet_tab", "status"])

    log_ws.append_row([
        datetime.now().strftime("%Y-%m-%d %H:%M"),
        len(signals),
        len(new_rows),
        sheet_name,
        "ok",
    ])

    sheet_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}"
    print(f"Sheet URL: {sheet_url}")
    return sheet_url


def main():
    parser = argparse.ArgumentParser(description="Push intent signals to Google Sheets")
    parser.add_argument("input", help="Path to scored signals JSON file")
    parser.add_argument("--sheet-name", default="Intent Radar", help="Worksheet name")
    parser.add_argument("--sheet-id", default=None, help="Google Spreadsheet ID")
    parser.add_argument("--credentials", default=None, help="Path to service account JSON")
    parser.add_argument("--csv-only", action="store_true", help="Skip Sheets, write CSV only")
    parser.add_argument("--min-score", type=int, default=40, help="Min score to include")
    args = parser.parse_args()

    # Load signals
    signals = load_signals(args.input)

    # Filter by score
    if args.min_score:
        signals = [s for s in signals if s.get("relevance_score", 0) >= args.min_score]
    print(f"Signals to push: {len(signals)}")

    if not signals:
        print("No signals above threshold.")
        return

    # Always write CSV as backup
    date_str = datetime.now().strftime("%Y-%m-%d")
    csv_dir = Path(args.input).parent
    csv_path = str(csv_dir / f"intent_radar_{date_str}.csv")
    write_csv(signals, csv_path)

    if args.csv_only:
        return

    # Try Google Sheets
    sheet_id = args.sheet_id or os.environ.get("GOOGLE_SHEET_ID")
    credentials_path = args.credentials or os.environ.get("GOOGLE_CREDENTIALS", "credentials.json")

    if not sheet_id:
        print("No GOOGLE_SHEET_ID set. Use --csv-only or set GOOGLE_SHEET_ID env var.")
        print(f"CSV output is at: {csv_path}")
        return

    if not os.path.exists(credentials_path):
        print(f"Credentials file not found: {credentials_path}")
        print("See README.md for how to set up Google Sheets access.")
        print(f"CSV output is at: {csv_path}")
        return

    result = push_to_gspread(signals, sheet_id, credentials_path, args.sheet_name)
    if result:
        print(f"\nDone! Sheet URL: {result}")


if __name__ == "__main__":
    main()
