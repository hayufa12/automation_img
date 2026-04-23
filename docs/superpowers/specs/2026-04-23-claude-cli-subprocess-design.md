# Design: Replace Playwright Claude Automation with `claude` CLI Subprocess

**Date:** 2026-04-23  
**Status:** Approved

## Problem

The current research pipeline drives Claude via Playwright browser automation (`claude_chat.py`), scraping the claude.ai web UI. This is fragile, slow, and clutters the user's interactive `claude` session history.

## Goal

Replace the Playwright layer for the Claude research step with `claude` CLI subprocess calls. The two-turn conversation flow (research → generation) is preserved. Output to the SSE stream is line-by-line as Claude responds. Automated runs are fully isolated from the user's main `~/.claude` history via a dedicated config directory.

## Scope

- **In:** `backend/automation/claude_cli.py` (new), changes to `backend/services/research.py`, deletion of `backend/automation/claude_chat.py` and `backend/automation/selectors.py`
- **Out:** Flow automation (Playwright for Adobe Stock upload remains untouched), frontend, SSE infrastructure, `run_manager.py`
- **Deliverable:** PR pushed to the project's GitHub repo

## Architecture

### New module: `backend/automation/claude_cli.py`

Two async functions that wrap subprocess execution:

```
run_claude(prompt, config_dir, on_line) -> str
run_claude_continue(prompt, config_dir, on_line) -> str
```

- `run_claude` spawns: `claude -p "<prompt>" --config-dir <config_dir>`
- `run_claude_continue` spawns: `claude --continue -p "<prompt>" --config-dir <config_dir>`
- Both read stdout line-by-line via `asyncio.subprocess`, call `on_line(line)` per line, and return the full accumulated response text.
- `config_dir` defaults to a dedicated path (e.g. `%APPDATA%/claude-automation` on Windows) configured in `backend/config.py`. This keeps all automated conversation history completely separate from `~/.claude`.

### Updated: `backend/services/research.py`

Signature change:

```python
# Before
async def run_research(page: Page, topic, niche, output_dir, notes="") -> PipelineState

# After
async def run_research(topic, niche, output_dir, notes="", emit=None) -> PipelineState
```

- `page` parameter removed entirely — no Playwright dependency.
- `emit` is an async callback `(event: str, data: str) -> None` for SSE events, matching the existing pipeline pattern.
- Turn 1 calls `run_claude(research_prompt, config_dir, on_line)` where `on_line` forwards each line as an SSE `log` event via `emit`.
- Turn 2 calls `run_claude_continue(generation_prompt, config_dir, on_line)` — `--continue` ensures Claude has full Turn 1 context.
- `parse_prompts` is unchanged — it already handles raw text extraction.

### Deleted files

- `backend/automation/claude_chat.py` — Playwright submit/wait/extract functions
- `backend/automation/selectors.py` — Playwright CSS selectors for claude.ai

### SSE streaming

Each stdout line from the subprocess is forwarded as an SSE `log` event — the same event type `LogPanel` already renders. No frontend changes needed. The `on_line` callback feeds into the same async queue used by the rest of the pipeline.

## History isolation

The `--config-dir` flag points to a fixed automation-only directory (never `~/.claude`). Both Turn 1 and Turn 2 use the same config dir so `--continue` resolves correctly within the run. This directory accumulates automation session data but is completely invisible to interactive `claude` usage.

Config path is defined once in `backend/config.py` as `CLAUDE_AUTOMATION_CONFIG_DIR` so it can be overridden via environment variable if needed.

## Error handling

- Non-zero exit code from subprocess raises `RuntimeError` with stderr content.
- Empty response from either turn raises `ValueError` (same as current behavior).
- `parse_prompts` validation is unchanged.

## Testing

- Existing `parse_prompts` unit tests are unchanged.
- New unit tests for `claude_cli.py` mock `asyncio.create_subprocess_exec` to verify correct CLI args, `--config-dir` usage, `--continue` on Turn 2, and line streaming.
- Integration test for `run_research` mocks `run_claude`/`run_claude_continue` and verifies correct turn sequencing and SSE emission.

## Delivery

- Feature branch off `master`
- PR to `main` on GitHub repo
