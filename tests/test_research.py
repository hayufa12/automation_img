"""
tests/test_research.py

Unit tests for backend/services/research.py.

Tests cover:
  - parse_prompts: extraction of 10 structured dicts from Claude-formatted output
  - run_research: orchestration, idempotency guard, state/CSV persistence
"""
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from backend.state import PipelineState, PromptRecord


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def _make_prompt_block(n: int) -> str:
    """Return a single well-formatted numbered prompt block."""
    keywords = ", ".join(f"keyword{i}" for i in range(1, 51))  # exactly 50
    return (
        f"{n}. A 16:9 landscape photograph of a serene mountain lake captured with "
        f"Canon EOS R5, 24-70mm f/2.8 lens, golden hour lighting, no visible human "
        f"faces, at Rocky Mountain National Park, featuring clear still water and "
        f"pine trees reflected in the surface\n"
        f"Title: Professional Stock Photo Title {n}\n"
        f"Keywords: {keywords}\n"
        f"Category: Nature"
    )


def sample_claude_output() -> str:
    """Return a realistic Claude-formatted string with exactly 10 numbered prompts."""
    blocks = [_make_prompt_block(i) for i in range(1, 11)]
    return "\n\n".join(blocks)


@pytest.fixture
def mock_page() -> MagicMock:
    """Return a MagicMock suitable for use as a Playwright Page."""
    return MagicMock()


# ---------------------------------------------------------------------------
# parse_prompts tests
# ---------------------------------------------------------------------------


def test_parse_prompts_ten_items():
    """Given a well-formatted 10-entry response, returns list of 10 dicts."""
    from backend.services.research import parse_prompts

    result = parse_prompts(sample_claude_output())
    assert len(result) == 10


def test_parse_prompts_wrong_count():
    """Given only 5 numbered items, raises ValueError with 'Expected 10 prompts'."""
    from backend.services.research import parse_prompts

    five_blocks = "\n\n".join(_make_prompt_block(i) for i in range(1, 6))
    with pytest.raises(ValueError, match="Expected 10 prompts"):
        parse_prompts(five_blocks)


def test_parse_prompts_empty_text():
    """Given empty string, raises ValueError."""
    from backend.services.research import parse_prompts

    with pytest.raises(ValueError):
        parse_prompts("")


def test_parse_prompt_fields_present():
    """Each parsed dict contains non-empty prompt, title, keywords (list), category."""
    from backend.services.research import parse_prompts

    result = parse_prompts(sample_claude_output())
    for item in result:
        assert item["prompt"].strip(), "prompt must be non-empty"
        assert item["title"].strip(), "title must be non-empty"
        assert isinstance(item["keywords"], list), "keywords must be a list"
        assert len(item["keywords"]) > 0, "keywords list must not be empty"
        assert item["category"].strip(), "category must be non-empty"


def test_parse_prompt_keywords_count():
    """Each parsed dict has exactly 50 keywords in the keywords list."""
    from backend.services.research import parse_prompts

    result = parse_prompts(sample_claude_output())
    for i, item in enumerate(result):
        assert len(item["keywords"]) == 50, (
            f"Prompt {i + 1}: expected 50 keywords, got {len(item['keywords'])}"
        )


# ---------------------------------------------------------------------------
# run_research orchestration tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_research_skips_when_state_exists(mock_page):
    """When read_state returns a PipelineState with 10 prompts, no Claude calls are made."""
    from backend.services.research import run_research

    # Build a minimal 10-prompt PipelineState
    existing_prompts = [
        PromptRecord(
            index=i,
            prompt=f"prompt {i}",
            title=f"Title {i}",
            keywords=[f"kw{j}" for j in range(50)],
            category="Nature",
        )
        for i in range(1, 11)
    ]
    existing_state = PipelineState(
        topic="test", niche="nature", output_dir="/tmp/out",
        prompts=existing_prompts,
    )

    with patch("backend.services.research.read_state", return_value=existing_state) as mock_read, \
         patch("backend.services.research.submit_message", new_callable=AsyncMock) as mock_submit:

        result = await run_research(mock_page, "test", "nature", Path("/tmp/out"))

    mock_submit.assert_not_awaited()
    assert result is existing_state


@pytest.mark.asyncio
async def test_run_research_calls_claude_twice(mock_page):
    """When read_state returns None, run_research calls submit_message exactly twice."""
    from backend.services.research import run_research

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state"), \
         patch("backend.services.research.write_csv"), \
         patch("backend.services.research.submit_message", new_callable=AsyncMock) as mock_submit, \
         patch("backend.services.research.wait_for_streaming_complete", new_callable=AsyncMock), \
         patch("backend.services.research.extract_last_response", new_callable=AsyncMock) as mock_extract:

        # Second call to extract_last_response returns the full sample output
        mock_extract.side_effect = ["research analysis text", sample_claude_output()]

        await run_research(mock_page, "sunset", "nature", Path("/tmp/out"))

    assert mock_submit.await_count == 2


@pytest.mark.asyncio
async def test_run_research_writes_state_and_csv(mock_page):
    """When read_state returns None, run_research calls write_state and write_csv."""
    from backend.services.research import run_research

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state") as mock_write_state, \
         patch("backend.services.research.write_csv") as mock_write_csv, \
         patch("backend.services.research.submit_message", new_callable=AsyncMock), \
         patch("backend.services.research.wait_for_streaming_complete", new_callable=AsyncMock), \
         patch("backend.services.research.extract_last_response", new_callable=AsyncMock) as mock_extract:

        mock_extract.side_effect = ["research analysis text", sample_claude_output()]

        await run_research(mock_page, "sunset", "nature", Path("/tmp/out"))

    mock_write_state.assert_called_once()
    mock_write_csv.assert_called_once()
