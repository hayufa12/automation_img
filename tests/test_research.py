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
    return {
        "prompt": (
            f"Wide-angle shot, 16:9 landscape orientation, no visible human faces, "
            f"Canon EOS R5, 24-70mm f/2.8, golden hour lighting, scene {n}"
        ),
        "title": f"Professional Stock Photo Title {n}",
        "keywords": [f"keyword{i}" for i in range(1, 51)],
        "category": "Nature",
    }


def sample_claude_json() -> str:
    return json.dumps([_make_prompt_item(i) for i in range(1, 11)])


def sample_claude_json_fenced() -> str:
    return f"```json\n{sample_claude_json()}\n```"


# ---------------------------------------------------------------------------
# parse_prompts tests (unchanged)
# ---------------------------------------------------------------------------


def test_parse_prompts_ten_items():
    from backend.services.research import parse_prompts
    result = parse_prompts(sample_claude_json())
    assert len(result) == 10


def test_parse_prompts_accepts_code_fence():
    from backend.services.research import parse_prompts
    result = parse_prompts(sample_claude_json_fenced())
    assert len(result) == 10


def test_parse_prompts_wrong_count():
    from backend.services.research import parse_prompts
    five_items = json.dumps([_make_prompt_item(i) for i in range(1, 6)])
    with pytest.raises(ValueError, match="Expected JSON array of 10"):
        parse_prompts(five_items)


def test_parse_prompts_empty_text():
    from backend.services.research import parse_prompts
    with pytest.raises(ValueError):
        parse_prompts("")


def test_parse_prompt_fields_present():
    from backend.services.research import parse_prompts
    result = parse_prompts(sample_claude_json())
    for item in result:
        assert item["prompt"].strip()
        assert item["title"].strip()
        assert isinstance(item["keywords"], list)
        assert len(item["keywords"]) > 0
        assert item["category"].strip()


def test_parse_prompt_keywords_count():
    from backend.services.research import parse_prompts
    result = parse_prompts(sample_claude_json())
    for i, item in enumerate(result):
        assert len(item["keywords"]) == 50, f"Prompt {i+1}: expected 50 keywords"


def test_parse_prompts_invalid_json():
    from backend.services.research import parse_prompts
    with pytest.raises(ValueError, match="JSON parse error"):
        parse_prompts("[not: valid json]")


# ---------------------------------------------------------------------------
# run_research orchestration tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_research_skips_when_state_exists():
    """When read_state returns a PipelineState with 10 prompts, no CLI calls are made."""
    from backend.services.research import run_research

    existing_prompts = [
        PromptRecord(
            index=i, prompt=f"p{i}", title=f"T{i}",
            keywords=[f"k{j}" for j in range(50)], category="Nature",
        )
        for i in range(1, 11)
    ]
    existing_state = PipelineState(
        topic="test", niche="nature", output_dir="/tmp/out",
        prompts=existing_prompts,
    )

    with patch("backend.services.research.read_state", return_value=existing_state), \
         patch("backend.services.research.run_claude", new_callable=AsyncMock) as mock_run:

        result = await run_research("test", "nature", Path("/tmp/out"))

    mock_run.assert_not_awaited()
    assert result is existing_state


@pytest.mark.asyncio
async def test_run_research_creates_config_dir(tmp_path):
    """run_research creates claude_automation_config_dir if it doesn't exist."""
    from backend.services.research import run_research

    config_dir = str(tmp_path / "new-automation-dir")

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state"), \
         patch("backend.services.research.write_csv"), \
         patch("backend.services.research.get_settings") as mock_settings, \
         patch("backend.services.research.run_claude", new_callable=AsyncMock, return_value="research text"), \
         patch("backend.services.research.run_claude_continue", new_callable=AsyncMock, return_value=sample_claude_json()):

        mock_settings.return_value.claude_automation_config_dir = config_dir
        await run_research("sunset", "nature", tmp_path)

    assert Path(config_dir).exists(), "config_dir should be created by run_research"


@pytest.mark.asyncio
async def test_run_research_calls_turn1_then_turn2():
    """run_research calls run_claude for Turn 1 then run_claude_continue for Turn 2."""
    from backend.services.research import run_research

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state"), \
         patch("backend.services.research.write_csv"), \
         patch("backend.services.research.run_claude", new_callable=AsyncMock, return_value="research text") as mock_t1, \
         patch("backend.services.research.run_claude_continue", new_callable=AsyncMock, return_value=sample_claude_json()) as mock_t2:

        await run_research("sunset", "nature", Path("/tmp/out"))

    mock_t1.assert_awaited_once()
    mock_t2.assert_awaited_once()


@pytest.mark.asyncio
async def test_run_research_passes_on_line_to_both_turns():
    """run_research passes the on_line callback to both run_claude and run_claude_continue."""
    from backend.services.research import run_research

    collected: list[str] = []

    def on_line(line: str) -> None:
        collected.append(line)

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state"), \
         patch("backend.services.research.write_csv"), \
         patch("backend.services.research.run_claude", new_callable=AsyncMock, return_value="research text") as mock_t1, \
         patch("backend.services.research.run_claude_continue", new_callable=AsyncMock, return_value=sample_claude_json()) as mock_t2:

        await run_research("sunset", "nature", Path("/tmp/out"), on_line=on_line)

    t1_kwargs = mock_t1.call_args[1] if mock_t1.call_args[1] else {}
    t1_args = mock_t1.call_args[0]
    t2_kwargs = mock_t2.call_args[1] if mock_t2.call_args[1] else {}
    t2_args = mock_t2.call_args[0]
    assert on_line in t1_args or t1_kwargs.get("on_line") is on_line
    assert on_line in t2_args or t2_kwargs.get("on_line") is on_line


@pytest.mark.asyncio
async def test_run_research_passes_style_and_elements_to_prompt_builders(tmp_path):
    """run_research passes style and elements to build_research_prompt and build_generation_prompt."""
    from backend.services.research import run_research

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state"), \
         patch("backend.services.research.write_csv"), \
         patch("backend.services.research.get_settings") as mock_settings, \
         patch("backend.services.research.run_claude", new_callable=AsyncMock, return_value="research text"), \
         patch("backend.services.research.run_claude_continue", new_callable=AsyncMock, return_value=sample_claude_json()), \
         patch("backend.services.research.build_research_prompt", return_value="rp") as mock_rp, \
         patch("backend.services.research.build_generation_prompt", return_value="gp") as mock_gp:

        mock_settings.return_value.claude_automation_config_dir = str(tmp_path / "cfg")
        await run_research(
            "sunset", "nature", tmp_path,
            style="cinematic", elements="red umbrella",
        )

    mock_rp.assert_called_once_with("sunset", "nature", "", style="cinematic", elements="red umbrella")
    mock_gp.assert_called_once_with(style="cinematic", elements="red umbrella")


@pytest.mark.asyncio
async def test_run_research_writes_state_and_csv():
    """run_research calls write_state and write_csv after successful generation."""
    from backend.services.research import run_research

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state") as mock_ws, \
         patch("backend.services.research.write_csv") as mock_wc, \
         patch("backend.services.research.run_claude", new_callable=AsyncMock, return_value="research text"), \
         patch("backend.services.research.run_claude_continue", new_callable=AsyncMock, return_value=sample_claude_json()):

        await run_research("sunset", "nature", Path("/tmp/out"))

    mock_ws.assert_called_once()
    mock_wc.assert_called_once()
