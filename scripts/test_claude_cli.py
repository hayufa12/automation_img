"""
Quick integration test for backend/automation/claude_cli.py.

Usage (from worktree root):
    python scripts/test_claude_cli.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.automation.claude_cli import run_claude, run_claude_continue
from backend.config import get_settings


async def main():
    config_dir = get_settings().claude_automation_config_dir
    Path(config_dir).mkdir(parents=True, exist_ok=True)

    print(f"Config dir (cwd): {config_dir}")
    print("=" * 60)

    print("TURN 1: sending research prompt...")
    print("-" * 60)

    def on_line(line: str) -> None:
        print(f"  {line}")

    await run_claude(
        "In 2-3 sentences, describe the top visual trends in nature photography for stock images.",
        config_dir,
        on_line=on_line,
    )

    print("-" * 60)
    print()

    print("TURN 2: sending follow-up prompt (--continue)...")
    print("-" * 60)

    await run_claude_continue(
        "Give me exactly 3 specific Adobe Stock search keywords from your answer above. One per line, no numbering.",
        config_dir,
        on_line=on_line,
    )

    print("-" * 60)
    print()
    print("SUCCESS — claude CLI subprocess is working correctly.")


if __name__ == "__main__":
    asyncio.run(main())
