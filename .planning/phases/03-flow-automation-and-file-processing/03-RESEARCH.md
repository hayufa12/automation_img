# Phase 3: Flow Automation and File Processing - Research

**Researched:** 2026-03-27
**Domain:** Playwright hover/download mechanics, Pillow PNG-to-JPG conversion, idempotent file pipeline
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Flow UI Interaction**
- Flow uses a chat-style input (same pattern as Claude.ai) — submit prompt as a message
- Submit all 10 prompts sequentially in one conversation — no need to start a new chat per image
- Model selection (Nano Banana Pro/2) is pre-set by the user before running the script — script does NOT need to select the model
- Generation complete signal: wait for a new `<img>` element to appear in the chat after submitting the prompt (no fixed sleep)
- 2k download: hover the generated image → 3-dot menu appears → click "Download" option (downloads 2k version)
- Flow tab is found by URL fragment (same `find_tab_by_url` pattern as Claude tab)

**Failure Handling**
- If generation times out or no download appears: retry once, then skip and log a warning
- Skipped images are NOT marked `completed` in state.json — a re-run will pick them up automatically (idempotency handles gap-filling)
- On completion (even with skipped images): exit with success (exit 0) and log a summary of which images were skipped
- No hard abort on single-image failure — pipeline continues to remaining prompts

**Idempotency**
- Before submitting a prompt, check `PromptRecord.completed` — if True, skip that prompt entirely (already downloaded)
- After each successful download + rename + convert: set `completed = True` and call `write_state` — state is updated per-image so a crash mid-run loses only the in-flight image
- `read_state` at startup to detect existing progress

**File Processing Sequence**
- Download PNG from Flow → save to temp location in output_dir
- Convert PNG → JPG (Pillow, RGBA→RGB, quality=95, subsampling=0)
- Rename JPG to `{sanitize_filename(title)}.jpg`
- Write final JPG to `./output/{topic_slug}/{sanitize_filename(title)}.jpg`
- Delete the original PNG after successful conversion

**Metadata CSV**
- `write_csv` is already implemented in `backend/state.py` — call it once after all images complete (or after each image for partial output)
- CSV written to `./output/{topic_slug}/metadata.csv` alongside the images

### Claude's Discretion
- Exact selector values for Flow chat input, image element, and 3-dot menu — to be discovered via a selector discovery script (same pattern as `scripts/discover_selectors.py`)
- Whether to use a separate `flow_selectors.py` module or inline constants
- Hover mechanics for triggering the 3-dot menu (mouse move + wait vs locator hover)
- Exact timeout values for generation wait (reasonable starting point: 120s per image)

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope.
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| IMGN-01 | System submits each prompt to the open Flow by Google tab with the Nano Banana Pro (or Nano Banana 2) model selected | `submit_message` pattern from `claude_chat.py` maps directly; model pre-set by user — no selection logic needed |
| IMGN-02 | System waits for image generation to complete using `wait_for_selector` on the download button (no fixed sleep) | Playwright `page.wait_for_selector` / `locator.wait_for(state="visible")` is the correct mechanism; see Architecture Patterns |
| IMGN-03 | System downloads the 2k upscaled image for each prompt via CDP `Page.setDownloadBehavior` | `setup_download_routing` already handles this via `page.on("download")` + `save_as`; hover + 3-dot menu click triggers the browser download event |
| IMGN-04 | System emits a progress event every ~15 seconds during generation so the dashboard does not appear frozen | `asyncio` periodic task pattern: fire-and-forget background task that calls SSE emitter every 15s while waiting; cancelled after wait completes |
| IMGN-05 | On re-run after partial failure, system detects already-completed prompts in the state file and skips them | `PromptRecord.completed` field already exists; `read_state` at startup + `if record.completed: continue` loop guard |
| FILE-01 | System renames each downloaded image using the Adobe Stock standard title from the metadata CSV | `sanitize_filename(record.title) + ".jpg"` — `sanitize_filename` already implemented in `state.py` |
| FILE-02 | System converts each image from PNG to JPG with RGBA→RGB conversion (Pillow, quality=95, subsampling=0) | Pillow 12.0.0 installed and verified: `Image.open(png).convert("RGB").save(jpg, format="JPEG", quality=95, subsampling=0)` |
| FILE-03 | System sanitizes filenames to remove characters invalid on Windows before writing any files | `sanitize_filename` already strips `\/:*?"<>|` — no new implementation needed |
| FILE-04 | System organizes all output into `./output/{topic_slug}/` subfolders, one folder per pipeline run | `output_dir` from `PipelineState.output_dir` already carries this path; `output_dir.mkdir(parents=True, exist_ok=True)` pattern established |
| FILE-05 | System writes the metadata CSV to the same output subfolder as the images | `write_csv(state, output_dir)` already writes to `output_dir / "metadata.csv"` |
</phase_requirements>

---

## Summary

Phase 3 is primarily an integration and wiring phase, not a greenfield build. The core machinery — download routing, state persistence, filename sanitization, CSV writing, and the submit/wait/extract interaction pattern — already exists and is tested. The new work is threefold: (1) replicate the Claude automation pattern for Flow's DOM (flow_chat.py + flow_selectors.py), (2) implement the PNG-to-JPG conversion step using Pillow (already installed at v12.0.0), and (3) wire everything into an idempotent `run_flow` orchestrator that updates `PromptRecord.completed` after each successful image.

The biggest unknown remains the Flow DOM selectors — they must be discovered against the live UI before writing automation code, using the same `discover_selectors.py` pattern already established in Phase 2. The hover-to-reveal 3-dot menu is the key UI mechanic to nail down: Playwright's `locator.hover()` is the right tool, but the exact timing and selector for the menu overlay are unknown until discovery runs.

The IMGN-04 progress-event requirement (emit every ~15s during generation) is the one genuinely new pattern — an `asyncio` background task that fires while the main coroutine awaits image generation.

**Primary recommendation:** Start with a `scripts/discover_flow_selectors.py` script (Wave 0), then implement `flow_selectors.py` + `flow_chat.py` + `backend/services/flow.py` in sequence, following the established module pattern exactly.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Pillow | 12.0.0 (installed) | PNG→JPG conversion, RGBA→RGB | Already installed; de-facto Python imaging library; handles all edge cases of RGBA flattening |
| playwright | >=1.49.0 (installed) | Browser automation — hover, click, wait_for_selector | Already the project's automation layer; locator hover API is built-in |
| asyncio (stdlib) | Python 3.11+ | Background progress emitter during generation wait | No new dependency; `asyncio.create_task` + `asyncio.sleep` pattern |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pathlib.Path (stdlib) | — | Temp file management, path construction | Use throughout for cross-platform paths |
| logging (stdlib) | — | Per-image skip/success/failure logging | Use same `logger = logging.getLogger(__name__)` pattern |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Pillow `convert("RGB")` | Keep RGBA, save as PNG | PNG files are 3-5x larger than JPEG; Adobe Stock requires JPEG |
| `page.on("download")` routing | CDP `Page.setDownloadBehavior` directly | `page.on("download")` is higher-level Playwright API, already abstracted in `setup_download_routing` — no reason to change |
| `locator.hover()` | `page.mouse.move(x, y)` | `locator.hover()` is selector-based, more resilient than coordinate-based mouse move |

**Installation:** No new packages required. Pillow is already installed. Add `Pillow>=10.0.0` to `backend/requirements.txt` to make the dependency explicit.

---

## Architecture Patterns

### Recommended Project Structure (new files only)

```
backend/
├── automation/
│   ├── flow_chat.py         # submit_prompt, wait_for_image, trigger_download
│   └── flow_selectors.py    # FLOW_* selector constants
├── services/
│   └── flow.py              # run_flow(page, state, output_dir) orchestrator
scripts/
└── discover_flow_selectors.py   # one-time selector discovery script
tests/
└── test_flow_chat.py        # unit tests with AsyncMock (mirrors test_claude_chat.py)
└── test_flow_service.py     # unit tests for run_flow orchestration logic
```

### Pattern 1: Flow Chat Module (mirrors claude_chat.py)

**What:** Three async functions on a `Page` object — submit, wait, download
**When to use:** The single interaction point for all Flow DOM operations

```python
# backend/automation/flow_chat.py
from playwright.async_api import Page
from backend.automation.flow_selectors import (
    FLOW_INPUT_SELECTOR,
    FLOW_IMAGE_SELECTOR,
    FLOW_DOTS_MENU_SELECTOR,
    FLOW_DOWNLOAD_OPTION_SELECTOR,
)

async def submit_prompt(page: Page, prompt: str) -> None:
    """Type prompt into Flow chat input and press Enter."""
    input_el = page.locator(FLOW_INPUT_SELECTOR)
    await input_el.wait_for(state="visible", timeout=10_000)
    await input_el.click()
    await input_el.fill(prompt)
    await input_el.press("Enter")

async def wait_for_new_image(page: Page, image_count_before: int, timeout_ms: int = 120_000) -> None:
    """Wait until at least image_count_before+1 img elements exist in the chat."""
    await page.wait_for_function(
        "(count) => document.querySelectorAll('" + FLOW_IMAGE_SELECTOR + "').length > count",
        arg=image_count_before,
        timeout=timeout_ms,
        polling=1000,
    )

async def trigger_download(page: Page, image_count_before: int) -> None:
    """Hover the newest image to reveal 3-dot menu, then click Download."""
    # Get the newest image (last in DOM after generation)
    images = page.locator(FLOW_IMAGE_SELECTOR)
    newest = images.last
    await newest.hover()
    # Wait for 3-dot menu to appear
    dots_menu = page.locator(FLOW_DOTS_MENU_SELECTOR)
    await dots_menu.wait_for(state="visible", timeout=5_000)
    await dots_menu.click()
    # Click Download option in the menu
    download_option = page.locator(FLOW_DOWNLOAD_OPTION_SELECTOR)
    await download_option.wait_for(state="visible", timeout=5_000)
    await download_option.click()
```

### Pattern 2: Image Count Tracking (key to wait_for_new_image correctness)

**What:** Capture current `<img>` count before submitting each prompt; wait until count increases
**When to use:** Every prompt submission loop iteration

```python
# Before submitting prompt N:
image_count_before = await page.locator(FLOW_IMAGE_SELECTOR).count()
await submit_prompt(page, record.prompt)
await wait_for_new_image(page, image_count_before, timeout_ms=120_000)
```

This is more reliable than a fixed selector for "the newest image" because it does not depend on Flow adding a unique attribute to each generation result.

### Pattern 3: Download with Routing and File Tracking

**What:** `setup_download_routing` accumulates paths in a list. Capture list length before triggering download, wait for it to grow by 1.
**When to use:** Pairing `trigger_download` with knowing which file was just downloaded

```python
# setup_download_routing returns a list that grows as files arrive
downloaded_paths: list[Path] = await setup_download_routing(page, output_dir)

# Per-image download sequence:
count_before = len(downloaded_paths)
await trigger_download(page, image_count_before)

# Wait for the download to land (Playwright fires the event, handler appends to list)
deadline = asyncio.get_event_loop().time() + 30
while len(downloaded_paths) <= count_before:
    if asyncio.get_event_loop().time() > deadline:
        raise TimeoutError("Download did not complete within 30 seconds")
    await asyncio.sleep(0.5)

png_path = downloaded_paths[-1]
```

### Pattern 4: PNG→JPG Conversion (Pillow)

**What:** Open PNG, convert RGBA→RGB to drop alpha channel, save as JPEG
**When to use:** Immediately after download path is confirmed

```python
# Source: Pillow 12.0.0 official API — verified locally
from PIL import Image
from pathlib import Path

def convert_png_to_jpg(png_path: Path, jpg_path: Path) -> None:
    """Convert PNG (potentially RGBA) to JPG at quality=95, subsampling=0."""
    with Image.open(png_path) as img:
        rgb = img.convert("RGB")   # safe for RGBA, RGB, and L modes
        rgb.save(str(jpg_path), format="JPEG", quality=95, subsampling=0)
    png_path.unlink()  # delete original PNG after successful conversion
```

Verified: `Image.convert("RGB")` on an RGBA image composites the alpha channel over a black background. For stock photography this is acceptable (generated images rarely have non-opaque regions).

### Pattern 5: Per-Image Idempotency + State Write

**What:** Check `completed` before submitting; set `completed = True` and call `write_state` immediately after successful file write
**When to use:** Every iteration of the 10-prompt loop

```python
for record in state.prompts:
    if record.completed:
        logger.info("Prompt %d already completed — skipping.", record.index)
        continue

    # ... submit, wait, download, convert, rename ...

    record.completed = True
    write_state(state, output_dir)
    logger.info("Prompt %d complete — state persisted.", record.index)
```

### Pattern 6: Progress Event (IMGN-04) — asyncio background task

**What:** Periodic emitter fires every 15s while waiting for generation
**When to use:** Wrap each `wait_for_new_image` call with a background task

```python
import asyncio

async def _emit_progress_periodically(emit_fn, prompt_index: int, interval: float = 15.0):
    """Background task: call emit_fn every interval seconds."""
    count = 0
    while True:
        await asyncio.sleep(interval)
        count += 1
        emit_fn(f"Generating image {prompt_index}/10... ({count * interval:.0f}s elapsed)")

# Usage:
task = asyncio.create_task(_emit_progress_periodically(emit_fn, record.index))
try:
    await wait_for_new_image(page, image_count_before, timeout_ms=120_000)
finally:
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
```

Note: Phase 3 does not wire to the dashboard SSE — that is Phase 4/5. For Phase 3, `emit_fn` can be a simple `logger.info` stub so the signature is forward-compatible.

### Pattern 7: Retry-Once + Skip Failure Handling

**What:** Wrap each image attempt in a try/except; on first failure, retry once; on second failure, log warning and continue
**When to use:** Outer loop in `run_flow`

```python
for record in state.prompts:
    if record.completed:
        continue
    for attempt in range(2):  # attempt 0 = first try, attempt 1 = retry
        try:
            await _process_single_image(page, record, state, output_dir, downloaded_paths)
            break  # success
        except Exception as exc:
            if attempt == 0:
                logger.warning("Prompt %d failed (attempt 1): %s — retrying.", record.index, exc)
            else:
                logger.warning("Prompt %d failed (attempt 2): %s — skipping.", record.index, exc)
                skipped.append(record.index)
```

### Anti-Patterns to Avoid

- **Fixed sleep for generation wait:** Never `await asyncio.sleep(30)` and assume generation is done. Always use `wait_for_function` on image count or `wait_for_selector` on a generation-complete indicator.
- **Coordinate-based mouse move for hover:** `page.mouse.move(x, y)` breaks when the layout shifts. Use `locator.hover()` which resolves coordinates from the element's current bounding box.
- **Writing final JPG before deleting PNG in the same call:** If the rename fails after deletion, the image is lost. The safe sequence is: write JPG first → verify it exists → then delete PNG.
- **Calling `setup_download_routing` after triggering a download:** The `page.on("download")` listener must be registered before the click that starts the download. Call `setup_download_routing` once at the start of `run_flow`, before any prompts are submitted.
- **Hardcoding Flow's URL as `flow.google.com`:** The actual URL may differ (e.g., `labs.google.com/flow`). Use the URL fragment `"flow"` or `"labs.google"` and confirm against the live tab URL during discovery.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| PNG→JPG conversion | Custom byte-manipulation or subprocess `ffmpeg` call | `Pillow Image.convert("RGB").save(quality=95, subsampling=0)` | Handles all color modes (L, LA, RGB, RGBA, P) correctly; subsampling=0 needed for Adobe Stock quality |
| Windows filename sanitization | Custom regex | `sanitize_filename` already in `state.py` | Already tested; strips exactly the 8 Windows-invalid characters |
| Download file routing | CDP `Page.setDownloadBehavior` directly | `setup_download_routing(page, output_dir)` in `chrome.py` | Already implemented and tested; wraps Playwright's download event properly |
| Finding Flow tab | Iterating `context.pages` manually | `find_tab_by_url(context, "flow")` in `chrome.py` | Already implemented |
| State persistence | Direct JSON writes | `write_state` / `read_state` in `state.py` | Pydantic validation on both read and write prevents schema drift |
| CSV writing | Manual csv module calls | `write_csv(state, output_dir)` in `state.py` | Already handles Adobe Stock field names and format |

**Key insight:** Phase 3 is primarily wiring — almost every "hard" problem is already solved in Phase 1/2 infrastructure. The only genuinely new code is `flow_chat.py`, `flow_selectors.py`, `backend/services/flow.py`, and the Pillow conversion helper.

---

## Common Pitfalls

### Pitfall 1: Stale Image Count After Retry

**What goes wrong:** On a retry, `image_count_before` is the count from before the first attempt. If the first attempt partially rendered an image before timing out, the count may already be `image_count_before + 1`, so `wait_for_new_image` returns immediately and picks up the partial/wrong image.

**Why it happens:** `wait_for_function` checks DOM state at call time — if a previous failed attempt added an `<img>` element, the count is already higher.

**How to avoid:** Re-query the image count at the start of each attempt (inside the retry loop), not before the retry loop.

**Warning signs:** Downloaded images are fewer than 10 but `completed` count in state is correct — images are misaligned from prompts.

### Pitfall 2: Download Event Fires Before `save_as` Completes

**What goes wrong:** `downloaded_paths` list is appended in the `handle_download` coroutine which awaits `download.save_as`. If the main loop checks `len(downloaded_paths)` before the async handler finishes writing, the path appears but the file is still being written.

**Why it happens:** Playwright's download event fires when the browser starts the download, not when `save_as` finishes. The `handle_download` coroutine is scheduled on the event loop but may not have completed by the time the main loop sees the list grow.

**How to avoid:** The `handle_download` in `chrome.py` already `await`s `download.save_as` before appending to the list — this is correct. Do not change this ordering. When polling the list length, also verify `png_path.stat().st_size > 0` before proceeding.

**Warning signs:** `FileNotFoundError` or zero-byte PNG files immediately after download detection.

### Pitfall 3: 3-Dot Menu Disappears Before Click

**What goes wrong:** Hover reveals the 3-dot menu, but the menu fades out before the click lands (race condition between hover event and click).

**Why it happens:** Flow's hover overlay likely has a CSS transition or a brief delay. If the locator resolution for the click takes longer than the overlay's visibility window, the click misses.

**How to avoid:** Use `locator.hover()` on the image first, wait for the dots menu `visible` state before clicking it. If still flaky, use `page.mouse.move` to the image center followed by a small `asyncio.sleep(0.3)` before clicking the menu.

**Warning signs:** `TimeoutError` on `FLOW_DOTS_MENU_SELECTOR.wait_for(state="visible")` or click lands on wrong element.

### Pitfall 4: Flow Chat Uses textarea vs contenteditable

**What goes wrong:** `locator.fill()` works on `<textarea>` and `<input>` but not on ProseMirror/contenteditable divs (same issue as Claude.ai Phase 2).

**Why it happens:** Flow may use the same ProseMirror-based input as Claude.ai. `fill()` on contenteditable sets the value but may not fire the events Flow listens for.

**How to avoid:** Same workaround as Claude.ai: `await input_el.click()` before `fill()` to focus the element. If `fill()` fails, fall back to `input_el.type(prompt)` which simulates key events.

**Warning signs:** Prompt text appears in the input but submit does not trigger generation, or input field remains blank after `fill()`.

### Pitfall 5: JPEG Subsampling Mode for Adobe Stock

**What goes wrong:** Adobe Stock contributors report rejection for low-quality chroma subsampling. The default `subsampling` in Pillow JPEG save is `2` (4:2:0), which visibly degrades color edges.

**Why it happens:** Pillow's `Image.save(..., format="JPEG")` default subsampling is lossy for color channels.

**How to avoid:** Always pass `subsampling=0` (4:4:4 — no chroma subsampling) alongside `quality=95`. This is locked in the CONTEXT.md decisions.

**Warning signs:** Images pass conversion but look slightly blurry at color edges; Adobe Stock automated quality check rejection.

---

## Code Examples

Verified patterns from official sources and existing project code:

### Pillow PNG→JPG Conversion (verified locally with Pillow 12.0.0)

```python
# Source: verified locally — Pillow 12.0.0 installed at E:\Code\Automation_Ugi
from PIL import Image
from pathlib import Path

def convert_png_to_jpg(png_path: Path, jpg_path: Path) -> None:
    with Image.open(png_path) as img:
        rgb = img.convert("RGB")
        rgb.save(str(jpg_path), format="JPEG", quality=95, subsampling=0)
    png_path.unlink()
```

### Image Count Wait Pattern (Playwright wait_for_function)

```python
# Source: Playwright async API — existing project uses identical pattern in claude_chat.py
async def wait_for_new_image(page: Page, count_before: int, timeout_ms: int = 120_000) -> None:
    await page.wait_for_function(
        f"(n) => document.querySelectorAll('{FLOW_IMAGE_SELECTOR}').length > n",
        arg=count_before,
        timeout=timeout_ms,
        polling=1_000,
    )
```

### Hover + Download Trigger Pattern

```python
# Source: Playwright locator.hover() official API
async def trigger_download(page: Page) -> None:
    newest_image = page.locator(FLOW_IMAGE_SELECTOR).last
    await newest_image.hover()
    dots_btn = page.locator(FLOW_DOTS_MENU_SELECTOR)
    await dots_btn.wait_for(state="visible", timeout=5_000)
    await dots_btn.click()
    download_option = page.locator(FLOW_DOWNLOAD_OPTION_SELECTOR)
    await download_option.wait_for(state="visible", timeout=3_000)
    await download_option.click()
```

### Idempotency Guard (from existing PromptRecord schema)

```python
# Source: backend/state.py PromptRecord.completed field — already designed for this
for record in state.prompts:
    if record.completed:
        logger.info("Prompt %d (%s) already done — skipping.", record.index, record.title)
        continue
    # ... process ...
    record.completed = True
    write_state(state, output_dir)
```

### run_flow Orchestrator Signature (mirrors run_research)

```python
# Source: backend/services/research.py pattern — established in Phase 2
async def run_flow(
    page: Page,
    state: PipelineState,
    output_dir: Path,
    emit_fn=None,   # optional; Phase 4/5 will pass SSE emitter
) -> PipelineState:
    ...
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `CDP Page.setDownloadBehavior` directly | `page.on("download")` + `save_as` | Phase 1 decision | Already resolved; `setup_download_routing` encapsulates this |
| Fixed `time.sleep` for generation wait | `wait_for_function` on DOM element count | Phase 2 establishes pattern | No guessing — waits exactly as long as needed |
| Pillow `save(quality=85)` default | `save(quality=95, subsampling=0)` | Project requirement | Required for Adobe Stock; both params must be explicit |

---

## Open Questions

1. **Flow's exact image selector and 3-dot menu selector**
   - What we know: The mechanism is hover → 3-dot menu → download click; `discover_selectors.py` pattern exists
   - What's unclear: Exact CSS selectors for the generated `<img>`, the hover overlay div, and the download `<button>` or `<a>` element
   - Recommendation: Wave 0 task — run `scripts/discover_flow_selectors.py` against live Flow tab before any automation code is written; block implementation tasks on selector confirmation

2. **Whether Flow's chat input is textarea or contenteditable**
   - What we know: Claude.ai uses ProseMirror contenteditable; Flow is a Google product and may use a different input widget
   - What's unclear: Whether `fill()` alone works or whether the click-then-fill workaround is required
   - Recommendation: Confirm via selector discovery script; implement the same click-then-fill pattern as Claude.ai defensively

3. **Download filename from Flow**
   - What we know: `download.suggested_filename` is the filename Flow sends in the HTTP Content-Disposition header; this is how `setup_download_routing` names the file
   - What's unclear: Whether Flow names downloads with a generic name (e.g., `download.png`) or a unique one; if generic, multiple concurrent downloads could collide (not a concern here — sequential processing)
   - Recommendation: Log `download.suggested_filename` in the first live test to confirm; the temp name doesn't matter since Phase 3 renames to `sanitize_filename(title).jpg` anyway

4. **IMGN-04 emit_fn interface for Phase 4/5 compatibility**
   - What we know: Phase 4 will add SSE streaming; `run_flow` needs an `emit_fn` parameter
   - What's unclear: Exact signature Phase 4 will require (callable? async? specific argument shape?)
   - Recommendation: Use `emit_fn: callable | None = None` with a `if emit_fn: emit_fn(msg)` guard in Phase 3; Phase 4 can replace the signature if needed without breaking Phase 3 tests

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x + pytest-asyncio 0.23.x |
| Config file | `pytest.ini` or `pyproject.toml` (check project root) |
| Quick run command | `python -m pytest tests/test_flow_chat.py tests/test_flow_service.py -x -q` |
| Full suite command | `python -m pytest tests/ -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| IMGN-01 | submit_prompt fills input and presses Enter | unit | `pytest tests/test_flow_chat.py::test_submit_prompt_fills_and_presses_enter -x` | Wave 0 |
| IMGN-02 | wait_for_new_image polls until count increases | unit | `pytest tests/test_flow_chat.py::test_wait_for_new_image_polls -x` | Wave 0 |
| IMGN-03 | trigger_download hovers image then clicks download option | unit | `pytest tests/test_flow_chat.py::test_trigger_download_hovers_and_clicks -x` | Wave 0 |
| IMGN-04 | progress background task fires emit_fn every 15s | unit | `pytest tests/test_flow_service.py::test_progress_task_fires_emit_fn -x` | Wave 0 |
| IMGN-05 | run_flow skips record with completed=True | unit | `pytest tests/test_flow_service.py::test_run_flow_skips_completed -x` | Wave 0 |
| FILE-01 | final JPG named from sanitize_filename(title)+".jpg" | unit | `pytest tests/test_flow_service.py::test_output_filename_uses_title -x` | Wave 0 |
| FILE-02 | PNG→JPG conversion produces valid JPEG at quality=95 | unit | `pytest tests/test_flow_service.py::test_png_to_jpg_conversion -x` | Wave 0 |
| FILE-03 | Windows-invalid chars stripped from filename | unit (existing) | `pytest tests/test_state.py::test_sanitize_filename_removes_invalid -x` | ✅ |
| FILE-04 | output written to output_dir path | unit | `pytest tests/test_flow_service.py::test_output_written_to_output_dir -x` | Wave 0 |
| FILE-05 | write_csv called and produces metadata.csv in output_dir | unit (existing) | `pytest tests/test_state.py::test_write_csv_headers -x` | ✅ (failing — pre-existing) |

### Sampling Rate

- **Per task commit:** `python -m pytest tests/test_flow_chat.py tests/test_flow_service.py -x -q`
- **Per wave merge:** `python -m pytest tests/ -q`
- **Phase gate:** Full suite passes (minus the 5 pre-existing failures) before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/test_flow_chat.py` — unit tests for submit_prompt, wait_for_new_image, trigger_download (mirrors test_claude_chat.py)
- [ ] `tests/test_flow_service.py` — unit tests for run_flow idempotency, retry logic, PNG→JPG conversion, emit_fn integration
- [ ] `scripts/discover_flow_selectors.py` — selector discovery script for Flow DOM (blocks all automation tasks)
- [ ] `backend/requirements.txt` — add `Pillow>=10.0.0` explicit dependency (currently installed but not declared)

---

## Sources

### Primary (HIGH confidence)

- Pillow 12.0.0 installed locally — `Image.convert("RGB").save(format="JPEG", quality=95, subsampling=0)` verified working via `python -c` test
- `backend/automation/chrome.py` — `setup_download_routing`, `find_tab_by_url` reviewed directly
- `backend/automation/claude_chat.py` — submit/wait/extract pattern reviewed directly; `flow_chat.py` mirrors this
- `backend/state.py` — `PromptRecord.completed`, `write_state`, `read_state`, `sanitize_filename`, `write_csv` reviewed directly
- `tests/test_claude_chat.py` — AsyncMock pattern for Playwright unit tests reviewed directly
- `.planning/phases/03-flow-automation-and-file-processing/03-CONTEXT.md` — all locked decisions

### Secondary (MEDIUM confidence)

- Playwright `locator.hover()` — standard Playwright API, widely documented; hover-to-reveal pattern is standard Playwright test practice

### Tertiary (LOW confidence)

- Flow DOM selectors (FLOW_INPUT_SELECTOR, FLOW_IMAGE_SELECTOR, FLOW_DOTS_MENU_SELECTOR, FLOW_DOWNLOAD_OPTION_SELECTOR) — completely unverified; must be discovered via live DOM inspection before implementation

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — Pillow installed and verified; Playwright already in use; no new dependencies
- Architecture patterns: HIGH — directly mirrors established Phase 2 patterns; Playwright APIs confirmed
- Pitfalls: MEDIUM — pitfalls 1/2/5 are verified from code inspection; pitfalls 3/4 are known Playwright patterns; Flow-specific hover behavior (pitfall 3) is LOW until selectors are discovered
- Flow selectors: LOW — entirely undiscovered; Wave 0 discovery script is a hard dependency

**Research date:** 2026-03-27
**Valid until:** 2026-04-27 (stable libraries; Flow UI selectors may change at any time — re-run discovery if UI updates)
