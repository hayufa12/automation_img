# Microstock Automation Tool

## What This Is

A full-stack automation pipeline for generating and organizing microstock images for Adobe Stock. The user provides a topic, niche, and style preferences via a modern web dashboard; from there, a Python + Playwright script automates a live Chrome instance — using open Claude and Flow by Google browser tabs — to research trends, generate 10 image prompts + a metadata CSV, produce 2k images, download and rename them, convert them to JPG, and organize by topic. v1.0 MVP is shipped and working end-to-end.

## Core Value

End-to-end automation from topic input to a ready-to-upload folder of renamed, formatted images and their metadata CSV — with zero manual steps between dashboard submit and output folder.

## Requirements

### Validated

- ✓ Web dashboard (React/Next.js) for entering topic, niche, and special requests and triggering pipeline runs — v1.0
- ✓ Backend API (FastAPI/Python) that receives dashboard input, orchestrates the pipeline, and streams real-time status back to the UI — v1.0
- ✓ Playwright connects to a Chrome instance launched with `--remote-debugging-port` (user's existing Google/Claude sessions reused) — v1.0
- ✓ Playwright automates open Claude tab: runs niche/trend research for the given topic, then generates 10 detailed image prompts + Adobe Stock metadata — v1.0
- ✓ Each prompt targets the Nano Banana Pro/2 model in Flow, specifies 16:9 landscape orientation, no visible faces, and includes camera model, shot type, lens, lighting, place, subjects, objects — v1.0
- ✓ Each prompt paired with a high-selling Adobe Stock standard title used as the filename — v1.0
- ✓ Metadata CSV generated with columns: Filename (.jpg), Title, Keywords (≤50), Category, Releases (empty) — v1.0
- ✓ Playwright automates open Flow by Google tab: submits each prompt, waits for generation, downloads 2k (upscaled) version — v1.0
- ✓ Downloaded images renamed using the Adobe Stock titles from the metadata CSV — v1.0
- ✓ Images converted from PNG to JPG — v1.0
- ✓ Output organized by topic into `./output/{topic_name}/` subfolders — v1.0
- ✓ Dashboard shows live pipeline status per step (researching → generating prompts → generating images → downloading → converting) — v1.0
- ✓ User can review and approve 10 prompts before image generation begins — v1.0
- ✓ User can abort/cancel an in-progress run — v1.0
- ✓ Download all outputs as ZIP — v1.0
- ✓ LAN access: dashboard and backend bind to 0.0.0.0, accessible from other devices on same network — v1.0

### Active

- [ ] Run history: dashboard shows past runs with topic, date, duration, status (HIST-01, HIST-02)
- [ ] Per-image thumbnail preview as images download (PREV-03)
- [ ] Output folder quick-open button (PREV-04)
- [ ] Dry-run mode for Chrome/tab validation without executing pipeline (VALD-01)
- [ ] Per-run markdown summary exported alongside output images (OUTP-01)

### Out of Scope

- Adobe Stock upload automation — risk of contributor account ban; user uploads manually
- Any API-based Claude or image generation calls — all automation is browser-based via Playwright
- Multi-user / cloud deployment — runs locally on the user's machine; Chrome must run locally for CDP
- Batch queue (multiple topics) — one run at a time is the correct model for this use case

## Context

**Shipped v1.0 with:**
- ~3,961 Python LOC + ~9,348 TypeScript LOC (111 files, 17 days)
- Tech stack: FastAPI + Playwright (backend), React/Next.js + Tailwind v4 (frontend)
- Chrome CDP via `--remote-debugging-port`; Playwright attaches to live user sessions (no re-login)
- SSE direct-to-backend connection (bypasses Next.js proxy to avoid buffering)
- Fresh Claude session navigation (`claude.ai/new`) before each run
- New Flow project setup before each image generation batch

**Known working constraints:**
- Windows only: ProactorEventLoop required for Playwright subprocess support
- Claude.ai SPA navigation requires retry logic (count_responses 5-attempt retry with 1s sleep)
- Turn 2 (10-prompt JSON generation) needs 6-minute timeout — Claude takes 3-5 min for the full array
- Flow UI selectors must be reverified if Flow by Google updates its UI

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Browser automation over API | User's Claude and Flow access is browser-based; no API keys required | ✓ Good — zero setup friction |
| Chrome debug port connection | Lets Playwright attach to user's live sessions without re-login | ✓ Good — preserves login state |
| Skip Adobe Stock upload | Risk of contributor account ban outweighs automation benefit | ✓ Good — correct call |
| Python for automation layer | Matches existing codebase, strong Playwright support | ✓ Good |
| React/Next.js dashboard | User requested modern web UI with real-time status | ✓ Good — Tailwind v4 terminal theme works well |
| SSE direct-to-backend (not through Next.js proxy) | Next.js dev proxy buffers SSE, breaking real-time updates | ✓ Good — CORS * on backend enables this |
| WindowsProactorEventLoopPolicy set in root main.py before uvicorn | Playwright requires ProactorEventLoop on Windows; uvicorn resets policy if set inside app | ✓ Good — critical for Windows compat |
| _last_run persisted after pipeline completes | _active_run cleared in finally block; outputs must remain fetchable after run ends | ✓ Good — enables post-completion downloads |
| approval_event on RunRecord | Pipeline pauses between research and image generation; frontend controls gate | ✓ Good |
| domcontentloaded + explicit selector wait (not networkidle) | Claude.ai and Flow are SPAs with constant background requests; networkidle never fires | ✓ Good |

---
*Last updated: 2026-04-10 after v1.0 milestone*
