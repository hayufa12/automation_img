# Phase 2: Claude Automation - Context

**Gathered:** 2026-03-26
**Status:** Ready for replanning (minor changes)

<domain>
## Phase Boundary

Drive the Claude.ai browser tab to produce exactly 10 research-informed image prompts via a two-turn conversation. Persist results as state.json and metadata.csv before handing off to image generation.

</domain>

<decisions>
## Implementation Decisions

### Two-Turn Claude Conversation (CHANGED from single-turn)
- Turn 1 — Web Research: Ask Claude to use its web search tool to research the topic/niche. Research goal: find trending subjects AND current visual style trends (color palettes, composition, lighting moods) that buyers respond to on Adobe Stock. Claude should surface market gaps, seasonal demand, and competitor gaps.
- Turn 2 — Generation: Using the research from Turn 1 as context, generate exactly 10 image prompts as a JSON array. Turn 2 references Turn 1 output explicitly.
- Note: User's Claude.ai account has web search enabled — Turn 1 prompt must trigger Claude to actually use web search, not just draw from internal knowledge.

### New Input Fields (ADDED: style and elements)
- **style**: Photography style, framing, and composition preferences (e.g. "editorial lifestyle, shallow depth of field, rule of thirds"). Woven into all 10 prompts.
- **elements**: Free-text optional field for any specific requirements — objects, mood, atmosphere, constraints (e.g. "bamboo, terracotta pots, airy feel"). Incorporated into all 10 prompts if provided.
- Both fields are passed alongside `topic` and `niche` to the research service. `elements` is optional (can be empty string).

### Output Format (unchanged)
- Claude Turn 2 must output ONLY a raw JSON array — no preamble, no code fence, starts with `[` ends with `]`
- Each object: `prompt`, `title`, `keywords` (array of exactly 50), `category`
- 10 objects exactly — parser raises ValueError if count differs

### CSV Columns (CHANGED: Prompt column removed)
- CSV columns: `Filename`, `Title`, `Keywords`, `Category`, `Releases`
- `Prompt` column removed from CSV — it clutters the Adobe Stock upload file
- Prompt data still persisted in `state.json` for Phase 3 to read

### Unchanged Decisions
- Keywords: exactly 50 per prompt (pad with `stock-N` placeholders if Claude under-generates, truncate if over)
- Filename: `{sanitize_filename(title)}.jpg`
- Idempotency: if `state.json` with 10 prompts exists, skip Claude entirely and return existing state
- State persistence: write `state.json` before returning from research service

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project context
- `.planning/PROJECT.md` — Vision, constraints, tech stack
- `.planning/REQUIREMENTS.md` — RSCH-01 through RSCH-05 acceptance criteria

### Existing implementation (MUST READ — replan modifies these files)
- `backend/automation/claude_chat.py` — submit_message, wait_for_streaming_complete, extract_last_response
- `backend/automation/selectors.py` — Confirmed live DOM selectors for Claude.ai
- `backend/automation/prompts.py` — Current single-turn build_prompt (to be replaced with two-turn)
- `backend/services/research.py` — run_research orchestration, parse_prompts
- `backend/state.py` — PipelineState, PromptRecord models, write_state, write_csv, sanitize_filename
- `tests/test_research.py` — Existing unit tests (must be updated for two-turn + new inputs)
- `tests/test_state.py` — Existing CSV header test (must be updated for removed Prompt column)

### Phase 2 research
- `.planning/phases/02-claude-automation/02-RESEARCH.md` — Streaming detection patterns, selector strategy, parsing approach

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `submit_message(page, message)` — already works, just needs to be called twice
- `wait_for_streaming_complete(page)` — already works for both turns
- `extract_last_response(page)` — already works; Turn 2 response is the last element
- `parse_prompts(raw_text)` — already parses JSON array, validate 10 items — reuse unchanged
- `sanitize_filename(name)` — reuse unchanged
- `read_state / write_state` — reuse unchanged

### Changes Required
- `build_prompt(topic, niche, notes)` → split into `build_research_prompt(topic, niche, style, elements)` and `build_generation_prompt(research_text, topic, niche, style, elements)`
- `run_research(page, topic, niche, output_dir, notes)` → add `style` and `elements` parameters, change to two-turn flow
- `write_csv` → remove `Prompt` field from row dict and `ADOBE_STOCK_FIELDNAMES`
- `tests/test_state.py` line 85 → update header assertion to `"Filename,Title,Keywords,Category,Releases"`
- `tests/test_research.py` → update `run_research` mock calls to include `style` and `elements` args; update two-turn mock expectations

### Integration Points
- `scripts/test_live.py` — must pass `style` and `elements` when calling `run_research`
- Phase 3 reads prompts from `state.json` (not CSV) — removing Prompt from CSV is safe

</code_context>

<specifics>
## Specific Ideas

- Turn 1 prompt should explicitly instruct Claude to use web search: phrase it as "Search the web for..." or "Use your web search to find..." so Claude actually triggers the search tool rather than relying on internal knowledge.
- Turn 2 prompt should reference Turn 1 results: "Based on your research above, generate..." — this makes Claude use the web research findings rather than ignoring them.
- `style` should be injected into every prompt's composition/framing description. `elements` (if provided) should be explicitly listed as must-include in all 10 images.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 02-claude-automation*
*Context gathered: 2026-03-26 — replanning for two-turn web research + style/elements inputs + CSV Prompt column removal*
