import asyncio
import io
import sys
import zipfile

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from typing import Annotated
from dotenv import set_key
from backend.config import Settings, get_settings
from backend.models import ChromeStatusResponse, RunRequest, RunResponse, CdpPortUpdate
from backend.automation.chrome import attach_to_chrome, find_tab_by_url
from backend.services.run_manager import (
    start_run,
    cancel_run,
    approve_run,
    get_active_run,
    is_run_active,
    event_generator,
)

app = FastAPI(title="Microstock Automation")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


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
    record = await start_run(req.topic, req.niche, req.notes, settings, style=req.style, elements=req.elements)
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


@app.post("/api/run/{run_id}/approve")
async def approve_run_endpoint(run_id: str):
    """Approve prompts and resume pipeline image generation. Returns 404 if run_id not found."""
    success = await approve_run(run_id)
    if not success:
        raise HTTPException(status_code=404, detail="No active run with that ID")
    return {"status": "approved", "run_id": run_id}


@app.get("/api/settings")
async def get_current_settings(settings: Annotated[Settings, Depends(get_settings)]):
    """Return current settings values."""
    return {"cdp_port": settings.cdp_port}


@app.patch("/api/settings/cdp-port")
async def update_cdp_port(body: CdpPortUpdate):
    """Update CDP port in .env file and clear settings cache."""
    set_key(".env", "CDP_PORT", str(body.cdp_port))
    get_settings.cache_clear()
    return {"cdp_port": body.cdp_port}


@app.get("/api/run/{run_id}/outputs/download-all")
async def download_all_outputs(run_id: str):
    """Stream all output files (.jpg, .csv) as a ZIP archive."""
    record = get_active_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="No active run with that ID")
    output_path = Path(record.output_dir)
    files = [f for f in output_path.iterdir() if f.is_file() and f.suffix in (".jpg", ".csv")]
    if not files:
        raise HTTPException(status_code=404, detail="No output files found")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, f.name)
    buf.seek(0)

    folder_name = output_path.name
    return StreamingResponse(
        iter([buf.read()]),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{folder_name}.zip"'},
    )


@app.get("/api/run/{run_id}/outputs/{filename}")
async def serve_output_file(run_id: str, filename: str):
    """Serve a single output file for download. Returns 404 if not found."""
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    record = get_active_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="No active run with that ID")
    file_path = Path(record.output_dir) / filename
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type="application/octet-stream",
    )


@app.get("/api/run/{run_id}/outputs")
async def get_run_outputs(run_id: str):
    """List output files (.jpg, .csv) for a run. Returns 404 if run_id not found."""
    record = get_active_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="No active run with that ID")
    output_path = Path(record.output_dir)
    files = []
    if output_path.exists():
        for f in output_path.iterdir():
            if f.is_file() and f.suffix in (".jpg", ".csv"):
                files.append({"name": f.name, "size": f.stat().st_size})
    return {"files": files}
