"""
backend/services/research.py

Research orchestration service.

Orchestrates two sequential Claude.ai conversations:
  Turn 1 — Niche research: identify 10 commercially viable scene concepts.
  Turn 2 — Prompt generation: produce 10 detailed image prompts with titles,
            50 keywords each, and Adobe Stock categories.

Exports:
    run_research        — async orchestration entry point
    parse_prompts       — parse Claude's numbered list into 10 structured dicts
    parse_prompt_with_title — parse a single numbered block (used internally)
"""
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


def parse_prompt_with_title(block: str) -> dict:
    """
    Parse a single numbered prompt block into a structured dict.

    Expected block format (leading number and dot already stripped):

        [DETAILED IMAGE PROMPT TEXT]
        Title: [TITLE]
        Keywords: [kw1, kw2, ...]
        Category: [CATEGORY]

    Args:
        block: Raw text of one numbered item (number prefix removed).

    Returns:
        dict with keys: prompt (str), title (str), keywords (list[str]),
        category (str).
    """
    # Split on labelled lines to extract metadata
    title_match = re.search(r"(?m)^Title:\s*(.+)$", block)
    keywords_match = re.search(r"(?m)^Keywords:\s*(.+)$", block)
    category_match = re.search(r"(?m)^Category:\s*(.+)$", block)

    title = title_match.group(1).strip() if title_match else ""
    keywords_raw = keywords_match.group(1).strip() if keywords_match else ""
    category = category_match.group(1).strip() if category_match else ""

    # Keywords: split by ", " (or fall back to "," for robustness)
    if ", " in keywords_raw:
        keywords = [k.strip() for k in keywords_raw.split(", ") if k.strip()]
    else:
        keywords = [k.strip() for k in keywords_raw.split(",") if k.strip()]

    # Prompt: everything before the first labelled line (Title:/Keywords:/Category:)
    first_label = re.search(r"(?m)^(?:Title|Keywords|Category):", block)
    prompt = block[: first_label.start()].strip() if first_label else block.strip()

    return {
        "prompt": prompt,
        "title": title,
        "keywords": keywords,
        "category": category,
    }


def parse_prompts(raw_text: str) -> list[dict]:
    """
    Parse Claude's numbered-list output into exactly 10 structured dicts.

    Each dict contains: prompt (str), title (str), keywords (list[str]),
    category (str).

    Args:
        raw_text: The full text returned by Claude for the generation turn.

    Returns:
        List of 10 dicts.

    Raises:
        ValueError: If the number of extracted items is not exactly 10.
    """
    if not raw_text or not raw_text.strip():
        raise ValueError(
            f"Expected 10 prompts, extracted 0. Raw output (first 500 chars): {raw_text[:500]}"
        )

    # Split into numbered blocks using the pattern: start-of-line digit(s) followed by ". "
    # Use a lookahead so the delimiter is not consumed.
    parts = re.split(r"(?m)(?=^\s*\d+\.\s)", raw_text.strip())
    # Filter out empty / whitespace-only splits
    parts = [p for p in parts if p.strip()]

    results = []
    for part in parts:
        # Strip the leading "N. " numbering from the block
        block = re.sub(r"^\s*\d+\.\s*", "", part, count=1)
        if block.strip():
            results.append(parse_prompt_with_title(block))

    if len(results) != 10:
        raise ValueError(
            f"Expected 10 prompts, extracted {len(results)}. "
            f"Raw output (first 500 chars): {raw_text[:500]}"
        )

    return results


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
