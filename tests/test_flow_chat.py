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
async def test_submit_prompt_fills_and_clicks_submit():
    """submit_prompt fills the input then clicks the submit button."""
    page = mock_page()
    locator = page.locator.return_value

    await submit_prompt(page, "Generate a sunset")

    locator.fill.assert_awaited_once_with("Generate a sunset")
    # Implementation uses a dedicated submit button (FLOW_SUBMIT_SELECTOR) clicked
    # via locator.click(), not press("Enter")
    locator.click.assert_awaited()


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


def _make_trigger_mocks(page):
    """
    Set up 3 locator mocks matching trigger_download's actual call sequence:
      1. FLOW_IMAGE_SELECTOR  → .first.click()
      2. FLOW_DOWNLOAD_OPTION_SELECTOR → .first.wait_for() + .first.click()
      3. FLOW_2K_SELECTOR     → .wait_for() + .click()
    Returns (image_mock, download_btn_mock, two_k_mock).
    """
    first_mock = MagicMock()
    first_mock.click = AsyncMock()
    first_mock.wait_for = AsyncMock()

    image_mock = MagicMock()
    image_mock.first = first_mock

    dl_first_mock = MagicMock()
    dl_first_mock.click = AsyncMock()
    dl_first_mock.wait_for = AsyncMock()

    download_btn_mock = MagicMock()
    download_btn_mock.first = dl_first_mock

    two_k_mock = MagicMock()
    two_k_mock.click = AsyncMock()
    two_k_mock.wait_for = AsyncMock()

    page.locator.side_effect = [image_mock, download_btn_mock, two_k_mock]
    return image_mock, download_btn_mock, two_k_mock


@pytest.mark.asyncio
async def test_trigger_download_clicks_newest_image():
    """trigger_download clicks the .first image locator to open detail view."""
    page = mock_page()
    image_mock, _, _ = _make_trigger_mocks(page)

    await trigger_download(page)

    image_mock.first.click.assert_awaited_once()


@pytest.mark.asyncio
async def test_trigger_download_waits_for_download_button():
    """trigger_download calls wait_for(state='visible') on the download button before clicking."""
    page = mock_page()
    _, download_btn_mock, _ = _make_trigger_mocks(page)

    await trigger_download(page)

    download_btn_mock.first.wait_for.assert_awaited_once_with(state="visible", timeout=5_000)
    download_btn_mock.first.click.assert_awaited_once()


@pytest.mark.asyncio
async def test_trigger_download_clicks_2k_option():
    """trigger_download waits for the 2K resolution option then clicks it."""
    page = mock_page()
    _, _, two_k_mock = _make_trigger_mocks(page)

    await trigger_download(page)

    two_k_mock.wait_for.assert_awaited_once_with(state="visible", timeout=5_000)
    two_k_mock.click.assert_awaited_once()
