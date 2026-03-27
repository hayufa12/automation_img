---
phase: 03-flow-automation-and-file-processing
plan: 01
subsystem: automation
tags: [playwright, browser-automation, flow-google, dom-selectors, async, pytest]

# Dependency graph
requires:
  - phase: 02-claude-automation
    provides: "claude_chat.py and selectors.py patterns that flow_chat.py mirrors"
provides:
  - "scripts/discover_flow_selectors.py — standalone live DOM inspector for Flow by Google tab"
  - "backend/automation/flow_selectors.py — 4 FLOW_* selector constants (placeholder, to be verified)"
  - "backend/automation/flow_chat.py — submit_prompt, wait_for_new_image, trigger_download async functions"
  - "tests/test_flow_chat.py — 7 unit tests covering all three flow_chat functions"
affects: [03-02-file-processing, 03-03-orchestration, research-service]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Placeholder selectors with PLACEHOLDER comment — single file to update after live DOM discovery"
    - "wait_for_function with JS f-string embedding selector — polls DOM every 1s for image appearance"
    - "side_effect list in tests for locator calls — separate mocks per selector in trigger_download tests"

key-files:
  created:
    - scripts/discover_flow_selectors.py
    - backend/automation/flow_selectors.py
    - backend/automation/flow_chat.py
    - tests/test_flow_chat.py
  modified: []

key-decisions:
  - "FLOW_IMAGE_SELECTOR embedded in JS f-string for wait_for_function — avoids passing separate arg for selector"
  - "PLACEHOLDER comments in flow_selectors.py mark all 4 constants as unverified pending live DOM run"
  - "trigger_download uses .last on image locator — gets newest generated image without counting"

patterns-established:
  - "Discovery script pattern: connect_over_cdp, find tab by URL fragment, evaluate JS categories"
  - "flow_chat mirrors claude_chat — same Page arg, same wait_for visible before interact, same press Enter"

requirements-completed: [IMGN-01, IMGN-02, IMGN-03]

# Metrics
duration: recovered (previously committed)
completed: 2026-03-27
---

# Phase 3 Plan 01: Flow Browser Automation Module Summary

**Playwright DOM interaction layer for Flow by Google — submit_prompt, wait_for_new_image, trigger_download with 7 passing unit tests and a live discovery script**

## Performance

- **Duration:** recovered from prior session (commits exist)
- **Started:** 2026-03-27
- **Completed:** 2026-03-27
- **Tasks:** 2
- **Files modified:** 4 created

## Accomplishments
- Created standalone Flow DOM discovery script mirroring discover_selectors.py pattern — connects via CDP, finds labs.google tab, prints input/image/button/download elements
- Created flow_selectors.py with 4 FLOW_* placeholder constants with clear verification instructions
- Created flow_chat.py with 3 async functions (submit_prompt, wait_for_new_image, trigger_download) mirroring claude_chat.py architecture
- All 7 unit tests pass — covers fill/press order, wait_for visible before fill, wait_for_function args, hover on .last, dots menu wait and click, download option wait and click

## Task Commits

Each task was committed atomically:

1. **Task 1: Create Flow selector discovery script and selectors module** - `39bb7c7` (feat)
2. **Task 2: Create flow_chat.py tests (RED)** - `4f99ce1` (test)
3. **Task 2: Create flow_chat.py module (GREEN)** - `40d2f7b` (feat)

## Files Created/Modified
- `scripts/discover_flow_selectors.py` - Standalone live DOM inspector for labs.google Flow tab
- `backend/automation/flow_selectors.py` - 4 FLOW_* selector constants (PLACEHOLDER, pending live verification)
- `backend/automation/flow_chat.py` - submit_prompt, wait_for_new_image, trigger_download async functions
- `tests/test_flow_chat.py` - 7 unit tests for all three flow_chat functions

## Decisions Made
- FLOW_IMAGE_SELECTOR embedded directly in JS f-string for wait_for_function — the selector value is known at call time so no need for a JS arg; simpler than passing it as a separate parameter
- All 4 selector constants marked PLACEHOLDER pending a live DOM run with discover_flow_selectors.py
- trigger_download uses `.last` on the image locator to always target the newest generated image

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required. Note: flow_selectors.py placeholder values must be verified against live DOM before end-to-end automation works. Run `python scripts/discover_flow_selectors.py` after opening labs.google.com/flow in Chrome debug session.

## Next Phase Readiness
- flow_chat.py DOM interaction layer is complete and tested — ready for Plan 03-03 orchestration
- flow_selectors.py placeholder constants must be verified via live DOM inspection before Plan 03-03 integration testing
- 03-02 file processing module already complete (committed in parallel)

---
*Phase: 03-flow-automation-and-file-processing*
*Completed: 2026-03-27*
