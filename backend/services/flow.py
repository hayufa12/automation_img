"""
backend/services/flow.py
Flow image generation orchestrator.

Processes all prompts via the Flow by Google tab:
submit prompt -> wait for image -> trigger download -> convert PNG to JPG -> persist state.

Exports:
    run_flow — async orchestration entry point
"""
import asyncio
import logging
from pathlib import Path
from typing import Callable

from playwright.async_api import Page

from backend.automation.chrome import setup_download_routing
from backend.automation.flow_chat import submit_prompt, wait_for_new_image, trigger_download
from backend.automation.flow_selectors import FLOW_IMAGE_SELECTOR
from backend.services.files import process_downloaded_image
from backend.state import PipelineState, write_state, write_csv

logger = logging.getLogger(__name__)


async def _ensure_gallery_view(page: Page) -> None:
    """
    If the page has navigated into the image edit view (/edit/UUID), go back
    to the project gallery so image counts and selectors work correctly.
    """
    if "/edit/" in page.url:
        project_url = page.url.split("/edit/")[0]
        await page.goto(project_url)
        await page.wait_for_load_state("networkidle")


async def _emit_progress_periodically(
    emit_fn: Callable,
    prompt_index: int,
    interval: float = 15.0,
) -> None:
    """
    Emit progress messages at regular intervals during image generation.

    Runs until cancelled. Intended to be used as an asyncio background task
    alongside the image generation wait.

    Args:
        emit_fn:      Callable that accepts a single string message.
        prompt_index: The 1-based index of the prompt being generated.
        interval:     Seconds between progress messages (default 15 s).
    """
    count = 0
    while True:
        await asyncio.sleep(interval)
        count += 1
        emit_fn(
            f"Generating image {prompt_index}/10... ({count * interval:.0f}s elapsed)"
        )


async def _process_single_image(
    page: Page,
    record,
    state: PipelineState,
    output_dir: Path,
    downloaded_paths: list,
) -> None:
    """
    Process one prompt through the full Flow pipeline.

    Steps:
    1. Record current image count before submitting.
    2. Submit the prompt text.
    3. Wait until a new image appears in the DOM.
    4. Trigger the download and wait for the file to land.
    5. Verify the downloaded file is non-empty.
    6. Convert PNG to JPG with the record's title as the filename.
    7. Mark the record complete and persist state.

    Args:
        page:             Playwright Page attached to the Flow tab.
        record:           PromptRecord for the current prompt.
        state:            Full PipelineState (needed for write_state).
        output_dir:       Directory for the final JPG and state.json.
        downloaded_paths: Shared list that accumulates downloaded file paths
                          (populated by setup_download_routing handler).

    Raises:
        TimeoutError:   If the download file does not arrive within 30 s.
        RuntimeError:   If the downloaded file is empty or missing after landing.
    """
    # Return to gallery if a previous attempt left the page on the edit view
    await _ensure_gallery_view(page)

    # Snapshot image count before submitting so we know when the new one arrives
    image_count_before = await page.locator(FLOW_IMAGE_SELECTOR).count()

    await submit_prompt(page, record.prompt)
    await wait_for_new_image(page, image_count_before, timeout_ms=120_000)

    # Snapshot existing PNGs so we can detect the newly arrived file
    existing_pngs = set(output_dir.glob("*.png"))
    dl_count_before = len(downloaded_paths)
    await trigger_download(page)

    # Wait for download — detected via either Playwright event or filesystem
    # (CDP-routed downloads land directly in output_dir without firing page.on("download"))
    deadline = asyncio.get_event_loop().time() + 60
    png_path: Path | None = None
    while png_path is None:
        if asyncio.get_event_loop().time() > deadline:
            raise TimeoutError("Download did not complete within 60 seconds")
        # Path 1: Playwright download event populated downloaded_paths
        if len(downloaded_paths) > dl_count_before:
            png_path = downloaded_paths[-1]
            break
        # Path 2: CDP-routed file appeared directly in output_dir
        new_pngs = {
            p for p in output_dir.glob("*.png")
            if p not in existing_pngs and not p.name.endswith(".crdownload")
        }
        if new_pngs:
            png_path = next(iter(new_pngs))
            break
        await asyncio.sleep(0.5)

    # Verify the file is real
    if not png_path.exists() or png_path.stat().st_size == 0:
        raise RuntimeError("Downloaded file is empty or missing")

    process_downloaded_image(png_path, record, output_dir)
    record.completed = True
    write_state(state, output_dir)
    logger.info("Prompt %d complete (%s).", record.index, record.title)


async def run_flow(
    page: Page,
    state: PipelineState,
    output_dir: Path,
    emit_fn: Callable | None = None,
    cancel_event: asyncio.Event | None = None,
) -> PipelineState:
    """
    Orchestrate image generation for all 10 prompts via Flow by Google.

    Idempotency: prompts where record.completed is True are silently skipped.
    Retry: each prompt is attempted up to 2 times; on the second failure the
    prompt is skipped and the next one is attempted.
    Progress: if emit_fn is provided, a background task fires it every 15 s
    during each image generation wait.
    Persistence: write_state is called after each successful image; write_csv
    is called once after all prompts have been processed.
    Cancellation: if cancel_event is set between images, the loop exits
    cooperatively (current image completes fully before checking).

    Args:
        page:         Playwright Page attached to the Flow by Google tab.
        state:        PipelineState with 10 PromptRecord entries.
        output_dir:   Directory for JPG files, state.json, and metadata.csv.
        emit_fn:      Optional callable(str) for progress messages.
        cancel_event: Optional asyncio.Event; when set, stops after current image.

    Returns:
        The mutated PipelineState (same object passed in).
    """
    output_dir = Path(output_dir) if isinstance(output_dir, str) else output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    downloaded_paths: list = await setup_download_routing(page, output_dir)
    skipped: list[int] = []

    _noop_emit = lambda msg: None  # noqa: E731
    _emit = emit_fn or _noop_emit

    for record in state.prompts:
        if record.completed:
            logger.info(
                "Prompt %d already completed — skipping.", record.index
            )
            continue

        # Cooperative cancellation — finish current image, then stop
        if cancel_event is not None and cancel_event.is_set():
            completed_count = sum(1 for p in state.prompts if p.completed)
            logger.info("Cancel requested after %d/10 images — stopping.", completed_count)
            break

        for attempt in range(2):
            progress_task = asyncio.create_task(
                _emit_progress_periodically(_emit, record.index)
            )
            try:
                await _process_single_image(
                    page, record, state, output_dir, downloaded_paths
                )
                break  # success — move on to next prompt
            except Exception as exc:
                if attempt == 0:
                    logger.warning(
                        "Prompt %d failed (attempt 1): %s — retrying.",
                        record.index,
                        exc,
                    )
                    # Re-query image count is handled by _process_single_image
                    # at the start of the next attempt (pitfall: stale count)
                else:
                    logger.warning(
                        "Prompt %d failed (attempt 2): %s — skipping.",
                        record.index,
                        exc,
                    )
                    skipped.append(record.index)
            finally:
                progress_task.cancel()
                try:
                    await progress_task
                except asyncio.CancelledError:
                    pass

    write_csv(state, output_dir)

    if skipped:
        logger.warning("Run complete. Skipped prompts: %s", skipped)
    else:
        logger.info("Run complete. All 10 images processed.")

    return state
