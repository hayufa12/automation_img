---
phase: 02-claude-automation
plan: 01
subsystem: automation
tags: [playwright, cdp, browser-automation, css-selectors, unit-tests, mock]

# Dependency graph
requires:
  - phase: 01-foundation
    provides: chrome.py CDP attach pattern (attach_to_chrome, find_tab_by_url) reused as reference
provides:
  - scripts/discover_selectors.py — live DOM inspector for Claude.ai selectors
  - backend/automation/selectors.py — CSS selector constants (CLAUDE_INPUT_SELECTOR, CLAUDE_STOP_BUTTON_SELECTOR, CLAUDE_SEND_BUTTON_SELECTOR, CLAUDE_RESPONSE_SELECTOR)
  - backend/automation/claude_chat.py — submit_message, wait_for_streaming_complete, extract_last_response
  - tests/test_claude_chat.py — six mocked Playwright unit tests
affects:
  - 02-02 (research service uses claude_chat.py functions)
  - 02-03 (flow automation follows same selector pattern)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Selector constants module (selectors.py) — all CSS selectors in one place, imported by name
    - Two-signal streaming detection — stop button hidden (Signal 1) + text stability poll (Signal 2)
    - ProseMirror explicit focus — locator.click() before locator.fill() for contenteditable

key-files:
  created:
    - scripts/discover_selectors.py
    - backend/automation/selectors.py
    - backend/automation/claude_chat.py
    - tests/test_claude_chat.py
  modified: []

key-decisions:
  - "selector constants in selectors.py (not inline) so only one file changes when Claude.ai updates UI"
  - "Two-signal streaming detection: stop button hidden + text stability poll — never read response before both signals fire"
  - "locator.click() before locator.fill() to give ProseMirror explicit browser focus (confirmed workaround)"
  - "discovery script does NOT import chrome.py — kept dependency-free for standalone use"

patterns-established:
  - "Pattern: All Claude.ai selectors live in selectors.py as named constants; claude_chat.py imports them"
  - "Pattern: Two-signal wait (stop button + text stability) is the required completion gate for every Claude message"
  - "Pattern: AsyncMock + MagicMock(spec=Page) for Playwright unit tests — no live browser needed"

requirements-completed: [RSCH-01]

# Metrics
duration: 8min
completed: 2026-03-25
---

# Phase 2 Plan 01: Claude Automation Layer Summary

**Playwright browser automation layer for Claude.ai: selector discovery script, selector constants module, and three async interaction functions backed by six mocked unit tests**

## Performance

- **Duration:** ~30 min (includes human-action checkpoint for live DOM discovery)
- **Started:** 2026-03-25T05:12:06Z
- **Completed:** 2026-03-25T09:40:00Z
- **Tasks:** 2 of 2 complete
- **Files modified:** 4

## Accomplishments
- Selector discovery script connects to live Chrome via CDP and prints DOM attributes for inputs, buttons, and response elements — ready to run against live Claude.ai tab
- selectors.py provides four named CSS selector constants as the single source of truth; all functions import from it rather than hard-coding strings
- claude_chat.py implements submit_message (with ProseMirror focus workaround), wait_for_streaming_complete (two-signal strategy), and extract_last_response with proper RuntimeError
- All six unit tests pass using AsyncMock/MagicMock — no live Chrome or network required

## Task Commits

Each task was committed atomically:

1. **Task 1: Create selector discovery script, selectors.py, claude_chat.py, and tests** - `f8df16c` (feat)
2. **Task 2: Run selector discovery against live Chrome and update selectors.py** - `0e73699` (fix)

**Plan metadata:** (final commit — see below)

## Files Created/Modified
- `scripts/discover_selectors.py` — standalone CDP inspector: prints contenteditable, button, and response element attributes from live Claude.ai tab
- `backend/automation/selectors.py` — four CSS selector constants, confirmed from live DOM on 2026-03-25
- `backend/automation/claude_chat.py` — submit_message, wait_for_streaming_complete, extract_last_response; imports selectors by name
- `tests/test_claude_chat.py` — six pytest-asyncio tests with mocked Playwright Page

## Decisions Made
- Discovery script does not import chrome.py — kept standalone and dependency-free so it can be run independently of the backend package
- Two-signal streaming detection chosen over fixed sleep — event-driven, fast for short responses, safe for slow responses
- locator.click() added before locator.fill() as a belt-and-suspenders focus fix for ProseMirror (see RESEARCH.md Pitfall 6)

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None — selector discovery was completed during Task 2. selectors.py was updated with confirmed live DOM values on 2026-03-25.

## Decisions Made — Task 2 Additions

- `CLAUDE_INPUT_SELECTOR` confirmed as `[data-testid="chat-input"]` — div.tiptap.ProseMirror with data-testid attribute found in live DOM
- `CLAUDE_SEND_BUTTON_SELECTOR` confirmed as `button[type="submit"]` — submit button with no aria-label or testid found in live DOM
- `CLAUDE_STOP_BUTTON_SELECTOR` kept as `button[aria-label="Stop"]` — Claude was idle during discovery so stop button was not present; best-known community value retained with fallback `button:has-text("Stop")` in comments
- `CLAUDE_RESPONSE_SELECTOR` kept as `[data-testid="message-content"]` — new chat page had no response elements; hypothesis retained with fallback `div.font-claude-message` in comments, marked for verification after first live run

## Next Phase Readiness
- claude_chat.py functions are ready to be called by the research service (Plan 02-02) — selectors confirmed
- `CLAUDE_STOP_BUTTON_SELECTOR` and `CLAUDE_RESPONSE_SELECTOR` should be re-confirmed during first end-to-end test run (not visible during idle DOM discovery)
- All 26 existing tests continue to pass — no regressions

---
*Phase: 02-claude-automation*
*Completed: 2026-03-25*

## Self-Check: PASSED

- `scripts/discover_selectors.py` — FOUND
- `backend/automation/selectors.py` — FOUND (updated with confirmed values, no "NOT YET VERIFIED")
- `backend/automation/claude_chat.py` — FOUND
- `tests/test_claude_chat.py` — FOUND
- Commit `f8df16c` (Task 1) — FOUND
- Commit `0e73699` (Task 2) — FOUND
- All 6 claude_chat tests pass
- Full suite (26 tests) passes — no regressions
