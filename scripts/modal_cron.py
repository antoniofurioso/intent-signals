#!/usr/bin/env python3
"""
Modal Cron Job for Intent Radar — runs daily at 8am UTC.

Deploy:
    modal deploy .claude/skills/intent-radar/scripts/modal_cron.py

Test:
    modal run .claude/skills/intent-radar/scripts/modal_cron.py::run_intent_radar
"""

import modal
import subprocess
import os

app = modal.App("intent-radar")

# Mount the entire project so scripts can access each other
project_mount = modal.Mount.from_local_dir(
    ".",
    remote_path="/app",
    condition=lambda path: (
        ".claude/skills/intent-radar" in path
        or ".claude/skills/scrape-leads/scripts/update_sheet.py" in path
        or path.endswith(".env")
        or path.endswith("token.json")
        or path.endswith("credentials.json")
        or path.endswith("service_account.json")
    ),
)

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "apify-client",
        "anthropic",
        "requests",
        "python-dotenv",
        "gspread",
        "google-auth",
        "google-auth-oauthlib",
        "pandas",
    )
)


@app.function(
    image=image,
    mounts=[project_mount],
    schedule=modal.Cron("0 8 * * *"),  # Daily at 8am UTC
    timeout=900,  # 15min max
    secrets=[
        modal.Secret.from_name("intent-radar-secrets"),  # Create in Modal dashboard
    ],
)
def run_intent_radar():
    """Daily intent radar run."""
    os.chdir("/app")

    result = subprocess.run(
        [
            "python3",
            ".claude/skills/intent-radar/scripts/orchestrator.py",
            "--min-score", "40",
            "--alert-score", "70",
            "--sheet-name", "Intent Radar",
        ],
        capture_output=True,
        text=True,
        timeout=800,
    )

    print(result.stdout)
    if result.stderr:
        print("STDERR:", result.stderr)

    if result.returncode != 0:
        raise Exception(f"Orchestrator failed with code {result.returncode}")

    return {"status": "ok", "output": result.stdout[-500:]}
