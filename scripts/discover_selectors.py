"""
scripts/discover_selectors.py
Run once against a live Chrome session to discover actual Claude.ai DOM selectors.

Usage:
    1. Run start-chrome.bat to launch Chrome with remote debugging
    2. Open claude.ai in a tab and ensure you are logged in
    3. python scripts/discover_selectors.py

Output: prints tag, attributes, and text previews for input, button, and response elements.
Use the output to fill in placeholder values in backend/automation/selectors.py.
"""
import asyncio
from playwright.async_api import async_playwright


async def main() -> None:
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp("http://localhost:9222")
        context = browser.contexts[0]

        claude_page = next(
            (p for p in context.pages if "claude.ai" in p.url),
            None,
        )
        if claude_page is None:
            raise RuntimeError(
                "No Claude.ai tab found. Open https://claude.ai in Chrome and try again."
            )

        print(f"Found Claude.ai tab: {claude_page.url}\n")

        # === Input elements (contenteditable) ===
        print("=== Input elements (contenteditable) ===")
        inputs = await claude_page.evaluate(
            """
            () => [...document.querySelectorAll('[contenteditable="true"]')]
              .map(el => ({
                tag: el.tagName,
                id: el.id,
                classes: el.className,
                testid: el.dataset?.testid,
                placeholder: el.getAttribute('placeholder'),
                ariaLabel: el.getAttribute('aria-label'),
              }))
            """
        )
        for el in inputs:
            print(el)

        # === Button elements ===
        print("\n=== Button elements ===")
        buttons = await claude_page.evaluate(
            """
            () => [...document.querySelectorAll('button')]
              .map(b => ({
                text: b.innerText.slice(0, 40),
                ariaLabel: b.getAttribute('aria-label'),
                testid: b.dataset?.testid,
                type: b.type,
              }))
            """
        )
        for b in buttons:
            print(b)

        # === Response content elements ===
        print("\n=== Response content elements ===")
        responses = await claude_page.evaluate(
            """
            () => [...document.querySelectorAll('[class*="message"], [class*="response"], [data-testid*="message"]')]
              .slice(0, 5)
              .map(el => ({
                tag: el.tagName,
                classes: el.className.slice(0, 80),
                testid: el.dataset?.testid,
                textPreview: el.innerText.slice(0, 60),
              }))
            """
        )
        for r in responses:
            print(r)

        print(
            "\nDone. Update backend/automation/selectors.py with the values above."
        )


if __name__ == "__main__":
    asyncio.run(main())
