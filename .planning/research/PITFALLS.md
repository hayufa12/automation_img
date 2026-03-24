# Domain Pitfalls

**Domain:** Browser automation pipeline — AI chat interfaces + image generation platforms
**Project:** Microstock Automation Tool
**Researched:** 2026-03-24
**Confidence:** MEDIUM — Based on Playwright Python documentation knowledge (Aug 2025 cutoff) + domain expertise in CDP automation. No live verification possible in this session.

---

## Critical Pitfalls

Mistakes that cause rewrites, data loss, or silently incorrect output.

---

### Pitfall 1: CDP Connection — Page Context Mismatch

**What goes wrong:** `playwright.chromium.connect_over_cdp()` attaches to the browser, but `.contexts[0].pages` may not include all visible tabs, or may return pages in an unexpected order. You assume `pages[0]` is Claude and `pages[1]` is Flow, but tab order shifts when the user switches focus, opens new tabs, or a background tab reloads.

**Why it happens:** CDP page enumeration reflects the browser's internal page list, not the visual tab order. Background tabs that have been discarded (Chrome's memory-saving tab suspension) return as blank pages until reactivated.

**Consequences:** The script submits a prompt to the wrong tab, or crashes with "element not found" on a page that isn't Claude/Flow at all.

**Prevention:**
- Never rely on page index. After connecting, iterate `context.pages` and identify each tab by `page.url` containing `claude.ai` or `flow.google.com` (or whatever the actual Flow domain is).
- Wrap tab identification in a helper that raises a descriptive error if neither target tab is found: `"Claude tab not found — ensure claude.ai is open before running"`.
- Re-identify tabs at the start of each prompt iteration, not just once at script startup.

**Detection (warning signs):**
- Script errors on selectors that definitely exist on Claude.ai but "can't find element"
- URL logged in debug output shows `chrome://newtab` or an unrelated site

**Phase:** Foundation / CDP connection setup (Phase 1)

---

### Pitfall 2: Claude.ai Streaming — Treating Incomplete Response as Final

**What goes wrong:** Claude.ai streams its response token by token in the UI. A naive "wait for text to appear and read it" approach reads partial output — the first sentence or paragraph — before the response finishes.

**Why it happens:** Playwright's `wait_for_selector` or `inner_text()` returns as soon as the element exists and has *some* content, not when streaming is complete.

**Consequences:** Prompts sent to Flow are incomplete fragments. Image generation fails or produces unintended outputs. The metadata CSV is truncated. This failure is **silent** — the pipeline continues with bad data and you don't find out until you look at the output files.

**Prevention:**
- Wait for a specific "completion signal" in the Claude UI rather than waiting for text. Reliable signals (in order of preference):
  1. The "Stop generating" button disappears (streaming active → button present; streaming done → button absent). Use `wait_for_selector('[aria-label="Stop generating"]', state='hidden')` or equivalent.
  2. A "Copy" button or response toolbar appears at the bottom of the response (only renders after completion).
  3. The send button re-enables (becomes clickable again).
- After detecting completion, add a 1-2 second buffer before reading — Claude's UI sometimes finalizes rendering after the stream ends.
- Validate extracted text has the expected structure (10 numbered prompts, CSV block) before proceeding.

**Detection (warning signs):**
- Extracted text is shorter than expected (fewer than ~500 characters for 10 prompts)
- Output contains trailing `...` or cuts off mid-sentence
- Image generation gives unexpected results for seemingly valid prompts

**Phase:** Claude automation module (Phase 2)

---

### Pitfall 3: Selector Brittleness — Claude.ai and Flow UI Changes

**What goes wrong:** Both Claude.ai and Flow by Google are actively developed SaaS products. Their HTML structure, CSS class names, and aria-labels change without notice. A script that works today breaks after a UI update, often mid-run on a multi-image pipeline.

**Why it happens:** Claude.ai uses React with generated class names (e.g., `class="sc-abc123"`). Flow uses Angular/Lit components with shadow DOM. Neither platform exposes a stable automation-friendly API.

**Consequences:** The entire pipeline halts. If it breaks mid-run (after some images downloaded), you have partial output with no easy resume mechanism.

**Prevention:**
- Use the **most stable selector type available**, in order of preference:
  1. `aria-label` attributes (most stable — tied to accessibility, changes less frequently)
  2. `data-testid` or `data-cy` attributes if present
  3. Role-based selectors: `page.get_by_role("button", name="Send")`
  4. Text content: `page.get_by_text("Download")`
  5. CSS class names: last resort, expect to break
- For Claude.ai specifically: the message input is likely a `contenteditable` div, not a `<textarea>`. Target it by role or placeholder text, not by tag.
- For Flow: the model selector, prompt input, and download button are the three critical selectors. Identify them by visible text or aria-label.
- Store all selectors in a single `selectors.py` config file. When UI breaks, you fix one file, not hunt through the codebase.
- Log the full selector used in each step. When a step fails, you immediately know which selector broke.

**Detection (warning signs):**
- `TimeoutError: waiting for selector` on a step that previously worked
- Element found but `click()` has no effect (overlay or shadow DOM issue)
- Error occurs consistently on the same step across multiple runs

**Phase:** All automation phases. Selector config file in Phase 1 foundation.

---

### Pitfall 4: Flow Generation Timeout — Variable Wait Times

**What goes wrong:** Flow image generation time is non-deterministic. Simple prompts may complete in 30 seconds; complex high-resolution prompts with the Nano Banana Pro/2 model may take 3-5 minutes. A fixed `page.wait_for_timeout(60000)` either times out on slow generations or wastes time on fast ones.

**Why it happens:** Generation time depends on server load, prompt complexity, model inference speed, and upscaling for the 2k download.

**Consequences:** Either the pipeline fails with a timeout error on legitimate generations, or it idles for minutes per image unnecessarily, making a 10-image run take 30+ minutes.

**Prevention:**
- Use event-driven waiting, not time-based: wait for the "Download" button or download progress indicator to appear using `page.wait_for_selector(download_button_selector, timeout=300_000)` (5-minute max).
- Poll for generation completion by checking for the "generated" state indicator in the UI (a thumbnail appearing, a progress bar reaching 100%, or the download button becoming enabled).
- Set a generous but firm upper timeout of 5 minutes per image. If exceeded, log the failure and continue with the next prompt rather than crashing the entire run.
- Implement progress feedback: emit a status event every 15 seconds during generation ("still generating image 3/10...") so the dashboard doesn't appear frozen.

**Detection (warning signs):**
- Fixed timeouts in the codebase (`sleep(60)`, `wait_for_timeout(30000)`)
- Dashboard shows no status updates for extended periods
- Generation phase has no per-image timeout, meaning a hung generation blocks the entire pipeline

**Phase:** Flow automation module (Phase 3)

---

### Pitfall 5: Download Interception Failure with CDP-Attached Browser

**What goes wrong:** Playwright's download event system (`page.expect_download()`) works differently — and less reliably — when attached to an existing Chrome instance via CDP versus launching a fresh browser. Chrome's native download manager may handle the download directly, bypassing Playwright's interception layer entirely. The file appears in the user's default Downloads folder, not where the script expects it.

**Why it happens:** `connect_over_cdp()` attaches to an existing browser context. Playwright's download interception requires setting `accept_downloads=True` on the browser context, but you cannot change an existing context's settings after the fact. Chrome may also have its own download behavior configured (auto-download to folder, ask for location, etc.).

**Consequences:** The script calls `download.path()` and gets `None` or a path that doesn't exist. The rename step fails. The pipeline produces no output despite successfully generating images.

**Prevention:**
- **Do not rely on Playwright's download event** for a CDP-attached browser. Instead, use one of these approaches:
  1. **Filesystem polling**: Before clicking the 2k download button, note the contents of the user's Downloads folder. After clicking, poll the folder for a new `.png` file appearing (using `pathlib.Path.stat()` timestamps or file count). Wait until the file is no longer `.crdownload` (incomplete Chrome download) before moving it.
  2. **Chrome DevTools Protocol directly**: Use CDP's `Page.setDownloadBehavior` method to control where files download (`behavior: 'allow', downloadPath: '/your/output/dir'`). This is available via Playwright's `page.client()` or `context.new_cdp_session()`.
  3. **Configure Chrome before running**: Document that the user must set Chrome's download folder to a known path, or disable "Ask where to save each file."
- The CDP approach (option 2) is the most reliable and is specifically designed for this scenario. Call it once at connection time: `await session.send('Page.setDownloadBehavior', {'behavior': 'allow', 'downloadPath': str(output_dir)})`.

**Detection (warning signs):**
- `download.path()` returns `None`
- Files appear in `~/Downloads` instead of the expected output directory
- `.crdownload` files left behind in Downloads folder

**Phase:** Download handling module (Phase 3). Address in Phase 1 by verifying CDP download behavior before building the full pipeline.

---

### Pitfall 6: Partial Pipeline Failure — No Resumption Mechanism

**What goes wrong:** A 10-image run fails on image 7 (timeout, selector break, network error). The first 6 images are downloaded and renamed. On re-run, the script starts over: re-researches Claude, regenerates all 10 prompts (slightly different due to AI variability), and duplicates the first 6 images — or worse, overwrites them with differently-named files, breaking the CSV metadata alignment.

**Why it happens:** No run state is persisted. The pipeline is designed as a single linear flow without checkpointing.

**Consequences:** Wasted generation time, misaligned metadata CSV, duplicate or overwritten files, confused output folder.

**Prevention:**
- Save the Claude output (10 prompts + CSV) to a JSON state file at the research step, before any images are generated. If the file exists on re-run, skip the Claude step and load from file.
- Track which prompts have been successfully processed. A simple `completed_prompts.json` in the output folder listing prompt indices is sufficient.
- On re-run, detect existing output images and skip already-completed prompts.
- Use atomic writes: write downloaded images to a `.tmp` file first, then rename to final name only on success.

**Detection (warning signs):**
- No state files written during pipeline execution
- Re-run always starts from scratch regardless of what exists in output folder
- No idempotency in any pipeline step

**Phase:** Pipeline orchestration (Phase 2 planning, implemented across Phases 2-3)

---

## Moderate Pitfalls

---

### Pitfall 7: Claude.ai Anti-Automation Detection

**What goes wrong:** Claude.ai may detect automation patterns and throttle, show CAPTCHAs, or require re-verification. This is more likely if the Playwright script types at an inhuman speed, doesn't move the mouse naturally, or sends requests in rapid succession.

**Prevention:**
- Use `page.type(selector, text, delay=random.randint(30, 80))` rather than `page.fill()` to simulate human typing speed.
- Add small random delays (0.5-2 seconds) between actions (focus → type → click Send).
- Do not run more than one pipeline concurrently on the same Claude tab.
- Since this connects to the user's existing logged-in session (not a headless bot), the risk is lower than a fresh browser. The session cookies are genuine.

**Phase:** Claude automation module (Phase 2)

---

### Pitfall 8: FastAPI SSE / WebSocket Streaming — Event Loop Conflicts

**What goes wrong:** FastAPI is async. The Playwright automation runs in an async context. Streaming status events to the React frontend (via SSE or WebSocket) from within the Playwright automation coroutine causes event loop conflicts or blocks the stream if not structured correctly. Common mistake: running Playwright's `asyncio` loop in a thread while FastAPI uses its own loop.

**Prevention:**
- Run everything in a single `asyncio` event loop. FastAPI's `lifespan` and route handlers are async; Playwright Python's async API (`async_playwright`) slots in naturally.
- Use `asyncio.Queue` to decouple automation status events from the HTTP stream. The automation coroutine puts events onto the queue; the SSE endpoint reads from it.
- Never use `asyncio.run()` inside a FastAPI route — this creates a new event loop inside the existing one, causing `RuntimeError`.
- Use `playwright.async_api` (not `sync_api`) throughout. Mixing sync and async Playwright in the same process causes deadlocks.

**Phase:** Backend API / streaming setup (Phase 1-2)

---

### Pitfall 9: Flow Model Selection — Silent Default Model Use

**What goes wrong:** If the "Nano Banana Pro/2" model isn't explicitly selected before submitting a prompt, Flow silently uses its default model. The pipeline completes, images download, but they were generated by the wrong model. This is invisible in filenames or metadata.

**Prevention:**
- At the start of every pipeline run (not just once), verify the selected model by reading the model selector's current value and comparing to the expected string.
- If the expected model is not selected, click the selector and choose it before proceeding.
- Log the confirmed model name in the pipeline status output.
- Include model name in an internal run manifest (not the user-facing CSV, but a `run_manifest.json`) for debugging.

**Phase:** Flow automation module (Phase 3)

---

### Pitfall 10: PNG to JPG Conversion — Quality and Color Space Issues

**What goes wrong:** A naive `image.convert('RGB').save('output.jpg')` call may produce JPGs with visibly degraded quality (default Pillow JPEG quality is 75) or incorrect colors if the PNG uses a non-sRGB color profile (e.g., P-mode palette images, or images with embedded ICC profiles).

**Prevention:**
- Set explicit JPEG quality: `save(..., quality=95, subsampling=0)` for maximum fidelity acceptable for microstock submission.
- Handle color mode conversion explicitly: check `image.mode` and convert `RGBA` → `RGB` properly (paste onto white background if transparency exists), convert `P` → `RGB` before converting to JPEG.
- Adobe Stock has minimum image quality requirements. Verify the output JPG meets size and quality specs before finalizing the pipeline.
- Preserve or strip metadata (EXIF/ICC) intentionally — don't accidentally strip it, which can cause color rendering differences between tools.

**Phase:** File processing module (Phase 3-4)

---

### Pitfall 11: Filename Collision and Special Characters in Adobe Stock Titles

**What goes wrong:** Claude generates titles like "Sunrise Over the Amazon — Golden Hour Photography" that contain em-dashes, colons, slashes, or other characters that are invalid in Windows/Linux filenames. The rename step crashes or silently truncates the filename.

**Prevention:**
- Sanitize all filenames immediately after extracting them from Claude's output. Apply a `sanitize_filename()` function that:
  - Replaces `/ \ : * ? " < > |` with `-` or removes them
  - Strips leading/trailing spaces and dots
  - Truncates to 200 characters (Windows MAX_PATH safe)
  - Normalizes Unicode characters (e.g., `é` → `e` or keep with normalization)
- Test this function in isolation before integrating. Feed it intentionally adversarial titles.
- Include the sanitized filename in the state file so renaming uses the same filename as the CSV.

**Phase:** Output processing (Phase 3), sanitizer utility in Phase 1 foundation

---

## Minor Pitfalls

---

### Pitfall 12: Chrome Remote Debugging Port Not Running

**What goes wrong:** The user forgets to launch Chrome with `--remote-debugging-port=9222`. The script fails with a connection refused error on startup, which is confusing if the error message doesn't explain it.

**Prevention:**
- In the FastAPI startup or pipeline entry point, attempt the CDP connection and catch `ConnectionRefusedError` / `playwright._impl._errors.Error`. Return a clear user-facing error: `"Could not connect to Chrome. Launch Chrome with: chrome --remote-debugging-port=9222"`.
- Optionally, check if port 9222 is in use before attempting Playwright connection (faster fail).

**Phase:** Phase 1 foundation

---

### Pitfall 13: Multiple Chrome Instances — Wrong Instance Attached

**What goes wrong:** User has two Chrome instances running (work profile, personal profile). Playwright connects to whichever responds on port 9222, which may not be the one with the Claude/Flow tabs.

**Prevention:**
- Log the browser version and first 5 open tab titles immediately after connecting, before doing anything else. This confirmation output helps the user verify the right instance was attached.
- Document clearly that only one Chrome instance should have `--remote-debugging-port=9222`.

**Phase:** Phase 1 foundation

---

### Pitfall 14: React Hot Reload Disrupting In-Progress Pipeline

**What goes wrong:** During development, saving a frontend file triggers Next.js hot reload. This doesn't affect the backend directly, but if the SSE/WebSocket connection is managed client-side with reconnection logic, the frontend may reconnect mid-run and show a stale status or miss events.

**Prevention:**
- Design the SSE stream to be re-joinable: store the last N status events in memory on the server, and replay them to a reconnecting client.
- In production (which for this project is "local production" since it runs locally), hot reload isn't a concern.

**Phase:** Frontend development only

---

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| CDP connection setup | Tab order mismatch; wrong tab targeted | Identify tabs by URL, not index |
| CDP connection setup | Downloads bypass Playwright's interceptor | Use CDP `Page.setDownloadBehavior` at connection time |
| Claude automation | Reading partial streamed response | Wait for "Stop generating" to disappear |
| Claude automation | Anti-automation detection from fast typing | Simulate human typing speed with random delays |
| Flow automation | Variable generation time causing timeouts | Event-driven wait on download button, 5-min max timeout |
| Flow automation | Wrong model silently used | Verify model selector state before every run |
| Pipeline orchestration | No resume on partial failure | Persist state after Claude step; track per-prompt completion |
| File processing | Filename special characters crash rename | Sanitize all Claude-generated titles before use |
| File processing | JPG quality degradation for microstock | Use `quality=95, subsampling=0` in Pillow |
| FastAPI backend | Async event loop conflicts with Playwright | Single event loop; use `asyncio.Queue` for status events |

---

## Sources

- Confidence: MEDIUM — Drawing on Playwright Python async API documentation (training knowledge, Aug 2025 cutoff), Chrome DevTools Protocol specification behavior, and common browser automation failure patterns.
- Playwright Python docs: https://playwright.dev/python/docs/intro
- CDP `Page.setDownloadBehavior`: https://chromedevtools.github.io/devtools-protocol/tot/Page/#method-setDownloadBehavior
- No live verification was possible in this research session (external tool access restricted). Flag for validation during Phase 1 implementation.
