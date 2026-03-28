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
    FLOW_SUBMIT_SELECTOR,
    FLOW_DOTS_MENU_SELECTOR,
    FLOW_DOWNLOAD_OPTION_SELECTOR,
    FLOW_2K_SELECTOR,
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
    submit_btn = page.locator(FLOW_SUBMIT_SELECTOR)
    await submit_btn.click()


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


async def trigger_download(page: Page, image_count_before: int) -> None:
    """
    Click the newly generated image, then download it at 2K resolution.

    Flow opens an image detail view when you click an image, with a Download
    button that reveals a resolution picker (1K / 2K / 4K). We always select 2K.

    Args:
        page:               Playwright Page attached to the Flow by Google tab.
        image_count_before: Number of images that existed before this prompt was
                            submitted. Used to locate the newly generated image
                            by index rather than relying on DOM order.

    Raises:
        playwright.async_api.TimeoutError: If the Download button or 2K option
            does not appear within 5 seconds (selectors may need updating in
            flow_selectors.py).
    """
    # Click the newly generated image (at the index it was inserted)
    new_image = page.locator(FLOW_IMAGE_SELECTOR).nth(image_count_before)
    await new_image.click()

    # Click the Download button — opens 1K/2K/4K resolution picker
    # Use .first to avoid strict-mode violation when edit toolbar also has a Download button
    download_btn = page.locator(FLOW_DOWNLOAD_OPTION_SELECTOR).first
    await download_btn.wait_for(state="visible", timeout=5_000)
    await download_btn.click()

    # Select 2K Upscaled from the resolution picker
    two_k = page.locator(FLOW_2K_SELECTOR)
    await two_k.wait_for(state="visible", timeout=5_000)
    await two_k.click()
