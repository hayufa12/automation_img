# Phase 2: Claude Automation - Research

**Researched:** 2026-03-25
**Domain:** Playwright CDP automation of Claude.ai, structured text extraction, CSV generation, JSON state persistence
**Confidence:** MEDIUM-HIGH (core Playwright patterns HIGH; Claude.ai DOM selectors LOW — must be discovered live)

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| RSCH-01 | System submits a niche research prompt to the open Claude.ai tab and waits for streaming to fully complete before reading the response | Two-signal wait strategy: (1) wait for stop/send button to return to send state, (2) poll text stability via `page.wait_for_function` |
| RSCH-02 | System submits a prompt-generation request to Claude.ai and extracts exactly 10 image prompts, each with a high-selling Adobe Stock standard title as the filename | `locator.inner_text()` on response container + `re.findall` regex to parse numbered list of 10 prompts |
| RSCH-03 | Each generated prompt specifies 16:9 landscape orientation, no visible faces, camera model, shot type, lens, lighting, place, subjects, and objects | Enforced via Claude prompt template (structured system message), not programmatically validated — validated by count (10 prompts) and field presence check |
| RSCH-04 | System generates a metadata CSV with columns: Filename (.jpg), Title, Keywords (exactly 50), Category, Releases (empty) | `csv.DictWriter` with `fieldnames=['Filename', 'Title', 'Keywords', 'Category', 'Releases']`, `newline=''` on open; 50 keywords comma-joined |
| RSCH-05 | System persists the 10 prompts and CSV data to a JSON state file before image generation begins (enables resume on failure) | `json.dumps` to `pathlib.Path` write; state file read-before-run guards re-call to Claude |
</phase_requirements>

---

## Summary

Phase 2 automates the Claude.ai browser tab to run two sequential conversations — a niche research query then a prompt-generation request — and extracts exactly 10 structured image prompts plus metadata. The extracted data is serialised to a JSON state file and a CSV structure before any image generation begins, enabling re-run safety.

The primary technical challenge is reliably detecting when Claude's streaming response has finished before reading the DOM. Claude.ai renders into a `contenteditable` ProseMirror editor for input and a series of response `div` elements for output. There is no documented or stable API — all selectors must be discovered by inspecting the live DOM. A two-signal wait strategy (stop-button disappearance + text-content stability polling) is the safest approach to avoid partial reads.

The second challenge is parsing Claude's output into exactly 10 structured prompts. Claude will be instructed via a prompt template to output a numbered list in a defined format. A `re.findall` regex extracts the 10 items; if fewer than 10 are found, the caller raises `ValueError` so the pipeline can retry rather than silently proceeding with a partial set.

**Primary recommendation:** Build `backend/automation/claude_chat.py` with three functions: `submit_and_wait`, `extract_prompts`, and `build_metadata`. Keep DOM selector constants in `backend/automation/selectors.py`. Write a selector discovery script that prints live DOM attributes — run it against the live Chrome session before implementing the module.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| playwright (Python) | 1.49+ (already installed) | Tab control, input, waiting, text extraction | `connect_over_cdp` already proven in Phase 1; `locator.fill`, `locator.inner_text`, `locator.wait_for` all built-in |
| Python `re` | stdlib | Regex parsing of Claude's numbered output | No dependency; `re.findall` with capturing groups returns structured tuples |
| Python `csv` | stdlib | Write metadata CSV | `DictWriter` handles quoting, encoding, headers |
| Python `json` | stdlib | JSON state file read/write | No dependency; sufficient for the flat state structure |
| Python `pathlib` | stdlib | File paths for state and CSV | Already used in Phase 1 for `output_dir` |
| pydantic (bundled with fastapi) | 2.x | State/prompt data models for validation | Already installed; `BaseModel` validates prompt field presence before writing state |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| Python `asyncio` | stdlib | Polling loop for text-stability check | `asyncio.sleep` in `wait_for_function` polling fallback |
| Python `unittest.mock` | stdlib | Mocking Playwright objects in unit tests | Already used in Phase 1 tests; same pattern applies here |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `re.findall` regex | `json.loads` on Claude's output | Requires Claude to output valid JSON — fragile; LLMs regularly produce near-JSON with comments or trailing commas. Regex on a numbered list format is more robust |
| `csv.DictWriter` | `pandas.DataFrame.to_csv` | Pandas is a 30MB dependency for a 5-line CSV write. Use stdlib. |
| Flat JSON state file | SQLite via `sqlite3` | SQLite adds query complexity with no benefit for a single-run 10-item dataset. Plain JSON is readable, diff-able, and trivially portable. |
| Two-signal streaming detection | Fixed `asyncio.sleep(30)` | Sleep is brittle — slow responses miss the deadline; fast responses waste time. Event-driven detection with a timeout ceiling is correct. |

**Installation:** No new packages required. All tools are either stdlib or already installed from Phase 1.

---

## Architecture Patterns

### Recommended Project Structure

```
backend/
├── automation/
│   ├── __init__.py
│   ├── chrome.py            # Phase 1: CDP attach, tab discovery (already built)
│   ├── claude_chat.py       # NEW: submit prompt, wait for completion, extract text
│   └── selectors.py         # NEW: all UI selector constants (Claude + Flow)
├── services/
│   └── research.py          # NEW: orchestrate two-turn Claude conversation, return state dict
├── state.py                 # NEW: Pydantic models for pipeline state + read/write helpers
└── ...
output/
└── {topic_slug}/
    ├── state.json           # Persisted prompts + CSV data (written before image gen)
    └── metadata.csv         # Written alongside images in Phase 3
```

### Pattern 1: Selector Constants Module

**What:** All CSS/XPath/attribute selectors live in one place — `selectors.py`. Functions in `claude_chat.py` import them by name, never hard-code selector strings inline.

**When to use:** Always. When Claude.ai updates its UI, only `selectors.py` needs changing.

```python
# backend/automation/selectors.py
# Source: discovered via live DOM inspection — values below are PLACEHOLDERS
# Run discovery script before implementing claude_chat.py

CLAUDE_INPUT_SELECTOR = 'div[contenteditable="true"].ProseMirror'
# Fallback: 'div[contenteditable="true"][data-testid]'
# Fallback: 'div[contenteditable="true"][placeholder]'

CLAUDE_STOP_BUTTON_SELECTOR = 'button[aria-label="Stop"]'
# Fallback by text: 'button:has-text("Stop")'

CLAUDE_SEND_BUTTON_SELECTOR = 'button[aria-label="Send message"]'
# Fallback: 'button[type="submit"]'

CLAUDE_RESPONSE_SELECTOR = '[data-testid="message-content"]'
# Fallback: 'div.font-claude-message'  (last .prose div in the conversation)
# MUST be discovered live — these are placeholder hypotheses
```

**CRITICAL:** The actual selector values are UNKNOWN until live DOM inspection. The module provides a stable import boundary; the discovery script fills in real values.

### Pattern 2: Two-Signal Streaming Completion Detection

**What:** Detect streaming completion with two signals chained in order. Signal 1: wait for the Stop button to disappear or become hidden (streaming is over). Signal 2: poll text-content stability (last response length stays constant for N ms), guarding against brief pauses mid-stream.

**When to use:** Every time a message is submitted to Claude. Never read response text before both signals fire.

```python
# backend/automation/claude_chat.py
# Source: Playwright Python docs (locator.wait_for, page.wait_for_function)
import asyncio
from playwright.async_api import Page

async def wait_for_streaming_complete(
    page: Page,
    stop_button_selector: str,
    response_selector: str,
    stability_ms: int = 1500,
    timeout_ms: int = 120_000,
) -> None:
    """
    Wait for Claude to finish streaming its response.

    Signal 1: The stop/send button returns to the send state (stop button hidden).
    Signal 2: Response text length stays stable for stability_ms milliseconds.

    Raises TimeoutError if timeout_ms elapses before both signals fire.
    """
    # Signal 1: stop button hidden (streaming has ended)
    await page.locator(stop_button_selector).wait_for(
        state="hidden",
        timeout=timeout_ms
    )

    # Signal 2: text stability — poll until text length unchanged for stability_ms
    await page.wait_for_function(
        """
        ({selector, stabilityMs}) => {
            const el = document.querySelector(selector);
            if (!el) return false;
            const len = el.innerText.length;
            if (!window._prevLen || window._prevLen !== len) {
                window._prevLen = len;
                window._stableStart = Date.now();
                return false;
            }
            return (Date.now() - window._stableStart) >= stabilityMs;
        }
        """,
        arg={"selector": response_selector, "stabilityMs": stability_ms},
        timeout=timeout_ms,
        polling=200,  # check every 200ms
    )
```

**Why both signals:** The stop button disappears when the stream ends at the protocol level, but the DOM may still be updating for a few hundred milliseconds. The stability poll ensures the text is fully rendered before extraction.

### Pattern 3: Submit Message to Claude

**What:** Clear the input, type the message, and press Enter (or click Send). Claude's input is a `contenteditable` ProseMirror div — use `locator.fill()` for it, which handles `contenteditable` correctly.

```python
# backend/automation/claude_chat.py
from playwright.async_api import Page
from backend.automation.selectors import CLAUDE_INPUT_SELECTOR, CLAUDE_SEND_BUTTON_SELECTOR

async def submit_message(page: Page, message: str) -> None:
    """
    Type message into Claude's input and send it.
    Waits for the input to be visible and enabled before typing.
    """
    input_el = page.locator(CLAUDE_INPUT_SELECTOR)
    await input_el.wait_for(state="visible", timeout=10_000)
    await input_el.fill(message)
    # Press Enter — Claude.ai sends on Enter (Shift+Enter for newline)
    await input_el.press("Enter")
    # Alternative if Enter doesn't submit:
    # await page.locator(CLAUDE_SEND_BUTTON_SELECTOR).click()
```

### Pattern 4: Extract Response Text

**What:** Read the last Claude response from the DOM after streaming is confirmed complete.

```python
# backend/automation/claude_chat.py
from playwright.async_api import Page
from backend.automation.selectors import CLAUDE_RESPONSE_SELECTOR

async def extract_last_response(page: Page) -> str:
    """
    Return the text of the most recent Claude response.
    Call only AFTER wait_for_streaming_complete() has returned.
    """
    # all_inner_texts() returns a list; the last item is the most recent response
    all_responses = await page.locator(CLAUDE_RESPONSE_SELECTOR).all_inner_texts()
    if not all_responses:
        raise RuntimeError("No Claude response elements found in DOM")
    return all_responses[-1]
```

### Pattern 5: Parse 10 Prompts from Claude Output

**What:** Use `re.findall` with a capturing group pattern to extract 10 numbered items. The Claude prompt template must instruct output in a machine-parseable format. Raise `ValueError` if exactly 10 are not found.

```python
# backend/services/research.py
import re

PROMPT_PATTERN = re.compile(
    r'^\s*\d+\.\s+(.+?)(?=^\s*\d+\.|\Z)',
    re.MULTILINE | re.DOTALL
)

def parse_prompts(raw_text: str) -> list[str]:
    """
    Extract exactly 10 prompts from Claude's numbered list output.
    Raises ValueError if the count is not exactly 10.
    """
    prompts = [m.strip() for m in PROMPT_PATTERN.findall(raw_text)]
    if len(prompts) != 10:
        raise ValueError(
            f"Expected 10 prompts, extracted {len(prompts)}. "
            f"Raw output (first 500 chars): {raw_text[:500]}"
        )
    return prompts
```

**Prompt template design:** Claude must be instructed to output a numbered list with a defined separator between the image prompt and the title. A reliable format:

```
1. [IMAGE PROMPT TEXT]
   Title: [ADOBE STOCK TITLE]

2. [IMAGE PROMPT TEXT]
   Title: [ADOBE STOCK TITLE]
...
```

Parse separately: one regex for the prompt body, one for the `Title:` line in each item.

### Pattern 6: JSON State File

**What:** Write all 10 prompts plus the CSV row data to a JSON file before image generation starts. On re-run, check if state file exists and is complete — skip Claude if so.

```python
# backend/state.py
import json
from pathlib import Path
from pydantic import BaseModel

class PromptRecord(BaseModel):
    index: int                  # 1-10
    prompt: str                 # full image prompt text
    title: str                  # Adobe Stock title (becomes filename stem)
    keywords: list[str]         # exactly 50 keywords
    category: str               # Adobe Stock category
    completed: bool = False     # set True after image is downloaded in Phase 3

class PipelineState(BaseModel):
    topic: str
    niche: str
    output_dir: str
    prompts: list[PromptRecord]

def write_state(state: PipelineState, output_dir: Path) -> Path:
    """Write state to JSON. Returns path written."""
    path = output_dir / "state.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
    return path

def read_state(output_dir: Path) -> PipelineState | None:
    """Return PipelineState if state.json exists and is valid, else None."""
    path = output_dir / "state.json"
    if not path.exists():
        return None
    try:
        return PipelineState.model_validate_json(path.read_text(encoding="utf-8"))
    except Exception:
        return None  # corrupted state — re-run Claude
```

### Pattern 7: CSV Generation

**What:** Generate the Adobe Stock metadata CSV from the `PipelineState`. Written to `output/{topic_slug}/metadata.csv`. Columns: `Filename`, `Title`, `Keywords`, `Category`, `Releases`.

```python
# backend/state.py (continued)
import csv

ADOBE_STOCK_FIELDNAMES = ["Filename", "Title", "Keywords", "Category", "Releases"]

def write_csv(state: PipelineState, output_dir: Path) -> Path:
    """
    Write Adobe Stock metadata CSV from pipeline state.
    Keywords field: exactly 50 keywords joined with ', '.
    Filename field: sanitized title + '.jpg'.
    """
    path = output_dir / "metadata.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=ADOBE_STOCK_FIELDNAMES)
        writer.writeheader()
        for record in state.prompts:
            writer.writerow({
                "Filename": f"{sanitize_filename(record.title)}.jpg",
                "Title": record.title,
                "Keywords": ", ".join(record.keywords),
                "Category": record.category,
                "Releases": "",  # always empty per requirements
            })
    return path

def sanitize_filename(name: str) -> str:
    """Remove characters invalid on Windows."""
    # Invalid Windows chars: \ / : * ? " < > |
    invalid = r'\/:*?"<>|'
    return "".join(c for c in name if c not in invalid).strip()
```

**Note:** `sanitize_filename` is implemented here for Phase 2 (state file writing). Phase 3 (FILE-03) will reuse the same function for final file renaming.

### Anti-Patterns to Avoid

- **Hard-coding selectors inline:** When Claude.ai updates its UI (which it does regularly), every call site breaks. Always use `selectors.py` constants.
- **Reading response text immediately after pressing Enter:** Claude's streaming response takes 5-30 seconds. Reading immediately returns empty or partial text. Always `wait_for_streaming_complete` first.
- **Using `asyncio.sleep(N)` to wait for streaming:** Hard sleeps either expire too early (partial read) or waste time (slow Claude). Use event-driven detection.
- **Using `locator.type()` instead of `locator.fill()` for the ProseMirror input:** `type()` fires key events character-by-character; for long prompts this is extremely slow. `fill()` sets the value directly and fires a single input event — much faster.
- **Calling Claude twice when state file exists:** The idempotency guard (`read_state` + `len(state.prompts) == 10`) must be checked at the top of the research service function before any Playwright calls.
- **Not validating keyword count at write time:** If Claude returns fewer or more than 50 keywords, the `PromptRecord` model should enforce this. Use a Pydantic `@field_validator` to truncate or pad, or raise an error that triggers a retry.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| CSV writing | Custom string concatenation with commas | `csv.DictWriter` | Handles quoting special chars, commas in values, line endings correctly on all platforms |
| JSON serialization | Custom dict-to-string logic | `pydantic.BaseModel.model_dump_json()` | Validates field types before serializing; round-trips cleanly with `model_validate_json()` |
| Filename sanitization | Complex regex with character classes | Simple comprehension against known invalid chars | Only 8 invalid Windows chars; a comprehension is readable and maintainable |
| Streaming detection | Time-based polling with `asyncio.sleep` | Playwright `locator.wait_for(state='hidden')` + `page.wait_for_function` | Event-driven; fails fast on unexpected conditions; respects configured timeouts |
| Prompt count validation | Post-hoc check after pipeline proceeds | `ValueError` raised immediately in `parse_prompts` | Fail early — do not write a state file with 9 prompts and silently continue |

---

## Common Pitfalls

### Pitfall 1: Claude.ai Selectors Change Without Notice

**What goes wrong:** Claude.ai is a React SPA. Class names are often hashed or generated at build time. A selector that worked last week may return zero results after a UI deploy.

**Why it happens:** Anthropic deploys frontend updates regularly; they make no commitments to selector stability for third-party automation.

**How to avoid:** Centralise all selectors in `selectors.py`. Prefer attribute-based selectors over class selectors: `div[contenteditable="true"]` is more stable than `div.class-9a2f1`. Add a fallback selector list per element, tried in order. On `RuntimeError` from a missing selector, the error message should name the selector constant so it is immediately findable.

**Warning signs:** `TimeoutError` on `wait_for(state='visible', timeout=10000)` for the input element. Check live DOM.

### Pitfall 2: Partial Prompt Extraction

**What goes wrong:** `parse_prompts` returns 8 or 9 items. State file is written with incomplete data. Image generation produces fewer images. Pipeline reports "success" with incorrect output.

**Why it happens:** Claude occasionally formats output differently — uses subheadings, adds commentary between items, or includes an intro paragraph that confuses the regex.

**How to avoid:** The `parse_prompts` function MUST raise `ValueError` if count != 10. The caller retries (re-submits the prompt-generation request) up to N times before giving up. Never write a state file with a partial prompt list.

**Warning signs:** `len(state.prompts) < 10` after Claude call. Check raw response text for unexpected formatting.

### Pitfall 3: Reading Response Before Streaming Completes

**What goes wrong:** `extract_last_response()` returns truncated text — the first 200 words of a 600-word response. `parse_prompts` finds only 3 items. Pipeline retries unnecessarily.

**Why it happens:** Signal 1 (stop button hidden) fires too early — the button can disappear briefly mid-stream on some Claude.ai versions. Signal 2 (text stability) is the true guard.

**How to avoid:** Always use both signals. The stop button signal is a fast early indicator; the stability poll is the authoritative completion signal. Do not remove Signal 2 as an optimisation.

**Warning signs:** Extracted prompt count consistently low (3-6) despite Claude outputting all 10. Add logging of raw response length before and 1 second after extraction to diagnose.

### Pitfall 4: `contenteditable` Input Retains Previous Text

**What goes wrong:** `locator.fill()` on the ProseMirror input appends to existing text instead of replacing it, because the browser element still has content from a previous interaction.

**Why it happens:** `fill()` on `contenteditable` elements clears and replaces in standard Playwright behaviour, but some React-managed inputs intercept the event and revert. Testing required.

**How to avoid:** Before `fill()`, call `locator.clear()` or use `Ctrl+A` + `Delete` as a belt-and-suspenders clear. Verify the input is empty before typing.

**Warning signs:** Submitted prompt begins with leftover text from previous run.

### Pitfall 5: State File Written Before Validation

**What goes wrong:** State file is written with malformed prompts (wrong keyword count, empty title). Phase 3 reads the state and fails on the first iteration. Re-run reads the same invalid state and fails again without calling Claude.

**Why it happens:** `write_state` is called before validating all 10 `PromptRecord` entries pass field constraints.

**How to avoid:** Validate all 10 records via Pydantic `PipelineState` model BEFORE calling `write_state`. If any record is invalid, raise before writing. Only a fully validated `PipelineState` reaches the file system.

**Warning signs:** Re-run exits immediately with "resuming from state" but then fails on the first image prompt.

### Pitfall 6: ProseMirror Fill Requires Explicit Focus

**What goes wrong:** `locator.fill()` completes without error but the input field remains empty. Message is never sent.

**Why it happens:** ProseMirror sometimes ignores programmatic `fill()` calls when the element lacks focus. The editor must be focused before setting its value.

**How to avoid:** Call `locator.click()` on the input element first to give it explicit browser focus, then `locator.fill()`. This is a confirmed workaround for ProseMirror-based editors.

**Warning signs:** `locator.fill()` succeeds (no timeout) but `locator.inner_text()` returns empty string. The send button remains disabled.

---

## Code Examples

Verified patterns from official sources:

### Playwright locator.wait_for (state options)

```python
# Source: https://playwright.dev/python/docs/api/class-locator#locator-wait-for
# state options: "visible", "hidden", "attached", "detached"
await page.locator(selector).wait_for(state="hidden", timeout=120_000)
await page.locator(selector).wait_for(state="visible", timeout=10_000)
```

### Playwright page.wait_for_function (JavaScript polling)

```python
# Source: https://playwright.dev/python/docs/api/class-page
# Polls expression until it returns truthy. polling=interval in ms.
await page.wait_for_function(
    "() => document.querySelector('.response')?.innerText.length > 100",
    timeout=120_000,
    polling=500,
)
```

### Playwright locator.fill on contenteditable

```python
# Source: https://playwright.dev/python/docs/api/class-locator#locator-fill
# fill() works on input, textarea, and [contenteditable] elements
await page.locator('div[contenteditable="true"]').click()   # focus first
await page.locator('div[contenteditable="true"]').fill("message text")
```

### Playwright locator.all_inner_texts

```python
# Source: https://playwright.dev/python/docs/api/class-locator
# Returns list of innerText for ALL matching elements
texts = await page.locator('[data-testid="message-content"]').all_inner_texts()
last_response = texts[-1]  # most recent response
```

### Python csv.DictWriter (stdlib)

```python
# Source: https://docs.python.org/3/library/csv.html
import csv
fieldnames = ["Filename", "Title", "Keywords", "Category", "Releases"]
with open("metadata.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerow({
        "Filename": "my-image.jpg",
        "Title": "Professional Office Meeting",
        "Keywords": "business, office, meeting, ...",  # comma-joined
        "Category": "Business",
        "Releases": "",
    })
```

### Pydantic model_dump_json / model_validate_json roundtrip

```python
# Source: https://docs.pydantic.dev/latest/concepts/serialization/
# Write
path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
# Read
state = PipelineState.model_validate_json(path.read_text(encoding="utf-8"))
```

### Selector Discovery Script (run against live Chrome before implementing)

```python
# scripts/discover_selectors.py
# Run once against live Chrome session to discover actual DOM selectors
# Usage: python scripts/discover_selectors.py
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp("http://localhost:9222")
        context = browser.contexts[0]
        claude_page = next(p for p in context.pages if "claude.ai" in p.url)

        print("=== Input elements (contenteditable) ===")
        inputs = await claude_page.evaluate("""
            () => [...document.querySelectorAll('[contenteditable="true"]')]
              .map(el => ({
                tag: el.tagName,
                id: el.id,
                classes: el.className,
                testid: el.dataset?.testid,
                placeholder: el.getAttribute('placeholder'),
                ariaLabel: el.getAttribute('aria-label'),
              }))
        """)
        for el in inputs:
            print(el)

        print("\\n=== Button elements ===")
        buttons = await claude_page.evaluate("""
            () => [...document.querySelectorAll('button')]
              .map(b => ({
                text: b.innerText.slice(0, 40),
                ariaLabel: b.getAttribute('aria-label'),
                testid: b.dataset?.testid,
                type: b.type,
              }))
        """)
        for b in buttons:
            print(b)

        print("\\n=== Response content elements ===")
        responses = await claude_page.evaluate("""
            () => [...document.querySelectorAll('[class*="message"], [class*="response"], [data-testid*="message"]')]
              .slice(0, 5)
              .map(el => ({
                tag: el.tagName,
                classes: el.className.slice(0, 80),
                testid: el.dataset?.testid,
                textPreview: el.innerText.slice(0, 60),
              }))
        """)
        for r in responses:
            print(r)

asyncio.run(main())
```

**This script is MANDATORY to run before implementing `claude_chat.py`.** Its output fills in the placeholder values in `selectors.py`.

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `asyncio.sleep(30)` to wait for LLM response | Event-driven: stop-button hidden + text stability polling | Playwright `locator.wait_for` availability | Eliminates arbitrary sleep; faster for short responses, safe for slow responses |
| `element.type()` character-by-character | `locator.fill()` direct value set | Playwright best practice | Orders of magnitude faster for long prompts |
| Class-based CSS selectors | Attribute-based selectors (`[contenteditable]`, `[data-testid]`, `[aria-label]`) | React app evolution | Survives UI redeployments that hash class names |
| `pickle` for state persistence | `json` + Pydantic models | Security/portability standard | JSON is human-readable, diff-able, cross-platform, no deserialization attack surface |

**Deprecated/outdated:**
- `selenium` for this use case: No `connect_over_cdp` equivalent; cannot reuse existing Chrome session with logged-in accounts. Do not use.
- `page.waitForTimeout()` / `asyncio.sleep()` for streaming completion: Brittle and wastes time. Use event-driven detection.

---

## Open Questions

1. **What are the actual Claude.ai DOM selectors?**
   - What we know: Input is `contenteditable` ProseMirror, likely `div[contenteditable="true"].ProseMirror`. Stop button likely has `aria-label="Stop"`. Response container has `data-testid` containing "message".
   - What's unclear: Exact values as of today. Claude.ai deploys without warning. Any of these placeholders could be wrong.
   - Recommendation: Wave 0 of Phase 2 MUST include running `scripts/discover_selectors.py` against live Chrome before writing any `claude_chat.py` implementation. Record confirmed selectors in `selectors.py` with the discovery date.

2. **Does `locator.fill()` work reliably on Claude's ProseMirror editor?**
   - What we know: ProseMirror intercepts browser events; some versions require explicit focus first. `locator.click()` before `locator.fill()` is the documented workaround.
   - What's unclear: Whether the current Claude.ai ProseMirror version requires `click()` first or accepts `fill()` directly.
   - Recommendation: Test `fill()` directly; fall back to `click()` then `fill()` if empty. Document the pattern that works in `selectors.py` as a comment.

3. **Does the stop button selector survive a conversation with two turns?**
   - What we know: Two separate Claude calls are needed (research query + prompt-generation request). The stop button appears and disappears for each.
   - What's unclear: Whether the stop button selector is consistent across turns, or whether the DOM is rebuilt between turns changing element positions.
   - Recommendation: Validate `wait_for_streaming_complete` on both turns independently during integration testing. Add a `turn_index` parameter for logging.

4. **Should keywords (50 per prompt) be generated by Claude, or derived separately?**
   - What we know: RSCH-04 requires exactly 50 keywords per row. Claude can generate these if instructed.
   - What's unclear: Whether to ask Claude for keywords as part of the prompt-generation request (one call) or as a third conversation turn (more reliable count control).
   - Recommendation: Include keyword generation in the prompt-generation request to keep it to two Claude calls. The prompt template instructs "list exactly 50 comma-separated keywords." If count != 50, add or trim at the service layer (log a warning, not an error).

---

## Validation Architecture

`nyquist_validation` is `true` in `.planning/config.json` — this section is required.

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x + pytest-asyncio 0.23+ (already installed from Phase 1) |
| Config file | `pytest.ini` (already exists from Phase 1) |
| Quick run command | `pytest tests/ -x -q` |
| Full suite command | `pytest tests/ -v` |

### Phase Requirements -> Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| RSCH-01 | `wait_for_streaming_complete` calls `locator.wait_for(state='hidden')` then `page.wait_for_function` | unit (mock) | `pytest tests/test_claude_chat.py::test_wait_for_streaming_complete -x` | Wave 0 |
| RSCH-01 | `submit_and_wait` raises `TimeoutError` if streaming never completes within timeout | unit (mock) | `pytest tests/test_claude_chat.py::test_submit_timeout -x` | Wave 0 |
| RSCH-02 | `parse_prompts` returns list of 10 strings from correctly-formatted output | unit | `pytest tests/test_research.py::test_parse_prompts_ten_items -x` | Wave 0 |
| RSCH-02 | `parse_prompts` raises `ValueError` if fewer than 10 prompts found | unit | `pytest tests/test_research.py::test_parse_prompts_wrong_count -x` | Wave 0 |
| RSCH-03 | Each extracted prompt string contains required fields (camera, lens, etc.) | unit (regex check on fixture) | `pytest tests/test_research.py::test_prompt_fields_present -x` | Wave 0 |
| RSCH-04 | `write_csv` produces file with correct headers and 10 rows | unit | `pytest tests/test_state.py::test_write_csv_headers -x` | Wave 0 |
| RSCH-04 | Each CSV row Keywords field contains exactly 50 comma-separated terms | unit | `pytest tests/test_state.py::test_csv_keyword_count -x` | Wave 0 |
| RSCH-05 | `write_state` + `read_state` roundtrip preserves all 10 `PromptRecord` fields | unit | `pytest tests/test_state.py::test_state_roundtrip -x` | Wave 0 |
| RSCH-05 | `read_state` returns `None` when state file does not exist | unit | `pytest tests/test_state.py::test_read_state_missing -x` | Wave 0 |
| RSCH-05 | `read_state` returns `None` when state file is corrupted JSON | unit | `pytest tests/test_state.py::test_read_state_corrupted -x` | Wave 0 |

**Note on RSCH-01 tests:** `claude_chat.py` tests mock the Playwright `Page` object using `AsyncMock`. The `locator()` method returns a mock with `.wait_for` and `.all_inner_texts` as `AsyncMock`. `page.wait_for_function` is also an `AsyncMock`. No live Chrome required for these tests.

### Sampling Rate

- **Per task commit:** `pytest tests/ -x -q`
- **Per wave merge:** `pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/test_claude_chat.py` — covers RSCH-01 (streaming wait, timeout, submit with mocked Playwright)
- [ ] `tests/test_research.py` — covers RSCH-02, RSCH-03 (prompt parsing, field presence)
- [ ] `tests/test_state.py` — covers RSCH-04, RSCH-05 (CSV write, JSON roundtrip, missing/corrupted state)
- [ ] `scripts/discover_selectors.py` — selector discovery utility (run manually against live Chrome; not a test file)
- [ ] `backend/automation/selectors.py` — placeholder values; filled in after running discovery script
- [ ] `backend/automation/claude_chat.py` — new module
- [ ] `backend/services/research.py` — new module
- [ ] `backend/state.py` — new module

---

## Sources

### Primary (HIGH confidence)

- [playwright.dev/python — Locator API](https://playwright.dev/python/docs/api/class-locator) — `fill()`, `wait_for()`, `all_inner_texts()`, `inner_text()`, `click()`, `press()`
- [playwright.dev/python — Page API](https://playwright.dev/python/docs/api/class-page) — `wait_for_function()`, `evaluate()`, `locator()`
- [docs.python.org — csv module](https://docs.python.org/3/library/csv.html) — `DictWriter`, `writeheader()`, `writerow()`, `newline=''` pattern
- [docs.pydantic.dev — Serialization](https://docs.pydantic.dev/latest/concepts/serialization/) — `model_dump_json()`, `model_validate_json()`

### Secondary (MEDIUM confidence)

- Chrome extension developer blog (dev.to): Claude's input is a `contenteditable` ProseMirror div; attribute-based selectors more stable than class selectors — confirmed by developer who built Chrome extension for Claude in 2025
- BrowserStack guide on Playwright wait types: `locator.wait_for(state='hidden')` pattern for element disappearance detection
- Playwright GitHub issues (maintainer responses): `locator.wait_for` with `state='hidden'` is the idiomatic way to detect element disappearance; `waitForFunction` with `polling` for custom JS conditions

### Tertiary (LOW confidence — flag for validation)

- Specific Claude.ai selector values (`ProseMirror`, `aria-label="Stop"`, `data-testid="message-content"`): these are community observations from 2024-2025 that match the general pattern but are NOT verified against the current live UI. Run `discover_selectors.py` to confirm.
- `locator.fill()` on ProseMirror without prior `click()`: behaviour is consistent in standard Playwright but ProseMirror is known to sometimes require explicit focus. Test required.

---

## Metadata

**Confidence breakdown:**
- Standard stack (Playwright, re, csv, json, pydantic): HIGH — all stdlib or already installed; APIs verified via official docs
- Architecture patterns (selector module, two-signal wait, state file): HIGH — patterns derived from official Playwright docs
- Claude.ai DOM selectors: LOW — must be discovered live; placeholder values provided as hypotheses only
- CSV/JSON implementation patterns: HIGH — stdlib docs verified directly
- Pitfalls: MEDIUM — five pitfalls from documented Playwright behaviour and community reports; Claude.ai-specific pitfalls are reasoning from first principles given unknown live DOM

**Research date:** 2026-03-25
**Valid until:** 2026-04-25 (stable stack); Claude.ai selectors section may be immediately outdated — always run `discover_selectors.py` before implementation
