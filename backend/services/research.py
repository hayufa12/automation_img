"""
backend/services/research.py

Research orchestration service.

Two-turn claude CLI conversation:
  Turn 1 — Research: Claude analyses the topic and shares findings.
  Turn 2 — Generation: Claude generates a JSON array of 10 prompts.

Exports:
    run_research   — async orchestration entry point
    parse_prompts  — extract and validate JSON array from Claude's response
"""
import json
import logging
import re
from pathlib import Path
from typing import Callable

from backend.automation.claude_cli import run_claude, run_claude_continue
from backend.automation.prompts import build_generation_prompt, build_research_prompt
from backend.config import get_settings
from backend.state import (
    PipelineState,
    PromptRecord,
    read_state,
    write_csv,
    write_state,
)

logger = logging.getLogger(__name__)


def parse_prompts(raw_text: str) -> list[dict]:
    """
    Extract and validate the JSON array from Claude's generation response.

    Strips optional ```json ... ``` code fence, parses the JSON, and validates
    that exactly 10 items are returned with the required keys.

    Args:
        raw_text: Full text returned by Claude for the generation turn.

    Returns:
        List of 10 dicts with keys: prompt, title, keywords, category.

    Raises:
        ValueError: If JSON cannot be parsed or item count is not exactly 10.
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("Claude returned an empty response for the generation turn.")

    text = raw_text.strip()

    fence_match = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    if fence_match:
        text = fence_match.group(1).strip()

    array_start = text.find("[")
    array_end = text.rfind("]")
    if array_start == -1 or array_end == -1:
        raise ValueError(
            f"No JSON array found in Claude response. "
            f"First 500 chars: {raw_text[:500]}"
        )
    text = text[array_start: array_end + 1]

    try:
        items = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"JSON parse error: {exc}. First 500 chars: {raw_text[:500]}"
        ) from exc

    if not isinstance(items, list) or len(items) != 10:
        raise ValueError(
            f"Expected JSON array of 10 items, got "
            f"{len(items) if isinstance(items, list) else type(items).__name__}."
        )

    required_keys = {"prompt", "title", "keywords", "category"}
    for i, item in enumerate(items):
        missing = required_keys - set(item.keys())
        if missing:
            raise ValueError(f"Item {i + 1} missing keys: {missing}")
        if not isinstance(item["keywords"], list):
            raise ValueError(
                f"Item {i + 1} 'keywords' must be a JSON array, "
                f"got {type(item['keywords']).__name__}"
            )

    return items


async def run_research(
    topic: str,
    niche: str,
    output_dir: Path,
    notes: str = "",
    style: str = "",
    elements: str = "",
    on_line: Callable[[str], None] | None = None,
) -> PipelineState:
    """
    Orchestrate the two-turn Claude research conversation via the CLI.

    Idempotency: if a state.json with 10 valid prompts already exists in
    output_dir, returns the existing state without calling Claude.

    Turn 1 — Research: run_claude with the research prompt.
    Turn 2 — Generation: run_claude_continue with the generation prompt.
              The --continue flag ensures Claude has full Turn 1 context.

    All CLI calls use the isolated config dir from settings so automated
    conversations never appear in the user's interactive claude history.

    Args:
        topic:      Photography topic (e.g. "sustainable farming").
        niche:      Adobe Stock niche (e.g. "agriculture").
        output_dir: Directory for state.json and metadata.csv output.
        notes:      Optional extra instructions for the research prompt.
        style:      Optional visual style constraint (e.g. "cinematic").
        elements:   Optional elements to include (e.g. "red umbrella").
        on_line:    Optional sync callback called with each stdout line.

    Returns:
        PipelineState with 10 populated PromptRecord entries.
    """
    existing = read_state(output_dir)
    if existing is not None and len(existing.prompts) == 10:
        logger.info("Existing state with 10 prompts found — skipping Claude call.")
        return existing

    config_dir = get_settings().claude_automation_config_dir
    Path(config_dir).mkdir(parents=True, exist_ok=True)

    # Turn 1 — Research
    logger.info("Turn 1: submitting research prompt to Claude CLI.")
    await run_claude(
        build_research_prompt(topic, niche, notes, style=style, elements=elements),
        config_dir,
        on_line=on_line,
    )
    logger.info("Turn 1 complete — research response received.")

    # Turn 2 — Generation
    logger.info("Turn 2: submitting generation prompt to Claude CLI.")
    generation_text = await run_claude_continue(
        build_generation_prompt(style=style, elements=elements),
        config_dir,
        on_line=on_line,
    )
    logger.info("Turn 2 complete — generation response received.")

    parsed = parse_prompts(generation_text)

    records: list[PromptRecord] = []
    for i, item in enumerate(parsed):
        kws = item["keywords"]
        if len(kws) > 50:
            logger.warning("Prompt %d has %d keywords — truncating to 50.", i + 1, len(kws))
            kws = kws[:50]
        records.append(
            PromptRecord(
                index=i + 1,
                prompt=item["prompt"],
                title=item["title"],
                keywords=kws,
                category=item["category"],
            )
        )

    state = PipelineState(
        topic=topic,
        niche=niche,
        output_dir=str(output_dir),
        prompts=records,
    )

    write_state(state, output_dir)
    write_csv(state, output_dir)

    logger.info("Research complete — state and CSV written to %s.", output_dir)
    return state
