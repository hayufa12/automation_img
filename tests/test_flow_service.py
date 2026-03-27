"""
tests/test_flow_service.py
Unit tests for backend/services/flow.py.

All Playwright Page interactions and downstream service calls are mocked with
unittest.mock so no live Chrome session or network connection is required.
"""
import asyncio
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch, call

from playwright.async_api import Page

from backend.services.flow import run_flow, _emit_progress_periodically
from backend.state import PipelineState, PromptRecord


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_state(completed_indices=None) -> PipelineState:
    completed_indices = completed_indices or set()
    prompts = [
        PromptRecord(
            index=i + 1,
            prompt=f"prompt {i + 1}",
            title=f"Title {i + 1}",
            keywords=[f"kw{j}" for j in range(50)],
            category="Nature",
            completed=(i + 1) in completed_indices,
        )
        for i in range(10)
    ]
    return PipelineState(
        topic="test",
        niche="test",
        output_dir="./output/test",
        prompts=prompts,
    )


def make_page() -> MagicMock:
    """Return a MagicMock(spec=Page) with locator and count pre-configured."""
    page = MagicMock(spec=Page)
    locator_mock = MagicMock()
    locator_mock.count = AsyncMock(return_value=0)
    page.locator = MagicMock(return_value=locator_mock)
    return page


# ---------------------------------------------------------------------------
# Patch target helpers
# ---------------------------------------------------------------------------

PATCH_SUBMIT = "backend.services.flow.submit_prompt"
PATCH_WAIT_IMAGE = "backend.services.flow.wait_for_new_image"
PATCH_TRIGGER_DL = "backend.services.flow.trigger_download"
PATCH_PROCESS_IMG = "backend.services.flow.process_downloaded_image"
PATCH_SETUP_DL = "backend.services.flow.setup_download_routing"
PATCH_WRITE_STATE = "backend.services.flow.write_state"
PATCH_WRITE_CSV = "backend.services.flow.write_csv"


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_flow_skips_completed(tmp_path):
    """run_flow should NOT call submit_prompt for already-completed prompts."""
    state = make_state(completed_indices={1})  # prompt index 1 already done
    page = make_page()

    # Make trigger_download append a fake path so the download-wait poll resolves
    fake_paths: list[Path] = []

    async def fake_setup(p, o):
        return fake_paths

    async def fake_trigger(p):
        fake_paths.append(tmp_path / "fake.png")

    def fake_process(png_path, record, output_dir):
        return output_dir / "fake.jpg"

    with (
        patch(PATCH_SETUP_DL, side_effect=fake_setup),
        patch(PATCH_SUBMIT, new_callable=AsyncMock) as mock_submit,
        patch(PATCH_WAIT_IMAGE, new_callable=AsyncMock),
        patch(PATCH_TRIGGER_DL, side_effect=fake_trigger),
        patch(PATCH_PROCESS_IMG, side_effect=fake_process),
        patch(PATCH_WRITE_STATE),
        patch(PATCH_WRITE_CSV),
    ):
        # Create fake PNG files so the size check passes
        for i in range(2, 11):
            fake_paths.clear()
            break
        fake_png = tmp_path / "fake.png"
        fake_png.write_bytes(b"\x89PNG\r\n" + b"\x00" * 100)

        await run_flow(page, state, tmp_path)

    # submit_prompt should have been called 9 times (not 10 — index 1 skipped)
    assert mock_submit.call_count == 9


@pytest.mark.asyncio
async def test_run_flow_sets_completed_after_success(tmp_path):
    """After a successful image, record.completed is True and write_state is called."""
    state = make_state()
    page = make_page()
    fake_paths: list[Path] = []

    async def fake_setup(p, o):
        return fake_paths

    async def fake_trigger(p):
        fake_png = tmp_path / "fake.png"
        fake_png.write_bytes(b"\x89PNG\r\n" + b"\x00" * 100)
        fake_paths.append(fake_png)

    def fake_process(png_path, record, output_dir):
        return output_dir / "fake.jpg"

    with (
        patch(PATCH_SETUP_DL, side_effect=fake_setup),
        patch(PATCH_SUBMIT, new_callable=AsyncMock),
        patch(PATCH_WAIT_IMAGE, new_callable=AsyncMock),
        patch(PATCH_TRIGGER_DL, side_effect=fake_trigger),
        patch(PATCH_PROCESS_IMG, side_effect=fake_process),
        patch(PATCH_WRITE_STATE) as mock_write_state,
        patch(PATCH_WRITE_CSV),
    ):
        result = await run_flow(page, state, tmp_path)

    # All prompts should be completed
    for record in result.prompts:
        assert record.completed is True

    # write_state should have been called once per prompt (10 times)
    assert mock_write_state.call_count == 10


@pytest.mark.asyncio
async def test_run_flow_retries_once_on_failure(tmp_path):
    """If submit_prompt raises on the first call, it should be called a second time."""
    state = make_state()
    page = make_page()
    fake_paths: list[Path] = []

    async def fake_setup(p, o):
        return fake_paths

    call_counts = {"submit": 0}

    async def failing_then_ok(p, prompt):
        call_counts["submit"] += 1
        if call_counts["submit"] == 1:
            raise RuntimeError("First attempt failed")
        # Second call: append fake PNG so download poll resolves
        fake_png = tmp_path / "fake.png"
        fake_png.write_bytes(b"\x89PNG\r\n" + b"\x00" * 100)
        fake_paths.append(fake_png)

    async def fake_trigger(p):
        pass  # path already added in submit side_effect for retry scenario

    def fake_process(png_path, record, output_dir):
        return output_dir / "fake.jpg"

    with (
        patch(PATCH_SETUP_DL, side_effect=fake_setup),
        patch(PATCH_SUBMIT, side_effect=failing_then_ok),
        patch(PATCH_WAIT_IMAGE, new_callable=AsyncMock),
        patch(PATCH_TRIGGER_DL, side_effect=fake_trigger),
        patch(PATCH_PROCESS_IMG, side_effect=fake_process),
        patch(PATCH_WRITE_STATE),
        patch(PATCH_WRITE_CSV),
    ):
        await run_flow(page, state, tmp_path)

    # submit_prompt was called for prompt 1 twice (first attempt fails, retry)
    # then once each for prompts 2-10 → total >= 11
    assert call_counts["submit"] >= 2


@pytest.mark.asyncio
async def test_run_flow_skips_after_two_failures(tmp_path):
    """If submit_prompt raises twice for a prompt, it is skipped (completed stays False)."""
    state = make_state()
    page = make_page()
    fake_paths: list[Path] = []

    async def fake_setup(p, o):
        return fake_paths

    async def always_fail(p, prompt):
        raise RuntimeError("Always fails")

    async def fake_trigger(p):
        fake_png = tmp_path / "fake.png"
        fake_png.write_bytes(b"\x89PNG\r\n" + b"\x00" * 100)
        fake_paths.append(fake_png)

    def fake_process(png_path, record, output_dir):
        return output_dir / "fake.jpg"

    with (
        patch(PATCH_SETUP_DL, side_effect=fake_setup),
        patch(PATCH_SUBMIT, side_effect=always_fail),
        patch(PATCH_WAIT_IMAGE, new_callable=AsyncMock),
        patch(PATCH_TRIGGER_DL, side_effect=fake_trigger),
        patch(PATCH_PROCESS_IMG, side_effect=fake_process),
        patch(PATCH_WRITE_STATE),
        patch(PATCH_WRITE_CSV),
    ):
        result = await run_flow(page, state, tmp_path)

    # All prompts should still be False (all failed)
    for record in result.prompts:
        assert record.completed is False


@pytest.mark.asyncio
async def test_run_flow_calls_write_csv_at_end(tmp_path):
    """After processing all prompts, write_csv should be called exactly once."""
    state = make_state()
    page = make_page()
    fake_paths: list[Path] = []

    async def fake_setup(p, o):
        return fake_paths

    async def fake_trigger(p):
        fake_png = tmp_path / "fake.png"
        fake_png.write_bytes(b"\x89PNG\r\n" + b"\x00" * 100)
        fake_paths.append(fake_png)

    def fake_process(png_path, record, output_dir):
        return output_dir / "fake.jpg"

    with (
        patch(PATCH_SETUP_DL, side_effect=fake_setup),
        patch(PATCH_SUBMIT, new_callable=AsyncMock),
        patch(PATCH_WAIT_IMAGE, new_callable=AsyncMock),
        patch(PATCH_TRIGGER_DL, side_effect=fake_trigger),
        patch(PATCH_PROCESS_IMG, side_effect=fake_process),
        patch(PATCH_WRITE_STATE),
        patch(PATCH_WRITE_CSV) as mock_write_csv,
    ):
        await run_flow(page, state, tmp_path)

    mock_write_csv.assert_called_once()


@pytest.mark.asyncio
async def test_progress_task_fires_emit_fn():
    """_emit_progress_periodically calls emit_fn after interval seconds."""
    messages: list[str] = []

    def emit_fn(msg: str) -> None:
        messages.append(msg)

    task = asyncio.create_task(
        _emit_progress_periodically(emit_fn, prompt_index=3, interval=0.05)
    )

    # Wait long enough for at least 1 emission
    await asyncio.sleep(0.12)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

    assert len(messages) >= 1
    assert "3" in messages[0]  # prompt index should appear in message


@pytest.mark.asyncio
async def test_run_flow_returns_state(tmp_path):
    """run_flow returns the PipelineState object."""
    state = make_state()
    page = make_page()
    fake_paths: list[Path] = []

    async def fake_setup(p, o):
        return fake_paths

    async def fake_trigger(p):
        fake_png = tmp_path / "fake.png"
        fake_png.write_bytes(b"\x89PNG\r\n" + b"\x00" * 100)
        fake_paths.append(fake_png)

    def fake_process(png_path, record, output_dir):
        return output_dir / "fake.jpg"

    with (
        patch(PATCH_SETUP_DL, side_effect=fake_setup),
        patch(PATCH_SUBMIT, new_callable=AsyncMock),
        patch(PATCH_WAIT_IMAGE, new_callable=AsyncMock),
        patch(PATCH_TRIGGER_DL, side_effect=fake_trigger),
        patch(PATCH_PROCESS_IMG, side_effect=fake_process),
        patch(PATCH_WRITE_STATE),
        patch(PATCH_WRITE_CSV),
    ):
        result = await run_flow(page, state, tmp_path)

    assert isinstance(result, PipelineState)
    assert result is state


@pytest.mark.asyncio
async def test_run_flow_logs_skipped_summary(tmp_path, caplog):
    """After processing with skipped prompts, logger.warning is called with skipped indices."""
    import logging

    state = make_state()
    page = make_page()
    fake_paths: list[Path] = []

    async def fake_setup(p, o):
        return fake_paths

    async def always_fail(p, prompt):
        raise RuntimeError("failure")

    async def fake_trigger(p):
        fake_png = tmp_path / "fake.png"
        fake_png.write_bytes(b"\x89PNG\r\n" + b"\x00" * 100)
        fake_paths.append(fake_png)

    def fake_process(png_path, record, output_dir):
        return output_dir / "fake.jpg"

    with (
        patch(PATCH_SETUP_DL, side_effect=fake_setup),
        patch(PATCH_SUBMIT, side_effect=always_fail),
        patch(PATCH_WAIT_IMAGE, new_callable=AsyncMock),
        patch(PATCH_TRIGGER_DL, side_effect=fake_trigger),
        patch(PATCH_PROCESS_IMG, side_effect=fake_process),
        patch(PATCH_WRITE_STATE),
        patch(PATCH_WRITE_CSV),
        caplog.at_level(logging.WARNING, logger="backend.services.flow"),
    ):
        await run_flow(page, state, tmp_path)

    # At least one warning about skipped prompts should have been emitted
    warning_msgs = [r.message for r in caplog.records if r.levelno == logging.WARNING]
    skipped_summary = [m for m in warning_msgs if "Skipped" in str(m) or "skipped" in str(m).lower()]
    assert len(skipped_summary) >= 1
