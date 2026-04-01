from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from typing import Annotated
from backend.config import Settings, get_settings
from backend.models import ChromeStatusResponse, RunRequest, RunResponse
from backend.automation.chrome import attach_to_chrome, find_tab_by_url
from backend.services.run_manager import (
    start_run,
    cancel_run,
    get_active_run,
    is_run_active,
    event_generator,
)

app = FastAPI(title="Microstock Automation")


@app.get("/api/status/chrome", response_model=ChromeStatusResponse)
async def chrome_status(settings: Annotated[Settings, Depends(get_settings)]):
    """
    Fast connection probe. Returns connected=True if Chrome is reachable
    and both required tabs are open.
    """
    try:
        browser, context = await attach_to_chrome(settings.cdp_port)
        try:
            claude_tab = find_tab_by_url(context, "claude.ai")
            flow_tab = find_tab_by_url(context, "labs.google/fx/tools/flow")
            tabs = {
                "claude": claude_tab.url,
                "flow": flow_tab.url
            }
            return ChromeStatusResponse(
                connected=True,
                message="Chrome connected. Claude and Flow tabs found.",
                tabs=tabs
            )
        except RuntimeError as exc:
            return ChromeStatusResponse(
                connected=False,
                message=str(exc),
                tabs={}
            )
        finally:
            await browser.close()
    except ConnectionError as exc:
        return ChromeStatusResponse(
            connected=False,
            message=str(exc),
            tabs={}
        )


@app.post("/api/run", status_code=202, response_model=RunResponse)
async def create_run(
    req: RunRequest,
    settings: Annotated[Settings, Depends(get_settings)],
):
    """Trigger a new pipeline run. Returns 409 if a run is already active."""
    if is_run_active():
        raise HTTPException(status_code=409, detail="A run is already in progress")
    record = await start_run(req.topic, req.niche, req.notes, settings)
    return RunResponse(run_id=record.run_id, status="started")


@app.get("/api/run/{run_id}/stream")
async def stream_run(run_id: str):
    """SSE stream for a running pipeline. Returns 404 if run_id not found."""
    record = get_active_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="No active run with that ID")
    return StreamingResponse(
        event_generator(record),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/run/{run_id}/cancel")
async def cancel_run_endpoint(run_id: str):
    """Cancel an in-progress run. Returns 404 if run_id not found."""
    success = await cancel_run(run_id)
    if not success:
        raise HTTPException(status_code=404, detail="No active run with that ID")
    return {"status": "cancel_requested", "run_id": run_id}
