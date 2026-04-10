# Milestones

## v1.0 MVP (Shipped: 2026-04-10)

**Phases completed:** 5 phases, 13 plans
**Timeline:** 2026-03-24 → 2026-04-10 (17 days)
**Code:** ~3,961 Python LOC + ~9,348 TypeScript LOC (111 files)

**Key accomplishments:**
1. Scaffolded FastAPI + Playwright monorepo with Chrome CDP attachment — discovers Claude.ai and Flow by Google tabs by URL, routes downloads to output directory
2. Two-turn Claude.ai automation — submits niche research prompt, waits for full streaming completion, then extracts exactly 10 structured image prompts with Adobe Stock titles, keywords (≤50), and category
3. Flow by Google tab automation — submits each prompt, waits for 2k image generation, downloads via CDP `Page.setDownloadBehavior`, converts PNG→JPG (quality=95), renames by Adobe Stock title, organizes into `output/{topic_slug}/`
4. End-to-end pipeline orchestration with FastAPI backend — SSE streaming for every step, one-run-at-a-time enforcement (HTTP 409), cooperative cancel, approval gate pausing between research and image generation
5. React/Next.js dark-terminal dashboard — live SSE log, prompt preview/approval panel, output listing with CSV download link, ZIP download-all, settings modal for CDP port, LAN access on 0.0.0.0

**Archive:** `.planning/milestones/v1.0-ROADMAP.md`, `.planning/milestones/v1.0-REQUIREMENTS.md`

---
