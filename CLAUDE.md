# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Running the app
```bash
# Start everything (Mac/Linux — checks prereqs, installs deps, launches both servers)
./start.sh

# Windows
start-all.bat

# Manual: backend (from project root)
python main.py

# Manual: frontend
cd frontend && npm run dev
```

### Tests
```bash
# All tests (excluding live-browser tests)
pytest --ignore=tests/test_flow_chat.py --ignore=tests/test_chrome.py

# All tests including browser tests (requires Chrome open with CDP)
pytest

# Single file
pytest tests/test_research.py -v

# Single test
pytest tests/test_research.py::test_run_research_writes_state_and_csv -v
```

`asyncio_mode = auto` is set in `pytest.ini` — all async tests work without `@pytest.mark.asyncio`.

### Frontend type check
```bash
cd frontend && npx tsc --noEmit
```

### Environment
Copy `.env.example` to `.env`. The only settings are `CDP_PORT` (default 9222) and `OUTPUT_DIR` (default `./output`). Both can also be changed at runtime via the dashboard Settings modal.

---

## Architecture

### Pipeline overview

```
React Dashboard (port 3000)
    ↓ POST /api/run  +  GET /api/run/{id}/stream (SSE)
FastAPI Backend (port 8000)
    ├── run_manager.py  —  asyncio.Lock (one run at a time), RunRecord, SSE queue
    ├── research.py     —  two-turn Claude CLI subprocess conversation
    │       └── prompts.py  —  build_research_prompt / build_generation_prompt
    └── flow.py         —  Playwright automation of Flow by Google tab
Chrome (CDP port 9222)
    ├── claude.ai tab   —  NOT used for research (CLI subprocess instead)
    └── Flow by Google tab  —  image generation (still uses Playwright/CDP)
output/{topic-slug}/
    ├── state.json      —  pipeline state (enables resume on failure)
    ├── metadata.csv    —  Adobe Stock upload format
    └── *.jpg           —  10 generated images
```

### Key design decisions

**Claude research uses CLI subprocess, not browser automation.** `backend/automation/claude_cli.py` spawns `claude -p <prompt>` and `claude --continue -p <prompt>`. Session isolation is achieved by setting `cwd` to `claude_automation_config_dir` (default `~/.claude-automation`). The `.claude.ai` tab discovery in `chrome_status` is vestigial — it's only checked for connection health.

**Two-turn research flow.** Turn 1 (`run_claude`) researches the topic. Turn 2 (`run_claude_continue`) generates a JSON array of exactly 10 prompts using Turn 1 as context. Both turns receive `style` and `elements` parameters that get injected into the prompts.

**Approval gate.** After research, `_execute_pipeline` emits a `prompts_generated` SSE event and calls `await record.approval_event.wait()`. The pipeline is suspended until the user clicks Approve (or Regenerate, which cancels and restarts).

**Idempotency.** `run_research` skips Claude entirely if `state.json` already has 10 prompts. `run_flow` skips individual images where `completed=True`. This enables safe resume after crash.

**SSE mid-run reconnect.** `event_generator` replays `record.current_step` as a synthetic event on reconnect so the dashboard is never blank.

**Cooperative cancellation.** `cancel_event` (asyncio.Event) is checked between images in `run_flow`. The pipeline finishes the current image before stopping.

### State shape

`backend/state.py` defines `PipelineState` and `PromptRecord` (Pydantic models). `write_state`/`read_state` persist to `state.json`. `write_csv` produces Adobe Stock–compatible `metadata.csv` with columns: `Filename, Title, Keywords, Category, Releases`.

### Frontend

`useDashboard.ts` is the single state machine. It drives all phases (`idle → running → awaiting_approval → running → complete`), owns the SSE `EventSource` connection, and stores `formDataRef` (all 5 form fields including `style`/`elements`) for the regenerate-prompts replay.

The Next.js `next.config.ts` rewrites `/api/*` to `http://localhost:8000/api/*` in dev. In `useDashboard.ts`, the SSE connection bypasses this rewrite and connects directly to `http://{hostname}:8000` — this is intentional for LAN access from other devices.

**⚠️ This project uses Next.js 16.2.2 with React 19.** APIs and conventions differ significantly from earlier versions. Read `node_modules/next/dist/docs/` before making routing, layout, or server component changes.

### Tests that require live infrastructure

`tests/test_flow_chat.py` and `tests/test_chrome.py` require Chrome running with `--remote-debugging-port=9222`. Skip them in CI or when Chrome is not available with `--ignore=tests/test_flow_chat.py --ignore=tests/test_chrome.py`.
