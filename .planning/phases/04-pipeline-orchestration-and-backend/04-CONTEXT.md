# Phase 4: Pipeline Orchestration and Backend - Context

**Gathered:** 2026-03-30
**Status:** Ready for planning

<domain>
## Phase Boundary

Wire the existing `run_research` and `run_flow` services behind a FastAPI API. Delivers:
- POST `/api/run` — triggers the full pipeline (research → prompts → image generation → file processing)
- GET `/api/run/{id}/stream` — SSE stream with live per-stage status events
- One-active-run-at-a-time enforcement (HTTP 409 if busy)
- Abort/cancel endpoint that stops the pipeline cleanly

Phase 5 (dashboard) consumes these endpoints. This phase does NOT build any frontend.

</domain>

<decisions>
## Implementation Decisions

### SSE Event Schema
- Emit events **per stage only** — no sub-events within a stage:
  - `research_started` — pipeline begins, Claude research turn initiated
  - `prompts_generated` — 10 prompts ready (after Turn 2 completes)
  - `image_generating` — per-image event, data includes `{index: N, total: 10}`
  - `image_complete` — per-image completion, data includes `{index: N, title: "..."}`
  - `complete` — all images done; data includes `{skipped: [N, ...]}` if any were skipped
  - `error` — single-image failure; data includes `{index: N, message: "..."}`. Run continues (matches Phase 3 skip-and-continue behavior)
  - `cancelled` — emitted when run is aborted; message includes how many images completed

- Each SSE event shape:
  ```json
  {"step": "<step_name>", "message": "<human-readable string>", "data": {...}}
  ```
  `data` is optional and only present for events that carry structured payload.

- **Mid-run reconnect behavior:** When a client connects to `/api/run/{id}/stream` and a run is already in progress, immediately emit one synthetic event with the current step (so dashboard is not blank), then stream normally from that point forward. No full history replay.

### Abort/Cancel Behavior
- Cancel granularity: **finish current image, then stop**. The in-flight image completes fully (PNG downloaded, converted to JPG, state written) before the loop checks the cancel flag and exits.
- State after abort: **keep state.json as-is**. Completed images are already marked `completed=True`. A re-run after abort automatically resumes from the first incomplete image — no special handling needed.
- SSE stream on abort: emit `{step: "cancelled", message: "Run cancelled after N/10 images"}` then close the stream. Dashboard sees a definitive end state.
- Cancel is a cooperative flag — the pipeline loop checks it between images, not mid-image.

### Claude's Discretion
- Run ID format (UUID, timestamp slug, etc.) and in-memory run registry structure
- How to manage the Playwright browser session across a full pipeline run (attach once at start, pass pages to run_research and run_flow, close on completion or abort)
- How to enforce the one-active-run constraint (boolean flag, asyncio.Lock, or similar)
- How to store the current-step state needed for mid-run reconnects (in-memory alongside the event generator)
- Exact `DELETE /api/run/{id}` or `POST /api/run/{id}/cancel` endpoint path for abort

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project context
- `.planning/PROJECT.md` — Vision, constraints, tech stack (FastAPI + Python + Playwright)
- `.planning/REQUIREMENTS.md` — ORCH-01 through ORCH-04 acceptance criteria (the exact success conditions)

### Existing services to orchestrate (MUST READ — phase 4 calls these)
- `backend/services/research.py` — `run_research(page, topic, niche, output_dir, notes)` — call for Turn 1+2
- `backend/services/flow.py` — `run_flow(page, state, output_dir, emit_fn)` — `emit_fn` is the SSE integration point; already designed for this
- `backend/state.py` — `PipelineState`, `read_state`, `write_state` — run state persistence schema

### Existing FastAPI app (MUST READ — phase 4 extends this)
- `backend/main.py` — existing FastAPI app with `/api/status/chrome`; new run endpoints go here
- `backend/config.py` — `Settings` with `cdp_port` and `output_dir`; use `get_settings` dependency
- `backend/models.py` — existing response models; new models (RunResponse, etc.) extend this pattern

### Chrome/browser management (MUST READ — phase 4 manages the session)
- `backend/automation/chrome.py` — `attach_to_chrome`, `find_tab_by_url` — how to get the Claude and Flow pages

### Prior phase context (for understanding what each service delivers)
- `.planning/phases/03-flow-automation-and-file-processing/03-CONTEXT.md` — emit_fn pattern, skip-and-continue behavior, output dir structure
- `.planning/phases/02-claude-automation/02-CONTEXT.md` — run_research inputs (topic, niche, notes), state.json schema

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `attach_to_chrome(cdp_port)` → `(browser, context)` — attach to Chrome; call once per run
- `find_tab_by_url(context, url_fragment)` → `Page` — get Claude and Flow tabs
- `run_research(page, topic, niche, output_dir, notes)` → `PipelineState` — already handles idempotency
- `run_flow(page, state, output_dir, emit_fn)` → `PipelineState` — `emit_fn: Callable | None` is the SSE hook
- `get_settings()` — injectable FastAPI dependency for `cdp_port`, `output_dir`
- `Settings` — add new fields here if needed (e.g., `run_timeout`)

### Established Patterns
- FastAPI dependency injection via `Annotated[Settings, Depends(get_settings)]` — follow this for all endpoints
- Services are async; endpoints must be `async def`
- Pydantic models for all request/response schemas (see `models.py`, `state.py`)
- `lru_cache` on settings — don't reinstantiate per-request

### Integration Points
- New endpoints added to `backend/main.py`: POST `/api/run`, GET `/api/run/{id}/stream`, cancel endpoint
- New run management module: `backend/services/run_manager.py` (or similar) — holds in-flight run state, cancel flag, current-step tracker
- SSE response: FastAPI `StreamingResponse` with `media_type="text/event-stream"`
- The `emit_fn` passed to `run_flow` publishes to a per-run queue/generator that the SSE endpoint reads

</code_context>

<specifics>
## Specific Ideas

- `run_flow` already has `emit_fn: Callable | None = None` — this was designed specifically for SSE. The orchestrator creates a per-run event queue and passes `queue.put_nowait` as `emit_fn`.
- The cancel flag is checked between images inside `run_flow`'s loop — this is the natural cooperative cancellation point already established by the loop structure.
- The "current step" for mid-run reconnects can be a simple string field on the in-memory run record, updated as stages change. No replay queue needed.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 04-pipeline-orchestration-and-backend*
*Context gathered: 2026-03-30*
