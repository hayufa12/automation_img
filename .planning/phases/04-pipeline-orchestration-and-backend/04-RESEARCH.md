# Phase 4: Pipeline Orchestration and Backend - Research

**Researched:** 2026-03-30
**Domain:** FastAPI SSE streaming, asyncio pipeline orchestration, cooperative cancellation
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**SSE Event Schema — emit per stage only:**
- `research_started` — pipeline begins, Claude research turn initiated
- `prompts_generated` — 10 prompts ready (after Turn 2 completes)
- `image_generating` — per-image event, data includes `{index: N, total: 10}`
- `image_complete` — per-image completion, data includes `{index: N, title: "..."}`
- `complete` — all images done; data includes `{skipped: [N, ...]}` if any were skipped
- `error` — single-image failure; data includes `{index: N, message: "..."}`. Run continues (matches Phase 3 skip-and-continue behavior)
- `cancelled` — emitted when run is aborted; message includes how many images completed

**Each SSE event shape:**
```json
{"step": "<step_name>", "message": "<human-readable string>", "data": {...}}
```
`data` is optional and only present for events that carry structured payload.

**Mid-run reconnect behavior:** When a client connects to `/api/run/{id}/stream` and a run is already in progress, immediately emit one synthetic event with the current step (so dashboard is not blank), then stream normally from that point forward. No full history replay.

**Abort/Cancel Behavior:**
- Cancel granularity: finish current image, then stop. The in-flight image completes fully (PNG downloaded, converted to JPG, state written) before the loop checks the cancel flag and exits.
- State after abort: keep state.json as-is. Completed images are already marked `completed=True`. A re-run after abort automatically resumes from the first incomplete image — no special handling needed.
- SSE stream on abort: emit `{step: "cancelled", message: "Run cancelled after N/10 images"}` then close the stream. Dashboard sees a definitive end state.
- Cancel is a cooperative flag — the pipeline loop checks it between images, not mid-image.

### Claude's Discretion
- Run ID format (UUID, timestamp slug, etc.) and in-memory run registry structure
- How to manage the Playwright browser session across a full pipeline run (attach once at start, pass pages to run_research and run_flow, close on completion or abort)
- How to enforce the one-active-run constraint (boolean flag, asyncio.Lock, or similar)
- How to store the current-step state needed for mid-run reconnects (in-memory alongside the event generator)
- Exact `DELETE /api/run/{id}` or `POST /api/run/{id}/cancel` endpoint path for abort

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| ORCH-01 | User can trigger a pipeline run by submitting topic, niche, and optional special requests from the dashboard | POST `/api/run` endpoint wired to `run_research` + `run_flow`; Pydantic `RunRequest` model; `asyncio.create_task` for non-blocking execution |
| ORCH-02 | System enforces one active run at a time (returns 409 if a run is already in progress) | `asyncio.Lock.locked()` check before acquiring; HTTP 409 with JSON error body; lock held for full pipeline duration |
| ORCH-03 | User can abort/cancel an in-progress run from the dashboard | `asyncio.Event` cancel flag passed through `run_flow`; cooperative check between images; cancel endpoint sets the flag; SSE emits `cancelled` event then closes |
| ORCH-04 | System streams real-time status events to the dashboard via SSE for every pipeline step | `StreamingResponse(media_type="text/event-stream")`; `asyncio.Queue` as per-run event bus; `emit_fn = queue.put_nowait`; sentinel `None` closes generator |
</phase_requirements>

---

## Summary

Phase 4 wires the already-complete `run_research` and `run_flow` services behind three FastAPI endpoints. The technical challenge is entirely about async orchestration: a long-running pipeline (several minutes) must run as a background asyncio task, publish events to a queue that an SSE endpoint drains, support cooperative cancellation between images, and let a second client connect mid-run and receive a synthetic "current step" event before joining the live stream.

All required Python primitives are available in the project's current environment (FastAPI 0.135.2, Starlette 1.0.0, anyio 4.9.0). No new packages are required. The pattern is: `asyncio.Queue` as event bus, `asyncio.Lock` for single-run enforcement, `asyncio.Event` as cancel flag, `asyncio.create_task` for background pipeline execution, and FastAPI `StreamingResponse` with `media_type="text/event-stream"` for the SSE endpoint. All of this is pure Python standard library plus what's already installed.

The key integration work is: (a) extending `run_flow`'s existing `emit_fn` hook to publish structured SSE events to the queue rather than plain strings, and (b) adding a `cancel_event` parameter to `run_flow` so the loop can exit cooperatively. The orchestrator (`run_manager.py`) holds the in-memory run registry and glues everything together.

**Primary recommendation:** Use a single module `backend/services/run_manager.py` that owns module-level `_run_lock: asyncio.Lock` and `_active_run: RunRecord | None`. The `RunRecord` dataclass holds `run_id`, `task`, `queue`, `cancel_event`, and `current_step`. This is the minimal structure needed to satisfy all four ORCH requirements without over-engineering.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| FastAPI | 0.135.2 (installed) | HTTP endpoints + StreamingResponse | Already in project |
| Starlette | 1.0.0 (installed) | StreamingResponse, media_type SSE | FastAPI dependency, already present |
| asyncio | stdlib | Queue, Lock, Event, create_task | Zero-dependency; correct tool for async coordination |
| anyio | 4.10.0 (installed) | Async I/O backend for FastAPI/Starlette | Already installed |
| httpx | 0.28.1 (installed) | Async HTTP client for tests | Already in project test suite |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| uuid (stdlib) | stdlib | Generate run IDs | UUID4 recommended — globally unique, no collision risk |
| dataclasses (stdlib) | stdlib | RunRecord in-memory struct | Lightweight; no serialization needed for in-memory only |
| pydantic | installed | RunRequest, RunResponse, ErrorResponse models | Already established project pattern |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| asyncio.Lock for 409 | Boolean flag | Lock is safer — no race condition between check and set; flag can be set/cleared between check and acquire |
| asyncio.Event for cancel | asyncio.Lock cancel | Event is cleaner — `is_set()` check reads without consuming; correct semantics for "stop requested" |
| asyncio.Queue for SSE bus | asyncio.Event + list | Queue is the right abstraction — producer pushes, consumer pops, no polling needed |
| asyncio.create_task for pipeline | BackgroundTasks | create_task returns a reference — required to cancel and await completion; BackgroundTasks does not |

**Installation:** No new packages required — all dependencies already installed.

---

## Architecture Patterns

### Recommended Project Structure
```
backend/
├── main.py                    # ADD: POST /api/run, GET /api/run/{id}/stream, cancel endpoint
├── models.py                  # ADD: RunRequest, RunResponse, RunStatusResponse, ErrorResponse
├── config.py                  # UNCHANGED (Settings already has cdp_port, output_dir)
└── services/
    ├── run_manager.py         # NEW: RunRecord, _run_lock, _active_run, start_run, cancel_run
    ├── research.py            # UNCHANGED — called by run_manager
    └── flow.py                # EXTEND: add cancel_event param to run_flow
```

### Pattern 1: SSE via asyncio.Queue + StreamingResponse
**What:** The pipeline task puts structured event dicts into a per-run `asyncio.Queue`. The SSE endpoint is an async generator that drains the queue and formats each item as `data: {json}\n\n`. A `None` sentinel signals end-of-stream.
**When to use:** Any long-running FastAPI endpoint that needs to push events to the client without polling.

**Example:**
```python
# Source: FastAPI docs + verified against Starlette 1.0.0 StreamingResponse
import asyncio, json
from fastapi.responses import StreamingResponse

async def event_generator(queue: asyncio.Queue) -> AsyncGenerator[str, None]:
    while True:
        event = await queue.get()
        if event is None:          # sentinel — pipeline finished or cancelled
            break
        yield f"data: {json.dumps(event)}\n\n"

@app.get("/api/run/{run_id}/stream")
async def stream_run(run_id: str):
    record = get_active_run(run_id)          # raises 404 if not found
    return StreamingResponse(
        event_generator(record.queue),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
```

### Pattern 2: One-Active-Run Enforcement with asyncio.Lock
**What:** A module-level `asyncio.Lock` is held for the entire duration of a pipeline run. The start endpoint checks `_run_lock.locked()` and returns 409 immediately if busy. The lock is released in a `finally` block when the pipeline completes, errors, or is cancelled.
**When to use:** Enforcing mutual exclusion on a shared resource (Chrome tabs) without blocking callers.

**Example:**
```python
# Source: Python asyncio docs — verified against Python 3.12 stdlib
_run_lock = asyncio.Lock()

async def _run_pipeline(record: RunRecord, ...):
    async with _run_lock:
        try:
            # ... run research and flow ...
        finally:
            _active_run = None
            await record.queue.put(None)  # close SSE stream

@app.post("/api/run", status_code=202)
async def start_run(req: RunRequest, settings: Annotated[Settings, Depends(get_settings)]):
    if _run_lock.locked():
        raise HTTPException(status_code=409, detail="A run is already in progress")
    record = RunRecord(run_id=str(uuid.uuid4()), ...)
    asyncio.create_task(_run_pipeline(record, settings))
    return RunResponse(run_id=record.run_id, status="started")
```

### Pattern 3: Cooperative Cancellation via asyncio.Event
**What:** A per-run `asyncio.Event` is set by the cancel endpoint. `run_flow`'s loop checks `cancel_event.is_set()` between images (after the current image fully completes). When detected, it emits the `cancelled` event and returns early.
**When to use:** Long loops where you want clean exit at safe checkpoints rather than mid-operation interruption.

**Example:**
```python
# Source: Python asyncio docs — verified pattern
cancel_event = asyncio.Event()

# In run_flow loop (extend existing signature):
for record in state.prompts:
    if cancel_event.is_set():
        completed_count = sum(1 for p in state.prompts if p.completed)
        emit_fn({"step": "cancelled", "message": f"Run cancelled after {completed_count}/10 images"})
        return state
    # ... process image ...
```

### Pattern 4: Mid-Run Reconnect with current_step Field
**What:** The `RunRecord` holds a `current_step: str` field updated synchronously by the pipeline as each stage starts. When a new client connects to `/api/run/{id}/stream`, the endpoint immediately emits one synthetic event with `current_step` before attaching to the live queue.
**When to use:** When SSE clients may connect after the stream has already started (dashboard page reload mid-run).

**Example:**
```python
async def event_generator(record: RunRecord) -> AsyncGenerator[str, None]:
    # Immediate synthetic event for mid-run reconnects
    if record.current_step:
        synthetic = {"step": record.current_step, "message": f"(resumed) Currently: {record.current_step}"}
        yield f"data: {json.dumps(synthetic)}\n\n"
    # Then drain live queue
    async for event_str in _drain_queue(record.queue):
        yield event_str
```

### Anti-Patterns to Avoid
- **BackgroundTasks for pipeline:** FastAPI's `BackgroundTasks` runs after response is sent — fine for fire-and-forget, but returns no reference for cancellation. Use `asyncio.create_task` instead.
- **Storing queue events for replay:** Don't buffer all emitted events to replay to reconnecting clients. Context decision: emit synthetic single current-step event, no full history. Replay queue adds memory complexity with no benefit for this use case.
- **Holding the asyncio.Lock in the endpoint handler:** The lock must be held inside the background task (`_run_pipeline`), not in the endpoint handler. The endpoint must return immediately (202 Accepted) so the HTTP response is sent before the pipeline starts.
- **Closing the browser in a `finally` without `await`:** `browser.close()` is async. Missing `await` silently fails to close the browser. Pattern: `finally: await browser.close()`.
- **Using `asyncio.Lock.acquire()` in the check:** Use `lock.locked()` for the 409 check — non-blocking read. `acquire()` would block, defeating the purpose.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSE formatting | Custom chunked encoding | `StreamingResponse(media_type="text/event-stream")` | Starlette handles keep-alive, buffering headers, and chunked transfer |
| Async background execution | Thread pool / subprocess | `asyncio.create_task` | Pipeline is already async; create_task runs concurrently on the same event loop with no overhead |
| Event bus | Custom pub/sub class | `asyncio.Queue` | Built-in, thread-safe, supports `await get()` naturally in async generators |
| Cancel signal | Shared boolean flag | `asyncio.Event` | Event has `is_set()` (non-consuming read) and is safe across coroutines without locks |
| One-run enforcement | Global boolean + manual set/clear | `asyncio.Lock` | Lock handles the check-then-acquire atomically; no race condition |

**Key insight:** Every coordination primitive needed is in Python's stdlib asyncio. Zero new dependencies required for this phase.

---

## Common Pitfalls

### Pitfall 1: Lock Acquired in Endpoint, Not Background Task
**What goes wrong:** The endpoint acquires `_run_lock` then calls `asyncio.create_task(...)`. The lock is released when the endpoint returns (before the pipeline finishes), so the 409 check stops working.
**Why it happens:** Confusion about when the `async with` block exits vs. when the task runs.
**How to avoid:** Acquire the lock INSIDE `_run_pipeline` (the task coroutine), not in the endpoint handler. The endpoint only checks `lock.locked()` and creates the task.
**Warning signs:** Second simultaneous POST returns 202 instead of 409.

### Pitfall 2: Queue Not Drained After Pipeline Error
**What goes wrong:** An unhandled exception in `_run_pipeline` exits without putting `None` sentinel into the queue. The SSE generator hangs forever waiting on `queue.get()`.
**Why it happens:** Missing `finally` block around the pipeline execution.
**How to avoid:** Always put the sentinel in `finally`, not just at normal completion:
```python
try:
    await run_research(...)
    await run_flow(...)
    await record.queue.put({"step": "complete", ...})
except Exception as exc:
    await record.queue.put({"step": "error", "message": str(exc)})
finally:
    await record.queue.put(None)  # ALWAYS close the stream
    _run_lock_release()
```
**Warning signs:** SSE stream hangs indefinitely after a pipeline exception.

### Pitfall 3: Browser Not Closed on Cancel
**What goes wrong:** Cancel sets the event, pipeline exits early, but `browser.close()` is only in the normal completion path. The browser/Playwright instance leaks.
**Why it happens:** Cancel path skips the `finally` block or uses a separate return path.
**How to avoid:** `browser.close()` must be in the outermost `finally` of `_run_pipeline`, which runs regardless of normal exit, exception, or cancel.
**Warning signs:** Chrome shows multiple Playwright connections after repeated runs.

### Pitfall 4: emit_fn Signature Mismatch
**What goes wrong:** `run_flow` calls `emit_fn(string_message)` but the new SSE-aware emit_fn expects a dict `{"step": ..., "message": ...}`.
**Why it happens:** `run_flow`'s existing `_emit_progress_periodically` passes plain strings. The orchestrator's `queue.put_nowait` will receive a string instead of a structured event dict.
**How to avoid:** The `emit_fn` passed to `run_flow` must be a wrapper that constructs the event dict from the string message. OR update `run_flow` to accept and pass structured dicts. The CONTEXT.md specifies structured SSE events — the wrapper approach avoids modifying Phase 3 code.
**Warning signs:** SSE client receives `data: "Generating image 1/10... (15s elapsed)"` instead of a structured JSON object.

### Pitfall 5: asyncio.Queue.put_nowait Raises QueueFull
**What goes wrong:** `put_nowait` raises `asyncio.QueueFull` if the queue has a maxsize and the SSE consumer is slower than the producer.
**Why it happens:** Queue created with `asyncio.Queue(maxsize=N)`.
**How to avoid:** Use `asyncio.Queue()` with no maxsize (unlimited). For a pipeline producing ~12 events total, unbounded queue is correct.
**Warning signs:** `QueueFull` exception in logs during pipeline execution.

### Pitfall 6: Multiple SSE Clients Consuming Same Queue
**What goes wrong:** Two dashboard tabs connect to `/api/run/{id}/stream`. Each `queue.get()` call pops the same event — one client gets it, the other misses it.
**Why it happens:** `asyncio.Queue` is a single-consumer abstraction.
**How to avoid:** For this phase, document single-consumer behavior. Mid-run reconnect sends a synthetic current-step event; the second consumer then drains remaining events. If both tabs are open simultaneously, events will be split between them — acceptable for a single-user local tool.
**Warning signs:** Second tab sees fewer SSE events than expected.

---

## Code Examples

Verified patterns from the existing codebase and stdlib:

### SSE Event Formatting
```python
# Verified: standard SSE wire format
import json

def format_sse_event(step: str, message: str, data: dict | None = None) -> str:
    payload: dict = {"step": step, "message": message}
    if data is not None:
        payload["data"] = data
    return f"data: {json.dumps(payload)}\n\n"
```

### RunRecord Structure
```python
# Recommended: dataclass for in-memory run state
from dataclasses import dataclass, field
import asyncio

@dataclass
class RunRecord:
    run_id: str
    task: asyncio.Task
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    current_step: str = "research_started"
```

### POST /api/run Endpoint
```python
# Follows existing pattern: Annotated[Settings, Depends(get_settings)]
from fastapi import HTTPException
from typing import Annotated

@app.post("/api/run", status_code=202, response_model=RunResponse)
async def start_run(
    req: RunRequest,
    settings: Annotated[Settings, Depends(get_settings)],
):
    if _run_lock.locked():
        raise HTTPException(status_code=409, detail="A run is already in progress")

    run_id = str(uuid.uuid4())
    record = RunRecord(run_id=run_id, task=None)   # task set below
    _set_active_run(record)

    record.task = asyncio.create_task(
        _execute_pipeline(record, req, settings)
    )
    return RunResponse(run_id=run_id, status="started")
```

### GET /api/run/{id}/stream Endpoint
```python
from fastapi.responses import StreamingResponse
from typing import AsyncGenerator

async def _event_generator(record: RunRecord) -> AsyncGenerator[str, None]:
    # Mid-run reconnect: emit synthetic current-step immediately
    if record.current_step:
        yield format_sse_event(record.current_step, f"(resumed) {record.current_step}")
    # Drain live queue until sentinel
    while True:
        event = await record.queue.get()
        if event is None:
            break
        yield event  # already formatted as "data: ...\n\n"

@app.get("/api/run/{run_id}/stream")
async def stream_run(run_id: str):
    record = _get_active_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="No active run with that ID")
    return StreamingResponse(
        _event_generator(record),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
```

### run_flow emit_fn Adapter
```python
# Adapter wraps run_flow's plain-string emit into structured SSE event
def make_emit_fn(record: RunRecord):
    def emit(message: str) -> None:
        record.current_step = "image_generating"
        event_str = format_sse_event("image_generating", message)
        record.queue.put_nowait(event_str)
    return emit
```

### Existing FastAPI Dependency Pattern (from main.py)
```python
# Follow this exact pattern for all new endpoints — established in Phase 1
from typing import Annotated
from backend.config import Settings, get_settings

@app.get("/api/status/chrome", response_model=ChromeStatusResponse)
async def chrome_status(settings: Annotated[Settings, Depends(get_settings)]):
    ...
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `threading.Event` for cancel | `asyncio.Event` | Python 3.7+ async adoption | No thread safety overhead needed; asyncio.Event is naturally safe in single-threaded event loop |
| Flask + SSE hacks | FastAPI `StreamingResponse` with `media_type="text/event-stream"` | FastAPI became standard ~2020 | Native support, no extensions needed |
| Celery for background tasks | `asyncio.create_task` for single-server async tasks | Python 3.7+ | Celery is overkill for single-user local tool; create_task is zero infrastructure |

**Deprecated/outdated:**
- `loop.run_in_executor` for background async: unnecessary for async coroutines; use `create_task` directly
- FastAPI `BackgroundTasks` for pipeline: returns no reference, no cancellation support

---

## Open Questions

1. **run_flow cancel_event parameter — modify signature or pass via wrapper**
   - What we know: `run_flow` currently takes `emit_fn: Callable | None = None`. The cancel check must happen inside the loop.
   - What's unclear: Whether to add `cancel_event: asyncio.Event | None = None` as a new parameter to `run_flow`, or have the orchestrator wrap `run_flow` in a task and call `task.cancel()` from outside.
   - Recommendation: Add `cancel_event` as an optional parameter to `run_flow`. This is more explicit and testable than relying on task cancellation mid-loop. The CONTEXT.md specifies "cooperative flag — loop checks between images" which implies the check is inside `run_flow`.

2. **Cancel endpoint path — DELETE vs POST**
   - What we know: CONTEXT.md marks this as Claude's discretion.
   - What's unclear: REST convention favors `DELETE /api/run/{id}` for "stop this resource" but `POST /api/run/{id}/cancel` is more explicit and avoids confusion with "delete run history".
   - Recommendation: Use `POST /api/run/{id}/cancel` — clearer intent, matches the "action" semantics of triggering a cancellation.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.4.2 + pytest-asyncio 1.3.0 |
| Config file | `pytest.ini` (asyncio_mode = auto) |
| Quick run command | `python -m pytest tests/test_api.py -x -q` |
| Full suite command | `python -m pytest tests/ -q` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ORCH-01 | POST `/api/run` with valid body returns 202 with run_id | unit | `python -m pytest tests/test_run_api.py::test_start_run_returns_202 -x` | Wave 0 |
| ORCH-01 | POST `/api/run` triggers pipeline (research + flow called) | unit (mock) | `python -m pytest tests/test_run_api.py::test_start_run_calls_pipeline -x` | Wave 0 |
| ORCH-02 | Second POST while run active returns 409 | unit | `python -m pytest tests/test_run_api.py::test_second_run_returns_409 -x` | Wave 0 |
| ORCH-03 | Cancel endpoint sets cancel flag | unit | `python -m pytest tests/test_run_manager.py::test_cancel_sets_event -x` | Wave 0 |
| ORCH-03 | run_flow stops after current image when cancel_event set | unit (mock) | `python -m pytest tests/test_run_manager.py::test_run_flow_respects_cancel -x` | Wave 0 |
| ORCH-04 | GET stream returns SSE content-type | unit | `python -m pytest tests/test_run_api.py::test_stream_content_type -x` | Wave 0 |
| ORCH-04 | SSE events are valid JSON with step+message fields | unit | `python -m pytest tests/test_run_api.py::test_sse_event_format -x` | Wave 0 |
| ORCH-04 | Mid-run reconnect emits current_step synthetic event | unit | `python -m pytest tests/test_run_api.py::test_stream_reconnect_synthetic_event -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `python -m pytest tests/test_run_api.py tests/test_run_manager.py -x -q`
- **Per wave merge:** `python -m pytest tests/ -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_run_api.py` — covers ORCH-01, ORCH-02, ORCH-04
- [ ] `tests/test_run_manager.py` — covers ORCH-03, cancel flag, run registry logic

*(Existing test infrastructure: `pytest.ini`, `tests/conftest.py`, `tests/test_api.py` all present and working. New test files cover new endpoints only.)*

---

## Sources

### Primary (HIGH confidence)
- Python stdlib asyncio docs — `asyncio.Queue`, `asyncio.Lock`, `asyncio.Event`, `asyncio.create_task` — all verified by running against Python 3.12 (via `python -c` tests above)
- FastAPI 0.135.2 installed — `StreamingResponse`, `HTTPException`, `Depends` — verified by import in running environment
- Existing codebase — `run_flow` signature, `emit_fn` pattern, `attach_to_chrome`, `find_tab_by_url`, `get_settings` dependency pattern — read directly from source

### Secondary (MEDIUM confidence)
- SSE wire format (`data: {json}\n\n`) — verified via Python string construction; matches SSE spec (W3C Server-Sent Events specification)
- `X-Accel-Buffering: no` header — standard nginx/proxy SSE header to disable response buffering; widely documented

### Tertiary (LOW confidence)
- None — all findings are verifiable from installed packages and source code

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all packages verified as installed; no new dependencies
- Architecture: HIGH — all primitives tested with `python -c` verification scripts
- Pitfalls: HIGH — most derived from direct code inspection (emit_fn signature, lock scope) with one MEDIUM (multi-client queue splitting is logical deduction not tested)

**Research date:** 2026-03-30
**Valid until:** 2026-07-30 (stable stdlib patterns; FastAPI SSE API unchanged since v0.50)
