"""
backend/automation/claude_cli.py

Async subprocess wrappers for the claude CLI.

Exports:
    run_claude          — spawn `claude -p <prompt>` with session isolation via cwd
    run_claude_continue — spawn `claude --continue -p <prompt>` for Turn 2
"""
import asyncio
from typing import Callable


async def run_claude(
    prompt: str,
    config_dir: str,
    on_line: Callable[[str], None] | None = None,
) -> str:
    """
    Spawn `claude -p <prompt>` with cwd=config_dir for session isolation.

    Reads stdout line-by-line, calling on_line for each line.
    Returns the full response as lines joined by newline.

    Raises RuntimeError if the process exits with a non-zero code.
    """
    proc = await asyncio.create_subprocess_exec(
        "claude", "-p", prompt,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=config_dir,
    )
    lines: list[str] = []
    async for raw in proc.stdout:
        line = raw.decode().rstrip()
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
    Spawn `claude --continue -p <prompt>` with cwd=config_dir.

    Continues the most recent conversation in config_dir (Turn 2 of the
    two-turn research flow). Otherwise identical to run_claude.
    """
    proc = await asyncio.create_subprocess_exec(
        "claude", "--continue", "-p", prompt,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=config_dir,
    )
    lines: list[str] = []
    async for raw in proc.stdout:
        line = raw.decode().rstrip()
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
