# Phase 3: Flow Automation and File Processing - Context

**Gathered:** 2026-03-26
**Status:** Ready for planning

<domain>
## Phase Boundary

Automate the Flow by Google browser tab to submit each of the 10 prompts from state.json, wait for image generation, download the 2k PNG, convert to JPG, rename using the Adobe Stock title, and organize into `./output/{topic_slug}/`. Produces a complete set of 10 named JPGs and the metadata CSV in the output folder.

</domain>

<decisions>
## Implementation Decisions

### Flow UI Interaction
- Flow uses a **chat-style input** (same pattern as Claude.ai) — submit prompt as a message
- Submit all 10 prompts **sequentially in one conversation** — no need to start a new chat per image
- Model selection (Nano Banana Pro/2) is **pre-set by the user** before running the script — script does NOT need to select the model
- Generation complete signal: **wait for a new `<img>` element to appear** in the chat after submitting the prompt (no fixed sleep)
- 2k download: hover the generated image → 3-dot menu appears → click "Download" option (downloads 2k version)
- Flow tab is found by URL fragment (same `find_tab_by_url` pattern as Claude tab)

### Failure Handling
- If generation times out or no download appears: **retry once**, then skip and log a warning
- Skipped images are NOT marked `completed` in state.json — a re-run will pick them up automatically (idempotency handles gap-filling)
- On completion (even with skipped images): **exit with success (exit 0)** and log a summary of which images were skipped
- No hard abort on single-image failure — pipeline continues to remaining prompts

### Idempotency
- Before submitting a prompt, check `PromptRecord.completed` — if True, skip that prompt entirely (already downloaded)
- After each successful download + rename + convert: set `completed = True` and call `write_state` — state is updated per-image so a crash mid-run loses only the in-flight image
- `read_state` at startup to detect existing progress

### File Processing Sequence
- Download PNG from Flow → save to temp location in output_dir
- Convert PNG → JPG (Pillow, RGBA→RGB, quality=95, subsampling=0)
- Rename JPG to `{sanitize_filename(title)}.jpg`
- Write final JPG to `./output/{topic_slug}/{sanitize_filename(title)}.jpg`
- Delete the original PNG after successful conversion

### Metadata CSV
- `write_csv` is already implemented in `backend/state.py` — call it once after all images complete (or after each image for partial output)
- CSV written to `./output/{topic_slug}/metadata.csv` alongside the images

### Claude's Discretion
- Exact selector values for Flow chat input, image element, and 3-dot menu — to be discovered via a selector discovery script (same pattern as `scripts/discover_selectors.py`)
- Whether to use a separate `flow_selectors.py` module or inline constants
- Hover mechanics for triggering the 3-dot menu (mouse move + wait vs locator hover)
- Exact timeout values for generation wait (reasonable starting point: 120s per image)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project context
- `.planning/PROJECT.md` — Vision, constraints, Flow model requirement (Nano Banana Pro/2), output format
- `.planning/REQUIREMENTS.md` — IMGN-01 through IMGN-05, FILE-01 through FILE-05 acceptance criteria

### Existing implementation to reuse
- `backend/automation/chrome.py` — `setup_download_routing`, `find_tab_by_url`, `attach_to_chrome` (all reusable)
- `backend/automation/claude_chat.py` — Pattern to follow for Flow automation module (submit, wait, extract pattern)
- `backend/automation/selectors.py` — Pattern for Flow selectors module
- `backend/state.py` — `PromptRecord.completed`, `read_state`, `write_state`, `sanitize_filename`, `write_csv` (all reusable)
- `backend/services/research.py` — Pattern for new Flow service module

### Existing tests (pattern to follow for new tests)
- `tests/test_claude_chat.py` — Mock pattern for Playwright automation tests
- `tests/test_state.py` — State persistence test patterns
- `scripts/test_live.py` — Live integration test pattern (create equivalent for Flow)

### Phase 2 implementation (upstream output this phase consumes)
- `backend/automation/prompts.py` — Prompt format; Phase 3 reads `prompt` field from state.json
- `.planning/phases/02-claude-automation/02-VERIFICATION.md` — What Phase 2 delivers; state.json schema

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `setup_download_routing(page, output_dir)` — already routes `page.on("download")` events to a directory; returns list of downloaded paths. Call once after finding the Flow tab.
- `find_tab_by_url(context, url_fragment)` — finds Flow tab by URL (e.g., `"labs.google.com"` or `"flow.google"`)
- `PromptRecord.completed: bool = False` — already designed for per-image idempotency in Phase 3
- `read_state(output_dir)` / `write_state(state, output_dir)` — JSON roundtrip via Pydantic; use to load and persist `completed` flags
- `sanitize_filename(name)` — strips Windows-invalid characters; already used in Phase 2
- `write_csv(state, output_dir)` — writes `metadata.csv`; call after all images complete

### Established Patterns
- Automation modules follow: selector constants file + async functions on `Page` object
- Services follow: `async def run_X(page, ..., output_dir) -> PipelineState` signature
- Tests mock Playwright Page with `AsyncMock`; no live browser required for unit tests
- Live integration tests live in `scripts/` (e.g., `scripts/test_live.py`)

### Integration Points
- New module: `backend/automation/flow_chat.py` — submit prompt, wait for image, trigger download
- New selectors: `backend/automation/flow_selectors.py` — Flow DOM selector constants
- New service: `backend/services/flow.py` — `run_flow(page, state, output_dir)` orchestrator
- File conversion: `backend/services/files.py` or inline in `flow.py` — PNG→JPG with Pillow
- Live test: `scripts/test_live_flow.py` — end-to-end test against live Flow tab
- `backend/state.py` — no schema changes needed; `completed` field already present

</code_context>

<specifics>
## Specific Ideas

- The 3-dot menu on Flow images is hover-triggered — script needs to hover the `<img>` element first to make the menu appear, then click the download option
- `setup_download_routing` is already built and tested — wiring it to the Flow tab is the primary download mechanism
- Discover Flow selectors using a script similar to `scripts/discover_selectors.py` before writing automation code (same pattern used for Claude.ai in Phase 2)

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 03-flow-automation-and-file-processing*
*Context gathered: 2026-03-26*
