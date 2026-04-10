# Roadmap: Microstock Automation Tool

## Overview

Five phases build the pipeline in strict dependency order: prove CDP and browser attachment before writing automation code, then build Claude automation, then Flow image generation and file processing, then wire everything together behind a FastAPI backend, and finally deliver the React dashboard. Each phase is a coherent vertical slice that can be verified independently. At the end of Phase 5, the user submits a topic from a web dashboard and receives a ready-to-upload folder of renamed JPG images and a metadata CSV — with no manual steps between.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation** - Project scaffolding, Chrome CDP connection, tab discovery, and download behavior validation
- [ ] **Phase 2: Claude Automation** - Two-turn web research + prompt generation via Claude.ai tab, JSON state persistence for pipeline resume (replanning in progress 2026-03-26)
- [x] **Phase 3: Flow Automation and File Processing** - Image generation via Flow tab, download, PNG-to-JPG conversion, and output organization (completed 2026-03-27)
- [x] **Phase 4: Pipeline Orchestration and Backend** - Full run orchestrator, FastAPI API with SSE, run management, and abort/cancel (completed 2026-04-01)
- [x] **Phase 5: Dashboard** - React/Next.js dashboard with run trigger, live status log, prompt preview, output listing, and settings (gap closure in progress 2026-04-03) (completed 2026-04-03)

## Phase Details

### Phase 1: Foundation
**Goal**: The project is scaffolded and Chrome CDP attachment is proven — tab discovery works, download routing works, and errors are reported cleanly
**Depends on**: Nothing (first phase)
**Requirements**: SETUP-01, SETUP-02, SETUP-03, SETUP-04
**Success Criteria** (what must be TRUE):
  1. Running the setup utility against a Chrome instance with a Claude.ai tab and a Flow tab open returns both tabs successfully identified by URL
  2. Running the setup utility against a Chrome instance that is not running (or lacks the expected tabs) displays a clear, actionable error message — no stack traces
  3. The Chrome debug port is configurable without editing source code (settings file or environment variable)
  4. A test script can route a CDP-triggered download to a specified output directory using `Page.setDownloadBehavior` — download lands in the right place
**Plans:** 2 plans
Plans:
- [x] 01-01-PLAN.md — Scaffold monorepo, config, test infrastructure, Chrome launcher
- [x] 01-02-PLAN.md — Implement CDP connection, tab discovery, status endpoint, all tests green

### Phase 2: Claude Automation
**Goal**: The system can drive the Claude.ai tab to produce exactly 10 research-informed image prompts via a two-turn web research conversation, a metadata CSV structure, and a persisted JSON state file — ready to hand off to image generation
**Depends on**: Phase 1
**Requirements**: RSCH-01, RSCH-02, RSCH-03, RSCH-04, RSCH-05
**Success Criteria** (what must be TRUE):
  1. After submitting a niche research prompt (Turn 1), the system waits for Claude's full streaming response before submitting the generation prompt (Turn 2) — no partial reads between turns
  2. The system extracts exactly 10 image prompts from Claude's Turn 2 output; each prompt includes 16:9 landscape orientation, no visible faces, camera model, shot type, lens, lighting, place, subjects, and objects
  3. Each prompt is paired with an Adobe Stock standard title that will become the filename
  4. A metadata CSV structure is generated with Filename (.jpg), Title, Keywords (exactly 50), Category, and Releases (empty) columns
  5. A JSON state file containing all 10 prompts and CSV data is written to disk before image generation begins; a re-run after interruption reads this file and does not call Claude again
**Plans:** 3 plans
Plans:
- [ ] 02-01-PLAN.md — Two-turn prompt templates (build_research_prompt, build_generation_prompt), remove Prompt from CSV fieldnames, fix test_state.py header assertion
- [ ] 02-02-PLAN.md — Update run_research to two-turn flow with style and elements parameters
- [ ] 02-03-PLAN.md — Update test_research.py for two-turn mocks, add research feed-through test, wire STYLE/ELEMENTS into test_live.py

### Phase 3: Flow Automation and File Processing
**Goal**: The system can submit each of the 10 prompts to Flow, wait for generation, download the 2k image, convert it, rename it, and place it in the correct output folder — producing a complete set of 10 named JPGs and a metadata CSV
**Depends on**: Phase 2
**Requirements**: IMGN-01, IMGN-02, IMGN-03, IMGN-04, IMGN-05, FILE-01, FILE-02, FILE-03, FILE-04, FILE-05
**Success Criteria** (what must be TRUE):
  1. After a pipeline run, the `./output/{topic_slug}/` folder contains exactly 10 JPG files, each named with the Adobe Stock standard title from the metadata CSV
  2. Each downloaded PNG is converted to JPG with RGBA-to-RGB conversion, quality=95, subsampling=0 — resulting files open correctly in image viewers with no color artifacts
  3. Filenames contain no characters invalid on Windows (no `\`, `/`, `:`, `*`, `?`, `"`, `<`, `>`, `|`)
  4. The metadata CSV is written to the same output subfolder as the images
  5. On a re-run after partial failure (some images already generated), the system skips already-completed prompts and resumes from where it left off
**Plans:** 3/3 plans complete
Plans:
- [ ] 03-01-PLAN.md — Flow selectors discovery, flow_selectors.py, flow_chat.py automation module + tests
- [ ] 03-02-PLAN.md — File processing module (PNG-to-JPG conversion, renaming, output organization) + tests
- [ ] 03-03-PLAN.md — run_flow orchestrator service (idempotency, retry, progress, CSV write) + live test script

### Phase 4: Pipeline Orchestration and Backend
**Goal**: The complete pipeline runs end-to-end as a single API call — all stages are wired in sequence, status events stream out in real time, one-run-at-a-time is enforced, and the user can abort a run in progress
**Depends on**: Phase 3
**Requirements**: ORCH-01, ORCH-02, ORCH-03, ORCH-04
**Success Criteria** (what must be TRUE):
  1. A POST to `/api/run` with topic, niche, and optional notes triggers the full pipeline (research → prompts → image generation → file processing) without any additional user action
  2. A GET to `/api/run/{id}/stream` returns a live SSE stream with one event per pipeline step — a client connecting mid-run sees the current step and all subsequent steps
  3. Submitting a second run while one is in progress returns HTTP 409 with a clear message
  4. Sending a cancel request while a run is in progress stops the pipeline cleanly — no orphaned processes, no partial files left without the JSON state being updated
**Plans:** 2/2 plans complete
Plans:
- [ ] 04-01-PLAN.md — Run manager module, Pydantic models, cancel_event in run_flow, unit tests
- [ ] 04-02-PLAN.md — FastAPI endpoints (POST /api/run, GET /api/run/{id}/stream, POST /api/run/{id}/cancel), HTTP tests

### Phase 5: Dashboard
**Goal**: A user can open the web dashboard, configure Chrome settings once, submit a topic and see live pipeline progress, review and approve the 10 prompts before image generation, and download the metadata CSV when the run completes — all from the browser
**Depends on**: Phase 4
**Requirements**: DASH-01, DASH-02, DASH-03, DASH-04, DASH-05, DASH-06, DASH-07, DASH-08, PREV-01, PREV-02
**Success Criteria** (what must be TRUE):
  1. The run form accepts topic, niche, and special requests; the submit button is disabled while a run is active, preventing duplicate submissions
  2. During a run, the dashboard displays a live step-by-step log showing the current step and per-image progress counter ("Generating image N/10") — the screen is never blank or unresponsive during a 10-minute run
  3. After Claude generates prompts, the dashboard pauses and shows all 10 prompts for review; the user can approve them to proceed to image generation, or request regeneration
  4. Errors display with the step name and failure reason — the user knows exactly which step failed and why
  5. After a run completes, the dashboard lists all output files with filenames and sizes, and provides a working download link for the metadata CSV
  6. The settings panel allows changing the Chrome debug port without editing any source file; the new value persists across page reloads
**Plans:** 3/3 plans complete
Plans:
- [x] 05-01-PLAN.md — Backend endpoints: approval gate, settings CRUD, outputs listing
- [x] 05-02-PLAN.md — Next.js frontend: run form, SSE log, prompt review, output panel, settings modal
- [ ] 05-03-PLAN.md — Gap closure: fix SSE proxy URL, add CSV download link (DASH-07)

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation | 2/2 | Complete | 2026-03-25 |
| 2. Claude Automation | 0/3 | Replanning | - |
| 3. Flow Automation and File Processing | 3/3 | Complete   | 2026-03-27 |
| 4. Pipeline Orchestration and Backend | 2/2 | Complete   | 2026-04-01 |
| 5. Dashboard | 3/3 | Complete   | 2026-04-03 |
