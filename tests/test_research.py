"""
tests/test_research.py

Unit tests for backend/services/research.py.

Tests cover:
  - parse_prompts: extract and validate JSON array from Claude response
  - run_research: orchestration, idempotency guard, state/CSV persistence
"""
import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from backend.state import PipelineState, PromptRecord


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def _make_prompt_item(n: int) -> dict:
    """Return a single well-formed prompt dict as Claude would output."""
    return {
        "prompt": (
            f"Wide-angle shot, 16:9 landscape orientation, no visible human faces, "
            f"Canon EOS R5, 24-70mm f/2.8, golden hour lighting, scene {n}"
        ),
        "title": f"Professional Stock Photo Title {n}",
        "keywords": [f"keyword{i}" for i in range(1, 51)],  # exactly 50
        "category": "Nature",
    }


def sample_claude_json() -> str:
    """Return a JSON string with exactly 10 prompt objects (as Claude would output)."""
    return json.dumps([_make_prompt_item(i) for i in range(1, 11)])


def sample_claude_json_fenced() -> str:
    """Return the same JSON wrapped in a ```json code fence."""
    return f"```json\n{sample_claude_json()}\n```"


@pytest.fixture
def mock_page() -> MagicMock:
    """Return a MagicMock suitable for use as a Playwright Page."""
    return MagicMock()


# ---------------------------------------------------------------------------
# parse_prompts tests
# ---------------------------------------------------------------------------


def test_parse_prompts_ten_items():
    """Given a valid JSON array with 10 items, returns list of 10 dicts."""
    from backend.services.research import parse_prompts

    result = parse_prompts(sample_claude_json())
    assert len(result) == 10


def test_parse_prompts_accepts_code_fence():
    """parse_prompts strips ```json ... ``` code fences before parsing."""
    from backend.services.research import parse_prompts

    result = parse_prompts(sample_claude_json_fenced())
    assert len(result) == 10


def test_parse_prompts_wrong_count():
    """Given a JSON array with only 5 items, raises ValueError."""
    from backend.services.research import parse_prompts

    five_items = json.dumps([_make_prompt_item(i) for i in range(1, 6)])
    with pytest.raises(ValueError, match="Expected JSON array of 10"):
        parse_prompts(five_items)


def test_parse_prompts_empty_text():
    """Given empty string, raises ValueError."""
    from backend.services.research import parse_prompts

    with pytest.raises(ValueError):
        parse_prompts("")


def test_parse_prompt_fields_present():
    """Each parsed dict contains non-empty prompt, title, keywords (list), category."""
    from backend.services.research import parse_prompts

    result = parse_prompts(sample_claude_json())
    for item in result:
        assert item["prompt"].strip(), "prompt must be non-empty"
        assert item["title"].strip(), "title must be non-empty"
        assert isinstance(item["keywords"], list), "keywords must be a list"
        assert len(item["keywords"]) > 0, "keywords list must not be empty"
        assert item["category"].strip(), "category must be non-empty"


def test_parse_prompt_keywords_count():
    """Each parsed dict has exactly 50 keywords."""
    from backend.services.research import parse_prompts

    result = parse_prompts(sample_claude_json())
    for i, item in enumerate(result):
        assert len(item["keywords"]) == 50, (
            f"Prompt {i + 1}: expected 50 keywords, got {len(item['keywords'])}"
        )


def test_parse_prompts_invalid_json():
    """Given invalid JSON (valid brackets, bad content), raises ValueError."""
    from backend.services.research import parse_prompts

    with pytest.raises(ValueError, match="JSON parse error"):
        parse_prompts("[not: valid json]")


# ---------------------------------------------------------------------------
# run_research orchestration tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_research_skips_when_state_exists(mock_page):
    """When read_state returns a PipelineState with 10 prompts, no Claude calls are made."""
    from backend.services.research import run_research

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

    with patch("backend.services.research.read_state", return_value=existing_state), \
         patch("backend.services.research.submit_message", new_callable=AsyncMock) as mock_submit:

        result = await run_research(mock_page, "test", "nature", Path("/tmp/out"))

    mock_submit.assert_not_awaited()
    assert result is existing_state


@pytest.mark.asyncio
async def test_run_research_calls_claude_twice(mock_page):
    """When read_state returns None, run_research calls submit_message twice (Turn 1 research + Turn 2 generation)."""
    from backend.services.research import run_research

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state"), \
         patch("backend.services.research.write_csv"), \
         patch("backend.services.research.submit_message", new_callable=AsyncMock) as mock_submit, \
         patch("backend.services.research.wait_for_streaming_complete", new_callable=AsyncMock), \
         patch("backend.services.research.extract_last_response", new_callable=AsyncMock) as mock_extract, \
         patch("backend.services.research.count_responses", new_callable=AsyncMock, return_value=0):

        mock_extract.return_value = sample_claude_json()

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
         patch("backend.services.research.extract_last_response", new_callable=AsyncMock) as mock_extract, \
         patch("backend.services.research.count_responses", new_callable=AsyncMock, return_value=0):

        mock_extract.return_value = sample_claude_json()

        await run_research(mock_page, "sunset", "nature", Path("/tmp/out"))

    mock_write_state.assert_called_once()
    mock_write_csv.assert_called_once()
