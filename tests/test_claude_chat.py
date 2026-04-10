"""
tests/test_claude_chat.py
Unit tests for backend/automation/claude_chat.py.

All Playwright Page interactions are mocked with unittest.mock so no live
Chrome session or network connection is required.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock
from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError

from backend.automation.claude_chat import (
    submit_message,
    wait_for_streaming_complete,
    extract_last_response,
)


def mock_page() -> MagicMock:
    """
    Return a MagicMock(spec=Page) with the async methods expected by
    claude_chat.py pre-configured as AsyncMocks.
    """
    page = MagicMock(spec=Page)

    # locator() returns a mock whose async interaction methods are AsyncMocks.
    locator_mock = MagicMock()
    locator_mock.wait_for = AsyncMock()
    locator_mock.click = AsyncMock()
    locator_mock.fill = AsyncMock()
    locator_mock.press = AsyncMock()
    locator_mock.all_inner_texts = AsyncMock()
    # .last returns the same mock so wait_for chaining works
    locator_mock.last = locator_mock

    page.locator = MagicMock(return_value=locator_mock)
    page.wait_for_function = AsyncMock()
    page.wait_for_timeout = AsyncMock()

    return page


# ---------------------------------------------------------------------------
# submit_message tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_submit_message_fills_and_presses_enter():
    """submit_message calls fill() with the message then presses Enter."""
    page = mock_page()
    locator = page.locator.return_value

    await submit_message(page, "Hello Claude")

    locator.fill.assert_awaited_once_with("Hello Claude")
    locator.press.assert_awaited_once_with("Enter")


@pytest.mark.asyncio
async def test_submit_message_waits_for_visible():
    """submit_message calls wait_for(state='visible', timeout=10000) before fill."""
    page = mock_page()
    locator = page.locator.return_value
    call_order: list[str] = []

    async def record_wait_for(**kwargs):
        call_order.append("wait_for")

    async def record_fill(text):
        call_order.append("fill")

    locator.wait_for = AsyncMock(side_effect=record_wait_for)
    locator.fill = AsyncMock(side_effect=record_fill)

    await submit_message(page, "test")

    locator.wait_for.assert_awaited_once_with(state="visible", timeout=10_000)
    assert call_order.index("wait_for") < call_order.index("fill")


# ---------------------------------------------------------------------------
# wait_for_streaming_complete tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_wait_for_streaming_complete_both_signals():
    """wait_for_streaming_complete uses stop-button signals then text-stability check."""
    page = mock_page()
    locator = page.locator.return_value

    await wait_for_streaming_complete(page)

    # Stop button: first waited for "visible" (streaming started),
    # then "hidden" (streaming ended)
    calls = locator.wait_for.await_args_list
    states = [c.kwargs.get("state") or (c.args[0] if c.args else None) for c in calls]
    assert "visible" in states
    assert "hidden" in states
    # Step 3: text-stability check via JS polling
    page.wait_for_function.assert_awaited_once()
    _, kwargs = page.wait_for_function.call_args
    assert kwargs.get("polling") == 500


@pytest.mark.asyncio
async def test_wait_for_streaming_complete_timeout():
    """wait_for_streaming_complete lets TimeoutError from wait_for_function propagate."""
    page = mock_page()
    # Step 1 (stop button visible) succeeds, step 2 (hidden) succeeds,
    # step 3 (wait_for_function) times out — that's what reaches the caller.
    page.wait_for_function = AsyncMock(side_effect=PlaywrightTimeoutError("timed out"))

    with pytest.raises(PlaywrightTimeoutError):
        await wait_for_streaming_complete(page)


# ---------------------------------------------------------------------------
# extract_last_response tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_extract_last_response_returns_last():
    """extract_last_response returns the last item from all_inner_texts."""
    page = mock_page()
    locator = page.locator.return_value
    locator.all_inner_texts = AsyncMock(return_value=["resp1", "resp2"])

    result = await extract_last_response(page)

    assert result == "resp2"


@pytest.mark.asyncio
async def test_extract_last_response_empty_raises():
    """extract_last_response raises RuntimeError when all_inner_texts returns []."""
    page = mock_page()
    locator = page.locator.return_value
    locator.all_inner_texts = AsyncMock(return_value=[])

    with pytest.raises(RuntimeError, match="No Claude response elements found"):
        await extract_last_response(page)
