from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Download
from pathlib import Path


async def attach_to_chrome(cdp_port: int = 9222) -> tuple[Browser, BrowserContext]:
    """Attach to running Chrome via CDP. Raises ConnectionError if unreachable."""
    raise NotImplementedError("Implemented in Plan 02")


def find_tab_by_url(context: BrowserContext, url_fragment: str) -> Page:
    """Find tab by URL fragment. Raises RuntimeError if not found."""
    raise NotImplementedError("Implemented in Plan 02")


async def setup_download_routing(page: Page, output_dir: Path) -> list[Path]:
    """Route downloads to output_dir. Returns list that accumulates downloaded paths."""
    raise NotImplementedError("Implemented in Plan 02")
