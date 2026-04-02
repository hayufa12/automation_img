"""
backend/services/run_manager.py
Run orchestration module.

Owns the in-memory run registry, asyncio.Lock enforcement, SSE event formatting,
and the background pipeline task that wires run_research + run_flow together.

Exports:
    RunRecord       — in-memory dataclass for a single pipeline run
    start_run       — creates a RunRecord and launches the background task
    cancel_run      — sets the cancel_event on the active run
    approve_run     — sets the approval_event on the active run (resumes pipeline)
    get_active_run  — retrieve active RunRecord by run_id
    is_run_active   — check whether _run_lock is currently held
    format_sse_event — format a structured SSE wire-format string
    make_emit_fn    — create an emit_fn adapter for run_flow
    event_generator — async generator that drains the run queue for SSE streaming
"""
import asyncio
import json
import logging
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncGenerator

from backend.automation.chrome import attach_to_chrome, find_tab_by_url
from backend.config import Settings
from backend.services.research import run_research
from backend.services.flow import run_flow

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level run state
# ---------------------------------------------------------------------------

_run_lock = asyncio.Lock()
_active_run: "RunRecord | None" = None


# ---------------------------------------------------------------------------
# RunRecord dataclass
# ---------------------------------------------------------------------------

@dataclass
class RunRecord:
    run_id: str
    task: asyncio.Task | None
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    approval_event: asyncio.Event = field(default_factory=asyncio.Event)
    current_step: str = ""
    output_dir: str = ""


# ---------------------------------------------------------------------------
# SSE formatting helpers
# ---------------------------------------------------------------------------

def format_sse_event(step: str, message: str, data: dict | None = None) -> str:
    """
    Format a structured SSE event as wire-format string.

    Returns a string of the form:
        data: {"step": "...", "message": "...", "data": {...}}\\n\\n

    The `data` field is omitted when None.
    """
    payload: dict = {"step": step, "message": message}
    if data is not None:
        payload["data"] = data
    return f"data: {json.dumps(payload)}\n\n"


def _emit(record: "RunRecord", step: str, message: str, data: dict | None = None) -> None:
    """Internal helper: update current_step, format event, and enqueue."""
    record.current_step = step
    event_str = format_sse_event(step, message, data)
    record.queue.put_nowait(event_str)


def make_emit_fn(record: "RunRecord"):
    """
    Create an emit_fn adapter for run_flow.

    run_flow calls emit_fn(plain_string_message). This adapter wraps that
    into a structured SSE event with step="image_generating" and puts it
    on the run's queue.
    """
    def emit(message: str) -> None:
        event_str = format_sse_event("image_generating", message)
        record.queue.put_nowait(event_str)
    return emit


# ---------------------------------------------------------------------------
# Run registry accessors
# ---------------------------------------------------------------------------

def get_active_run(run_id: str) -> "RunRecord | None":
    """Return the active RunRecord if its run_id matches, else None."""
    global _active_run
    if _active_run is not None and _active_run.run_id == run_id:
        return _active_run
    return None


def is_run_active() -> bool:
    """Return True if the run lock is currently held (pipeline running)."""
    return _run_lock.locked()


# ---------------------------------------------------------------------------
# SSE event generator
# ---------------------------------------------------------------------------

async def event_generator(record: "RunRecord") -> AsyncGenerator[str, None]:
    """
    Async generator that yields SSE-formatted event strings.

    Mid-run reconnect: if record.current_step is set, immediately yield a
    synthetic event before draining the live queue. This ensures the dashboard
    is not blank when a client reconnects mid-run.

    Terminates when the sentinel None is dequeued (pipeline finished or error).
    """
    # Mid-run reconnect: emit synthetic current-step immediately
    if record.current_step:
        yield format_sse_event(record.current_step, f"(resumed) Currently: {record.current_step}")
    # Drain live queue until sentinel
    while True:
        event = await record.queue.get()
        if event is None:
            break
        yield event


# ---------------------------------------------------------------------------
# Background pipeline task
# ---------------------------------------------------------------------------

async def _execute_pipeline(
    record: "RunRecord",
    topic: str,
    niche: str,
    notes: str,
    settings: Settings,
) -> None:
    """
    Background coroutine: acquire run lock and execute the full pipeline.

    Stages:
    1. Attach to Chrome and locate the Claude and Flow tabs.
    2. Run research phase via run_research.
    3. Check cancel_event between stages.
    4. Run image generation phase via run_flow with emit_fn + cancel_event.
    5. Emit final complete/cancelled event.

    Always closes the browser and puts sentinel None on the queue in finally
    blocks so the SSE stream is always properly terminated.
    """
    global _active_run
    async with _run_lock:
        try:
            output_dir = Path(settings.output_dir) / topic.lower().replace(" ", "-")
            record.output_dir = str(output_dir)

            # Attach to Chrome
            browser, context = await attach_to_chrome(settings.cdp_port)
            try:
                claude_page = find_tab_by_url(context, "claude.ai")
                flow_page = find_tab_by_url(context, "labs.google/fx/tools/flow")

                # Stage 1: Research
                _emit(record, "research_started", "Research phase started — submitting to Claude")
                state = await run_research(claude_page, topic, niche, output_dir, notes)

                # Emit prompts_generated with full prompt data for dashboard review
                _emit(record, "prompts_generated", f"{len(state.prompts)} prompts generated", {
                    "count": len(state.prompts),
                    "prompts": [{"title": p.title, "prompt": p.prompt} for p in state.prompts],
                })

                # Wait for user approval before starting image generation
                await record.approval_event.wait()

                # Check cancel between stages
                if record.cancel_event.is_set():
                    completed = sum(1 for p in state.prompts if p.completed)
                    _emit(record, "cancelled", f"Run cancelled after {completed}/10 images")
                    return

                # Stage 2: Image generation
                emit_fn = make_emit_fn(record)
                state = await run_flow(
                    flow_page,
                    state,
                    output_dir,
                    emit_fn=emit_fn,
                    cancel_event=record.cancel_event,
                )

                # Determine final status
                if record.cancel_event.is_set():
                    completed = sum(1 for p in state.prompts if p.completed)
                    _emit(record, "cancelled", f"Run cancelled after {completed}/10 images")
                else:
                    skipped = [p.index for p in state.prompts if not p.completed]
                    _emit(
                        record,
                        "complete",
                        "Pipeline complete",
                        {"skipped": skipped} if skipped else None,
                    )

            finally:
                await browser.close()

        except Exception as exc:
            logger.exception("Pipeline failed: %s", exc)
            _emit(record, "error", f"Pipeline error: {exc}")
        finally:
            await record.queue.put(None)  # sentinel — closes SSE stream
            _active_run = None


# ---------------------------------------------------------------------------
# Public start / cancel API
# ---------------------------------------------------------------------------

async def start_run(topic: str, niche: str, notes: str, settings: Settings) -> "RunRecord":
    """
    Create a RunRecord and launch the pipeline as a background asyncio task.

    Raises RuntimeError if a run is already in progress (lock held).
    """
    global _active_run
    if _run_lock.locked():
        raise RuntimeError("A run is already in progress")

    run_id = str(uuid.uuid4())
    record = RunRecord(run_id=run_id, task=None)
    _active_run = record

    record.task = asyncio.create_task(
        _execute_pipeline(record, topic, niche, notes, settings)
    )
    return record


async def cancel_run(run_id: str) -> bool:
    """
    Set the cancel_event on the active run matching run_id.

    Returns True if the cancel was applied, False if no matching active run.
    """
    global _active_run
    if _active_run is None or _active_run.run_id != run_id:
        return False
    _active_run.cancel_event.set()
    return True


async def approve_run(run_id: str) -> bool:
    """
    Set the approval_event on the active run matching run_id, resuming the pipeline.

    Returns True if the approval was applied, False if no matching active run.
    """
    global _active_run
    if _active_run is None or _active_run.run_id != run_id:
        return False
    _active_run.approval_event.set()
    return True
