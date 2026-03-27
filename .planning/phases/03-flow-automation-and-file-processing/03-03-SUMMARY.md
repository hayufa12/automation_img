---
phase: 03-flow-automation-and-file-processing
plan: "03"
subsystem: flow-orchestration
tags: [orchestrator, async, idempotency, retry, progress, csv]
dependency_graph:
  requires: [03-01, 03-02]
  provides: [run_flow, _emit_progress_periodically, scripts/test_live_flow.py]
  affects: [phase-04-pipeline-integration]
tech_stack:
  added: []
  patterns: [retry-once-loop, asyncio-background-task, download-poll, idempotent-orchestrator]
key_files:
  created:
    - backend/services/flow.py
    - scripts/test_live_flow.py
  modified:
    - tests/test_flow_service.py
decisions:
  - "[03-03]: download-poll uses asyncio.get_event_loop().time() + 30s deadline with 0.5s sleep — avoids asyncio.wait_for nesting complexity"
  - "[03-03]: progress task created per attempt inside retry loop, cancelled in finally — ensures no leaked tasks on both success and failure"
  - "[03-03]: _process_single_image re-queries image count at start of each call — fixes stale count pitfall on retry (per Phase 3 research)"
  - "[03-03]: test retry helper uses fake_trigger (not submit side-effect) to append download paths — matches actual download flow, avoids 30s poll hang"
metrics:
  duration: "9 min"
  completed_date: "2026-03-27"
  tasks_completed: 2
  files_changed: 3
---

# Phase 03 Plan 03: run_flow Orchestrator Summary

**One-liner:** Idempotent async run_flow orchestrator wiring flow_chat + files into retry-capable, progress-emitting, state-persisting image pipeline.

## What Was Built

### backend/services/flow.py

Top-level orchestrator for Phase 3 Flow automation. Three components:

- `_emit_progress_periodically(emit_fn, prompt_index, interval)` — infinite loop background task that fires emit_fn every `interval` seconds until cancelled
- `_process_single_image(page, record, state, output_dir, downloaded_paths)` — single-image pipeline: snapshot image count, submit prompt, wait for new image, trigger download, poll for file arrival (30s deadline), validate file, convert PNG to JPG, mark completed, persist state
- `run_flow(page, state, output_dir, emit_fn)` — main loop over 10 prompts with idempotency (skip completed), retry-once, per-image progress task, final write_csv

Key behaviors:
- Skips records where `record.completed is True` (idempotency)
- `for attempt in range(2)` — retries once on failure, skips on second failure
- Progress task created and cancelled in `finally` for each attempt to prevent task leaks
- `write_state` after each success, `write_csv` once after all prompts
- Collects skipped indices, logs warning summary if any

### tests/test_flow_service.py

8 unit tests (all async, mocked):

| Test | What it verifies |
|------|-----------------|
| test_run_flow_skips_completed | submit_prompt not called for completed records |
| test_run_flow_sets_completed_after_success | all records completed=True, write_state x10 |
| test_run_flow_retries_once_on_failure | submit_prompt called twice for first failed prompt |
| test_run_flow_skips_after_two_failures | completed stays False when both attempts fail |
| test_run_flow_calls_write_csv_at_end | write_csv called exactly once |
| test_progress_task_fires_emit_fn | _emit_progress_periodically emits "3/10" message |
| test_run_flow_returns_state | returns same PipelineState object |
| test_run_flow_logs_skipped_summary | warning logged with "Skipped"/"skipped" text |

### scripts/test_live_flow.py

CLI script for end-to-end live testing against real Chrome + Flow tab.
- `--topic`, `--niche`, `--count` (default 2) args
- Attaches to Chrome via CDP, finds `labs.google` tab
- Creates minimal PipelineState with N test prompts (mountain landscape)
- Calls `run_flow` with emit_fn printing to stdout
- Prints summary of completed/skipped counts and output files

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed test retry helper causing 30-second poll hang**
- **Found during:** Task 1 GREEN phase (test execution)
- **Issue:** `test_run_flow_retries_once_on_failure` appended the fake PNG to `downloaded_paths` inside the `submit_prompt` side effect (before `trigger_download` was called). On the second attempt, `dl_count_before` was already 1 (the pre-appended path), so the download poll waited for `len > 1` which never fired — causing a 30-second TimeoutError in the test
- **Fix:** Moved fake PNG creation into `fake_trigger` side effect so it appends the path when `trigger_download` is actually called, matching the real flow order
- **Files modified:** tests/test_flow_service.py
- **Commit:** 16a207e

## Pre-existing Failures (Out of Scope)

5 test failures were present in the suite from previous sessions (modified files not committed by this plan):
- `tests/test_claude_chat.py` — 2 failures (wait_for_streaming_complete signal count mismatch)
- `tests/test_research.py` — 2 failures (count_responses mock not returning awaitable)
- `tests/test_state.py` — 1 failure (test expects Prompt column in CSV, code doesn't have it)

These are pre-existing failures in files modified before this plan executed. Logged to deferred-items for Phase 4 resolution.

## Self-Check: PASSED

- `backend/services/flow.py` — exists, 192 lines, exports `run_flow`, `_emit_progress_periodically`
- `tests/test_flow_service.py` — exists, 8 tests, all pass
- `scripts/test_live_flow.py` — exists, syntax valid, contains `labs.google`
- Commits: 16a207e (Task 1), 6d7e765 (Task 2)
