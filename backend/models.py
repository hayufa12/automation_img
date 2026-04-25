from pydantic import BaseModel


class ChromeStatusResponse(BaseModel):
    connected: bool
    message: str
    tabs: dict[str, str] = {}


class RunRequest(BaseModel):
    topic: str
    niche: str
    notes: str = ""
    style: str = ""
    elements: str = ""


class RunResponse(BaseModel):
    run_id: str
    status: str  # "started"


class RunStatusEvent(BaseModel):
    step: str
    message: str
    data: dict | None = None


class CdpPortUpdate(BaseModel):
    cdp_port: int
