# backend/automation/claude_chat.py
"""
Claude.ai browser automation — submit, wait, and extract functions.

All three functions operate on a Playwright Page object attached to a live
Claude.ai tab via CDP.  Selector constants are imported from selectors.py so
that only one file needs changing when Claude.ai updates its UI.

Typical usage:
    await submit_message(page, "Your prompt here")
    await wait_for_streaming_complete(page)
    text = await extract_last_response(page)
"""
from playwright.async_api import Page

from backend.automation.selectors import (
    CLAUDE_INPUT_SELECTOR,
    CLAUDE_RESPONSE_SELECTOR,
    CLAUDE_STOP_BUTTON_SELECTOR,
)


async def submit_message(page: Page, message: str) -> None:
    """
    Type *message* into Claude's input field and press Enter to send.

    Args:
        page: Playwright Page attached to the Claude.ai tab.
        message: Text to send to Claude.

    Raises:
        playwright.async_api.TimeoutError: If input is not visible within
            10 seconds (selector may need updating in selectors.py).
    """
    input_el = page.locator(CLAUDE_INPUT_SELECTOR)
    await input_el.wait_for(state="visible", timeout=10_000)
    await input_el.click()
    await input_el.fill(message)
    await input_el.press("Enter")


async def wait_for_streaming_complete(
    page: Page,
    timeout_ms: int = 180_000,
    stability_ms: int = 1500,
    min_response_count: int = 1,
) -> None:
    """
    Block until Claude has fully finished streaming its response.

    Strategy:
      1. Wait for the Stop button to appear (streaming started).
      2. Wait for the Stop button to disappear (streaming ended).
      3. Wait for the last response element's text to be stable for
         *stability_ms* ms (DOM fully rendered).

    If the Stop button never appears within 10 s (very fast response),
    falls back directly to the text-stability check.

    Args:
        page: Playwright Page attached to the Claude.ai tab.
        timeout_ms: Maximum total wait time in milliseconds (default 3 min).
        stability_ms: How long the response text must be stable (default 1.5 s).

    Raises:
        playwright.async_api.TimeoutError: If timeout_ms elapses.
    """
    import asyncio

    # Step 1 — wait for Stop button to appear (streaming started)
    stop_locator = page.locator(CLAUDE_STOP_BUTTON_SELECTOR)
    try:
        await stop_locator.wait_for(state="visible", timeout=10_000)
        stop_appeared = True
    except Exception:
        stop_appeared = False

    # Step 2 — wait for Stop button to disappear (streaming ended)
    if stop_appeared:
        await stop_locator.wait_for(state="hidden", timeout=timeout_ms)
        # Brief settle time for DOM to finish rendering after stop
        await asyncio.sleep(0.5)

    # Step 3 — wait for expected response count AND text stability
    await page.wait_for_function(
        """
        ({selector, stabilityMs, minCount}) => {
            const els = document.querySelectorAll(selector);
            if (els.length < minCount) {
                window._gsdPrevLen = undefined;
                window._gsdStableAt = undefined;
                return false;
            }
            const text = els[els.length - 1].innerText;
            if (text.length < 10) return false;
            if (window._gsdPrevLen !== text.length) {
                window._gsdPrevLen = text.length;
                window._gsdStableAt = Date.now();
                return false;
            }
            return (Date.now() - window._gsdStableAt) >= stabilityMs;
        }
        """,
        arg={"selector": CLAUDE_RESPONSE_SELECTOR, "stabilityMs": stability_ms, "minCount": min_response_count},
        timeout=timeout_ms,
        polling=500,
    )


async def count_responses(page: Page) -> int:
    """Return the current number of Claude response elements in the DOM."""
    return await page.locator(CLAUDE_RESPONSE_SELECTOR).count()


async def extract_last_response(page: Page) -> str:
    """
    Return the text of the most recent Claude response element.

    Must be called only AFTER wait_for_streaming_complete() has returned.

    Args:
        page: Playwright Page attached to the Claude.ai tab.

    Returns:
        Inner text of the last matching response element.

    Raises:
        RuntimeError: If no response elements are found in the DOM (selector
            may be stale — check CLAUDE_RESPONSE_SELECTOR in selectors.py).
    """
    all_responses = await page.locator(CLAUDE_RESPONSE_SELECTOR).all_inner_texts()
    if not all_responses:
        raise RuntimeError("No Claude response elements found in DOM")
    return all_responses[-1]
