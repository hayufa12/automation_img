import pytest
from httpx import ASGITransport, AsyncClient
from backend.main import app


@pytest.mark.skip(reason="Plan 02 implements status endpoint logic")
async def test_status_endpoint_no_chrome():
    """SETUP-04: GET /api/status/chrome returns connected=false with actionable message"""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        response = await client.get("/api/status/chrome")
    assert response.status_code == 200
    data = response.json()
    assert data["connected"] is False
    assert "message" in data
    assert len(data["message"]) > 0


async def test_status_endpoint_exists():
    """SETUP-04: GET /api/status/chrome returns 200 (stub response)"""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        response = await client.get("/api/status/chrome")
    assert response.status_code == 200
    data = response.json()
    assert "connected" in data
    assert "message" in data
