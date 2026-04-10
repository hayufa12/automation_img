"""
scripts/test_live.py — Live integration test for Phase 2 Claude automation.

Usage:
    python scripts/test_live.py

Prerequisites:
    1. start-chrome.bat is running (Chrome with Claude.ai tab open and logged in)
    2. pip install -r backend/requirements.txt

What it does:
    1. Attaches to Chrome via CDP
    2. Finds the Claude.ai tab
    3. Runs a two-turn research conversation
    4. Saves state.json and metadata.csv to ./output/test_run/
    5. Prints a summary of the results
"""
import asyncio
import logging
import sys
import warnings
from pathlib import Path

# Suppress Windows asyncio pipe cleanup noise (harmless ResourceWarning)
warnings.filterwarnings("ignore", category=ResourceWarning)

# Make sure project root is on the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.automation.chrome import attach_to_chrome, find_tab_by_url
from backend.config import get_settings
from backend.services.research import run_research

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

# ── Edit these to change the test topic ──────────────────────────────────────
TOPIC = "sustainable urban gardening"
NICHE = "lifestyle and wellness"
OUTPUT_DIR = Path("output/test_run")
# ─────────────────────────────────────────────────────────────────────────────


async def main():
    settings = get_settings()

    print(f"\n{'='*60}")
    print(f"  Live Test: Phase 2 Claude Automation")
    print(f"  Topic : {TOPIC}")
    print(f"  Niche : {NICHE}")
    print(f"  Output: {OUTPUT_DIR}")
    print(f"{'='*60}\n")

    print("Connecting to Chrome...")
    browser, context = await attach_to_chrome(settings.cdp_port)

    try:
        print("Finding Claude.ai tab...")
        page = find_tab_by_url(context, "claude.ai")
        print(f"  Found: {page.url}\n")

        print("Running research (this will take 2-4 minutes)...")
        print("  Turn 1: niche research prompt → waiting for Claude response...")
        print("  Turn 2: generation prompt → waiting for JSON output...")
        state = await run_research(page, TOPIC, NICHE, OUTPUT_DIR)

        print(f"\n{'='*60}")
        print(f"  SUCCESS — {len(state.prompts)} prompts generated")
        print(f"  state.json  → {OUTPUT_DIR}/state.json")
        print(f"  metadata.csv → {OUTPUT_DIR}/metadata.csv")
        print(f"{'='*60}\n")

        for i, p in enumerate(state.prompts, 1):
            print(f"  {i:2}. {p.title}")
            print(f"      {p.prompt[:80]}...")
            print()

    finally:
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
