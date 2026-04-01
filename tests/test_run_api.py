"""Tests for Phase 4 FastAPI endpoints: /api/run, /api/run/{id}/stream, /api/run/{id}/cancel."""
import asyncio
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import AsyncClient, ASGITransport

from backend.main import app
from backend.services.run_manager import RunRecord, format_sse_event


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


class TestStartRun:
    @pytest.mark.asyncio
    async def test_start_run_returns_202(self, client):
        """POST /api/run with valid body returns 202 + run_id."""
        mock_record = RunRecord(run_id="test-uuid", task=None)
        with patch("backend.main.is_run_active", return_value=False):
            with patch("backend.main.start_run", new_callable=AsyncMock, return_value=mock_record):
                resp = await client.post("/api/run", json={"topic": "Nature", "niche": "landscapes"})
        assert resp.status_code == 202
        body = resp.json()
        assert body["run_id"] == "test-uuid"
        assert body["status"] == "started"

    @pytest.mark.asyncio
    async def test_start_run_with_notes(self, client):
        """POST /api/run accepts optional notes field."""
        mock_record = RunRecord(run_id="test-uuid", task=None)
        with patch("backend.main.is_run_active", return_value=False):
            with patch("backend.main.start_run", new_callable=AsyncMock, return_value=mock_record) as mock_start:
                resp = await client.post("/api/run", json={"topic": "Nature", "niche": "landscapes", "notes": "focus on water"})
        assert resp.status_code == 202
        mock_start.assert_called_once()
        call_args = mock_start.call_args
        assert call_args[0][2] == "focus on water"  # notes argument

    @pytest.mark.asyncio
    async def test_second_run_returns_409(self, client):
        """POST /api/run while run active returns 409."""
        with patch("backend.main.is_run_active", return_value=True):
            resp = await client.post("/api/run", json={"topic": "Nature", "niche": "landscapes"})
        assert resp.status_code == 409
        assert "already in progress" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_start_run_missing_fields_returns_422(self, client):
        """POST /api/run without required fields returns 422."""
        with patch("backend.main.is_run_active", return_value=False):
            resp = await client.post("/api/run", json={})
        assert resp.status_code == 422


class TestStreamRun:
    @pytest.mark.asyncio
    async def test_stream_content_type(self, client):
        """GET /api/run/{id}/stream returns text/event-stream content-type."""
        record = RunRecord(run_id="stream-test", task=None)
        record.queue.put_nowait(format_sse_event("research_started", "Started"))
        record.queue.put_nowait(None)  # sentinel

        with patch("backend.main.get_active_run", return_value=record):
            resp = await client.get("/api/run/stream-test/stream")
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]

    @pytest.mark.asyncio
    async def test_sse_event_format(self, client):
        """SSE events are valid JSON with step+message fields."""
        record = RunRecord(run_id="format-test", task=None)
        record.queue.put_nowait(format_sse_event("research_started", "Research begun"))
        record.queue.put_nowait(format_sse_event("complete", "Done"))
        record.queue.put_nowait(None)

        with patch("backend.main.get_active_run", return_value=record):
            resp = await client.get("/api/run/format-test/stream")

        # Parse SSE events from response body
        lines = resp.text.strip().split("\n\n")
        assert len(lines) == 2

        for line in lines:
            assert line.startswith("data: ")
            payload = json.loads(line[len("data: "):])
            assert "step" in payload
            assert "message" in payload

    @pytest.mark.asyncio
    async def test_stream_reconnect_synthetic_event(self, client):
        """Mid-run reconnect emits synthetic current_step event first."""
        record = RunRecord(run_id="reconnect-test", task=None)
        record.current_step = "image_generating"
        record.queue.put_nowait(format_sse_event("complete", "Done"))
        record.queue.put_nowait(None)

        with patch("backend.main.get_active_run", return_value=record):
            resp = await client.get("/api/run/reconnect-test/stream")

        lines = resp.text.strip().split("\n\n")
        assert len(lines) == 2  # synthetic + complete

        first_payload = json.loads(lines[0][len("data: "):])
        assert first_payload["step"] == "image_generating"
        assert "(resumed)" in first_payload["message"]

    @pytest.mark.asyncio
    async def test_stream_unknown_id_returns_404(self, client):
        """GET /api/run/{id}/stream with unknown ID returns 404."""
        with patch("backend.main.get_active_run", return_value=None):
            resp = await client.get("/api/run/nonexistent/stream")
        assert resp.status_code == 404


class TestCancelRun:
    @pytest.mark.asyncio
    async def test_cancel_returns_200(self, client):
        """POST /api/run/{id}/cancel on active run returns 200."""
        with patch("backend.main.cancel_run", new_callable=AsyncMock, return_value=True):
            resp = await client.post("/api/run/test-id/cancel")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "cancel_requested"
        assert body["run_id"] == "test-id"

    @pytest.mark.asyncio
    async def test_cancel_unknown_id_returns_404(self, client):
        """POST /api/run/{id}/cancel with unknown ID returns 404."""
        with patch("backend.main.cancel_run", new_callable=AsyncMock, return_value=False):
            resp = await client.post("/api/run/nonexistent/cancel")
        assert resp.status_code == 404
