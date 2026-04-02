# Requirements: Microstock Automation Tool

**Defined:** 2026-03-24
**Core Value:** End-to-end automation from topic input to a ready-to-upload folder of renamed, formatted images and their metadata CSV — with zero manual steps between dashboard submit and output folder.

## v1 Requirements

### Setup & Connection

- [x] **SETUP-01**: User can configure Chrome debug port in a settings panel (no code edits required)
- [x] **SETUP-02**: System connects to a running Chrome instance via CDP (`--remote-debugging-port=9222`)
- [x] **SETUP-03**: System discovers the Claude.ai tab and Flow by Google tab by URL (not by index)
- [x] **SETUP-04**: System displays a clear error message if Chrome is not running or tabs are not found

### Research & Prompt Generation

- [x] **RSCH-01**: System submits a niche research prompt to the open Claude.ai tab and waits for streaming to fully complete before reading the response
- [x] **RSCH-02**: System submits a prompt-generation request to Claude.ai and extracts exactly 10 image prompts, each with a high-selling Adobe Stock standard title as the filename
- [x] **RSCH-03**: Each generated prompt specifies 16:9 landscape orientation, no visible faces, camera model, shot type, lens, lighting, place, subjects, and objects
- [x] **RSCH-04**: System generates a metadata CSV with columns: Filename (.jpg), Title, Keywords (exactly 50), Category, Releases (empty)
- [x] **RSCH-05**: System persists the 10 prompts and CSV data to a JSON state file before image generation begins (enables resume on failure)

### Image Generation

- [x] **IMGN-01**: System submits each prompt to the open Flow by Google tab with the Nano Banana Pro (or Nano Banana 2) model selected
- [x] **IMGN-02**: System waits for image generation to complete using `wait_for_selector` on the download button (no fixed sleep)
- [x] **IMGN-03**: System downloads the 2k upscaled image for each prompt via CDP `Page.setDownloadBehavior`
- [x] **IMGN-04**: System emits a progress event every ~15 seconds during generation so the dashboard does not appear frozen
- [x] **IMGN-05**: On re-run after partial failure, system detects already-completed prompts in the state file and skips them

### File Processing

- [x] **FILE-01**: System renames each downloaded image using the Adobe Stock standard title from the metadata CSV
- [x] **FILE-02**: System converts each image from PNG to JPG with RGBA→RGB conversion (Pillow, quality=95, subsampling=0)
- [x] **FILE-03**: System sanitizes filenames to remove characters invalid on Windows before writing any files
- [x] **FILE-04**: System organizes all output into `./output/{topic_slug}/` subfolders, one folder per pipeline run
- [x] **FILE-05**: System writes the metadata CSV to the same output subfolder as the images

### Pipeline Orchestration

- [x] **ORCH-01**: User can trigger a pipeline run by submitting topic, niche, and optional special requests from the dashboard
- [x] **ORCH-02**: System enforces one active run at a time (returns 409 if a run is already in progress)
- [x] **ORCH-03**: User can abort/cancel an in-progress run from the dashboard
- [x] **ORCH-04**: System streams real-time status events to the dashboard via SSE for every pipeline step

### Dashboard

- [x] **DASH-01**: Dashboard displays a run trigger form with topic, niche, and special requests fields; submit button is disabled during an active run
- [x] **DASH-02**: Dashboard displays a real-time step-by-step log via SSE as the pipeline executes
- [x] **DASH-03**: Dashboard shows per-image progress counter ("Generating image N/10") within the active generation step
- [x] **DASH-04**: Dashboard displays errors with step context (which step failed and why)
- [x] **DASH-05**: Dashboard has an abort/cancel button that cleanly stops the in-flight pipeline
- [x] **DASH-06**: Dashboard lists output files (filenames and sizes) after a run completes
- [x] **DASH-07**: Dashboard provides a download link for the metadata CSV after a run completes
- [x] **DASH-08**: Dashboard has a settings panel where user can set the Chrome debug port without editing code

### Prompt Preview

- [x] **PREV-01**: After Claude generates 10 prompts, system pauses and displays them in the dashboard for user review before starting image generation
- [x] **PREV-02**: User can approve prompts and proceed to image generation, or request regeneration from the dashboard

## v2 Requirements

### Run History

- **HIST-01**: Dashboard shows a history of past runs with topic, date, duration, and status
- **HIST-02**: System detects if the same topic has been run before and surfaces a warning

### Enhanced Output Preview

- **PREV-03**: Dashboard shows per-image thumbnail preview as each image downloads
- **PREV-04**: Dashboard has an output folder quick-open button that opens the OS file explorer

### Validation & Debug

- **VALD-01**: Dry-run mode validates Chrome connection and tab discovery without executing the pipeline
- **VALD-02**: Dashboard displays run duration estimates based on historical timing data

### Output Enhancements

- **OUTP-01**: System exports a per-run summary as a markdown file alongside the output images

## Out of Scope

| Feature | Reason |
|---------|--------|
| Adobe Stock upload automation | Risk of contributor account ban (ToS violation); user uploads manually |
| API-based Claude calls | Breaks session-reuse architecture; would require API key and separate billing |
| API-based image generation | Same as above; Flow is accessed via browser session only |
| Multi-user or auth layer | Single-user local tool by design; adding auth adds complexity with no benefit |
| Cloud / remote deployment | Fundamentally incompatible with CDP session reuse — Chrome must run locally |
| Batch queue (multiple topics) | One run at a time is correct for this use case; batch adds complexity |
| Mobile app | Web dashboard is local; no mobile use case |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SETUP-01 | Phase 1 | Complete (01-01) |
| SETUP-02 | Phase 1 | Complete (01-02) |
| SETUP-03 | Phase 1 | Complete (01-02) |
| SETUP-04 | Phase 1 | Complete (01-02) |
| RSCH-01 | Phase 2 | Complete |
| RSCH-02 | Phase 2 | Complete |
| RSCH-03 | Phase 2 | Complete |
| RSCH-04 | Phase 2 | Complete |
| RSCH-05 | Phase 2 | Complete |
| IMGN-01 | Phase 3 | Complete |
| IMGN-02 | Phase 3 | Complete |
| IMGN-03 | Phase 3 | Complete |
| IMGN-04 | Phase 3 | Complete |
| IMGN-05 | Phase 3 | Complete |
| FILE-01 | Phase 3 | Complete |
| FILE-02 | Phase 3 | Complete |
| FILE-03 | Phase 3 | Complete |
| FILE-04 | Phase 3 | Complete |
| FILE-05 | Phase 3 | Complete |
| ORCH-01 | Phase 4 | Complete |
| ORCH-02 | Phase 4 | Complete |
| ORCH-03 | Phase 4 | Complete |
| ORCH-04 | Phase 4 | Complete |
| DASH-01 | Phase 5 | Complete |
| DASH-02 | Phase 5 | Complete |
| DASH-03 | Phase 5 | Complete |
| DASH-04 | Phase 5 | Complete |
| DASH-05 | Phase 5 | Complete |
| DASH-06 | Phase 5 | Complete |
| DASH-07 | Phase 5 | Complete |
| DASH-08 | Phase 5 | Complete |
| PREV-01 | Phase 5 | Complete |
| PREV-02 | Phase 5 | Complete |

**Coverage:**
- v1 requirements: 34 total
- Mapped to phases: 34
- Unmapped: 0 ✓

---
*Requirements defined: 2026-03-24*
*Last updated: 2026-03-25 after 01-02 execution (SETUP-02, SETUP-03, SETUP-04 complete)*
