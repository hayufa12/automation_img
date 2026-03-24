# Microstock Automation Tool

## What This Is

A full-stack automation pipeline for generating and organizing microstock images for Adobe Stock. The user provides a topic, niche, and style preferences via a modern web dashboard; from there, a Python + Playwright script automates a live Chrome instance — using open Claude and Flow by Google browser tabs — to research trends, generate 10 image prompts + a metadata CSV, produce 2k images, download and rename them, and convert them to JPG, all organized by topic.

## Core Value

End-to-end automation from topic input to a ready-to-upload folder of renamed, formatted images and their metadata CSV — with zero manual steps between dashboard submit and output folder.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Web dashboard (React/Next.js) for entering topic, niche, and special requests and triggering pipeline runs
- [ ] Backend API (FastAPI/Python) that receives dashboard input, orchestrates the pipeline, and streams real-time status back to the UI
- [ ] Playwright connects to a Chrome instance launched with `--remote-debugging-port` (user's existing Google/Claude sessions reused)
- [ ] Playwright automates open Claude tab: runs niche/trend research for the given topic, then generates 10 detailed image prompts + Adobe Stock metadata
- [ ] Each prompt targets the Nano Banana Pro/2 model in Flow, specifies 16:9 landscape orientation, no visible faces, and includes camera model, shot type, lens, lighting, place, subjects, objects
- [ ] Each prompt paired with a high-selling Adobe Stock standard title used as the filename
- [ ] Metadata CSV generated with columns: Filename (.jpg), Title, Keywords (exactly 50), Category, Releases (empty)
- [ ] Playwright automates open Flow by Google tab: submits each prompt, waits for generation, downloads 2k (upscaled) version
- [ ] Downloaded images renamed using the Adobe Stock titles from the metadata CSV
- [ ] Images converted from PNG to JPG
- [ ] Output organized by topic into `./output/{topic_name}/` subfolders
- [ ] Dashboard shows live pipeline status per step (researching → generating prompts → generating images → downloading → converting)

### Out of Scope

- Adobe Stock upload automation — risk of account ban; user uploads manually
- Any API-based Claude or image generation calls — all automation is browser-based via Playwright
- Multi-user / cloud deployment — runs locally on the user's machine

## Context

- Automation target: Google Chrome launched via `--remote-debugging-port`; Playwright attaches to this instance
- The user keeps a Claude.ai tab and a Flow by Google tab open before running the script
- Playwright navigates these existing tabs rather than creating new sessions (preserving Google login state)
- 10 prompts per pipeline run; prompts are research-informed to maximize variety and marketability
- "No faces" constraint exists for microstock compliance (model releases would be required)
- Nano Banana Pro/2 is the Flow model used for generation (must be explicitly selected in Flow UI)
- Output images are 2k resolution (Flow's upscaled download option)
- Existing `main.py` in repo is a scratch file — project starts fresh

## Constraints

- **Tech Stack**: Python + Playwright for automation; React/Next.js for frontend; FastAPI for backend
- **Browser**: Chrome only, launched with `--remote-debugging-port`, user-managed login sessions
- **Image Format**: Output must be JPG (PNG downloaded from Flow, converted by script)
- **Prompt Quantity**: Exactly 10 prompts per run
- **Keywords**: Exactly 50 per image in metadata CSV
- **Orientation**: 16:9 landscape for all generated images
- **Subject**: No visible faces — body parts, silhouettes, over-the-shoulder only if humans present

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Browser automation over API | User's Claude and Flow access is browser-based; no API keys required | — Pending |
| Chrome debug port connection | Lets Playwright attach to user's live sessions without re-login | — Pending |
| Skip Adobe Stock upload | Risk of contributor account ban outweighs automation benefit | — Pending |
| Python for automation layer | Matches existing codebase, strong Playwright support | — Pending |
| React/Next.js dashboard | User requested modern web UI with real-time status | — Pending |

---
*Last updated: 2026-03-24 after initialization*
