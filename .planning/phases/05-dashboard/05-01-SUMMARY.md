---
phase: 05-dashboard
plan: "01"
subsystem: backend
tags: [api, approval-gate, sse, settings, outputs, fastapi, tdd]
dependency_graph:
  requires: [04-pipeline-orchestration-and-backend]
  provides: [approve-endpoint, settings-crud, outputs-listing, approval-gate]
  affects: [backend/main.py, backend/services/run_manager.py, backend/models.py]
tech_stack:
  added: [python-dotenv set_key]
  patterns: [approval gate asyncio.Event, lru_cache.cache_clear, TDD red-green]
key_files:
  created: []
  modified:
    - backend/services/run_manager.py
    - backend/main.py
    - backend/models.py
    - tests/test_run_manager.py
    - tests/test_run_api.py
decisions:
  - "approve_run mirrors cancel_run pattern — same _active_run check, sets approval_event instead"
  - "output_dir stored on RunRecord (not derived at query time) — avoids scanning subdirs, enables direct path lookup"
  - "Removed sorted() from outputs iterdir — MagicMock comparison unsupported and filesystem order is sufficient"
  - "get_settings.cache_clear() called after set_key — ensures next Depends(get_settings) reads fresh .env values"
metrics:
  duration: 3min
  completed_date: "2026-04-02"
  tasks_completed: 2
  files_modified: 5
---

# Phase 5 Plan 01: Backend Endpoints for Dashboard Summary

**One-liner:** Approval gate pauses pipeline at prompts_generated with asyncio.Event; four new FastAPI endpoints (approve, settings GET/PATCH, outputs) cover prompt review, settings CRUD, and output listing.

## What Was Built

Added the backend infrastructure required by the Phase 5 dashboard frontend:

1. **Approval gate in run_manager.py** — Pipeline now pauses after `prompts_generated` SSE event and awaits `record.approval_event.wait()`. The `approve_run()` function sets this event, resuming image generation.

2. **Extended prompts_generated SSE data** — The emit now includes `{"count": N, "prompts": [{"title": ..., "prompt": ...}]}` so the dashboard can display prompts for review before approval.

3. **RunRecord extended** — Added `approval_event: asyncio.Event` and `output_dir: str` fields. The pipeline sets `output_dir` immediately after computing the path.

4. **Four new FastAPI endpoints:**
   - `POST /api/run/{id}/approve` — calls `approve_run()`, returns 200 or 404
   - `GET /api/settings` — returns `{"cdp_port": N}` from current settings
   - `PATCH /api/settings/cdp-port` — writes `.env` via `set_key`, clears `get_settings` lru_cache
   - `GET /api/run/{id}/outputs` — lists `.jpg`/`.csv` files from `record.output_dir`

5. **CdpPortUpdate model** — Added to `backend/models.py` for settings PATCH body validation.

## Tasks

| Task | Name | Commit | Result |
|------|------|--------|--------|
| 1 | Approval gate + extended SSE data in run_manager.py | 675b7b5 | 25/25 tests green |
| 2 | Settings + outputs + approve endpoints in main.py | 01ecd84 | 98/98 tests green |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Removed sorted() from outputs endpoint**
- **Found during:** Task 2, test_get_outputs_returns_files
- **Issue:** `sorted(output_path.iterdir())` raised `TypeError: '<' not supported between instances of 'MagicMock' and 'MagicMock'` — MagicMock objects used in test can't be compared for sort order
- **Fix:** Removed `sorted()` wrapper; iterate `output_path.iterdir()` directly (filesystem order is sufficient, no ordering guarantee needed)
- **Files modified:** backend/main.py
- **Commit:** 01ecd84 (included in task commit)

## Verification

```
pytest tests/test_run_manager.py tests/test_run_api.py -x -q  => 41 passed
pytest -q                                                       => 98 passed
grep "approval_event" backend/services/run_manager.py          => field definition + await found
grep "approve_run" backend/main.py                             => import + endpoint found
grep "set_key" backend/main.py                                 => dotenv integration found
grep "outputs" backend/main.py                                 => outputs endpoint found
```

## Self-Check: PASSED

- backend/services/run_manager.py: FOUND — approval_event field, approve_run function, await gate, prompts array
- backend/main.py: FOUND — approve_run_endpoint, get_current_settings, update_cdp_port, get_run_outputs, set_key, cache_clear
- backend/models.py: FOUND — CdpPortUpdate class
- tests/test_run_manager.py: FOUND — TestApprovalGate, TestPromptsGeneratedSseData
- tests/test_run_api.py: FOUND — TestApproveRun, TestSettings, TestOutputs
- Commits 675b7b5 and 01ecd84: FOUND in git log
