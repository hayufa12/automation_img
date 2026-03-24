# Project Research Summary

**Project:** Microstock Automation Tool (Automation_Ugi)
**Domain:** Browser automation pipeline — AI chat + image generation + local dashboard
**Researched:** 2026-03-24
**Confidence:** MEDIUM-HIGH

## Executive Summary

This project is a locally-run personal tool that automates a multi-step microstock content pipeline: use Claude.ai to research a niche and generate image prompts and metadata, use Flow by Google to generate images from those prompts, then convert and organize the output for Adobe Stock submission. The recommended approach is a thin Python backend (FastAPI + Playwright) paired with a Next.js dashboard, with all communication flowing through Server-Sent Events. The entire system runs on localhost, attaches to the user's existing Chrome session via the Chrome DevTools Protocol, and must never be adapted for cloud or multi-user deployment — the session-reuse design depends fundamentally on local execution.

The most critical implementation decision is how to attach to Chrome. Only Playwright's `connect_over_cdp()` can attach to a running user session without losing authentication cookies. This is the only path to reusing existing Claude.ai and Flow logins, and it is the load-bearing constraint for every other architectural choice. Everything else — SSE over WebSockets, asyncio.Queue for event relay, sequential image generation, single-process uvicorn — is a simplification that follows from the single-user-local-tool nature of the product.

The two highest-risk unknowns going into implementation are: (1) the actual HTML selectors for Flow by Google's generate/download buttons, which cannot be verified without inspecting the live UI, and (2) reliable detection of download completion when Playwright is attached via CDP rather than launching a fresh browser. Both must be resolved in Phase 1 before the main pipeline can be built. All other pitfalls are well-understood and have clear mitigations documented in PITFALLS.md.

---

## Key Findings

### Recommended Stack

The backend is Python 3.12 with FastAPI 0.135.x (for native SSE support via `EventSourceResponse`) and Playwright for CDP browser attachment. Pillow handles PNG-to-JPG conversion. All async coordination uses stdlib `asyncio` — no Redis, no Celery, no external broker. The frontend is Next.js 16.2 with React 19.2.1, TypeScript, Tailwind CSS v4, and the native browser `EventSource` API for SSE consumption. No additional npm packages are needed for state management or streaming.

See `STACK.md` for version pinning details, installation commands, and complete project layout.

**Core technologies:**
- **Python 3.12 + Playwright 1.49+**: Browser automation with CDP attach — the only library with `connect_over_cdp()` that reuses existing sessions
- **FastAPI 0.135.x**: HTTP API with native SSE via `EventSourceResponse`; single `asyncio` event loop with no thread pool
- **asyncio.Queue (stdlib)**: In-process event bus between Playwright pipeline and SSE stream — no external broker needed
- **Pillow 10.x+**: PNG-to-JPG conversion with mandatory RGBA-to-RGB conversion before JPEG save
- **Next.js 16.2 + React 19.2.1**: Dashboard framework; React 19.2.1 required (19.0.x/19.1.x have security CVEs)
- **Tailwind CSS v4**: Included in `create-next-app` defaults; zero additional config

### Expected Features

The MVP scope is deliberately narrow: make the pipeline runnable and observable. Everything that adds UX polish or workflow convenience is deferred until the pipeline is proven correct.

See `FEATURES.md` for the full feature dependency graph and detailed anti-feature rationale.

**Must have (table stakes):**
- Pipeline trigger form (topic, niche, notes) with submit button disabled during run
- Real-time step status via SSE — users will not tolerate polling or a blank screen during a 10-minute run
- Per-step progress indicator ("Generating image 4/10") within the active step
- Error display with step context — failures must name the step that broke
- Abort/cancel button that cleanly cancels the in-flight coroutine
- Output file listing with filenames and sizes after run completes
- Metadata CSV download link post-run
- Chrome debug port config surfaced in a settings panel (not requiring code edits)
- Graceful browser disconnect detection with a clear error message

**Should have (high-value differentiators, post-MVP):**
- Per-image thumbnail preview as images download
- Prompt + keyword preview before generation (two-phase run with user confirmation)
- Dry-run mode for first-time setup validation
- Run history with per-run timing data
- Duplicate topic detection from run history
- Output folder quick-open button (OS file explorer)

**Defer to v2+:**
- Run duration estimates (requires historical timing data)
- Per-run notes/tags
- Configurable model selection in UI
- Export run summary as markdown

**Explicit anti-features (never build):**
- Adobe Stock upload automation (ToS violation risk, account ban)
- API-based Claude or image generation calls (breaks session-reuse design, adds cost)
- Multi-user or auth layer (this is single-user local)
- Cloud/remote deployment (fundamentally incompatible with CDP session reuse)
- Batch queue for multiple topics (adds complexity; one run at a time is correct)

### Architecture Approach

The architecture is a three-layer local stack: React dashboard talks to FastAPI via HTTP POST to start a run and SSE GET to stream status; FastAPI spawns the Playwright pipeline as an asyncio background task and relays events via `asyncio.Queue`; the Playwright orchestrator sequentially coordinates four stages (research, prompt generation, image generation loop, file processing) across two browser tabs (Claude.ai and Flow by Google). All file I/O is offloaded to `asyncio.to_thread` to prevent blocking the event loop during Pillow conversion.

See `ARCHITECTURE.md` for the full component diagram, data flow details, and 7-layer build order.

**Major components:**
1. **CDP Connection Utility** — attaches to Chrome via `connect_over_cdp(http://localhost:9222)`, finds tabs by URL (never by index), sets `Page.setDownloadBehavior` via CDP session
2. **Automation Orchestrator** — coordinates 4 sequential stages, manages asyncio.Queue for status events, handles cancellation tokens
3. **Claude.ai Stage** — inputs research and generation prompts, waits for completion signal (stop-button disappearance), extracts 10 prompts + CSV data
4. **Flow by Google Stage** — selects model, submits prompts, waits for download button via `wait_for_selector` (not fixed sleep), handles download file detection
5. **File System Layer** — PNG-to-JPG conversion, filename sanitization, metadata CSV write, output folder organization
6. **FastAPI Backend** — POST /api/run, GET /api/run/{id}/stream (SSE), static file serving for output directory
7. **React Dashboard** — run trigger form, SSE consumer, live step log, abort button, output listing

### Critical Pitfalls

See `PITFALLS.md` for full prevention strategies and detection signs.

1. **CDP tab context mismatch** — Never use page index to find tabs; always iterate `context.pages` and match by URL fragment. Re-identify tabs at the start of each prompt iteration. Raise a descriptive error if the target tab is not found.

2. **Claude.ai streaming — reading partial response** — Never read Claude's response immediately after text appears. Wait for the "Stop generating" button to disappear (or the send button to re-enable), then add a 1-2 second buffer before extracting text. Validate extracted text has the expected structure (10 prompts, CSV block) before proceeding.

3. **Download interception failure with CDP-attached browser** — Playwright's `expect_download()` is unreliable for CDP-attached contexts. Use CDP's `Page.setDownloadBehavior` method via `context.new_cdp_session()` at connection time to direct downloads to the output directory. This is the most reliable approach and must be validated in Phase 1.

4. **Flow generation timeout — variable wait times** — Never use fixed `sleep()` calls. Use `page.wait_for_selector(download_button, timeout=300_000)` (5-minute max). Emit progress events every 15 seconds during generation so the dashboard doesn't appear frozen.

5. **Partial pipeline failure with no resume** — Persist Claude output (10 prompts + CSV) to a JSON state file before image generation begins. Track per-prompt completion. On re-run, detect existing output and skip completed prompts. Use atomic writes (`.tmp` then rename).

---

## Implications for Roadmap

Based on the combined research, the natural phase structure follows the 7-layer build order from ARCHITECTURE.md, grouped into logical delivery milestones. The dependency chain is strict: CDP attach must be proven before Claude automation, Claude automation must complete before Flow automation, and the full pipeline must be integrated before the dashboard has anything real to display.

### Phase 1: Foundation and CDP Proof-of-Concept

**Rationale:** The two highest-risk unknowns are CDP download behavior and Flow UI selectors. Both must be resolved before any pipeline code is written, or the entire build plan is based on unverified assumptions. This phase produces no user-visible value but de-risks all subsequent phases.
**Delivers:** Working CDP attach utility, tab discovery by URL, confirmed `Page.setDownloadBehavior` behavior, first look at Flow selector structure, filename sanitizer utility, Chrome debug port error handling, project scaffolding
**Addresses:** Chrome debug port config (FEATURES.md table stakes), graceful browser disconnect handling
**Avoids:** Pitfall 1 (tab context mismatch), Pitfall 5 (download interception failure), Pitfall 12 (connection refused error), Pitfall 13 (wrong Chrome instance), Pitfall 11 (filename special characters)
**Research flag:** Needs `/gsd:research-phase` — Flow by Google selectors are unverified (LOW confidence from PITFALLS.md); CDP download behavior needs live validation

### Phase 2: Claude Automation and Prompt Pipeline

**Rationale:** Claude automation is the data source for everything downstream. Prompts and metadata from Claude feed directly into image generation and CSV output. This phase must be complete and validated before a single image is generated.
**Delivers:** Research stage (research_niche function), generation stage (generate_prompts_and_csv), JSON state file persistence for pipeline resume, structured output (list of 10 prompts, CSV data structure)
**Uses:** Playwright async API, asyncio event loop pattern, human-typing simulation
**Implements:** Claude.ai Stage component, partial Automation Orchestrator (state file logic)
**Avoids:** Pitfall 2 (partial streaming response), Pitfall 6 (no resume on partial failure), Pitfall 7 (anti-automation detection)
**Research flag:** Standard Playwright patterns — skip research-phase for this phase

### Phase 3: Flow Automation and File Processing

**Rationale:** Image generation is the core value delivery of the pipeline. This phase depends on Phase 1 (verified selectors) and Phase 2 (prompts to submit). File processing is tightly coupled to image download and is built in the same phase.
**Delivers:** Flow submission and generation wait loop, download handling via CDP, PNG-to-JPG conversion with correct RGBA handling, metadata CSV write, output folder organization per topic slug
**Uses:** Playwright CDP session for download behavior, Pillow `quality=95 subsampling=0`, asyncio.to_thread for non-blocking file I/O
**Implements:** Flow by Google Stage, File System Layer, Metadata CSV Writer
**Avoids:** Pitfall 4 (variable timeout), Pitfall 5 (download interception), Pitfall 9 (wrong model), Pitfall 10 (JPG quality/color space), Pitfall 11 (filename collision)
**Research flag:** Skip research-phase — patterns are standard; selectors validated in Phase 1

### Phase 4: Pipeline Orchestration and FastAPI Backend

**Rationale:** Once all three automation stages are individually working, they are wired together into the full orchestrator and exposed via the FastAPI API. This is the integration phase.
**Delivers:** Full run_pipeline orchestrator, asyncio.Queue event bus, POST /api/run, GET /api/run/{id}/stream (SSE), single-run enforcement (409 if run in progress), abort/cancel endpoint, static file serving for output directory
**Uses:** FastAPI 0.135.x EventSourceResponse, asyncio.Queue, pydantic StatusEvent models, uvicorn single-worker
**Implements:** Automation Orchestrator (complete), FastAPI Backend, Run Manager state machine
**Avoids:** Pitfall 6 (partial failure resume — orchestrator coordinates state files), Pitfall 8 (async event loop conflicts)
**Research flag:** Skip research-phase — FastAPI SSE patterns are well-documented and verified at HIGH confidence

### Phase 5: React Dashboard (MVP)

**Rationale:** The dashboard is built last because it depends on the complete API contract. It can be started earlier with mocked endpoints but the final wiring happens here.
**Delivers:** Run trigger form, real-time SSE step log, per-step progress display ("Generating image N/10"), error display with step context, abort button, output file listing, metadata CSV download link, Chrome debug port settings panel
**Uses:** Next.js 16.2, React 19.2.1, native EventSource API, Tailwind CSS v4, TypeScript
**Implements:** React Dashboard component (all MVP table-stakes features)
**Avoids:** Pitfall 14 (hot reload disrupting pipeline — design SSE stream to be re-joinable)
**Research flag:** Skip research-phase — Next.js/React/Tailwind patterns are standard and well-documented

### Phase 6: Post-MVP Enhancements (defer)

**Rationale:** All items in this phase are explicitly called out as post-MVP in FEATURES.md. They require a working pipeline to be meaningful (thumbnails need images, run history needs completed runs, duration estimates need timing data).
**Delivers:** Per-image thumbnail preview, run history log, duplicate topic detection, dry-run mode, output folder quick-open
**Research flag:** No research needed for run history (append-only JSON or SQLite, well-understood). Thumbnail serving may benefit from research if static file serving has edge cases.

### Phase Ordering Rationale

- Phase 1 before everything: Flow selectors and CDP download behavior are the only unknowns that could invalidate the entire architecture. Discovering them late wastes all prior implementation work.
- Phase 2 before Phase 3: Claude's output (prompts + CSV structure) defines the data contract that Flow and file processing consume. Building Flow automation against an unvalidated Claude output format invites rework.
- Phase 3 before Phase 4: The orchestrator can only be wired together once the individual stage functions exist and are tested in isolation.
- Phase 4 before Phase 5: The dashboard consumes the API contract; building it before the contract is finalized causes interface churn.
- Phase 5 scoped to MVP features: The anti-feature list (FEATURES.md) is explicit about what not to build. The sequencing enforces this discipline by deferring all post-MVP work to Phase 6.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 1:** Flow by Google selectors are completely unverified — no public API docs exist, selectors must be discovered by inspecting the live UI. CDP `Page.setDownloadBehavior` behavior in a CDP-attached (vs. launched) context should be verified against a live Playwright session.

Phases with standard patterns (skip research-phase):
- **Phase 2:** Playwright text extraction and completion detection patterns are well-established
- **Phase 3:** Pillow PNG-to-JPG and file organization patterns are straightforward; selectors validated in Phase 1
- **Phase 4:** FastAPI SSE with asyncio.Queue is verified at HIGH confidence against official docs
- **Phase 5:** Next.js, React, native EventSource — all standard and well-documented

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All major technology choices verified against official docs (FastAPI 0.135, Next.js 16.2, React 19.2.1, Playwright CDP). Version requirements are precise. |
| Features | MEDIUM | Based on project requirements doc (authoritative) plus domain knowledge of Adobe Stock workflows. No live ToS verification. Anti-feature list is well-reasoned. |
| Architecture | HIGH | CDP attach, asyncio.Queue event bus, SSE streaming, sequential image generation — all well-established patterns with official documentation. Single unknown is Flow selector structure. |
| Pitfalls | MEDIUM | Most pitfalls are derived from Playwright Python async patterns (HIGH confidence). CDP download interception behavior in attached contexts and Flow UI specifics are unverified (LOW confidence). |

**Overall confidence:** MEDIUM-HIGH

### Gaps to Address

- **Flow by Google UI selectors**: The three critical selectors (model selector, prompt input, 2k download button) cannot be known until someone inspects the live Flow UI. Phase 1 must include a selector discovery task before any automation code is written against Flow. Treat all selector names in ARCHITECTURE.md and PITFALLS.md as placeholders.

- **CDP download behavior in attached context**: Playwright's `expect_download()` behavior when connected via `connect_over_cdp` (versus `chromium.launch`) is documented as potentially unreliable in PITFALLS.md. The recommended mitigation (`Page.setDownloadBehavior` via CDP session) should be validated with a simple test script in Phase 1 before the full download pipeline is built.

- **Claude.ai completion signal**: The specific aria-label or element that signals "streaming complete" on Claude.ai's current UI must be verified. The "Stop generating" button approach is the recommended strategy (PITFALLS.md Pitfall 2), but the exact selector depends on the live DOM. Verify in Phase 2 before building the extraction logic.

- **Adobe Stock metadata requirements**: FEATURES.md notes that keyword count (50) and JPG quality requirements for Adobe Stock should be re-verified against current contributor guidelines, as the training data has an August 2025 cutoff.

---

## Sources

### Primary (HIGH confidence)
- FastAPI release notes and SSE tutorial: https://fastapi.tiangolo.com/release-notes/, https://fastapi.tiangolo.com/tutorial/server-sent-events/ (verified 2026-03-24)
- Next.js 16.2 installation docs: https://nextjs.org/docs/app/getting-started/installation (verified 2026-03-24)
- Tailwind CSS v4 announcement: https://tailwindcss.com/blog/tailwindcss-v4 (verified 2026-03-24)
- React 19.2 release: https://react.dev/blog (verified 2026-03-24)
- Playwright Python CDP docs: https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp (training data, not live-verified)
- Pillow JPEG documentation: https://pillow.readthedocs.io/en/stable/reference/Image.html (training data)

### Secondary (MEDIUM confidence)
- Project requirements: `e:/Code/Automation_Ugi/.planning/PROJECT.md` — authoritative for feature scope
- FastAPI WebSocket / asyncio.Queue patterns: FastAPI docs + training data — confirmed consistent with official patterns
- Adobe Stock contributor workflow constraints: training data (verify against current contributor guidelines)

### Tertiary (LOW confidence, needs validation)
- Flow by Google UI selectors: no public documentation; must be discovered by inspecting live UI in Phase 1
- CDP `Page.setDownloadBehavior` in attached (not launched) browser context: https://chromedevtools.github.io/devtools-protocol/tot/Page/#method-setDownloadBehavior — documented in Chrome DevTools Protocol but behavior in CDP-attached Playwright context needs live verification

---
*Research completed: 2026-03-24*
*Ready for roadmap: yes*
