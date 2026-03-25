from fastapi import Depends, FastAPI
from typing import Annotated
from backend.config import Settings, get_settings
from backend.models import ChromeStatusResponse

app = FastAPI(title="Microstock Automation")


@app.get("/api/status/chrome", response_model=ChromeStatusResponse)
async def chrome_status(settings: Annotated[Settings, Depends(get_settings)]):
    # Stub — Plan 02 implements the real connection logic
    return ChromeStatusResponse(
        connected=False,
        message=f"Not implemented yet (port {settings.cdp_port})",
        tabs={}
    )
