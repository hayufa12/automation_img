---
phase: 03-flow-automation-and-file-processing
plan: 02
subsystem: files
tags: [pillow, image-processing, png, jpg, file-organization]

# Dependency graph
requires:
  - phase: 02-claude-automation
    provides: PromptRecord and sanitize_filename from backend/state.py
provides:
  - convert_png_to_jpg function (RGBA->RGB, quality=95, subsampling=0, deletes original)
  - process_downloaded_image function (sanitized filename, output_dir creation, JPG path return)
  - Pillow>=10.0.0 in requirements.txt
affects: [03-flow-automation-and-file-processing plan-03 (run_flow integration)]

# Tech tracking
tech-stack:
  added: [Pillow>=10.0.0]
  patterns: [TDD red-green cycle, PIL Image.convert("RGB") for RGBA transparency flattening]

key-files:
  created:
    - backend/services/files.py
    - tests/test_files.py
  modified:
    - backend/requirements.txt

key-decisions:
  - "convert_png_to_jpg deletes source PNG after successful write (png_path.unlink()) — keeps temp download area clean"
  - "quality=95, subsampling=0 for maximum JPEG fidelity as required by Adobe Stock"
  - "process_downloaded_image calls output_dir.mkdir(parents=True, exist_ok=True) — tolerates missing parent dirs"

patterns-established:
  - "Image conversion pattern: open -> convert('RGB') -> save(format='JPEG', quality=95, subsampling=0) -> unlink source"
  - "Output path pattern: output_dir / (sanitize_filename(record.title) + '.jpg')"

requirements-completed: [FILE-01, FILE-02, FILE-03, FILE-04, FILE-05]

# Metrics
duration: 5min
completed: 2026-03-27
---

# Phase 3 Plan 02: File Processing Module Summary

**Pillow-based PNG-to-JPG conversion with RGBA flattening (quality=95, subsampling=0), sanitized filename from PromptRecord title, and automatic output_dir creation**

## Performance

- **Duration:** 5 min
- **Started:** 2026-03-27T13:36:35Z
- **Completed:** 2026-03-27T13:41:00Z
- **Tasks:** 1 (TDD — 2 commits: test + feat)
- **Files modified:** 3

## Accomplishments

- TDD RED: 6 unit tests written covering JPEG validity, mode, original deletion, filename sanitization, return type, and output directory placement
- TDD GREEN: `convert_png_to_jpg` and `process_downloaded_image` implemented — all 6 tests pass in 0.09s
- Pillow>=10.0.0 declared in requirements.txt; already installed in project environment

## Task Commits

Each task committed atomically via TDD workflow:

1. **Task 1 (RED): Failing tests** - `75a5582` (test)
2. **Task 1 (GREEN): Implementation + requirements.txt** - `1aadff6` (feat)

## Files Created/Modified

- `backend/services/files.py` - PNG-to-JPG conversion utilities (convert_png_to_jpg, process_downloaded_image)
- `tests/test_files.py` - 6 unit tests for file processing functions
- `backend/requirements.txt` - Added Pillow>=10.0.0

## Decisions Made

- `png_path.unlink()` after successful JPEG write — keeps download temp dir clean, conversion is atomic
- `quality=95, subsampling=0` — maximum fidelity for Adobe Stock upload requirements
- `output_dir.mkdir(parents=True, exist_ok=True)` inside `process_downloaded_image` — tolerates missing parent directories without caller needing to pre-create them

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- `backend/services/files.py` is ready for import by Plan 03 (run_flow automation)
- `process_downloaded_image(png_path, record, output_dir)` is the call site Plan 03 needs after each successful Flow download
- All FILE-01 through FILE-05 requirements are satisfied

---
*Phase: 03-flow-automation-and-file-processing*
*Completed: 2026-03-27*
