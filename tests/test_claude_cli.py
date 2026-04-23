"""
tests/test_claude_cli.py

Unit tests for backend/automation/claude_cli.py.
All subprocess calls are mocked — no live claude CLI required.
"""
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


def _make_process(stdout_lines: list[str], returncode: int = 0, stderr: bytes = b""):
    """Return a mock asyncio.Process with pre-configured stdout and returncode."""
    proc = MagicMock()
    proc.returncode = returncode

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
    with patch("asyncio.create_subprocess_exec", return_value=proc):
        result = await run_claude("hello", "/tmp/cfg")

    assert result == "line one\nline two\nline three"


@pytest.mark.asyncio
async def test_run_claude_uses_print_mode_flag():
    """run_claude spawns `claude -p <prompt>`."""
    from backend.automation.claude_cli import run_claude

    proc = _make_process(["ok"])
    with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
        await run_claude("my prompt", "/tmp/cfg")

    args = mock_exec.call_args[0]
    assert args[0] == "claude"
    assert "-p" in args
    assert "my prompt" in args


@pytest.mark.asyncio
async def test_run_claude_isolates_via_cwd():
    """run_claude passes config_dir as the subprocess cwd for history isolation."""
    from backend.automation.claude_cli import run_claude

    proc = _make_process(["ok"])
    with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
        await run_claude("prompt", "/tmp/isolated-cfg")

    kwargs = mock_exec.call_args[1]
    assert kwargs.get("cwd") == "/tmp/isolated-cfg"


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
async def test_run_claude_continue_uses_same_cwd():
    """run_claude_continue uses config_dir as cwd so --continue finds the right session."""
    from backend.automation.claude_cli import run_claude_continue

    proc = _make_process(["ok"])
    with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
        await run_claude_continue("prompt", "/tmp/isolated-cfg")

    kwargs = mock_exec.call_args[1]
    assert kwargs.get("cwd") == "/tmp/isolated-cfg"
