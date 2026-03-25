---
phase: 02-claude-automation
plan: 03
subsystem: automation
tags: [playwright, pydantic, research, prompts, claude-ai, microstock, adobe-stock]

# Dependency graph
requires:
  - phase: 02-claude-automation/02-01
    provides: submit_message, wait_for_streaming_complete, extract_last_response from claude_chat.py
  - phase: 02-claude-automation/02-02
    provides: PipelineState, PromptRecord, write_state, read_state, write_csv from state.py
provides:
  - build_research_prompt and build_generation_prompt templates in backend/automation/prompts.py
  - parse_prompts function extracting exactly 10 structured dicts from Claude numbered output
  - run_research async orchestration with idempotency guard, two-turn Claude flow, state and CSV persistence
affects: [03-image-generation, 04-pipeline-orchestration]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - regex lookahead split for numbered block parsing
    - two-turn Claude conversation pattern (research then generation)
    - idempotency guard via read_state before any Claude calls
    - keyword count enforcement (pad with stock-N / truncate to 50)

key-files:
  created:
    - backend/automation/prompts.py
    - backend/services/__init__.py
    - backend/services/research.py
    - tests/test_research.py
  modified: []

key-decisions:
  - "regex lookahead split (re.split with positive lookahead) for numbered block parsing — preserves block boundaries without consuming delimiters"
  - "keywords split on ', ' with fallback to ',' — handles Claude output variation without failing"
  - "keyword padding uses stock-N placeholder names with warning log — keeps PromptRecord schema valid even when Claude under-generates"
  - "parse_prompt_with_title exported as public function — enables downstream testing and reuse"

patterns-established:
  - "Numbered block parsing: re.split(r'(?m)(?=^\\s*\\d+\\.\\s)', text) to split Claude lists without consuming delimiters"
  - "Idempotency guard pattern: read_state first, return early if len(existing.prompts) == 10"
  - "TDD commit sequence: test(RED) -> feat(GREEN) for each unit-tested service"

requirements-completed: [RSCH-01, RSCH-02, RSCH-03, RSCH-04, RSCH-05]

# Metrics
duration: 3min
completed: 2026-03-25
---

# Phase 2 Plan 03: Research Service Summary

**Two-turn Claude.ai research pipeline with regex prompt parsing, idempotency guard, and 10-keyword-validated PromptRecord persistence**

## Performance

- **Duration:** 3 min
- **Started:** 2026-03-25T09:14:19Z
- **Completed:** 2026-03-25T09:17:50Z
- **Tasks:** 2 (1 standard + 1 TDD)
- **Files modified:** 4 created

## Accomplishments

- Prompt templates module with research and generation prompts covering all RSCH-03 fields (16:9, no faces, camera, lens, lighting, place, subjects, objects, 50 keywords)
- parse_prompts regex parser that raises ValueError for any count != 10, with field extraction for prompt text, title, keywords list, and category
- run_research async orchestration: idempotency guard, two Claude turns, keyword count enforcement (pad/truncate), state.json and metadata.csv persistence
- 8 unit tests covering parsing edge cases and orchestration mocking; full suite 34/34 green

## Task Commits

Each task was committed atomically:

1. **Task 1: Create prompt templates module** - `4459597` (feat)
2. **Task 2 RED: Add failing tests for research service** - `0457c90` (test)
3. **Task 2 GREEN: Implement research service** - `e32b8ac` (feat)

**Plan metadata:** (docs commit follows)

_Note: Task 2 used TDD — test commit precedes implementation commit_

## Files Created/Modified

- `backend/automation/prompts.py` - build_research_prompt and build_generation_prompt templates
- `backend/services/__init__.py` - Empty package init
- `backend/services/research.py` - parse_prompt_with_title, parse_prompts, run_research
- `tests/test_research.py` - 8 unit tests for parsing and orchestration

## Decisions Made

- regex lookahead split for numbered block parsing — `re.split(r'(?m)(?=^\s*\d+\.\s)', text)` preserves block boundaries without consuming delimiters
- keywords split on `", "` with fallback to `","` — handles Claude output variation without failing
- keyword padding uses `stock-N` placeholder names with warning log — keeps PromptRecord schema valid even when Claude under-generates keywords
- `parse_prompt_with_title` exported as public function — enables downstream testing and reuse by Phase 3

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Research pipeline complete: topic + niche in, 10 PromptRecord objects + state.json + metadata.csv out
- Phase 3 (image generation) can import `run_research` from `backend.services.research` and consume the returned PipelineState directly
- Idempotency guard means Phase 3 can call run_research on every pipeline boot without re-invoking Claude

## Self-Check: PASSED

- backend/automation/prompts.py: FOUND
- backend/services/__init__.py: FOUND
- backend/services/research.py: FOUND
- tests/test_research.py: FOUND
- .planning/phases/02-claude-automation/02-03-SUMMARY.md: FOUND
- Commit 4459597 (feat: prompt templates): FOUND
- Commit 0457c90 (test: failing tests): FOUND
- Commit e32b8ac (feat: research service): FOUND

---
*Phase: 02-claude-automation*
*Completed: 2026-03-25*
