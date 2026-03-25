from fastapi import Depends, FastAPI
from typing import Annotated
from backend.config import Settings, get_settings
from backend.models import ChromeStatusResponse
from backend.automation.chrome import attach_to_chrome, find_tab_by_url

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
