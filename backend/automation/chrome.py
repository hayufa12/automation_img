from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from pathlib import Path


async def attach_to_chrome(cdp_port: int = 9222) -> tuple[Browser, BrowserContext]:
    """
    Attach to a running Chrome instance via CDP.
    Raises ConnectionError with actionable message if Chrome is not reachable.
    """
    pw = await async_playwright().start()
    try:
        browser = await pw.chromium.connect_over_cdp(
            f"http://localhost:{cdp_port}",
            timeout=5000
        )
    except Exception as exc:
        await pw.stop()
        raise ConnectionError(
            f"Could not connect to Chrome on port {cdp_port}. "
            f"Run start-chrome.bat first."
        ) from exc

    context = browser.contexts[0]
    return browser, context


def find_tab_by_url(context: BrowserContext, url_fragment: str) -> Page:
    """
    Return the first page whose URL contains url_fragment.
    Raises RuntimeError with actionable message if not found.
    """
    for page in context.pages:
        if url_fragment in page.url:
            return page
    raise RuntimeError(
        f"No open tab matching '{url_fragment}'. "
        f"Open the tab in Chrome and try again."
    )


async def setup_download_routing(page: Page, output_dir: Path) -> list[Path]:
    """
    Route all downloads on the given page to output_dir via CDP.
    Returns an empty list (kept for API compatibility); actual download
    detection is done by filesystem polling in flow.py.

    page.on("download") is intentionally NOT used here: when Playwright is
    attached to an existing Chrome instance via CDP, both CDP routing and
    Playwright's save_as() would fire — save_as() overwrites the CDP-written
    file with 0 bytes because the stream is already consumed.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        cdp = await page.context.new_cdp_session(page)
        await cdp.send("Page.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": str(output_dir.resolve()),
        })
    except Exception:
        pass  # Best-effort; filesystem polling still works via system Downloads folder

    return []
