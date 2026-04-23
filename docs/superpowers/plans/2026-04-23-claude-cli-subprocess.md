# Claude CLI Subprocess Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the Playwright browser automation for the Claude research step with `claude` CLI subprocess calls, streaming output line-by-line to SSE, with conversation history isolated from the user's main `~/.claude` via a dedicated config directory.

**Architecture:** A new `backend/automation/claude_cli.py` module wraps `asyncio.create_subprocess_exec` calls to the `claude` CLI. `backend/services/research.py` drops its `page: Page` parameter and calls `run_claude` / `run_claude_continue` instead. `run_manager.py` removes all Claude-page setup and passes a sync `on_line` callback to `run_research` that forwards each line as an SSE log event.

**Tech Stack:** Python `asyncio.subprocess`, `claude` CLI (Claude Code), pydantic-settings, pytest + `unittest.mock`

---

## File Map

| Action | Path | Responsibility |
|--------|------|----------------|
| Create | `backend/automation/claude_cli.py` | Subprocess wrapper: `run_claude`, `run_claude_continue` |
| Modify | `backend/config.py` | Add `claude_automation_config_dir` setting |
| Modify | `backend/services/research.py` | Replace `page: Page` with `on_line` callback; use `claude_cli` |
| Modify | `backend/services/run_manager.py` | Remove Claude page setup; update `run_research` call |
| Create | `tests/test_claude_cli.py` | Unit tests for `claude_cli.py` |
| Modify | `tests/test_research.py` | Update orchestration tests to new signature |
| Modify | `tests/test_config.py` | Add test for new config field |
| Delete | `backend/automation/claude_chat.py` | Replaced by `claude_cli.py` |
| Delete | `backend/automation/selectors.py` | Claude selectors no longer needed |
| Delete | `tests/test_claude_chat.py` | Tests for deleted module |

---

## Task 1: Verify `claude` CLI flags

**Files:**
- No file changes — verification only

- [ ] **Step 1: Check available `claude` CLI flags**

Run: `claude --help`

Look for a `--config-dir` flag or note the equivalent. If `--config-dir` is present, we will use it as a CLI flag. If not, we will use the `CLAUDE_CONFIG_DIR` environment variable instead. Note the result — Task 2 uses whichever approach works.

Expected: help text listing available flags. The key flag to find is how to point the CLI at a custom config directory (flag name or env var name).

- [ ] **Step 2: Verify two-turn continuation flag**

Run: `claude --help | grep -i continue`

Expected: a `--continue` flag that resumes the most recent conversation in the config dir.

---

## Task 2: Add `claude_automation_config_dir` to config

**Files:**
- Modify: `backend/config.py`
- Modify: `tests/test_config.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_config.py`:

```python
def test_settings_claude_automation_config_dir_has_default():
    """claude_automation_config_dir defaults to a path under the user's home dir."""
    from pathlib import Path
    s = Settings(_env_file=None)
    assert "claude-automation" in s.claude_automation_config_dir
    # Must be an absolute path string
    assert Path(s.claude_automation_config_dir).is_absolute()


def test_settings_claude_automation_config_dir_overridable(monkeypatch):
    """claude_automation_config_dir can be overridden via environment variable."""
    monkeypatch.setenv("CLAUDE_AUTOMATION_CONFIG_DIR", "/custom/claude-config")
    s = Settings(_env_file=None)
    assert s.claude_automation_config_dir == "/custom/claude-config"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_config.py -v`

Expected: FAIL — `Settings` has no attribute `claude_automation_config_dir`

- [ ] **Step 3: Add the setting to `backend/config.py`**

Replace the full contents of `backend/config.py` with:

```python
import os
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_CLAUDE_CONFIG = str(Path.home() / ".claude-automation")


class Settings(BaseSettings):
    cdp_port: int = 9222
    output_dir: str = "./output"
    claude_automation_config_dir: str = _DEFAULT_CLAUDE_CONFIG

    model_config = SettingsConfigDict(env_file=".env")


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_config.py -v`

Expected: PASS (all 5 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/config.py tests/test_config.py
git commit -m "feat: add claude_automation_config_dir setting"
```

---

## Task 3: Create `backend/automation/claude_cli.py` (TDD)

**Files:**
- Create: `backend/automation/claude_cli.py`
- Create: `tests/test_claude_cli.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_claude_cli.py`:

```python
"""
tests/test_claude_cli.py

Unit tests for backend/automation/claude_cli.py.

All subprocess calls are mocked — no live claude CLI required.
"""
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, call


def _make_process(stdout_lines: list[str], returncode: int = 0, stderr: bytes = b""):
    """Return a mock asyncio.Process with pre-configured stdout and returncode."""
    proc = MagicMock()
    proc.returncode = returncode

    # stdout is an async iterable of encoded lines
    async def _aiter():
        for line in stdout_lines:
            yield (line + "\n").encode()

    proc.stdout = MagicMock()
    proc.stdout.__aiter__ = lambda self: _aiter()
    proc.wait = AsyncMock(return_value=returncode)
    proc.stderr = MagicMock()
    proc.stderr.read = AsyncMock(return_value=stderr)
    return proc


@pytest.mark.asyncio
async def test_run_claude_returns_joined_lines():
    """run_claude returns all stdout lines joined by newline."""
    from backend.automation.claude_cli import run_claude

    proc = _make_process(["line one", "line two", "line three"])
    with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
        result = await run_claude("hello", "/tmp/cfg")

    assert result == "line one\nline two\nline three"


@pytest.mark.asyncio
async def test_run_claude_uses_print_mode_flag():
    """run_claude spawns `claude -p <prompt>` with config isolation."""
    from backend.automation.claude_cli import run_claude

    proc = _make_process(["ok"])
    with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
        await run_claude("my prompt", "/tmp/cfg")

    args = mock_exec.call_args[0]
    assert args[0] == "claude"
    assert "-p" in args
    assert "my prompt" in args


@pytest.mark.asyncio
async def test_run_claude_isolates_config_dir():
    """run_claude passes config dir for history isolation (flag or env var)."""
    from backend.automation.claude_cli import run_claude

    proc = _make_process(["ok"])
    with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
        await run_claude("prompt", "/tmp/isolated-cfg")

    args = mock_exec.call_args[0]
    kwargs = mock_exec.call_args[1]
    # Either the config dir appears as a CLI arg OR in the env
    config_in_args = "/tmp/isolated-cfg" in args
    config_in_env = "/tmp/isolated-cfg" in (kwargs.get("env") or {}).values()
    assert config_in_args or config_in_env, (
        "config_dir must appear in CLI args or subprocess env"
    )


@pytest.mark.asyncio
async def test_run_claude_calls_on_line_per_line():
    """run_claude calls on_line callback for each stdout line."""
    from backend.automation.claude_cli import run_claude

    proc = _make_process(["alpha", "beta", "gamma"])
    collected: list[str] = []

    def on_line(line: str) -> None:
        collected.append(line)

    with patch("asyncio.create_subprocess_exec", return_value=proc):
        await run_claude("prompt", "/tmp/cfg", on_line=on_line)

    assert collected == ["alpha", "beta", "gamma"]


@pytest.mark.asyncio
async def test_run_claude_raises_on_nonzero_exit():
    """run_claude raises RuntimeError when the subprocess exits non-zero."""
    from backend.automation.claude_cli import run_claude

    proc = _make_process([], returncode=1, stderr=b"auth error")
    with patch("asyncio.create_subprocess_exec", return_value=proc):
        with pytest.raises(RuntimeError, match="auth error"):
            await run_claude("prompt", "/tmp/cfg")


@pytest.mark.asyncio
async def test_run_claude_continue_uses_continue_flag():
    """run_claude_continue spawns `claude --continue -p <prompt>`."""
    from backend.automation.claude_cli import run_claude_continue

    proc = _make_process(["response"])
    with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
        await run_claude_continue("turn2", "/tmp/cfg")

    args = mock_exec.call_args[0]
    assert "--continue" in args
    assert "-p" in args
    assert "turn2" in args


@pytest.mark.asyncio
async def test_run_claude_continue_isolates_same_config_dir():
    """run_claude_continue uses the same config_dir as run_claude for --continue to work."""
    from backend.automation.claude_cli import run_claude_continue

    proc = _make_process(["ok"])
    with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
        await run_claude_continue("prompt", "/tmp/isolated-cfg")

    args = mock_exec.call_args[0]
    kwargs = mock_exec.call_args[1]
    config_in_args = "/tmp/isolated-cfg" in args
    config_in_env = "/tmp/isolated-cfg" in (kwargs.get("env") or {}).values()
    assert config_in_args or config_in_env
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_claude_cli.py -v`

Expected: FAIL — `cannot import name 'run_claude' from 'backend.automation.claude_cli'` (module doesn't exist yet)

- [ ] **Step 3: Implement `backend/automation/claude_cli.py`**

> **Note:** In Step 1 of Task 1 you verified whether `claude` uses `--config-dir` as a CLI flag or `CLAUDE_CONFIG_DIR` as an env var. Use whichever approach you confirmed. The implementation below uses the CLI flag approach (`--config-dir`). If the env var approach is needed, replace the `--config-dir` argument with `env={**os.environ, "CLAUDE_CONFIG_DIR": config_dir}` in the subprocess calls.

Create `backend/automation/claude_cli.py`:

```python
import asyncio
import os
from typing import Callable


async def run_claude(
    prompt: str,
    config_dir: str,
    on_line: Callable[[str], None] | None = None,
) -> str:
    """
    Spawn `claude -p <prompt> --config-dir <config_dir>` as a subprocess.

    Reads stdout line-by-line, calling on_line for each line.
    Returns the full response as a single string (lines joined by newline).

    Raises RuntimeError if the process exits with a non-zero code.
    """
    proc = await asyncio.create_subprocess_exec(
        "claude", "-p", prompt, "--config-dir", config_dir,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    lines: list[str] = []
    async for raw in proc.stdout:
        line = raw.decode().rstrip("\n")
        lines.append(line)
        if on_line is not None:
            on_line(line)
    await proc.wait()
    if proc.returncode != 0:
        stderr = await proc.stderr.read()
        raise RuntimeError(
            f"claude CLI exited with code {proc.returncode}: {stderr.decode().strip()}"
        )
    return "\n".join(lines)


async def run_claude_continue(
    prompt: str,
    config_dir: str,
    on_line: Callable[[str], None] | None = None,
) -> str:
    """
    Spawn `claude --continue -p <prompt> --config-dir <config_dir>`.

    Continues the most recent conversation in config_dir (Turn 2 of the
    two-turn research flow). Otherwise identical to run_claude.
    """
    proc = await asyncio.create_subprocess_exec(
        "claude", "--continue", "-p", prompt, "--config-dir", config_dir,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    lines: list[str] = []
    async for raw in proc.stdout:
        line = raw.decode().rstrip("\n")
        lines.append(line)
        if on_line is not None:
            on_line(line)
    await proc.wait()
    if proc.returncode != 0:
        stderr = await proc.stderr.read()
        raise RuntimeError(
            f"claude CLI exited with code {proc.returncode}: {stderr.decode().strip()}"
        )
    return "\n".join(lines)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_claude_cli.py -v`

Expected: PASS (all 7 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/automation/claude_cli.py tests/test_claude_cli.py
git commit -m "feat: add claude_cli subprocess wrapper with run_claude and run_claude_continue"
```

---

## Task 4: Update `backend/services/research.py` (TDD)

**Files:**
- Modify: `backend/services/research.py`
- Modify: `tests/test_research.py`

- [ ] **Step 1: Update tests in `tests/test_research.py`**

Replace the entire `tests/test_research.py` with:

```python
"""
tests/test_research.py

Unit tests for backend/services/research.py.

Tests cover:
  - parse_prompts: extract and validate JSON array from Claude response
  - run_research: orchestration, idempotency guard, state/CSV persistence
"""
import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch, call

from backend.state import PipelineState, PromptRecord


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def _make_prompt_item(n: int) -> dict:
    return {
        "prompt": (
            f"Wide-angle shot, 16:9 landscape orientation, no visible human faces, "
            f"Canon EOS R5, 24-70mm f/2.8, golden hour lighting, scene {n}"
        ),
        "title": f"Professional Stock Photo Title {n}",
        "keywords": [f"keyword{i}" for i in range(1, 51)],
        "category": "Nature",
    }


def sample_claude_json() -> str:
    return json.dumps([_make_prompt_item(i) for i in range(1, 11)])


def sample_claude_json_fenced() -> str:
    return f"```json\n{sample_claude_json()}\n```"


# ---------------------------------------------------------------------------
# parse_prompts tests (unchanged)
# ---------------------------------------------------------------------------


def test_parse_prompts_ten_items():
    from backend.services.research import parse_prompts
    result = parse_prompts(sample_claude_json())
    assert len(result) == 10


def test_parse_prompts_accepts_code_fence():
    from backend.services.research import parse_prompts
    result = parse_prompts(sample_claude_json_fenced())
    assert len(result) == 10


def test_parse_prompts_wrong_count():
    from backend.services.research import parse_prompts
    five_items = json.dumps([_make_prompt_item(i) for i in range(1, 6)])
    with pytest.raises(ValueError, match="Expected JSON array of 10"):
        parse_prompts(five_items)


def test_parse_prompts_empty_text():
    from backend.services.research import parse_prompts
    with pytest.raises(ValueError):
        parse_prompts("")


def test_parse_prompt_fields_present():
    from backend.services.research import parse_prompts
    result = parse_prompts(sample_claude_json())
    for item in result:
        assert item["prompt"].strip()
        assert item["title"].strip()
        assert isinstance(item["keywords"], list)
        assert len(item["keywords"]) > 0
        assert item["category"].strip()


def test_parse_prompt_keywords_count():
    from backend.services.research import parse_prompts
    result = parse_prompts(sample_claude_json())
    for i, item in enumerate(result):
        assert len(item["keywords"]) == 50, f"Prompt {i+1}: expected 50 keywords"


def test_parse_prompts_invalid_json():
    from backend.services.research import parse_prompts
    with pytest.raises(ValueError, match="JSON parse error"):
        parse_prompts("[not: valid json]")


# ---------------------------------------------------------------------------
# run_research orchestration tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_research_skips_when_state_exists():
    """When read_state returns a PipelineState with 10 prompts, no CLI calls are made."""
    from backend.services.research import run_research

    existing_prompts = [
        PromptRecord(
            index=i, prompt=f"p{i}", title=f"T{i}",
            keywords=[f"k{j}" for j in range(50)], category="Nature",
        )
        for i in range(1, 11)
    ]
    existing_state = PipelineState(
        topic="test", niche="nature", output_dir="/tmp/out",
        prompts=existing_prompts,
    )

    with patch("backend.services.research.read_state", return_value=existing_state), \
         patch("backend.services.research.run_claude", new_callable=AsyncMock) as mock_run:

        result = await run_research("test", "nature", Path("/tmp/out"))

    mock_run.assert_not_awaited()
    assert result is existing_state


@pytest.mark.asyncio
async def test_run_research_calls_turn1_then_turn2():
    """run_research calls run_claude for Turn 1 then run_claude_continue for Turn 2."""
    from backend.services.research import run_research

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state"), \
         patch("backend.services.research.write_csv"), \
         patch("backend.services.research.run_claude", new_callable=AsyncMock, return_value="research text") as mock_t1, \
         patch("backend.services.research.run_claude_continue", new_callable=AsyncMock, return_value=sample_claude_json()) as mock_t2:

        await run_research("sunset", "nature", Path("/tmp/out"))

    mock_t1.assert_awaited_once()
    mock_t2.assert_awaited_once()


@pytest.mark.asyncio
async def test_run_research_passes_on_line_to_both_turns():
    """run_research passes the on_line callback to both run_claude and run_claude_continue."""
    from backend.services.research import run_research

    collected: list[str] = []

    def on_line(line: str) -> None:
        collected.append(line)

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state"), \
         patch("backend.services.research.write_csv"), \
         patch("backend.services.research.run_claude", new_callable=AsyncMock, return_value="research text") as mock_t1, \
         patch("backend.services.research.run_claude_continue", new_callable=AsyncMock, return_value=sample_claude_json()) as mock_t2:

        await run_research("sunset", "nature", Path("/tmp/out"), on_line=on_line)

    # Verify on_line was passed to both calls (as keyword or positional arg)
    t1_kwargs = mock_t1.call_args[1] if mock_t1.call_args[1] else {}
    t1_args = mock_t1.call_args[0]
    t2_kwargs = mock_t2.call_args[1] if mock_t2.call_args[1] else {}
    t2_args = mock_t2.call_args[0]
    assert on_line in t1_args or t1_kwargs.get("on_line") is on_line
    assert on_line in t2_args or t2_kwargs.get("on_line") is on_line


@pytest.mark.asyncio
async def test_run_research_writes_state_and_csv():
    """run_research calls write_state and write_csv after successful generation."""
    from backend.services.research import run_research

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state") as mock_ws, \
         patch("backend.services.research.write_csv") as mock_wc, \
         patch("backend.services.research.run_claude", new_callable=AsyncMock, return_value="research text"), \
         patch("backend.services.research.run_claude_continue", new_callable=AsyncMock, return_value=sample_claude_json()):

        await run_research("sunset", "nature", Path("/tmp/out"))

    mock_ws.assert_called_once()
    mock_wc.assert_called_once()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_research.py -v`

Expected: orchestration tests FAIL — `run_research` still requires `page` argument and imports old modules.

- [ ] **Step 3: Rewrite `backend/services/research.py`**

Replace the entire file:

```python
"""
backend/services/research.py

Research orchestration service.

Two-turn claude CLI conversation:
  Turn 1 — Research: Claude analyses the topic and shares findings.
  Turn 2 — Generation: Claude generates a JSON array of 10 prompts.

Exports:
    run_research   — async orchestration entry point
    parse_prompts  — extract and validate JSON array from Claude's response
"""
import json
import logging
import re
from pathlib import Path
from typing import Callable

from backend.automation.claude_cli import run_claude, run_claude_continue
from backend.automation.prompts import build_generation_prompt, build_research_prompt
from backend.config import get_settings
from backend.state import (
    PipelineState,
    PromptRecord,
    read_state,
    write_csv,
    write_state,
)

logger = logging.getLogger(__name__)


def parse_prompts(raw_text: str) -> list[dict]:
    """
    Extract and validate the JSON array from Claude's generation response.

    Strips optional ```json ... ``` code fence, parses the JSON, and validates
    that exactly 10 items are returned with the required keys.

    Args:
        raw_text: Full text returned by Claude for the generation turn.

    Returns:
        List of 10 dicts with keys: prompt, title, keywords, category.

    Raises:
        ValueError: If JSON cannot be parsed or item count is not exactly 10.
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("Claude returned an empty response for the generation turn.")

    text = raw_text.strip()

    fence_match = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    if fence_match:
        text = fence_match.group(1).strip()

    array_start = text.find("[")
    array_end = text.rfind("]")
    if array_start == -1 or array_end == -1:
        raise ValueError(
            f"No JSON array found in Claude response. "
            f"First 500 chars: {raw_text[:500]}"
        )
    text = text[array_start: array_end + 1]

    try:
        items = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"JSON parse error: {exc}. First 500 chars: {raw_text[:500]}"
        ) from exc

    if not isinstance(items, list) or len(items) != 10:
        raise ValueError(
            f"Expected JSON array of 10 items, got "
            f"{len(items) if isinstance(items, list) else type(items).__name__}."
        )

    required_keys = {"prompt", "title", "keywords", "category"}
    for i, item in enumerate(items):
        missing = required_keys - set(item.keys())
        if missing:
            raise ValueError(f"Item {i + 1} missing keys: {missing}")
        if not isinstance(item["keywords"], list):
            raise ValueError(
                f"Item {i + 1} 'keywords' must be a JSON array, "
                f"got {type(item['keywords']).__name__}"
            )

    return items


async def run_research(
    topic: str,
    niche: str,
    output_dir: Path,
    notes: str = "",
    on_line: Callable[[str], None] | None = None,
) -> PipelineState:
    """
    Orchestrate the two-turn Claude research conversation via the CLI.

    Idempotency: if a state.json with 10 valid prompts already exists in
    output_dir, returns the existing state without calling Claude.

    Turn 1 — Research: run_claude with the research prompt; streams each
              stdout line via on_line.
    Turn 2 — Generation: run_claude_continue with the generation prompt;
              streams each stdout line via on_line. The --continue flag
              ensures Claude has full Turn 1 context.

    All CLI calls use the isolated config dir from settings so automated
    conversations never appear in the user's interactive claude history.

    Args:
        topic:      Photography topic (e.g. "sustainable farming").
        niche:      Adobe Stock niche (e.g. "agriculture").
        output_dir: Directory for state.json and metadata.csv output.
        notes:      Optional extra instructions for the research prompt.
        on_line:    Optional sync callback called with each stdout line.

    Returns:
        PipelineState with 10 populated PromptRecord entries.
    """
    existing = read_state(output_dir)
    if existing is not None and len(existing.prompts) == 10:
        logger.info("Existing state with 10 prompts found — skipping Claude call.")
        return existing

    config_dir = get_settings().claude_automation_config_dir

    # Turn 1 — Research
    logger.info("Turn 1: submitting research prompt to Claude CLI.")
    await run_claude(
        build_research_prompt(topic, niche, notes),
        config_dir,
        on_line,
    )
    logger.info("Turn 1 complete — research response received.")

    # Turn 2 — Generation
    logger.info("Turn 2: submitting generation prompt to Claude CLI.")
    generation_text = await run_claude_continue(
        build_generation_prompt(),
        config_dir,
        on_line,
    )
    logger.info("Turn 2 complete — generation response received.")

    parsed = parse_prompts(generation_text)

    records: list[PromptRecord] = []
    for i, item in enumerate(parsed):
        kws = item["keywords"]
        if len(kws) > 50:
            logger.warning("Prompt %d has %d keywords — truncating to 50.", i + 1, len(kws))
            kws = kws[:50]
        records.append(
            PromptRecord(
                index=i + 1,
                prompt=item["prompt"],
                title=item["title"],
                keywords=kws,
                category=item["category"],
            )
        )

    state = PipelineState(
        topic=topic,
        niche=niche,
        output_dir=str(output_dir),
        prompts=records,
    )

    write_state(state, output_dir)
    write_csv(state, output_dir)

    logger.info("Research complete — state and CSV written to %s.", output_dir)
    return state
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_research.py -v`

Expected: PASS (all 11 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/services/research.py tests/test_research.py
git commit -m "feat: replace Playwright research with claude CLI subprocess"
```

---

## Task 5: Update `backend/services/run_manager.py`

**Files:**
- Modify: `backend/services/run_manager.py`

- [ ] **Step 1: Remove Claude page imports and update `_execute_pipeline`**

Make the following targeted edits to `backend/services/run_manager.py`:

**Remove this import (line 29):**
```python
from backend.automation.selectors import CLAUDE_INPUT_SELECTOR
```

**In `_execute_pipeline`, remove the Claude-page block:**

Find and remove:
```python
claude_page = find_tab_by_url(context, "claude.ai")
```

Find and remove the entire "Stage 1: Research — open a fresh Claude session first" block:
```python
# Stage 1: Research — open a fresh Claude session first
_emit(record, "research_started", "Opening fresh Claude session...")
await claude_page.goto(
    "https://claude.ai/new?incognito",
    wait_until="domcontentloaded",
    timeout=30000,
)
# Wait for the chat input to be ready (React renders after DOM)
await claude_page.locator(CLAUDE_INPUT_SELECTOR).wait_for(
    state="visible", timeout=30000
)
_emit(record, "research_started", "Research phase started — submitting to Claude")
state = await run_research(claude_page, topic, niche, output_dir, notes)
```

**Replace it with:**
```python
# Stage 1: Research — run via claude CLI subprocess
_emit(record, "research_started", "Research phase started — submitting to Claude CLI")

def _on_research_line(line: str) -> None:
    _emit(record, "research_started", line)

state = await run_research(topic, niche, output_dir, notes, on_line=_on_research_line)
```

- [ ] **Step 2: Run the existing run_manager tests**

Run: `pytest tests/test_run_manager.py tests/test_run_api.py -v`

Expected: PASS — no tests should reference the removed chrome/claude-page code path directly. If any tests fail, read the error and fix the import or mock path.

- [ ] **Step 3: Commit**

```bash
git add backend/services/run_manager.py
git commit -m "feat: remove claude page setup from run_manager, wire on_line callback"
```

---

## Task 6: Delete obsolete files

**Files:**
- Delete: `backend/automation/claude_chat.py`
- Delete: `backend/automation/selectors.py`
- Delete: `tests/test_claude_chat.py`

- [ ] **Step 1: Verify nothing else imports these files**

Run:
```bash
grep -rn "from backend.automation.claude_chat" backend/ tests/
grep -rn "from backend.automation.selectors" backend/ tests/
grep -rn "import claude_chat\|import selectors" backend/ tests/
```

Expected: no matches (we already removed the import from `run_manager.py` in Task 5).

- [ ] **Step 2: Delete the files**

```bash
git rm backend/automation/claude_chat.py
git rm backend/automation/selectors.py
git rm tests/test_claude_chat.py
```

- [ ] **Step 3: Commit**

```bash
git commit -m "chore: delete playwright claude_chat, selectors, and their tests"
```

---

## Task 7: Run full test suite

**Files:**
- No changes

- [ ] **Step 1: Run the full test suite**

Run: `pytest --tb=short -q`

Expected: all tests pass; no import errors from deleted modules.

If any test imports `claude_chat` or `selectors`, update the import to the new module or remove the test if it covered deleted functionality.

- [ ] **Step 2: Verify `claude_cli.py` is importable**

Run: `python -c "from backend.automation.claude_cli import run_claude, run_claude_continue; print('OK')`

Expected: `OK`

- [ ] **Step 3: Commit (if any fixes were needed)**

```bash
git add -p
git commit -m "fix: resolve any remaining import issues after cleanup"
```

---

## Task 8: Create GitHub PR

**Files:**
- No code changes

- [ ] **Step 1: Check remote and push the branch**

```bash
git remote -v
```

If `origin` is set (GitHub repo), push:

```bash
git push origin master
```

If the project is on a feature branch, push that branch and create a PR:

```bash
git push origin HEAD
gh pr create \
  --title "feat: replace Playwright Claude automation with claude CLI subprocess" \
  --body "$(cat <<'EOF'
## Summary
- Replaces `claude_chat.py` Playwright browser automation with `claude` CLI subprocess calls
- Two-turn conversation preserved via `claude -p` (Turn 1) + `claude --continue -p` (Turn 2)
- Stdout streamed line-by-line to SSE `log` events — dashboard LogPanel unchanged
- Automated runs isolated from user's interactive claude history via dedicated `--config-dir`
- New `claude_automation_config_dir` setting in `config.py` (overridable via env var)

## Files changed
- `backend/automation/claude_cli.py` — new subprocess wrapper
- `backend/services/research.py` — drops `page: Page`, uses CLI
- `backend/services/run_manager.py` — removes chrome/claude-page setup for research
- `backend/config.py` — adds `claude_automation_config_dir`
- Deleted: `claude_chat.py`, `selectors.py`, `test_claude_chat.py`

## Test plan
- [ ] `pytest tests/test_claude_cli.py` — all subprocess wrapper tests pass
- [ ] `pytest tests/test_research.py` — all orchestration tests pass
- [ ] `pytest tests/test_config.py` — config default and override tests pass
- [ ] `pytest --tb=short -q` — full suite green

🤖 Generated with [Claude Code](https://claude.ai/claude-code)
EOF
)"
```

- [ ] **Step 2: Confirm PR URL is returned and share it**

Expected: `gh pr create` prints the PR URL. Copy it and share with the team.
