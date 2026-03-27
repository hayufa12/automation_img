"""
scripts/test_live_flow.py
Live integration test for Flow by Google automation.

Prerequisites:
    1. Run start-chrome.bat
    2. Open Flow (labs.google.com/flow) in Chrome and ensure you are logged in
    3. Select the Nano Banana Pro (or Nano Banana 2) model in Flow
    4. python scripts/test_live_flow.py --topic "test topic" --niche "test niche"

This submits 1-2 test prompts (not all 10) to verify the pipeline works end-to-end.
"""
import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Add project root to sys.path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.automation.chrome import attach_to_chrome, find_tab_by_url
from backend.services.flow import run_flow
from backend.state import PipelineState, PromptRecord


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Live integration test for Flow by Google automation."
    )
    parser.add_argument(
        "--topic",
        default="test automation",
        help="Photography topic for test prompts (default: 'test automation')",
    )
    parser.add_argument(
        "--niche",
        default="technology",
        help="Adobe Stock niche (default: 'technology')",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=2,
        help="Number of test prompts to run (default: 2)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    logger = logging.getLogger(__name__)

    count = max(1, min(args.count, 10))
    output_dir = Path("./output/test_live_flow")

    print(f"\n{'=' * 60}")
    print("  Live Test: Flow by Google Automation")
    print(f"  Topic  : {args.topic}")
    print(f"  Niche  : {args.niche}")
    print(f"  Prompts: {count}")
    print(f"  Output : {output_dir}")
    print(f"{'=' * 60}\n")

    # Build a minimal PipelineState with `count` test prompts
    test_prompt = (
        "A serene mountain landscape at golden hour, 16:9, DSLR, "
        "wide angle lens, natural lighting"
    )
    prompts = [
        PromptRecord(
            index=i + 1,
            prompt=test_prompt,
            title=f"Mountain Landscape Golden Hour Test {i + 1}",
            keywords=[f"keyword{j}" for j in range(50)],
            category="Nature",
        )
        for i in range(count)
    ]
    state = PipelineState(
        topic=args.topic,
        niche=args.niche,
        output_dir=str(output_dir),
        prompts=prompts,
    )

    emit_fn = lambda msg: print(f"[PROGRESS] {msg}")  # noqa: E731

    print("Connecting to Chrome...")
    browser, context = await attach_to_chrome()

    try:
        print("Finding Flow tab...")
        page = find_tab_by_url(context, "labs.google")
        print(f"  Found: {page.url}\n")

        print(f"Running Flow pipeline ({count} prompt(s))...")
        result = await run_flow(page, state, output_dir, emit_fn=emit_fn)

        completed = sum(1 for r in result.prompts if r.completed)
        skipped = sum(1 for r in result.prompts if not r.completed)

        print(f"\n{'=' * 60}")
        print(f"  DONE — {completed} completed, {skipped} skipped")
        print(f"  Output dir: {output_dir.resolve()}")
        print(f"{'=' * 60}\n")

        output_files = list(output_dir.glob("*")) if output_dir.exists() else []
        if output_files:
            print("  Output files:")
            for f in sorted(output_files):
                size_kb = f.stat().st_size / 1024
                print(f"    {f.name}  ({size_kb:.1f} KB)")
        else:
            print("  No output files found.")

    finally:
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
