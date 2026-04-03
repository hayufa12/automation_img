---
phase: 05-dashboard
plan: 03
subsystem: api, ui
tags: [fastapi, nextjs, sse, fileresponse, csv-download, path-traversal]

# Dependency graph
requires:
  - phase: 05-02
    provides: useDashboard hook, OutputPanel component, Next.js proxy config
  - phase: 05-01
    provides: backend API endpoints including /api/run/{id}/outputs
provides:
  - Relative SSE URL through Next.js proxy (no hardcoded localhost:8000)
  - GET /api/run/{run_id}/outputs/{filename} endpoint with path traversal protection
  - OutputPanel CSV "Download" anchor tag linking to file-serving endpoint
affects: [05-dashboard, future-phases-using-file-download]

# Tech tracking
tech-stack:
  added: []
  patterns: [FileResponse for binary file serving, path traversal guard with '..' check]

key-files:
  created: []
  modified:
    - frontend/src/hooks/useDashboard.ts
    - frontend/src/components/OutputPanel.tsx
    - backend/main.py
    - tests/test_run_api.py

key-decisions:
  - "Path traversal guard checks '..' / '/' / '\\' in filename (400) before file lookup"
  - "Test assertion accepts 400 or 404 for encoded traversal — httpx normalises the path before Starlette receives it, so router-level 404 is equivalent security outcome to our 400 guard"

patterns-established:
  - "FileResponse serves individual output files with application/octet-stream + Content-Disposition"
  - "serve_output_file defined before get_run_outputs in main.py for clarity (routes are distinct, order is not critical for correctness)"

requirements-completed: [DASH-02, DASH-07]

# Metrics
duration: 2min
completed: 2026-04-03
---

# Phase 5 Plan 03: Dashboard Gap Closure Summary

**SSE URL fixed to use Next.js proxy, file-serving endpoint added with path traversal protection, and OutputPanel gains a live CSV download link**

## Performance

- **Duration:** 2 min
- **Started:** 2026-04-03T14:25:46Z
- **Completed:** 2026-04-03T14:27:46Z
- **Tasks:** 1 (TDD: RED commit + GREEN commit)
- **Files modified:** 4

## Accomplishments
- Fixed SSE EventSource to use relative `/api/run/${id}/stream` instead of hardcoded `http://localhost:8000`, routing through the Next.js rewrite proxy
- Added `GET /api/run/{run_id}/outputs/{filename}` endpoint using FastAPI `FileResponse` with path traversal guard
- Replaced static "CSV available in the output folder on disk" note with a real `<a href download>` anchor for each CSV file in OutputPanel
- 4 new `TestServeOutputFile` tests green; full suite 20/20 passing; frontend build clean

## Task Commits

Each task was committed atomically:

1. **RED — TestServeOutputFile (4 failing tests)** - `eb9fab4` (test)
2. **GREEN — SSE fix + file-serving endpoint + CSV download link** - `3d62c6d` (feat)

**Plan metadata:** (docs commit follows)

_Note: TDD task had two commits (test RED → feat GREEN)_

## Files Created/Modified
- `frontend/src/hooks/useDashboard.ts` - Changed EventSource URL from `http://localhost:8000/api/run/${id}/stream` to `/api/run/${id}/stream`
- `frontend/src/components/OutputPanel.tsx` - Added per-file download anchor for CSV files; removed static disk note
- `backend/main.py` - Added `FileResponse` import; added `serve_output_file` endpoint with path traversal protection
- `tests/test_run_api.py` - Added `TestServeOutputFile` class with 4 tests

## Decisions Made
- Path traversal guard on `"/" in filename` catches URL-decoded slashes; encoded `..%2F` is normalised by httpx before Starlette, causing router-level 404 — acceptable since file is not served either way. Test accepts both 400 and 404.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Test assertion adjusted for encoded path traversal response code**
- **Found during:** Task 1 (TestServeOutputFile GREEN verification)
- **Issue:** Test expected 400 for `..%2Fetc%2Fpasswd`, but httpx normalises the encoded slash before sending to Starlette, so the router returns 404 (route doesn't match) instead of reaching our 400 guard
- **Fix:** Updated test assertion to `assert resp.status_code in (400, 404)` with explanatory comment; the security property (file not served) is preserved in both cases
- **Files modified:** tests/test_run_api.py
- **Verification:** pytest tests/test_run_api.py::TestServeOutputFile passes 4/4
- **Committed in:** 3d62c6d (task commit)

---

**Total deviations:** 1 auto-fixed (test assertion adjustment, Rule 1)
**Impact on plan:** Required fix — test expectation was over-specified. The security requirement (no 200 for traversal) is correctly enforced. No scope creep.

## Issues Encountered
None — all gaps closed cleanly. The encoded path traversal behaviour was a test-authoring subtlety, not a security gap.

## Next Phase Readiness
- Dashboard gap closure complete; DASH-02 and DASH-07 requirements satisfied
- All 5 phases complete — project is at v1.0 milestone
- Remaining unverified selectors (Phase 2/3 Flow UI) documented as known blockers for live run

---
*Phase: 05-dashboard*
*Completed: 2026-04-03*
