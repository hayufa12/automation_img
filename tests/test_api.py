import pytest
from httpx import ASGITransport, AsyncClient
from backend.main import app


async def test_status_endpoint_exists():
    """SETUP-04: GET /api/status/chrome returns 200"""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        response = await client.get("/api/status/chrome")
    assert response.status_code == 200
    data = response.json()
    assert "connected" in data
    assert "message" in data


async def test_status_endpoint_no_chrome():
    """SETUP-04: Returns connected=false with actionable message when Chrome unavailable"""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        response = await client.get("/api/status/chrome")
    assert response.status_code == 200
    data = response.json()
    assert data["connected"] is False
    assert len(data["message"]) > 0
    # Message should be actionable — mention Chrome or how to fix
    assert "chrome" in data["message"].lower() or "start-chrome" in data["message"].lower()


async def test_status_response_has_tabs_field():
    """SETUP-04: Response includes tabs dict (empty when disconnected)"""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        response = await client.get("/api/status/chrome")
    data = response.json()
    assert "tabs" in data
    assert isinstance(data["tabs"], dict)
