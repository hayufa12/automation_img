"""
tests/test_flow_chat.py
Unit tests for backend/automation/flow_chat.py.

All Playwright Page interactions are mocked with unittest.mock so no live
Chrome session or network connection is required.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, call
from playwright.async_api import Page

from backend.automation.flow_chat import (
    submit_prompt,
    wait_for_new_image,
    trigger_download,
)


def mock_page() -> MagicMock:
    """
    Return a MagicMock(spec=Page) with the async methods expected by
    flow_chat.py pre-configured as AsyncMocks.
    """
    page = MagicMock(spec=Page)

    # locator() returns a mock whose async interaction methods are AsyncMocks.
    locator_mock = MagicMock()
    locator_mock.wait_for = AsyncMock()
    locator_mock.click = AsyncMock()
    locator_mock.fill = AsyncMock()
    locator_mock.press = AsyncMock()
    locator_mock.hover = AsyncMock()
    locator_mock.count = AsyncMock(return_value=3)
    # .last returns the same mock so chaining works
    locator_mock.last = locator_mock

    page.locator = MagicMock(return_value=locator_mock)
    page.wait_for_function = AsyncMock()

    return page


# ---------------------------------------------------------------------------
# submit_prompt tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_submit_prompt_fills_and_presses_enter():
    """submit_prompt calls fill() with the prompt then presses Enter."""
    page = mock_page()
    locator = page.locator.return_value

    await submit_prompt(page, "Generate a sunset")

    locator.fill.assert_awaited_once_with("Generate a sunset")
    locator.press.assert_awaited_once_with("Enter")


@pytest.mark.asyncio
async def test_submit_prompt_waits_for_visible():
    """submit_prompt calls wait_for(state='visible', timeout=10_000) before fill."""
    page = mock_page()
    locator = page.locator.return_value
    call_order: list[str] = []

    async def record_wait_for(**kwargs):
        call_order.append("wait_for")

    async def record_fill(text):
        call_order.append("fill")

    locator.wait_for = AsyncMock(side_effect=record_wait_for)
    locator.fill = AsyncMock(side_effect=record_fill)

    await submit_prompt(page, "test")

    locator.wait_for.assert_awaited_once_with(state="visible", timeout=10_000)
    assert call_order.index("wait_for") < call_order.index("fill")


# ---------------------------------------------------------------------------
# wait_for_new_image tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_wait_for_new_image_calls_wait_for_function():
    """wait_for_new_image calls page.wait_for_function with image_count_before as arg and polling=1000."""
    page = mock_page()

    await wait_for_new_image(page, image_count_before=2)

    page.wait_for_function.assert_awaited_once()
    _, kwargs = page.wait_for_function.call_args
    assert kwargs.get("arg") == 2
    assert kwargs.get("polling") == 1000


@pytest.mark.asyncio
async def test_wait_for_new_image_uses_timeout():
    """wait_for_new_image passes timeout_ms to wait_for_function."""
    page = mock_page()

    await wait_for_new_image(page, image_count_before=1, timeout_ms=60_000)

    _, kwargs = page.wait_for_function.call_args
    assert kwargs.get("timeout") == 60_000


# ---------------------------------------------------------------------------
# trigger_download tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_trigger_download_hovers_newest_image():
    """trigger_download calls hover() on the .last image locator."""
    page = mock_page()

    # Set up 3 separate locator mocks for 3 calls: image, dots menu, download option
    image_mock = MagicMock()
    image_mock.last = MagicMock()
    image_mock.last.hover = AsyncMock()
    image_mock.last.wait_for = AsyncMock()

    dots_mock = MagicMock()
    dots_mock.wait_for = AsyncMock()
    dots_mock.click = AsyncMock()

    download_mock = MagicMock()
    download_mock.wait_for = AsyncMock()
    download_mock.click = AsyncMock()

    page.locator.side_effect = [image_mock, dots_mock, download_mock]

    await trigger_download(page)

    image_mock.last.hover.assert_awaited_once()


@pytest.mark.asyncio
async def test_trigger_download_waits_for_dots_menu():
    """trigger_download calls wait_for(state='visible') on dots menu locator before clicking."""
    page = mock_page()

    image_mock = MagicMock()
    image_mock.last = MagicMock()
    image_mock.last.hover = AsyncMock()
    image_mock.last.wait_for = AsyncMock()

    dots_mock = MagicMock()
    dots_mock.wait_for = AsyncMock()
    dots_mock.click = AsyncMock()

    download_mock = MagicMock()
    download_mock.wait_for = AsyncMock()
    download_mock.click = AsyncMock()

    page.locator.side_effect = [image_mock, dots_mock, download_mock]

    await trigger_download(page)

    dots_mock.wait_for.assert_awaited_once_with(state="visible", timeout=5_000)
    dots_mock.click.assert_awaited_once()


@pytest.mark.asyncio
async def test_trigger_download_clicks_download_option():
    """trigger_download clicks the download option locator after the dots menu."""
    page = mock_page()

    image_mock = MagicMock()
    image_mock.last = MagicMock()
    image_mock.last.hover = AsyncMock()
    image_mock.last.wait_for = AsyncMock()

    dots_mock = MagicMock()
    dots_mock.wait_for = AsyncMock()
    dots_mock.click = AsyncMock()

    download_mock = MagicMock()
    download_mock.wait_for = AsyncMock()
    download_mock.click = AsyncMock()

    page.locator.side_effect = [image_mock, dots_mock, download_mock]

    await trigger_download(page)

    download_mock.wait_for.assert_awaited_once_with(state="visible", timeout=5_000)
    download_mock.click.assert_awaited_once()
