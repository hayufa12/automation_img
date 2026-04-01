# Phase 5: Dashboard - Context

**Gathered:** 2026-04-01
**Status:** Ready for planning

<domain>
## Phase Boundary

Build the React/Next.js web dashboard that consumes the Phase 4 backend API. Delivers: run trigger form, live SSE status log, prompt review gate (pause + approve/regenerate), output file listing with CSV download, and a settings panel for the Chrome debug port. No new backend business logic — Phase 5 may add a `/api/run/{id}/approve` endpoint to signal the pipeline to proceed past the prompt review gate.

</domain>

<decisions>
## Implementation Decisions

### Layout Structure
- **Single scrolling page** — stacked vertically: form at top → live log below → output section below that
- **Idle state (between runs):** only the run form is visible — no history, no last-run summary, no chrome status widget
- **Output section** appears below the log after a run completes (not a replacement — the log stays visible)
- **Visual style:** dark background, terminal-like aesthetic — monospace or semi-monospace text in the log area, dev-tool feel throughout

### Prompt Review UX (PREV-01 + PREV-02)
- When `prompts_generated` SSE event fires, the pipeline pauses; the dashboard displays the 10 prompts as a **numbered list inline below the log entries** (not a modal, not a grid)
- User actions: **two buttons only — "Approve — start image generation" and "Regenerate"**; no per-prompt editing, no deselection
- **Approve:** sends `POST /api/run/{id}/approve` to signal the backend to proceed to image generation
- **Regenerate:** sends the regenerate signal to the backend; the prompt list section clears immediately and the log resumes showing new events as Claude re-runs the research/prompt step
- Note: the `/api/run/{id}/approve` endpoint does not yet exist — Phase 5 must add it to `backend/main.py` wired to a new `approve_run()` function in `run_manager.py`

### Live Log Presentation (DASH-02 + DASH-03 + DASH-04)
- Each SSE event renders as a **timestamped log line**, terminal-style, monospace font, append-only, auto-scrolls to the bottom
  - Format: `[HH:MM:SS] ▶ {step} — {message}`
- **Image generation counter (DASH-03):** the `image_generating` events update the **most recent log line in place** rather than appending new lines — the line reads `[HH:MM:SS] ▶ Generating image N/10...` and its N updates as each event fires; does not produce 10 separate lines
- **Errors (DASH-04):** `error` events render as **red-colored log lines** in the same log stream — format: `[HH:MM:SS] ✗ {step} — {message}`; no banner or interruption of the log flow
- `cancelled` event renders as a yellow/amber log line and ends the stream

### Claude's Discretion
- Settings panel placement (not discussed) — Claude decides; a simple modal/drawer triggered by a settings icon is reasonable
- Exact color palette within the dark terminal theme (background, text, accent, error red, cancel amber)
- Next.js version (14+ with App Router is standard) and project scaffold details
- `run_manager.py` changes needed for the approval gate (asyncio.Event to pause pipeline between prompts_generated and image generation start)
- Log container scroll behavior details (max-height, sticky bottom, scroll-to-top button)
- Chrome connection status widget placement (if any — user said idle state is just the form, so if Chrome status is shown it's within or near the form, not a separate section)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements (MANDATORY — all 10 requirements for this phase)
- `.planning/REQUIREMENTS.md` — DASH-01 through DASH-08 and PREV-01, PREV-02 (exact acceptance criteria)

### Backend API (frontend consumes all of these)
- `backend/main.py` — all four existing endpoints: `GET /api/status/chrome`, `POST /api/run`, `GET /api/run/{id}/stream`, `POST /api/run/{id}/cancel`
- `backend/services/run_manager.py` — run_manager module; Phase 5 adds `approve_run()` here and the corresponding endpoint in main.py
- `backend/models.py` — Pydantic models: RunRequest, RunResponse, RunStatusEvent

### SSE event schema (CRITICAL — frontend must handle all event types)
- `.planning/phases/04-pipeline-orchestration-and-backend/04-CONTEXT.md` — complete SSE event schema (`research_started`, `prompts_generated`, `image_generating`, `image_complete`, `complete`, `error`, `cancelled`), event shape `{step, message, data}`, mid-run reconnect behavior

### Project constraints
- `.planning/PROJECT.md` — tech stack (React/Next.js + FastAPI), single-user local tool, no auth

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/main.py` — FastAPI app with CORS will need to be configured for the Next.js dev server origin
- `backend/config.py` — `Settings.cdp_port` is the value the settings panel reads/updates; settings are read from `.env` via pydantic-settings — frontend settings panel writes to `.env` or calls a new `PATCH /api/settings` endpoint
- `backend/services/run_manager.py` — `start_run`, `cancel_run`, `get_active_run`, `is_run_active`, `event_generator` are all already implemented; `approve_run` must be added

### Established Patterns
- No existing frontend — scaffold from scratch
- Backend follows FastAPI dependency injection (`Annotated[Settings, Depends(get_settings)]`) — any new backend endpoints must follow this
- All existing endpoints are `async def`

### Integration Points
- Frontend connects to backend at `http://localhost:8000` (or configurable base URL)
- SSE stream: `GET /api/run/{id}/stream` returns `text/event-stream` — frontend uses `EventSource` or `fetch` with streaming
- Approval gate: Phase 5 must add `POST /api/run/{id}/approve` to `backend/main.py`
- Settings panel: changing Chrome port either writes `.env` directly (simple) or via a new `PATCH /api/settings/cdp-port` endpoint — Claude decides the approach

</code_context>

<specifics>
## Specific Ideas

- The live log should feel like watching a terminal — dark bg, green or white text, red for errors, amber for cancelled. Not a SaaS card dashboard.
- The image counter line updates in place ("Generating image 3/10...") — similar to how npm progress or tqdm updates a single line rather than spamming new lines.
- Prompts appear as a numbered list right in the page flow, as if printed to the terminal — no modal interruption.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 05-dashboard*
*Context gathered: 2026-04-01*
