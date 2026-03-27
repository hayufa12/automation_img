# backend/automation/flow_chat.py
"""
Flow by Google browser automation — submit, wait, and download functions.

All three functions operate on a Playwright Page object attached to a live
Flow by Google tab via CDP.  Selector constants are imported from flow_selectors.py
so that only one file needs changing when Flow updates its UI.

Typical usage:
    count_before = await page.locator(FLOW_IMAGE_SELECTOR).count()
    await submit_prompt(page, "A serene mountain lake at sunset")
    await wait_for_new_image(page, image_count_before=count_before)
    await trigger_download(page)
"""
from playwright.async_api import Page

from backend.automation.flow_selectors import (
    FLOW_IMAGE_SELECTOR,
    FLOW_INPUT_SELECTOR,
    FLOW_DOTS_MENU_SELECTOR,
    FLOW_DOWNLOAD_OPTION_SELECTOR,
)


async def submit_prompt(page: Page, prompt: str) -> None:
    """
    Type *prompt* into Flow's input field and press Enter to send.

    Args:
        page: Playwright Page attached to the Flow by Google tab.
        prompt: Text prompt to submit for image generation.

    Raises:
        playwright.async_api.TimeoutError: If input is not visible within
            10 seconds (selector may need updating in flow_selectors.py).
    """
    input_el = page.locator(FLOW_INPUT_SELECTOR)
    await input_el.wait_for(state="visible", timeout=10_000)
    await input_el.click()
    await input_el.fill(prompt)
    await input_el.press("Enter")


async def wait_for_new_image(
    page: Page,
    image_count_before: int,
    timeout_ms: int = 120_000,
) -> None:
    """
    Block until a new image appears in the Flow DOM.

    Polls the DOM every second until the number of images matching
    FLOW_IMAGE_SELECTOR exceeds *image_count_before*.

    Args:
        page: Playwright Page attached to the Flow by Google tab.
        image_count_before: Number of images present before the prompt was submitted.
            Obtain via: await page.locator(FLOW_IMAGE_SELECTOR).count()
        timeout_ms: Maximum wait time in milliseconds (default 2 min).

    Raises:
        playwright.async_api.TimeoutError: If no new image appears within timeout_ms.
    """
    await page.wait_for_function(
        f"(count) => document.querySelectorAll('{FLOW_IMAGE_SELECTOR}').length > count",
        arg=image_count_before,
        timeout=timeout_ms,
        polling=1000,
    )


async def trigger_download(page: Page) -> None:
    """
    Hover the newest generated image, open its 3-dot menu, and click Download.

    Args:
        page: Playwright Page attached to the Flow by Google tab.

    Raises:
        playwright.async_api.TimeoutError: If the dots menu or download option
            does not appear within 5 seconds (selectors may need updating in
            flow_selectors.py).
    """
    # Hover the most recent image to reveal the action menu
    newest = page.locator(FLOW_IMAGE_SELECTOR).last
    await newest.hover()

    # Wait for and click the 3-dot menu button
    dots_menu = page.locator(FLOW_DOTS_MENU_SELECTOR)
    await dots_menu.wait_for(state="visible", timeout=5_000)
    await dots_menu.click()

    # Wait for and click the Download option
    download_option = page.locator(FLOW_DOWNLOAD_OPTION_SELECTOR)
    await download_option.wait_for(state="visible", timeout=5_000)
    await download_option.click()
