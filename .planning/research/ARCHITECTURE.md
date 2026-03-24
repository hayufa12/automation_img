# Architecture Patterns

**Project:** Microstock Automation Tool
**Researched:** 2026-03-24
**Confidence:** HIGH (well-established Python/FastAPI/Playwright/React patterns)

## Recommended Architecture

```
+------------------+        HTTP/WS         +------------------+
|  React/Next.js   | <--------------------> |   FastAPI        |
|  Dashboard       |   POST /run            |   Backend        |
|  - Run form      |   GET /status          |   - Run manager  |
|  - Live log feed |   WS /ws/{run_id}      |   - Job registry |
+------------------+                        +--------+---------+
                                                     |
                                            asyncio task / thread
                                                     |
                                            +--------v---------+
                                            |  Playwright      |
                                            |  Automation      |
                                            |  Orchestrator    |
                                            +--------+---------+
                                                     |
                              CDP attach via ws://localhost:9222
                                                     |
                                   +-----------------+------------------+
                                   |                                    |
                          +--------v--------+               +-----------v------+
                          |  Claude.ai tab  |               |  Flow by Google  |
                          |  (research +    |               |  tab             |
                          |   prompt gen)   |               |  (image gen +    |
                          +-----------------+               |   download)      |
                                                            +------------------+
                                                                     |
                                                                     v
                                                          +----------+----------+
                                                          |  File System Layer  |
                                                          |  - Rename files     |
                                                          |  - PNG → JPG        |
                                                          |  - ./output/{topic} |
                                                          +---------------------+
```

### Component Boundaries

| Component | Responsibility | Communicates With |
|-----------|---------------|-------------------|
| React Dashboard | Collect user input (topic/niche/requests), display live status log, trigger run | FastAPI via HTTP POST and WebSocket |
| FastAPI Backend | Accept run requests, spawn automation task, maintain run state, relay status events | Dashboard (WS), Playwright Orchestrator (in-process queue) |
| Run Manager | Per-run state machine: queued → running → complete/failed, holds run_id, status log | FastAPI routes, Automation Orchestrator |
| Automation Orchestrator | Coordinates the 4 sequential Playwright stages, writes status to shared queue | FastAPI (via asyncio.Queue), Browser tabs, File System Layer |
| Claude.ai Stage | Opens/finds existing Claude tab, inputs research prompt, reads response, inputs generation prompt, extracts 10 prompts + CSV | Playwright CDP session |
| Flow by Google Stage | Opens/finds existing Flow tab, for each prompt: selects model, submits, waits for readiness, clicks 2k download | Playwright CDP session |
| File System Layer | Watches browser download folder, renames files using metadata CSV titles, converts PNG to JPG, moves to ./output/{topic}/ | Automation Orchestrator (called after each download or in batch) |
| Metadata CSV Writer | Builds and writes the CSV (Filename, Title, Keywords, Category, Releases) | Automation Orchestrator |

---

## Data Flow

### Inbound (trigger)

```
User fills form (topic, niche, requests)
  → React POST /run  {"topic": "...", "niche": "...", "requests": "..."}
  → FastAPI creates run_id, enqueues job
  → Returns {"run_id": "abc123"}
  → React opens WebSocket ws://localhost:8000/ws/abc123
```

### Pipeline execution (inside Automation Orchestrator)

```
Stage 1 — Research
  Input:  topic, niche, requests
  Action: Type research prompt into Claude.ai tab, submit, wait for response
  Output: research_text (string) → passed to Stage 2
  Events: "status:researching", "log:<chunk>"

Stage 2 — Prompt + CSV generation
  Input:  research_text + topic + requirements (model, orientation, no faces, 50 keywords)
  Action: Type generation prompt into Claude.ai tab, submit, wait for full response
  Output: prompts[] (10 items), csv_data[] (10 rows) — parsed from Claude response
  Events: "status:generating_prompts", "log:<chunk>", "prompts_ready"

Stage 3 — Image generation (loop × 10)
  Input:  prompt[i], model = "Nano Banana Pro/2"
  Action: Switch to Flow tab, select model if not selected, clear input, paste prompt,
          submit, poll for generation complete indicator, click 2k download button
  Output: downloaded PNG file in browser default download folder
  Events: "status:generating_images", "log:Image N/10 submitted",
          "log:Image N/10 downloaded"

Stage 4 — File processing (loop × 10 or post-batch)
  Input:  downloaded PNG path, metadata csv_data[i]
  Action: Rename file to title (sanitized), convert PNG → JPG (Pillow), move to
          ./output/{topic_slug}/
  Output: ./output/{topic_slug}/{title}.jpg  +  ./output/{topic_slug}/metadata.csv
  Events: "status:processing_files", "log:Renamed + converted N/10",
          "status:complete", "log:Output folder: ./output/{topic_slug}/"
```

### Outbound (status streaming)

```
Automation Orchestrator → asyncio.Queue (status_queue)
  → FastAPI WebSocket handler reads queue
  → Sends JSON frames to React client

Frame schema:
  { "type": "log",    "message": "...",       "run_id": "abc123" }
  { "type": "status", "stage": "researching", "run_id": "abc123" }
  { "type": "done",   "output_path": "...",   "run_id": "abc123" }
  { "type": "error",  "message": "...",       "run_id": "abc123" }
```

---

## Patterns to Follow

### Pattern 1: CDP Attach to Existing Chrome

**What:** Playwright connects to a user-managed Chrome instance without launching a new one.

**When:** Chrome must be launched with `--remote-debugging-port=9222` before the script runs. User's existing Google/Claude login cookies are preserved this way.

**How:**
```python
from playwright.async_api import async_playwright

async def attach_to_chrome(debug_port: int = 9222):
    playwright = await async_playwright().start()
    browser = await playwright.chromium.connect_over_cdp(
        f"http://localhost:{debug_port}"
    )
    # Use the first default browser context (preserves existing sessions)
    context = browser.contexts[0]
    return browser, context
```

**Key constraint:** `connect_over_cdp` attaches to the existing context — do NOT call `browser.new_context()`, as that creates a fresh session without cookies. Use `context.pages` to find existing Claude/Flow tabs by URL.

**Tab finding pattern:**
```python
async def find_tab_by_url(context, url_fragment: str):
    for page in context.pages:
        if url_fragment in page.url:
            return page
    raise RuntimeError(f"No open tab matching '{url_fragment}'")

claude_page = await find_tab_by_url(context, "claude.ai")
flow_page   = await find_tab_by_url(context, "labs.google")
```

### Pattern 2: FastAPI + asyncio Task for Long-Running Automation

**What:** FastAPI endpoint spawns the Playwright pipeline as an asyncio background task; status events are relayed via a per-run `asyncio.Queue`.

**When:** Every time `/run` is called.

**How:**
```python
import asyncio
from fastapi import FastAPI, WebSocket
from typing import Dict

app = FastAPI()
run_queues: Dict[str, asyncio.Queue] = {}

@app.post("/run")
async def start_run(payload: RunRequest):
    run_id = generate_run_id()
    q = asyncio.Queue()
    run_queues[run_id] = q
    asyncio.create_task(run_pipeline(payload, run_id, q))
    return {"run_id": run_id}

@app.websocket("/ws/{run_id}")
async def ws_status(websocket: WebSocket, run_id: str):
    await websocket.accept()
    q = run_queues[run_id]
    while True:
        event = await q.get()
        await websocket.send_json(event)
        if event.get("type") in ("done", "error"):
            break
    await websocket.close()
```

**Critical:** Playwright `async_api` is natively async, so `run_pipeline` is a coroutine. Do NOT run Playwright in a thread pool — keep it on the main asyncio event loop.

### Pattern 3: SSE as WebSocket Alternative

**What:** Server-Sent Events as a simpler alternative to WebSocket for one-directional status streaming.

**When:** If WebSocket proves complex to set up, SSE with `EventSourceResponse` (via `sse-starlette`) is a drop-in replacement since status flow is server → client only.

**Tradeoff:** WebSocket is slightly more universal (supports bidirectional stop/cancel commands later). SSE is simpler to implement and debug. Recommend WebSocket for extensibility.

### Pattern 4: Flow UI Interaction Sequencing

**What:** Flow by Google has a generative UI — submission, model selection, and download are async UI events that require explicit wait strategies.

**When:** Stage 3 of every prompt iteration.

**Recommended wait strategy:**
```python
# After submitting prompt, wait for a stable "download" or "upscale" button
# rather than a fixed sleep — reduces flakiness
await flow_page.wait_for_selector("[data-testid='download-2k']", timeout=120_000)
await flow_page.click("[data-testid='download-2k']")

# After click, wait for download to start via Playwright download event
async with flow_page.expect_download() as download_info:
    await flow_page.click("[data-testid='download-2k']")
download = await download_info.value
path = await download.path()
```

**Note:** Actual selectors for Flow must be verified by inspecting the live UI. The selectors above are placeholders — this is a Phase 1 discovery task.

### Pattern 5: File Processing After Download

**What:** PNG → JPG conversion with Pillow, rename using sanitized metadata title, move to output folder.

**How:**
```python
from PIL import Image
import re, shutil, pathlib

def slugify(title: str) -> str:
    return re.sub(r"[^\w\s-]", "", title).strip().replace(" ", "_")

def process_image(png_path: str, title: str, output_dir: str):
    dest = pathlib.Path(output_dir) / f"{slugify(title)}.jpg"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(png_path) as img:
        img.convert("RGB").save(dest, "JPEG", quality=95)
    pathlib.Path(png_path).unlink()  # remove source PNG
    return str(dest)
```

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Running Playwright in a Thread Pool

**What:** Wrapping `asyncio`-based Playwright calls inside `loop.run_in_executor` or `threading.Thread`.

**Why bad:** Playwright's async API is not thread-safe. Running it in a thread pool leads to event loop conflicts and cryptic errors.

**Instead:** Keep the entire Playwright session on the FastAPI asyncio event loop using `asyncio.create_task`.

### Anti-Pattern 2: Creating a New Browser Context After CDP Attach

**What:** Calling `browser.new_context()` after `connect_over_cdp`.

**Why bad:** New contexts have no cookies or sessions. The user's Claude and Flow logins will be lost, requiring manual re-login.

**Instead:** Always use `browser.contexts[0]` to access the existing user session.

### Anti-Pattern 3: Fixed `asyncio.sleep` Waits for Flow UI

**What:** Using `await asyncio.sleep(30)` to wait for image generation to complete.

**Why bad:** Generation time is variable (typically 20-90 seconds). Fixed sleeps either time out on slow generations or waste time on fast ones.

**Instead:** Use `page.wait_for_selector(...)` with a generous but bounded timeout (120s). Poll for the download button's appearance.

### Anti-Pattern 4: Blocking FastAPI Event Loop with File I/O

**What:** Calling synchronous Pillow (`Image.open`) and `shutil` directly inside an async route handler or inside the pipeline coroutine without yielding.

**Why bad:** PIL conversion of 2k images can take 1-3 seconds and will block the event loop, preventing WebSocket frames from being sent.

**Instead:** Run file processing with `await asyncio.to_thread(process_image, ...)` to offload to a thread pool without blocking.

### Anti-Pattern 5: Storing All Run State in Memory Without Cleanup

**What:** `run_queues: Dict[str, asyncio.Queue]` grows unbounded if runs are never cleaned up.

**Why bad:** Single-user local tool, so this is low risk — but repeated runs will accumulate stale entries.

**Instead:** Delete the queue entry after the WebSocket closes, or use a simple TTL (e.g., keep last 20 runs).

---

## Component Build Order

Build in dependency order — each layer depends on the one below it.

```
Layer 1 — CDP Connection Utility (no deps)
  Proves: Playwright can attach to Chrome, find Claude + Flow tabs
  Risk: Highest unknown — verify Flow selectors here first
  Deliverable: attach_to_chrome(), find_tab_by_url()

Layer 2 — Claude Stage (deps: Layer 1)
  Proves: Can type into Claude, submit, extract full response
  Deliverable: research_niche(), generate_prompts_and_csv()
  Output: List[str] prompts, CSV data structure

Layer 3 — File System Layer (no deps — pure Python)
  Proves: PNG→JPG conversion, naming, folder structure
  Deliverable: process_image(), write_metadata_csv()
  Can be built + tested independently with sample files

Layer 4 — Flow Stage (deps: Layer 1)
  Proves: Can submit prompt, wait for generation, trigger 2k download
  Risk: Second highest unknown — Flow UI selectors must be discovered
  Deliverable: generate_and_download(prompt, title) → PNG path

Layer 5 — Automation Orchestrator (deps: Layers 2, 3, 4)
  Connects all stages, manages asyncio.Queue for status events
  Deliverable: run_pipeline(payload, run_id, queue)

Layer 6 — FastAPI Backend (deps: Layer 5)
  Wraps orchestrator in HTTP + WebSocket routes
  Deliverable: POST /run, WS /ws/{run_id}

Layer 7 — React Dashboard (deps: Layer 6)
  Depends only on API contract — can be mocked early
  Deliverable: RunForm, StatusLog, WS client hook
```

---

## Scalability Considerations

This is a single-user local tool. Scalability is not a design goal. The relevant operational constraints are:

| Concern | Local Single-User Approach |
|---------|---------------------------|
| Concurrent runs | Block: allow only one active run at a time. Return 409 if run in progress. |
| Chrome instance | One instance, managed by user. Playwright attaches once per run. |
| Download collisions | Process each image sequentially (not parallel) to avoid Flow tab state conflicts. |
| Output folder | Topic slug used as subfolder. Multiple runs with same topic overwrite — add timestamp suffix if needed. |

---

## Key Architecture Decisions

| Decision | Rationale |
|----------|-----------|
| `connect_over_cdp` not `launch` | Must reuse existing browser session with Google login cookies intact |
| asyncio.Queue not file/DB for status | In-process relay is sufficient for local single-user; avoids Redis/SQLite dependency |
| WebSocket over SSE | Enables future bidirectional commands (pause, cancel) without API change |
| Sequential image generation | Flow tab is stateful; parallel submissions would require multiple tabs and complicate selector targeting |
| Pillow for PNG→JPG | Zero-dependency pure Python; quality=95 JPEG matches microstock submission requirements |
| FastAPI over Flask/Django | Native async support; WebSocket handling built-in; no ASGI adapter required |

---

## Sources

- Playwright Python CDP docs: https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp (HIGH confidence — official docs)
- FastAPI WebSocket docs: https://fastapi.tiangolo.com/advanced/websockets/ (HIGH confidence — official docs)
- asyncio.create_task pattern: Python 3.11+ standard library (HIGH confidence)
- Pillow JPEG conversion: https://pillow.readthedocs.io/en/stable/reference/Image.html (HIGH confidence — official docs)
- Flow by Google selector specifics: UNVERIFIED — must be discovered by inspecting live UI in Phase 1 (LOW confidence — no public API docs exist)
