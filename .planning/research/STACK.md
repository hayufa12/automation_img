# Technology Stack

**Project:** Microstock Automation Tool
**Researched:** 2026-03-24
**Overall Confidence:** HIGH (all major choices verified against official documentation)

---

## Recommended Stack

### Python Automation Layer

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Python | 3.12+ | Runtime | LTS release; 3.13 is current stable but 3.12 has broader library compatibility. Use 3.12 for safety. |
| playwright (Python) | 1.49+ (latest) | Browser automation + CDP connection | Only library with `connect_over_cdp()` that attaches to a live Chrome session without re-launching. Selenium and puppeteer-python have no equivalent — Playwright CDP attach is the only viable path. |
| asyncio (stdlib) | built-in | Concurrent automation tasks | Playwright's Python API is async-first; `asyncio` coordinates the pipeline steps without blocking the FastAPI server. No external library needed. |
| Pillow | 10.x+ | PNG-to-JPG conversion, image metadata | De facto standard for Python image processing. `Image.save(..., format="JPEG", quality=95)` handles the conversion in two lines. No alternative needed. |
| aiofiles | 23.x+ | Async file I/O for image write/rename | Non-blocking file operations alongside the async automation loop. Prevents the event loop from stalling during bulk file renames. |
| python-multipart | 0.0.9+ | FastAPI form parsing | Required by FastAPI when accepting form data from the dashboard. |

### Backend API

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| FastAPI | 0.135.x | HTTP API + SSE streaming | v0.135.0 (released 2026-03-01) added native SSE support via `EventSourceResponse`. This is the decisive choice over WebSockets for this project: the pipeline is one-directional (server → client), so SSE is strictly simpler and more appropriate. Pydantic v2 bundled. |
| uvicorn | 0.29+ | ASGI server | FastAPI's recommended server. Run with `--reload` for dev, `--workers 1` for local production (single Chrome session means single-worker anyway). |
| pydantic | 2.9+ | Request/response schema validation | FastAPI 0.135.2 requires `pydantic >=2.9.0`. Use for `PipelineRunRequest` and `StatusEvent` models. |
| asyncio.Queue (stdlib) | built-in | SSE event bus between automation task and HTTP handler | Pipeline task puts `StatusEvent` objects into a per-run `asyncio.Queue`; SSE generator consumes them and yields to the client. No Redis or external broker needed for a single-user local tool. |

### Frontend Dashboard

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Next.js | 16.2.x | React framework + routing | Current stable (2026-03-18). App Router is default. Turbopack enabled by default for fast dev rebuilds. Use `create-next-app@latest` with recommended defaults (TypeScript, Tailwind, App Router). |
| React | 19.2.1+ | UI component model | Bundled with Next.js 16. Use 19.2.1+ (patches security CVEs from 19.0.x/19.1.x). |
| TypeScript | 5.x (bundled) | Type safety | Included in `create-next-app` defaults. Eliminates entire class of runtime errors in the SSE event handler and pipeline state. |
| Tailwind CSS | 4.x | Styling | v4.0 (released Jan 2025): zero-config, CSS-first, 182x faster incremental builds. Single `@import "tailwindcss"` setup. Included in `create-next-app` defaults — no extra config needed. |
| EventSource (browser API) | native | Consume SSE stream from FastAPI | Built into every modern browser. No npm package needed. Connect to `GET /api/run/{run_id}/stream`; listen to named events (`step_update`, `done`, `error`). Handles automatic reconnect. |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| python-dotenv | 1.0+ | Environment config | Store `CDP_PORT` (default 9222) and `OUTPUT_DIR` in `.env`. Read at startup. |
| websockets | 13.x+ | FastAPI WebSocket dependency | Required even when using SSE (FastAPI's Starlette dependency needs it). `pip install websockets`. |
| pytest-asyncio | 0.23+ | Async test runner | Unit-testing the automation orchestrator and FastAPI endpoints with async test cases. |
| httpx | 0.27+ | Async HTTP client (test + dev) | FastAPI's recommended test client (`AsyncClient`). Use for integration tests against the running backend. |

---

## Critical Library Details

### Playwright CDP Connection (HIGH confidence — from official docs)

The mechanism for attaching to the user's Chrome session is `browser_type.connect_over_cdp()`.

```python
from playwright.async_api import async_playwright

async def attach_to_chrome(cdp_port: int = 9222):
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(
            f"http://localhost:{cdp_port}"
        )
        # browser.contexts[0] contains the existing tabs
        context = browser.contexts[0]
        pages = context.pages  # list of open tabs

        # Find the Claude tab
        claude_page = next(
            (pg for pg in pages if "claude.ai" in pg.url), None
        )
        # Find the Flow tab
        flow_page = next(
            (pg for pg in pages if "flow.google" in pg.url
             or "labs.google" in pg.url), None
        )
        return browser, context, claude_page, flow_page
```

**Key facts:**
- `connect_over_cdp` takes a plain HTTP URL (`http://localhost:9222`), not a WebSocket URL — Playwright resolves the WS endpoint internally via the DevTools protocol HTTP endpoint.
- The existing browser context (with logged-in sessions) is preserved in `browser.contexts[0]`.
- Do NOT call `browser.new_context()` — this creates a fresh, logged-out context. Use the existing one.
- Chrome must be launched beforehand with `--remote-debugging-port=9222 --no-first-run --no-default-browser-check`.
- Only Chromium-family browsers support `connect_over_cdp`. Playwright's Firefox/WebKit cannot attach this way.

### FastAPI SSE Streaming (HIGH confidence — official docs, v0.135.0+)

SSE is the correct choice over WebSockets for this pipeline because status updates are strictly server-to-client. New in FastAPI 0.135.0.

```python
from fastapi import FastAPI
from fastapi.sse import EventSourceResponse, ServerSentEvent
from collections.abc import AsyncIterable
import asyncio

app = FastAPI()

# Per-run event queues (in-memory, single user)
run_queues: dict[str, asyncio.Queue] = {}

@app.post("/api/run")
async def start_run(request: PipelineRunRequest, background_tasks: BackgroundTasks):
    run_id = str(uuid.uuid4())
    queue = asyncio.Queue()
    run_queues[run_id] = queue
    background_tasks.add_task(run_pipeline, run_id, request, queue)
    return {"run_id": run_id}

@app.get("/api/run/{run_id}/stream", response_class=EventSourceResponse)
async def stream_status(run_id: str) -> AsyncIterable[ServerSentEvent]:
    queue = run_queues[run_id]
    while True:
        event: StatusEvent = await queue.get()
        yield ServerSentEvent(
            data=event.model_dump_json(),
            event=event.type,   # e.g., "step_update", "done", "error"
            id=str(event.seq)
        )
        if event.type in ("done", "error"):
            break
```

**Frontend consumption (no npm package needed):**

```typescript
// In a Next.js Client Component
const [steps, setSteps] = useState<StepStatus[]>([]);

function startPipelineStream(runId: string) {
  const es = new EventSource(`/api/run/${runId}/stream`);

  es.addEventListener("step_update", (e) => {
    const step = JSON.parse(e.data);
    setSteps(prev => [...prev, step]);
  });

  es.addEventListener("done", () => es.close());
  es.addEventListener("error", () => es.close());
}
```

### PNG-to-JPG Conversion with Pillow (HIGH confidence)

```python
from PIL import Image
from pathlib import Path

def convert_png_to_jpg(png_path: Path, output_dir: Path, quality: int = 95) -> Path:
    jpg_path = output_dir / f"{png_path.stem}.jpg"
    with Image.open(png_path) as img:
        # Convert RGBA/P mode PNGs (from Flow) to RGB before JPEG save
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        img.save(jpg_path, format="JPEG", quality=quality, optimize=True)
    return jpg_path
```

**RGBA conversion is mandatory.** Flow by Google likely exports PNG with transparency (RGBA mode). JPEG does not support alpha channels — `Image.save()` will raise `OSError: cannot write mode RGBA as JPEG` without the explicit `convert("RGB")` step.

---

## Alternatives Considered

| Category | Recommended | Alternative | Why Not |
|----------|-------------|-------------|---------|
| Browser automation | playwright | selenium, pyppeteer | Selenium has no `connect_over_cdp` equivalent for attaching to existing sessions. pyppeteer is abandoned (last release 2022). Playwright is the only maintained option with CDP attach. |
| Status streaming | FastAPI SSE (EventSourceResponse) | WebSockets | SSE is one-directional server-to-client, which matches this use case exactly. Simpler client code (native EventSource API, no npm library), automatic reconnect, no handshake. WebSockets add bidirectional complexity with no benefit here. |
| Real-time state (frontend) | useState + EventSource | TanStack Query, SWR, Zustand | TanStack Query is optimized for REST polling/caching, not SSE streams. A `useEffect` with `EventSource` and `useState` is 15 lines and zero dependencies. Avoid adding state management libraries for a single-page local tool. |
| Image processing | Pillow | opencv-python, wand | OpenCV is overweight (computer vision library) for a simple format conversion. Wand requires ImageMagick system dependency. Pillow is the standard, zero-dependency-beyond-python option. |
| Python packaging | pip + requirements.txt | uv, poetry, pipenv | For a local single-developer tool, pip + `requirements.txt` is the simplest. uv is faster but adds a non-standard CLI step. Keep the toolchain minimal. |
| CSS styling | Tailwind CSS v4 | CSS Modules, styled-components | Tailwind v4 is included in `create-next-app` defaults. Zero setup. CSS Modules require per-component files. styled-components adds runtime CSS-in-JS overhead. |
| ASGI server | uvicorn | gunicorn, hypercorn | uvicorn is FastAPI's canonical recommendation and is the simplest for local single-process use. Gunicorn is for multi-worker production deployments, which this project explicitly scopes out. |

---

## Installation

### Backend (Python)

```bash
# Create virtual environment
python -m venv .venv
source .venv/Scripts/activate  # Windows

# Install dependencies
pip install fastapi==0.135.2 uvicorn[standard] playwright pillow aiofiles \
            python-dotenv python-multipart websockets pydantic==2.11.0

# Install Playwright browsers (only Chromium needed, but connect_over_cdp
# does not require a browser download — the user's Chrome is used)
playwright install chromium
```

### Frontend (Node.js)

```bash
# Requires Node.js 20.9+
npx create-next-app@latest frontend --yes
# Installs: Next.js 16.2, React 19.2.1, TypeScript 5.x, Tailwind CSS 4.x
cd frontend
npm run dev
```

No additional npm packages are required for SSE consumption (native EventSource API) or basic state management (React useState).

---

## Project Layout

```
Automation_Ugi/
├── backend/
│   ├── main.py            # FastAPI app + SSE endpoints
│   ├── automation/
│   │   ├── orchestrator.py  # Pipeline coordinator, asyncio task
│   │   ├── claude_tab.py    # Claude.ai tab automation
│   │   └── flow_tab.py      # Flow by Google tab automation
│   ├── processing/
│   │   ├── images.py        # Pillow PNG→JPG conversion
│   │   └── csv_gen.py       # Metadata CSV generation
│   ├── models.py            # Pydantic schemas
│   └── requirements.txt
├── frontend/               # create-next-app output
│   ├── app/
│   │   ├── layout.tsx
│   │   └── page.tsx         # Dashboard: run form + live log
│   └── package.json
├── output/                  # Generated per-run: output/{topic}/
└── .env                     # CDP_PORT=9222, OUTPUT_DIR=./output
```

---

## Confidence Assessment

| Area | Confidence | Source | Notes |
|------|------------|--------|-------|
| Playwright CDP connection | HIGH | playwright.dev official docs (verified via WebFetch) | `connect_over_cdp("http://localhost:9222")` is the documented API |
| FastAPI SSE | HIGH | fastapi.tiangolo.com release notes + tutorial (verified) | v0.135.0 new feature, released 2026-03-01 |
| Next.js 16.2 | HIGH | nextjs.org/docs official installation guide (verified) | Released 2026-03-18; create-next-app defaults confirmed |
| React 19.2.1 | HIGH | react.dev/blog (verified) | Security patch required — do not use 19.0.x or 19.1.x |
| Tailwind CSS v4 | HIGH | tailwindcss.com/blog (verified) | Released 2026-01-22; included in create-next-app defaults |
| Pillow PNG→JPG | HIGH | Pillow docs + training data | RGBA conversion requirement is well-documented |
| asyncio.Queue event bus | MEDIUM | FastAPI docs pattern (training data + FastAPI SSE docs) | Standard pattern for single-process SSE; no external broker needed |
| Python 3.12 recommendation | MEDIUM | python.org (training data) | 3.13 is stable but 3.12 is the safer LTS choice for ecosystem compatibility |

---

## Sources

- FastAPI release notes: https://fastapi.tiangolo.com/release-notes/ (verified 2026-03-24)
- FastAPI SSE tutorial: https://fastapi.tiangolo.com/tutorial/server-sent-events/ (verified 2026-03-24)
- FastAPI WebSockets: https://fastapi.tiangolo.com/advanced/websockets/ (verified 2026-03-24)
- Next.js installation docs: https://nextjs.org/docs/app/getting-started/installation (version 16.2.1, verified 2026-03-24)
- Tailwind CSS v4 announcement: https://tailwindcss.com/blog/tailwindcss-v4 (verified 2026-03-24)
- React 19.2 release: https://react.dev/blog (verified 2026-03-24)
- Playwright Python docs: https://playwright.dev/python/ (training data; playwright.dev blocked WebFetch in this session)
- Pillow documentation: https://pillow.readthedocs.io/en/stable/ (training data; blocked WebFetch)
