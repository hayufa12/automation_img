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


class TestApproveRun:
    @pytest.mark.asyncio
    async def test_approve_returns_200(self, client):
        """POST /api/run/{id}/approve with matching active run returns 200."""
        with patch("backend.main.approve_run", new_callable=AsyncMock, return_value=True):
            resp = await client.post("/api/run/test-id/approve")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "approved"
        assert body["run_id"] == "test-id"

    @pytest.mark.asyncio
    async def test_approve_unknown_returns_404(self, client):
        """POST /api/run/{id}/approve with unknown run_id returns 404."""
        with patch("backend.main.approve_run", new_callable=AsyncMock, return_value=False):
            resp = await client.post("/api/run/nonexistent/approve")
        assert resp.status_code == 404


class TestSettings:
    @pytest.mark.asyncio
    async def test_patch_cdp_port(self, client):
        """PATCH /api/settings/cdp-port writes .env and clears cache, returns updated value."""
        with patch("backend.main.set_key") as mock_set_key, \
             patch("backend.main.get_settings") as mock_get_settings:
            mock_get_settings.cache_clear = MagicMock()
            resp = await client.patch("/api/settings/cdp-port", json={"cdp_port": 9333})
        assert resp.status_code == 200
        body = resp.json()
        assert body["cdp_port"] == 9333
        mock_set_key.assert_called_once_with(".env", "CDP_PORT", "9333")
        mock_get_settings.cache_clear.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_settings_returns_cdp_port(self, client):
        """GET /api/settings returns current cdp_port value."""
        resp = await client.get("/api/settings")
        assert resp.status_code == 200
        body = resp.json()
        assert "cdp_port" in body
        assert isinstance(body["cdp_port"], int)


class TestOutputs:
    @pytest.mark.asyncio
    async def test_get_outputs_returns_files(self, client):
        """GET /api/run/{id}/outputs returns list of files with name and size."""
        import backend.services.run_manager as rm
        record = RunRecord(run_id="output-test", task=None)
        record.output_dir = "/fake/output/topic"

        mock_file1 = MagicMock()
        mock_file1.name = "image1.jpg"
        mock_file1.suffix = ".jpg"
        mock_file1.is_file.return_value = True
        mock_file1.stat.return_value.st_size = 102400

        mock_file2 = MagicMock()
        mock_file2.name = "metadata.csv"
        mock_file2.suffix = ".csv"
        mock_file2.is_file.return_value = True
        mock_file2.stat.return_value.st_size = 512

        with patch("backend.main.get_active_run", return_value=record), \
             patch("backend.main.Path") as mock_path_cls:
            mock_path = MagicMock()
            mock_path.exists.return_value = True
            mock_path.__iter__ = MagicMock(return_value=iter([mock_file1, mock_file2]))
            mock_path.iterdir.return_value = [mock_file1, mock_file2]
            mock_path_cls.return_value = mock_path

            resp = await client.get("/api/run/output-test/outputs")

        assert resp.status_code == 200
        body = resp.json()
        assert "files" in body
        assert len(body["files"]) == 2
        names = [f["name"] for f in body["files"]]
        assert "image1.jpg" in names
        assert "metadata.csv" in names

    @pytest.mark.asyncio
    async def test_get_outputs_no_dir_returns_empty(self, client):
        """GET /api/run/{id}/outputs when output dir does not exist returns empty files list."""
        import backend.services.run_manager as rm
        record = RunRecord(run_id="no-dir-test", task=None)
        record.output_dir = "/nonexistent/path"

        with patch("backend.main.get_active_run", return_value=record), \
             patch("backend.main.Path") as mock_path_cls:
            mock_path = MagicMock()
            mock_path.exists.return_value = False
            mock_path_cls.return_value = mock_path

            resp = await client.get("/api/run/no-dir-test/outputs")

        assert resp.status_code == 200
        body = resp.json()
        assert body["files"] == []


class TestServeOutputFile:
    @pytest.mark.asyncio
    async def test_serve_csv_file(self, client, tmp_path):
        """GET /api/run/{id}/outputs/{filename} serves a real file with 200."""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text("col1,col2\nval1,val2\n")

        record = RunRecord(run_id="serve-test", task=None)
        record.output_dir = str(tmp_path)

        with patch("backend.main.get_active_run", return_value=record):
            resp = await client.get("/api/run/serve-test/outputs/test.csv")

        assert resp.status_code == 200
        assert b"col1" in resp.content

    @pytest.mark.asyncio
    async def test_serve_nonexistent_file(self, client, tmp_path):
        """GET /api/run/{id}/outputs/{filename} returns 404 when file does not exist."""
        record = RunRecord(run_id="serve-test", task=None)
        record.output_dir = str(tmp_path)

        with patch("backend.main.get_active_run", return_value=record):
            resp = await client.get("/api/run/serve-test/outputs/missing.csv")

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_serve_no_active_run(self, client):
        """GET /api/run/{id}/outputs/{filename} returns 404 when no active run."""
        with patch("backend.main.get_active_run", return_value=None):
            resp = await client.get("/api/run/nonexistent/outputs/test.csv")

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_path_traversal_blocked(self, client, tmp_path):
        """GET /api/run/{id}/outputs/{filename} with '..' in filename returns 400 or 404."""
        record = RunRecord(run_id="serve-test", task=None)
        record.output_dir = str(tmp_path)

        with patch("backend.main.get_active_run", return_value=record):
            # Encoded slash: httpx normalises the path before reaching our handler,
            # so Starlette returns 404 without invoking serve_output_file at all.
            # Either 400 (our guard) or 404 (router-level rejection) is acceptable —
            # the critical requirement is that the file is NOT served (no 200).
            resp = await client.get("/api/run/serve-test/outputs/..%2Fetc%2Fpasswd")

        assert resp.status_code in (400, 404)
