---
phase: 04-pipeline-orchestration-and-backend
plan: 01
subsystem: api
tags: [asyncio, fastapi, sse, pydantic, run-manager, cancellation, event-streaming]

# Dependency graph
requires:
  - phase: 03-flow-automation-and-file-processing
    provides: run_flow orchestrator with emit_fn hook
  - phase: 02-claude-automation
    provides: run_research coroutine
provides:
  - RunRecord dataclass with run_id, task, queue, cancel_event, current_step
  - run_manager module with start_run, cancel_run, get_active_run, is_run_active
  - format_sse_event SSE wire-format helper
  - make_emit_fn adapter bridging run_flow plain-string emit to structured SSE events
  - event_generator async generator with mid-run reconnect synthetic event
  - RunRequest, RunResponse, RunStatusEvent Pydantic models
  - cancel_event cooperative cancellation in run_flow between images
affects: [04-02-PLAN.md, main.py FastAPI endpoint wiring]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - asyncio.Queue as per-run SSE event bus with None sentinel to close stream
    - asyncio.Lock held inside background task for one-active-run enforcement
    - asyncio.Event for cooperative cancel — is_set() check between images
    - asyncio.create_task for background pipeline execution (not FastAPI BackgroundTasks)
    - SSE wire format: data: {json}\n\n with step+message+optional data fields
    - make_emit_fn adapter pattern — wraps plain-string emit_fn into structured SSE events

key-files:
  created:
    - backend/services/run_manager.py
    - tests/test_run_manager.py
  modified:
    - backend/models.py
    - backend/services/flow.py

key-decisions:
  - "RunRecord uses dataclass (not Pydantic) — in-memory only, no serialization needed"
  - "asyncio.Lock held inside _execute_pipeline task, not in start_run endpoint — endpoint must return immediately"
  - "make_emit_fn wraps plain-string emit from run_flow into structured SSE events — avoids changing Phase 3 emit_fn calling convention"
  - "cancel_event check placed after completed skip and before retry loop — cooperative granularity: finish current image, then stop"
  - "event_generator emits synthetic current_step event on reconnect before draining queue — no full history replay"
  - "None sentinel always put in finally block — SSE stream never hangs on pipeline error"

patterns-established:
  - "SSE event bus pattern: asyncio.Queue per run, None sentinel closes generator, format_sse_event formats wire format"
  - "run_manager owns all module-level state (_run_lock, _active_run) — HTTP layer calls functions, never accesses globals"

requirements-completed: [ORCH-01, ORCH-02, ORCH-03, ORCH-04]

# Metrics
duration: 12min
completed: 2026-04-01
---

# Phase 4 Plan 01: Run Manager and Pipeline Orchestration Summary

**asyncio.Queue/Lock/Event pipeline orchestrator with SSE event formatting, cooperative cancellation, and Pydantic RunRequest/RunResponse models**

## Performance

- **Duration:** 12 min
- **Started:** 2026-04-01T16:05:04Z
- **Completed:** 2026-04-01T16:17:00Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- Created `backend/services/run_manager.py` with full pipeline orchestration: RunRecord dataclass, _run_lock enforcement, start_run/cancel_run/get_active_run/is_run_active functions, format_sse_event SSE wire formatter, make_emit_fn adapter, event_generator async generator with mid-run reconnect support, and _execute_pipeline background task wiring run_research + run_flow
- Extended `backend/models.py` with three Pydantic models: RunRequest (topic, niche, notes), RunResponse (run_id, status), RunStatusEvent (step, message, data)
- Extended `run_flow` in `backend/services/flow.py` to accept optional `cancel_event: asyncio.Event | None = None` with cooperative check between images (after completed-skip, before retry loop)
- Created `tests/test_run_manager.py` with 19 tests across 9 test classes; all pass with no regression in existing 8 flow tests

## Task Commits

Each task was committed atomically:

1. **Task 1: Create Pydantic models and run_manager module** - `03845b6` (feat)
2. **Task 2: Add cancel_event parameter to run_flow and write tests** - `a41766f` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `backend/services/run_manager.py` - New module: RunRecord, _run_lock, _active_run, start_run, cancel_run, get_active_run, is_run_active, format_sse_event, make_emit_fn, event_generator, _execute_pipeline
- `backend/models.py` - Added RunRequest, RunResponse, RunStatusEvent Pydantic models
- `backend/services/flow.py` - Added cancel_event parameter to run_flow with cooperative break between images
- `tests/test_run_manager.py` - 19 unit tests covering all run_manager functions and flow cancel behavior

## Decisions Made

- asyncio.Lock held inside `_execute_pipeline` task, not in `start_run` — the endpoint must return its 202 immediately while the pipeline runs in background; holding the lock in the endpoint handler would block other requests
- `make_emit_fn` wraps run_flow's plain-string emit into structured SSE JSON — this avoids modifying the Phase 3 emit_fn calling convention while providing structured events at the HTTP layer
- `cancel_event` check placed after `if record.completed: continue` and before `for attempt in range(2):` — this matches the CONTEXT.md spec of "finish current image, then stop" (check is between images, not mid-image)
- None sentinel always put in `finally` block — ensures SSE stream is always terminated even on unhandled pipeline exception (prevents generator hanging forever)
- event_generator emits one synthetic current_step event on reconnect — no full history replay, single synthetic event is sufficient for dashboard not being blank

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- All run management primitives ready for Plan 02 to wire behind FastAPI endpoints
- `start_run` and `cancel_run` need to be called from POST /api/run and POST /api/run/{id}/cancel endpoints
- `event_generator` needs to be wrapped in StreamingResponse(media_type="text/event-stream") for GET /api/run/{id}/stream
- `is_run_active()` and `_run_lock.locked()` provide the 409 conflict check

---
*Phase: 04-pipeline-orchestration-and-backend*
*Completed: 2026-04-01*
