from pydantic import BaseModel


class ChromeStatusResponse(BaseModel):
    connected: bool
    message: str
    tabs: dict[str, str] = {}
