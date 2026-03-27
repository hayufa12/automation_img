"""
scripts/discover_flow_selectors.py
Run once against a live Chrome session to discover actual Flow by Google DOM selectors.

Usage:
    1. Run start-chrome.bat to launch Chrome with remote debugging
    2. Open labs.google.com in a tab and navigate to the Flow app, ensure you are logged in
    3. python scripts/discover_flow_selectors.py

Output: prints tag, attributes, and text previews for input, image, button, and download elements.
Use the output to fill in verified values in backend/automation/flow_selectors.py.
"""
import asyncio
from playwright.async_api import async_playwright


async def main() -> None:
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp("http://localhost:9222")
        context = browser.contexts[0]

        flow_page = next(
            (p for p in context.pages if "labs.google" in p.url),
            None,
        )
        if flow_page is None:
            raise RuntimeError(
                "No Flow tab found. Open https://labs.google.com in Chrome and navigate to Flow, then try again."
            )

        print(f"Found Flow tab: {flow_page.url}\n")

        # === Input elements ===
        print("=== Input elements ===")
        inputs = await flow_page.evaluate(
            """
            () => [...document.querySelectorAll('textarea, [contenteditable="true"], input[type="text"]')]
              .map(el => ({
                tag: el.tagName,
                id: el.id,
                classes: el.className.slice(0, 80),
                placeholder: el.getAttribute('placeholder'),
                ariaLabel: el.getAttribute('aria-label'),
                testid: el.dataset?.testid,
              }))
            """
        )
        for el in inputs:
            print(el)

        # === Image elements (last 5) ===
        print("\n=== Image elements (last 5) ===")
        images = await flow_page.evaluate(
            """
            () => {
                const imgs = [...document.querySelectorAll('img')];
                return imgs.slice(-5).map(img => ({
                    src: (img.src || '').slice(0, 80),
                    alt: img.getAttribute('alt'),
                    classes: img.className.slice(0, 80),
                    parentTag: img.parentElement?.tagName,
                    parentClasses: (img.parentElement?.className || '').slice(0, 80),
                }));
            }
            """
        )
        for img in images:
            print(img)

        # === Button/menu elements ===
        print("\n=== Button/menu elements ===")
        buttons = await flow_page.evaluate(
            """
            () => [...document.querySelectorAll('button, [role="menuitem"], [role="button"]')]
              .map(el => ({
                text: (el.innerText || '').slice(0, 40),
                ariaLabel: el.getAttribute('aria-label'),
                testid: el.dataset?.testid,
                classes: el.className.slice(0, 80),
              }))
            """
        )
        for b in buttons:
            print(b)

        # === Download-related elements ===
        print("\n=== Download-related elements ===")
        downloads = await flow_page.evaluate(
            """
            () => {
                const all = [...document.querySelectorAll('*')];
                return all
                    .filter(el => (el.innerText || '').toLowerCase().includes('download'))
                    .slice(0, 20)
                    .map(el => ({
                        tag: el.tagName,
                        text: (el.innerText || '').slice(0, 60),
                        href: el.getAttribute('href'),
                        classes: el.className.slice(0, 80),
                    }));
            }
            """
        )
        for d in downloads:
            print(d)

        print(
            "\nDone. Update backend/automation/flow_selectors.py with the values above."
        )


if __name__ == "__main__":
    asyncio.run(main())
