"""
backend/services/research.py

Research orchestration service.

Orchestrates two sequential Claude.ai conversations:
  Turn 1 — Niche research: identify 10 commercially viable scene concepts.
  Turn 2 — Prompt generation: produce exactly 10 prompts as a JSON array.

Exports:
    run_research   — async orchestration entry point
    parse_prompts  — extract and validate JSON array from Claude's response
"""
import json
import logging
import re
from pathlib import Path

from playwright.async_api import Page

from backend.automation.claude_chat import (
    extract_last_response,
    submit_message,
    wait_for_streaming_complete,
)
from backend.automation.prompts import build_generation_prompt, build_research_prompt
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

    Claude is instructed to output raw JSON only, but may wrap it in a
    ```json ... ``` code fence. This function strips the fence if present,
    parses the JSON, and validates that exactly 10 items are returned with
    the required keys.

    Args:
        raw_text: The full text returned by Claude for the generation turn.

    Returns:
        List of 10 dicts, each with keys: prompt, title, keywords, category.

    Raises:
        ValueError: If JSON cannot be parsed or item count is not exactly 10.
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("Claude returned an empty response for the generation turn.")

    text = raw_text.strip()

    # Strip ```json ... ``` or ``` ... ``` code fence if present
    fence_match = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    if fence_match:
        text = fence_match.group(1).strip()

    # Find the JSON array (starts with '[')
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
            f"Expected JSON array of 10 items, got {len(items) if isinstance(items, list) else type(items).__name__}."
        )

    required_keys = {"prompt", "title", "keywords", "category"}
    for i, item in enumerate(items):
        missing = required_keys - set(item.keys())
        if missing:
            raise ValueError(f"Item {i + 1} missing keys: {missing}")
        if not isinstance(item["keywords"], list):
            raise ValueError(f"Item {i + 1} 'keywords' must be a JSON array, got {type(item['keywords']).__name__}")

    return items


async def run_research(
    page: Page,
    topic: str,
    niche: str,
    output_dir: Path,
    notes: str = "",
) -> PipelineState:
    """
    Orchestrate the two-turn Claude research conversation and persist results.

    Idempotency: if a state.json with 10 valid prompts already exists in
    output_dir, this function returns the existing state without contacting
    Claude.

    Turn 1 — Research: submit niche research prompt, wait for streaming,
              extract the analysis text.
    Turn 2 — Generation: submit prompt-generation request referencing the
              research text, wait for streaming, extract and parse 10 prompts.

    Persists results as state.json and metadata.csv before returning.

    Args:
        page:       Playwright Page attached to the Claude.ai tab.
        topic:      Photography topic (e.g. "sustainable farming").
        niche:      Adobe Stock niche (e.g. "agriculture").
        output_dir: Directory for state.json and metadata.csv output.
        notes:      Optional extra instructions for the research prompt.

    Returns:
        PipelineState with 10 populated PromptRecord entries.
    """
    # Idempotency guard — skip Claude if 10 valid prompts already exist
    existing = read_state(output_dir)
    if existing is not None and len(existing.prompts) == 10:
        logger.info("Existing state with 10 prompts found — skipping Claude calls.")
        return existing

    # Turn 1: niche research
    logger.info("Turn 1: submitting niche research prompt to Claude.")
    await submit_message(page, build_research_prompt(topic, niche, notes))
    await wait_for_streaming_complete(page)
    research_text = await extract_last_response(page)

    # Turn 2: prompt generation
    logger.info("Turn 2: submitting prompt generation request to Claude.")
    await submit_message(page, build_generation_prompt(topic, niche, research_text))
    await wait_for_streaming_complete(page)
    generation_text = await extract_last_response(page)

    # Parse Claude's output into 10 structured dicts
    parsed = parse_prompts(generation_text)

    # Build PromptRecord objects with keyword count enforcement
    records: list[PromptRecord] = []
    for i, item in enumerate(parsed):
        kws = item["keywords"]

        if len(kws) < 50:
            logger.warning(
                "Prompt %d has only %d keywords — padding with stock-N placeholders.",
                i + 1,
                len(kws),
            )
            kws = kws + [f"stock-{j}" for j in range(len(kws), 50)]

        if len(kws) > 50:
            logger.warning(
                "Prompt %d has %d keywords — truncating to 50.",
                i + 1,
                len(kws),
            )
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
