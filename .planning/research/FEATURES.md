# Feature Landscape

**Domain:** Microstock automation pipeline with browser-driven content generation and real-time web dashboard
**Researched:** 2026-03-24
**Confidence:** MEDIUM — based on project requirements document plus training-data domain knowledge of pipeline tooling, microstock contributor workflows, and browser automation dashboards. Web search unavailable during this session.

---

## Table Stakes

Features users expect. Missing = product feels incomplete or unusable.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Pipeline trigger (topic + niche + notes → run) | Core product action; nothing works without it | Low | Form submit in dashboard, POST to FastAPI |
| Real-time step status display | User needs to know if pipeline is running, stuck, or done; polling is not acceptable UX | Medium | SSE or WebSocket from FastAPI; per-step state machine (researching → prompts → generating → downloading → converting → done) |
| Per-step progress indicators | 10 images generate sequentially; user must see which image # is in flight | Medium | Requires step substep model: step + item index |
| Error display with step context | When Playwright fails on step 3/10, user must know which step and what happened | Medium | Structured error objects streamed to UI |
| Abort / cancel in-flight run | User accidentally starts wrong topic; must be able to stop without killing the server | Medium | Cancellation token in Python; FastAPI cancels coroutine; UI shows cancelled state |
| Output file listing after run | User needs to confirm images and CSV were produced without opening a file explorer | Low | Directory scan on run completion; list filenames + sizes |
| Metadata CSV preview/download | CSV is a deliverable; user needs to verify it before Adobe Stock upload | Low | Serve generated CSV as downloadable; optional inline table view |
| Config: Chrome debug port | Playwright attach target is the only supported connection mode; must be configurable | Low | .env or settings page; default 9222 |
| Run history (last N runs) | User runs this repeatedly; needs to know what topics have been done | Low-Medium | Append-only JSON log or SQLite; list in sidebar |
| Graceful browser disconnect handling | Chrome may be closed mid-run; tool must detect and report this clearly rather than hanging | Medium | Playwright exception catch; surface as "Browser disconnected" error |

---

## Differentiators

Features that set this product apart from naive scripts. Not always expected, but high value.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Per-image thumbnail preview in dashboard | User sees images appear as they download without opening output folder | Medium | FastAPI serves output directory statically; dashboard polls or receives filenames via stream |
| Prompt + keyword preview before generation | Show the 10 generated prompts and keywords so user can abort if Claude output is poor | Medium | Requires two-phase run: research/generate prompts → pause → user confirms → generate images |
| Dry-run mode | Validate config, check browser attachment, and show what would run without generating anything | Low-Medium | Useful for first-time setup and debugging |
| Run duration estimate | "~12 minutes remaining" based on average per-image time from previous runs | Low | Requires run history with timing; simple rolling average |
| Duplicate topic detection | Warn user if the exact topic has been run before | Low | Check run history log; non-blocking warning, not a hard stop |
| Keyword validation (count = 50) | Metadata constraint is strict; surface keyword count mismatch before CSV write | Low | Python-side validation; log warning to UI stream |
| Output folder quick-open button | One-click to open `./output/{topic}/` in OS file explorer | Low | FastAPI endpoint calls `subprocess.Popen(['explorer', path])` on Windows |
| Per-run notes / tags | User can annotate runs with "batch 3 - travel" style notes for personal organization | Low | Stored in run history JSON alongside metadata |
| Configurable model selection | Flow model (Nano Banana Pro vs Pro/2) may change; should not require code edit | Low | Settings page or .env; dropdown in run form |
| Export run summary | Single-click export of run summary (topic, prompts, filenames, duration) as text/markdown | Low | Mostly a formatting task on existing run history data |

---

## Anti-Features

Features to explicitly NOT build.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| Adobe Stock upload automation | High risk of contributor account ban; Adobe ToS treats automated uploads as grounds for termination | Document the manual upload steps; organize output folder for easy drag-and-drop |
| API-based Claude calls (Anthropic API) | User's access is browser-based; introducing API keys adds cost, auth complexity, and a different model than browser Claude | Stick to Playwright browser automation |
| API-based image generation (Stability, Midjourney, etc.) | User's access is browser-based Flow; switching APIs changes model quality, cost structure, and breaks the reuse-session design | Continue using Playwright on the Flow tab |
| Multi-user / auth layer | This is a local single-user tool; adding auth creates maintenance burden with zero benefit | Hard-code single local user; no login required |
| Cloud / remote deployment | Session reuse (Chrome debug port) only works locally; cloud deployment fundamentally breaks the architecture | Keep localhost-only; document local setup |
| Batch queue (multiple topics in sequence) | Adds complexity to cancellation, error recovery, and status display; one run at a time is fine for personal use | Let user trigger new runs manually after each completes |
| Image editing / post-processing beyond PNG→JPG | Color grading, watermarking, cropping are out of scope; Flow output is the final image | Conversion only; no pixel manipulation |
| Prompt template editor in UI | Prompts are research-driven and Claude-generated; a template editor implies manual override, which undermines the automation value | If user dislikes prompt quality, improve the Claude instructions in code |
| Microstock keyword suggestion UI | Keywords come from Claude's metadata generation; a separate keyword UI duplicates that responsibility | Trust the pipeline; validate count only |
| Scheduler / cron triggering | Personal use; user decides when to run | Manual trigger only; document how to use OS task scheduler if user wants scheduling |

---

## Feature Dependencies

```
Chrome debug port config
  → Pipeline trigger (Playwright cannot attach without it)

Pipeline trigger
  → Real-time step status display (run must exist before status can stream)
  → Run history (run must complete to be logged)

Real-time step status display
  → Per-step progress indicators (substep model extends step model)
  → Error display with step context (errors are a step state)
  → Abort / cancel in-flight run (cancel targets the active run)

Run history
  → Duplicate topic detection (needs prior run records)
  → Run duration estimate (needs timing data from prior runs)
  → Per-run notes / tags (extends run history records)

Pipeline trigger (image generation complete)
  → Output file listing after run
  → Per-image thumbnail preview (images must exist on disk)
  → Metadata CSV preview/download (CSV must exist on disk)
  → Output folder quick-open button

Prompt + keyword preview before generation
  → Keyword validation (validation happens at preview time)
  → (Blocks image generation phase — two-phase run required)
```

---

## MVP Recommendation

Build only what makes the pipeline runnable and observable:

1. **Pipeline trigger form** — topic, niche, notes; submit button; disable during run
2. **Real-time step status** — 5-step state machine streamed via SSE; current step highlighted
3. **Per-step progress indicator** — "Generating image 4 / 10" within the active step
4. **Error display** — show step name + error message; offer retry or abort
5. **Abort button** — cancels in-flight run cleanly
6. **Output file listing** — filenames + sizes listed after completion
7. **Metadata CSV download** — single download link post-run
8. **Config: Chrome debug port** — .env value surfaced in a settings panel; editable without code change
9. **Graceful browser disconnect handling** — detect CDP disconnect; surface clear error

**Defer to post-MVP:**
- Prompt preview / two-phase run (adds UX friction; validate pipeline correctness first)
- Per-image thumbnails (needs static file serving; nice-to-have, not blocking)
- Run history (useful after first successful run proves the pipeline)
- Dry-run mode (useful for debugging; can be added once core pipeline is stable)
- Duration estimates (requires run history data to be meaningful)

---

## Sources

- Project requirements: `e:/Code/Automation_Ugi/.planning/PROJECT.md` (HIGH confidence — authoritative)
- Domain knowledge: Adobe Stock contributor program constraints, microstock metadata format requirements — MEDIUM confidence (training data; verify no ToS changes since August 2025)
- Pipeline dashboard patterns (SSE, step state machines, cancellation): MEDIUM confidence (standard FastAPI + React SSE patterns; well-established)
- Browser automation UX patterns: MEDIUM confidence (training data on Playwright tooling ecosystem)
- Web search unavailable during this session — no external verification performed
