# Project Retrospective

*A living document updated after each milestone. Lessons feed forward into future planning.*

## Milestone: v1.0 — MVP

**Shipped:** 2026-04-10
**Phases:** 5 | **Plans:** 13 | **Commits:** 96
**Timeline:** 2026-03-24 → 2026-04-10 (17 days)

### What Was Built
- Chrome CDP attachment and tab discovery — Playwright attaches to a running Chrome instance, finds Claude.ai and Flow tabs by URL fragment, routes downloads to output directory
- Two-turn Claude.ai automation — niche research prompt (Turn 1) → 10 structured image prompts with titles/keywords/category (Turn 2), with idempotency guard via state.json
- Flow by Google automation — submits each prompt, waits for 2k image generation, downloads via CDP, converts PNG→JPG (quality=95), renames by Adobe Stock title
- FastAPI pipeline backend — SSE streaming, one-run-at-a-time (HTTP 409), cooperative cancel via asyncio.Event, approval gate pausing pipeline between research and image generation
- React/Next.js dark-terminal dashboard — live SSE log panel, prompt preview/approval, output listing with CSV link and ZIP download, settings modal for CDP port, LAN access on 0.0.0.0

### What Worked
- **Dependency-ordered phases**: Building foundation (CDP) → research → generation → pipeline → dashboard in strict order meant each phase had a clear, testable deliverable and never blocked on missing dependencies
- **TDD with stub tests**: Marking stub tests `pytest.mark.skip` in Phase 1 documented exact contracts for Phase 2; green suite gate on each plan kept regressions rare
- **Selector constants in dedicated files**: `selectors.py` and `flow_selectors.py` as single change points for UI updates — updating selectors once fixed all automation functions
- **SSE direct-to-backend**: Bypassing the Next.js dev proxy eliminated buffering; CORS * on the backend made this transparent to the frontend
- **_last_run persistence**: Keeping the completed run record after `_active_run` is cleared allowed the frontend to fetch outputs post-completion without timing issues

### What Was Inefficient
- **Windows event loop issue diagnosed late**: ProactorEventLoop requirement for Playwright on Windows wasn't discovered until Phase 5 runtime — should be in Phase 1 scaffold documentation
- **SSE buffering diagnosed via observation**: Several sessions passed before identifying that Next.js dev proxy was buffering SSE events; the fix (direct backend URL) was one line but took time to isolate
- **Flow selector discovery took iteration**: Selectors.py placeholders were an honest acknowledgment; live DOM discovery should be a first-class Phase 3 task with explicit verification before automation code
- **Claude navigation timing**: `networkidle` on SPAs never resolves (Claude.ai / Flow have constant background requests); switching to `domcontentloaded` + explicit selector wait required debugging across multiple sessions

### Patterns Established
- **Root `main.py` entry point** sets `WindowsProactorEventLoopPolicy` before uvicorn import — must happen in the process entry point, not inside FastAPI app
- **`domcontentloaded` + explicit element wait** for SPA navigation instead of `networkidle`
- **5-attempt retry with 1s sleep** for any Playwright call that may race with SPA navigation (count_responses pattern)
- **Structured SSE events with `event:` type field** — frontend switches on event type rather than parsing all data
- **`_active_run` + `_last_run` pattern** — active run cleared in finally block, last run kept for post-completion queries
- **Route ordering matters in FastAPI**: static path segments (`/outputs/download-all`) must be registered before wildcard segments (`/outputs/{filename}`)

### Key Lessons
1. **Set event loop policy in the process entry point** — uvicorn creates the loop at startup; any policy set inside the app runs after loop creation and has no effect
2. **SPA navigation requires two signals**: `wait_until="domcontentloaded"` + `locator.wait_for(state="visible")` on a page element — networkidle will never fire on Claude.ai or Flow
3. **Emit progress events before long operations, not after** — if navigation or Claude submission hangs, the user needs to see activity before the hang, not after
4. **Test route ordering explicitly** — a `download-all` test that returns 404 because a `{filename}` route matched first is a silent failure; register specific routes before wildcards
5. **SSE through a dev proxy is unreliable** — always connect SSE directly to the origin that emits events; proxies add buffering that breaks real-time delivery

### Cost Observations
- Model mix: Sonnet 4.6 (executor), Opus 4.6 (planner)
- Sessions: ~15 across 17 days
- Notable: Planning phases were efficient; most debugging time was in Windows/SPA compat issues that could be pre-empted by documenting platform constraints in Phase 1

---

## Cross-Milestone Trends

### Process Evolution

| Milestone | Phases | Plans | Key Change |
|-----------|--------|-------|------------|
| v1.0 | 5 | 13 | Initial build — dependency-ordered phases worked well |

### Cumulative Quality

| Milestone | Commits | Files | LOC |
|-----------|---------|-------|-----|
| v1.0 | 96 | 111 | ~13,300 |

### Top Lessons (Verified Across Milestones)

1. Document platform-specific constraints (Windows event loop, SPA navigation) in Phase 1 so later phases don't rediscover them
2. Emit SSE progress before long-running operations, not after — users need feedback during the wait
