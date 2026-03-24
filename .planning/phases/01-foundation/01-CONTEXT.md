# Phase 1: Foundation - Context

**Gathered:** 2026-03-24
**Status:** Ready for planning

<domain>
## Phase Boundary

Project scaffolded and Chrome CDP attachment proven — tab discovery by URL works, download routing via `Page.setDownloadBehavior` works, and connection errors are reported cleanly in the dashboard. No automation logic (Claude, Flow) is built in this phase. This phase de-risks the two highest unknowns before pipeline code is written.

</domain>

<decisions>
## Implementation Decisions

### Project Structure
- Monorepo: `backend/`, `frontend/`, `output/` all in the same repo root
- Automation entry point lives inside the backend package: `backend/automation/`
- FastAPI imports automation directly — no subprocess calls
- Output folder root: `output/` at project root, organized as `output/{topic_slug}/` per run

### Chrome Launch Helper
- A `start-chrome.bat` (and/or `start_chrome.py`) helper script at the repo root
- User double-clicks it to launch Chrome with `--remote-debugging-port=9222`
- Script does NOT kill existing Chrome — opens a new window alongside existing ones
- Script automatically opens `claude.ai` and `flow.google.com` as tabs so they're ready before the user starts the pipeline
- Chrome debug port is configurable without editing source code (settings file or `.env`)

### Error Handling
- Connection errors (Chrome not running, tabs not found) surface as a dashboard error banner — e.g. "Chrome not detected. Run start-chrome.bat first."
- Single connection attempt — fail immediately with a clear message, no retries
- Dashboard shows a live Chrome connection status indicator (green/red badge) checked on page load
- Backend logs errors to console as well, but dashboard is the primary surface

### Claude's Discretion
- Exact project file/folder names within the monorepo structure
- .env vs JSON config file for settings storage (whichever is cleaner for FastAPI)
- Specific Chrome status polling interval for the connection indicator

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project requirements
- `.planning/PROJECT.md` — Project vision, constraints, tech stack decisions
- `.planning/REQUIREMENTS.md` — SETUP-01 through SETUP-04 acceptance criteria

### Research findings (critical for Phase 1)
- `.planning/research/STACK.md` — Verified stack versions (FastAPI 0.135, Next.js 16.2, Playwright, Pillow)
- `.planning/research/ARCHITECTURE.md` — CDP attach pattern (`connect_over_cdp`), tab discovery approach, `Page.setDownloadBehavior` pattern
- `.planning/research/PITFALLS.md` — CDP download interception pitfall, tab index vs URL pitfall, Chrome debug port error handling

No external specs — requirements are fully captured in decisions above and the referenced planning docs.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- None — greenfield project. `main.py` exists but is scratch; ignore it.

### Established Patterns
- No existing patterns. Phase 1 establishes the patterns all subsequent phases follow.

### Integration Points
- `backend/automation/` will be the import path for all automation modules in Phases 2–4
- `output/` at project root is the integration point for file system operations in Phases 3–5
- The Chrome status indicator (Phase 1 backend endpoint) will be consumed by the Phase 5 dashboard

</code_context>

<specifics>
## Specific Ideas

- The `start-chrome.bat` helper should feel like a one-click launcher — user runs it once before starting the dashboard, not every time
- The Chrome connection status badge should be visible at all times in the dashboard (not hidden behind a settings panel)
- Error messages should be actionable: tell the user what to run, not just what went wrong

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 01-foundation*
*Context gathered: 2026-03-24*
