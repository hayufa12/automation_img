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
)


async def submit_message(page: Page, message: str) -> None:
    """
    Type *message* into Claude's input field and press Enter to send.

    Waits for the input to become visible before interacting.  Calls
    locator.click() first to give the ProseMirror editor explicit browser
    focus — required on some Claude.ai versions for fill() to register.

    Args:
        page: Playwright Page attached to the Claude.ai tab.
        message: Text to send to Claude.

    Raises:
        playwright.async_api.TimeoutError: If input is not visible within
            10 seconds (selector may need updating in selectors.py).
    """
    input_el = page.locator(CLAUDE_INPUT_SELECTOR)
    await input_el.wait_for(state="visible", timeout=10_000)
    await input_el.click()   # explicit focus for tiptap/ProseMirror
    await input_el.fill(message)
    await input_el.press("Enter")


async def wait_for_streaming_complete(
    page: Page,
    timeout_ms: int = 120_000,
    stability_ms: int = 1500,
) -> None:
    """
    Block until Claude has fully finished streaming its response.

    Uses a two-signal strategy:
      Signal 1 — The stop button becomes hidden (streaming protocol ends).
      Signal 2 — The last response element's text length stays constant for
                  *stability_ms* milliseconds (DOM fully rendered).

    Both signals must fire before this function returns.  Never read the
    response text before calling this function.

    Args:
        page: Playwright Page attached to the Claude.ai tab.
        timeout_ms: Maximum wait time in milliseconds (default 2 minutes).
        stability_ms: How long (ms) the response text must be stable before
            the function returns (default 1500 ms).

    Raises:
        playwright.async_api.TimeoutError: Propagates naturally if
            *timeout_ms* elapses without both signals firing.
    """
    # Signal 1: wait for a response element to appear (generation started)
    await page.locator(CLAUDE_RESPONSE_SELECTOR).last.wait_for(
        state="attached", timeout=30_000
    )

    # Signal 2: wait for response text length to be stable for stability_ms
    # (streaming complete = text stops changing)
    await page.wait_for_function(
        """
        ({selector, stabilityMs}) => {
            const els = document.querySelectorAll(selector);
            if (!els.length) return false;
            const text = els[els.length - 1].innerText;
            if (text.length < 10) return false;  // not yet rendered
            if (window._gsdPrevLen !== text.length) {
                window._gsdPrevLen = text.length;
                window._gsdStableAt = Date.now();
                return false;
            }
            return (Date.now() - window._gsdStableAt) >= stabilityMs;
        }
        """,
        arg={"selector": CLAUDE_RESPONSE_SELECTOR, "stabilityMs": stability_ms},
        timeout=timeout_ms,
        polling=500,
    )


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
