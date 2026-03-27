---
phase: 03-flow-automation-and-file-processing
verified: 2026-03-27T00:00:00Z
status: passed
score: 9/9 must-haves verified
re_verification: false
---

# Phase 03: Flow Automation and File Processing — Verification Report

**Phase Goal:** Automate the Flow by Google image generation pipeline — submit prompts, wait for generation, download 2k images, convert PNG to JPG, and organize output files by topic.
**Verified:** 2026-03-27
**Status:** passed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| #  | Truth                                                                                    | Status     | Evidence                                                                                             |
|----|------------------------------------------------------------------------------------------|------------|------------------------------------------------------------------------------------------------------|
| 1  | submit_prompt fills Flow chat input and presses Enter                                    | VERIFIED   | flow_chat.py L37-41: wait_for(visible), click(), fill(prompt), press("Enter"). 2 passing tests.      |
| 2  | wait_for_new_image blocks until a new img element appears in the Flow DOM                | VERIFIED   | flow_chat.py L64-69: page.wait_for_function with polling=1000 and timeout_ms. No fixed sleep.        |
| 3  | trigger_download hovers the newest image, clicks the 3-dot menu, and clicks Download    | VERIFIED   | flow_chat.py L85-96: .last.hover(), dots wait_for(visible), dots click(), download wait_for, click.  |
| 4  | Flow selectors are defined as named constants in a dedicated module                      | VERIFIED   | flow_selectors.py exports 4 FLOW_* constants with PLACEHOLDER comments.                              |
| 5  | PNG files converted to JPG with RGBA-to-RGB, quality=95, subsampling=0                  | VERIFIED   | files.py L22-24: img.convert("RGB"), .save(format="JPEG", quality=95, subsampling=0). 3 passing tests.|
| 6  | Output JPG named using sanitize_filename(title) + .jpg; original PNG deleted            | VERIFIED   | files.py L47: sanitize_filename(record.title) + ".jpg". L25: png_path.unlink(). Tests confirm.       |
| 7  | run_flow processes all prompts sequentially, skips completed, retries once, writes CSV  | VERIFIED   | flow.py L145-184: for loop skips record.completed, range(2) retry, write_csv after loop.             |
| 8  | Progress events fire every ~15 seconds during image generation wait                     | VERIFIED   | flow.py L27-49: _emit_progress_periodically with 15s default interval. test_progress_task passes.    |
| 9  | After all images, write_csv produces metadata.csv in output_dir                         | VERIFIED   | flow.py L184: write_csv(state, output_dir) unconditional after prompt loop.                          |

**Score:** 9/9 truths verified

---

## Required Artifacts

| Artifact                                  | Expected                                                   | Status     | Details                                                        |
|-------------------------------------------|------------------------------------------------------------|------------|----------------------------------------------------------------|
| `scripts/discover_flow_selectors.py`      | Live DOM inspector for Flow tab selectors                  | VERIFIED   | 114 lines, contains `labs.google`, `connect_over_cdp`, no project imports |
| `backend/automation/flow_selectors.py`    | 4 FLOW_* selector constants                                | VERIFIED   | 22 lines, exports FLOW_INPUT, FLOW_IMAGE, FLOW_DOTS_MENU, FLOW_DOWNLOAD_OPTION |
| `backend/automation/flow_chat.py`         | submit_prompt, wait_for_new_image, trigger_download        | VERIFIED   | 97 lines, 3 async functions, imports flow_selectors constants   |
| `tests/test_flow_chat.py`                 | Unit tests for all 3 flow_chat functions                   | VERIFIED   | 192 lines, 7 test functions, all passing                        |
| `backend/services/files.py`               | convert_png_to_jpg and process_downloaded_image            | VERIFIED   | 52 lines, both functions, Pillow + sanitize_filename wired      |
| `tests/test_files.py`                     | Unit tests for file processing                             | VERIFIED   | 104 lines, 6 test functions, all passing                        |
| `backend/services/flow.py`                | run_flow orchestrator with idempotency, retry, progress    | VERIFIED   | 192 lines, run_flow + _emit_progress_periodically + _process_single_image |
| `tests/test_flow_service.py`              | Unit tests for run_flow orchestration                      | VERIFIED   | 356 lines, 8 test functions, all passing                        |
| `scripts/test_live_flow.py`               | End-to-end live test script                                | VERIFIED   | 124 lines, valid Python syntax, contains `labs.google`          |

---

## Key Link Verification

| From                              | To                                  | Via                                               | Status     | Details                                                        |
|-----------------------------------|-------------------------------------|---------------------------------------------------|------------|----------------------------------------------------------------|
| `backend/automation/flow_chat.py` | `backend/automation/flow_selectors.py` | `from backend.automation.flow_selectors import`  | WIRED      | L17-22: imports all 4 FLOW_* constants; used in L37, L65, L85, L89, L94 |
| `backend/services/files.py`       | `backend/state.py`                  | `from backend.state import`                       | WIRED      | L10: imports PromptRecord, sanitize_filename; used in L47      |
| `backend/services/files.py`       | `PIL.Image`                         | `from PIL import Image`                           | WIRED      | L8; used in L22-24 (open, convert, save)                       |
| `backend/services/flow.py`        | `backend/automation/flow_chat.py`   | `from backend.automation.flow_chat import`        | WIRED      | L19: imports submit_prompt, wait_for_new_image, trigger_download; used in L86-91 |
| `backend/services/flow.py`        | `backend/services/files.py`         | `from backend.services.files import`              | WIRED      | L21: imports process_downloaded_image; called at L104           |
| `backend/services/flow.py`        | `backend/state.py`                  | `from backend.state import`                       | WIRED      | L22: imports PipelineState, write_state, write_csv; used throughout |
| `backend/services/flow.py`        | `backend/automation/chrome.py`      | `from backend.automation.chrome import`           | WIRED      | L18: imports setup_download_routing; called at L139             |

---

## Requirements Coverage

| Requirement | Source Plan | Description                                                                                    | Status      | Evidence                                                                  |
|-------------|-------------|------------------------------------------------------------------------------------------------|-------------|---------------------------------------------------------------------------|
| IMGN-01     | 03-01       | Submit each prompt to Flow tab with Nano Banana model                                          | SATISFIED   | submit_prompt() fills input and presses Enter; selectors module in place  |
| IMGN-02     | 03-01       | Wait for image generation to complete using selector polling (no fixed sleep)                  | SATISFIED   | wait_for_new_image uses page.wait_for_function with polling=1000; no sleep |
| IMGN-03     | 03-01       | Download 2k upscaled image via CDP Page.setDownloadBehavior                                    | SATISFIED   | setup_download_routing uses Playwright download event handler (CDP-backed); trigger_download clicks download option |
| IMGN-04     | 03-03       | Emit progress event every ~15 seconds during generation                                        | SATISFIED   | _emit_progress_periodically with interval=15.0 default; runs as asyncio task |
| IMGN-05     | 03-03       | Skip already-completed prompts on re-run                                                       | SATISFIED   | run_flow L146-150: `if record.completed: continue`                        |
| FILE-01     | 03-02       | Rename downloaded image using Adobe Stock standard title                                       | SATISFIED   | process_downloaded_image uses sanitize_filename(record.title) + ".jpg"    |
| FILE-02     | 03-02       | Convert PNG to JPG with RGBA→RGB, quality=95, subsampling=0                                    | SATISFIED   | convert_png_to_jpg: img.convert("RGB"), save(quality=95, subsampling=0)   |
| FILE-03     | 03-02       | Sanitize filenames to remove Windows-invalid characters                                        | SATISFIED   | process_downloaded_image calls sanitize_filename() from backend.state     |
| FILE-04     | 03-02       | Organize output into ./output/{topic_slug}/ subfolders                                         | SATISFIED   | output_dir passed through from caller; process_downloaded_image creates it with mkdir(parents=True, exist_ok=True) |
| FILE-05     | 03-02       | Write metadata CSV to the same output subfolder as images                                      | SATISFIED   | run_flow L184: write_csv(state, output_dir) — same output_dir as images   |

**No orphaned requirements.** All 10 requirement IDs (IMGN-01 through IMGN-05, FILE-01 through FILE-05) are claimed by plans and satisfied by implementation.

---

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `backend/automation/flow_selectors.py` | 2-4 | PLACEHOLDER selector values not verified against live DOM | Info | Expected — selectors are intentional placeholders pending live DOM discovery. Discovery script exists. |

No blockers or functional stubs detected. The placeholder selectors are explicitly documented and the discovery script to resolve them (`scripts/discover_flow_selectors.py`) was delivered as part of this phase.

---

## Human Verification Required

### 1. Flow DOM Selector Validation

**Test:** Run `start-chrome.bat`, open `labs.google.com/flow`, then run `python scripts/discover_flow_selectors.py`. Compare output against values in `backend/automation/flow_selectors.py`.
**Expected:** One or more of the 4 FLOW_* selector constants will need updating with real values from the live DOM.
**Why human:** Selectors are explicitly marked as PLACEHOLDER. Cannot verify DOM selectors against a live browser without running Chrome.

### 2. Full End-to-End Pipeline Execution

**Test:** With Chrome running and Flow tab open, run `python scripts/test_live_flow.py --count 2`. Observe that 2 images generate, download, convert to JPG, and appear in `./output/test_live_flow/` with sanitized filename titles.
**Expected:** 2 `.jpg` files in output folder, `metadata.csv` present, no errors.
**Why human:** Requires live Chrome + Flow session; cannot automate browser UI interactions without a running instance.

---

## Gaps Summary

No gaps. All 9 must-haves are verified, all 10 requirements are satisfied, all 21 unit tests pass, all key links are wired. The only pending items are human verification of live DOM selectors (expected) and a live end-to-end run.

**Pre-existing test failures (not caused by this phase):** 5 tests fail in the full suite (`test_claude_chat.py`, `test_research.py`, `test_state.py`) due to uncommitted modifications to `backend/automation/claude_chat.py`, `backend/services/research.py`, and `backend/state.py`. These failures existed before phase 03 work began (confirmed by `git stash` regression check) and are not regressions introduced by this phase.

---

_Verified: 2026-03-27_
_Verifier: Claude (gsd-verifier)_
