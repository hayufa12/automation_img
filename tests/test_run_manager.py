"""Tests for backend/services/run_manager.py and flow.py cancel_event."""
import asyncio
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.services.run_manager import (
    RunRecord,
    format_sse_event,
    make_emit_fn,
    start_run,
    cancel_run,
    approve_run,
    get_active_run,
    is_run_active,
    event_generator,
    _run_lock,
)
from backend.models import RunRequest, RunResponse, RunStatusEvent


class TestFormatSseEvent:
    def test_basic_event(self):
        result = format_sse_event("research_started", "Research begun")
        assert result.startswith("data: ")
        assert result.endswith("\n\n")
        payload = json.loads(result[len("data: "):-2])
        assert payload["step"] == "research_started"
        assert payload["message"] == "Research begun"
        assert "data" not in payload

    def test_event_with_data(self):
        result = format_sse_event("image_complete", "Done", {"index": 1, "title": "test"})
        payload = json.loads(result[len("data: "):-2])
        assert payload["data"]["index"] == 1
        assert payload["data"]["title"] == "test"

    def test_all_event_types(self):
        """Verify all SSE event types from CONTEXT.md can be formatted."""
        events = [
            ("research_started", "Research started"),
            ("prompts_generated", "10 prompts ready"),
            ("image_generating", "Generating image 1/10"),
            ("image_complete", "Image 1 done"),
            ("complete", "All done"),
            ("error", "Something failed"),
            ("cancelled", "Run cancelled"),
        ]
        for step, msg in events:
            result = format_sse_event(step, msg)
            payload = json.loads(result[len("data: "):-2])
            assert payload["step"] == step


class TestRunRecord:
    def test_run_record_defaults(self):
        record = RunRecord(run_id="test-123", task=None)
        assert record.run_id == "test-123"
        assert record.task is None
        assert isinstance(record.queue, asyncio.Queue)
        assert isinstance(record.cancel_event, asyncio.Event)
        assert record.current_step == ""

    def test_cancel_event_not_set_by_default(self):
        record = RunRecord(run_id="test", task=None)
        assert not record.cancel_event.is_set()


class TestMakeEmitFn:
    def test_emit_puts_to_queue(self):
        record = RunRecord(run_id="test", task=None)
        emit = make_emit_fn(record)
        emit("Generating image 1/10... (15s elapsed)")
        assert not record.queue.empty()
        event_str = record.queue.get_nowait()
        payload = json.loads(event_str[len("data: "):-2])
        assert payload["step"] == "image_generating"
        assert "Generating image 1/10" in payload["message"]


class TestCancelRun:
    @pytest.mark.asyncio
    async def test_cancel_sets_event(self):
        """cancel_run sets cancel_event on active run."""
        import backend.services.run_manager as rm
        record = RunRecord(run_id="cancel-test", task=None)
        rm._active_run = record
        try:
            result = await cancel_run("cancel-test")
            assert result is True
            assert record.cancel_event.is_set()
        finally:
            rm._active_run = None

    @pytest.mark.asyncio
    async def test_cancel_wrong_id_returns_false(self):
        """cancel_run with wrong ID returns False."""
        import backend.services.run_manager as rm
        record = RunRecord(run_id="real-id", task=None)
        rm._active_run = record
        try:
            result = await cancel_run("wrong-id")
            assert result is False
            assert not record.cancel_event.is_set()
        finally:
            rm._active_run = None

    @pytest.mark.asyncio
    async def test_cancel_no_active_run_returns_false(self):
        import backend.services.run_manager as rm
        rm._active_run = None
        result = await cancel_run("any-id")
        assert result is False


class TestGetActiveRun:
    def test_returns_record_when_match(self):
        import backend.services.run_manager as rm
        record = RunRecord(run_id="abc", task=None)
        rm._active_run = record
        try:
            assert get_active_run("abc") is record
        finally:
            rm._active_run = None

    def test_returns_none_when_no_match(self):
        import backend.services.run_manager as rm
        rm._active_run = RunRecord(run_id="abc", task=None)
        try:
            assert get_active_run("xyz") is None
        finally:
            rm._active_run = None

    def test_returns_none_when_no_active(self):
        import backend.services.run_manager as rm
        rm._active_run = None
        assert get_active_run("abc") is None


class TestEventGenerator:
    @pytest.mark.asyncio
    async def test_drains_queue_until_sentinel(self):
        record = RunRecord(run_id="test", task=None)
        record.queue.put_nowait(format_sse_event("research_started", "Started"))
        record.queue.put_nowait(format_sse_event("complete", "Done"))
        record.queue.put_nowait(None)  # sentinel

        events = []
        async for event in event_generator(record):
            events.append(event)

        assert len(events) == 2
        assert "research_started" in events[0]
        assert "complete" in events[1]

    @pytest.mark.asyncio
    async def test_mid_run_reconnect_emits_synthetic(self):
        record = RunRecord(run_id="test", task=None)
        record.current_step = "image_generating"
        record.queue.put_nowait(None)  # immediate sentinel

        events = []
        async for event in event_generator(record):
            events.append(event)

        assert len(events) == 1
        payload = json.loads(events[0][len("data: "):-2])
        assert payload["step"] == "image_generating"
        assert "(resumed)" in payload["message"]


class TestRunFlowCancelEvent:
    """Test that run_flow respects cancel_event between images."""

    @pytest.mark.asyncio
    async def test_run_flow_stops_on_cancel(self):
        """When cancel_event is set, run_flow breaks after current image."""
        from backend.services.flow import run_flow
        from backend.state import PipelineState, PromptRecord

        # Create state with 3 prompts, none completed
        prompts = [
            PromptRecord(index=i, prompt=f"prompt {i}", title=f"title {i}",
                         keywords=[f"kw{j}" for j in range(50)], category="cat")
            for i in range(1, 4)
        ]
        state = PipelineState(topic="test", niche="test", output_dir="/tmp/test", prompts=prompts)

        cancel_event = asyncio.Event()
        cancel_event.set()  # Set immediately — should break before processing any

        page = AsyncMock()
        with patch("backend.services.flow.setup_download_routing", new_callable=AsyncMock, return_value=[]):
            with patch("backend.services.flow.write_csv"):
                result = await run_flow(page, state, "/tmp/test", cancel_event=cancel_event)

        # No prompts should have been processed
        assert all(not p.completed for p in result.prompts)


class TestIsRunActive:
    def test_returns_false_when_unlocked(self):
        assert is_run_active() is False


class TestRunRequestModel:
    def test_valid_request(self):
        req = RunRequest(topic="Nature", niche="landscapes")
        assert req.topic == "Nature"
        assert req.niche == "landscapes"
        assert req.notes == ""

    def test_with_notes(self):
        req = RunRequest(topic="Nature", niche="landscapes", notes="focus on water")
        assert req.notes == "focus on water"

    def test_style_field_defaults_to_empty(self):
        req = RunRequest(topic="Nature", niche="landscapes")
        assert req.style == ""

    def test_elements_field_defaults_to_empty(self):
        req = RunRequest(topic="Nature", niche="landscapes")
        assert req.elements == ""

    def test_with_style_and_elements(self):
        req = RunRequest(topic="Nature", niche="landscapes", style="cinematic", elements="red umbrella")
        assert req.style == "cinematic"
        assert req.elements == "red umbrella"


class TestRunResponseModel:
    def test_valid_response(self):
        resp = RunResponse(run_id="abc-123", status="started")
        assert resp.run_id == "abc-123"
        assert resp.status == "started"


class TestApprovalGate:
    def test_approval_event_on_run_record(self):
        """RunRecord has approval_event attribute that is an asyncio.Event not set by default."""
        record = RunRecord(run_id="x", task=None)
        assert hasattr(record, "approval_event")
        assert isinstance(record.approval_event, asyncio.Event)
        assert not record.approval_event.is_set()

    @pytest.mark.asyncio
    async def test_approve_run_sets_event(self):
        """approve_run with matching run_id sets approval_event and returns True."""
        import backend.services.run_manager as rm
        record = RunRecord(run_id="approve-test", task=None)
        rm._active_run = record
        try:
            result = await approve_run(record.run_id)
            assert result is True
            assert record.approval_event.is_set()
        finally:
            rm._active_run = None

    @pytest.mark.asyncio
    async def test_approve_run_wrong_id(self):
        """approve_run with wrong run_id returns False and does NOT set approval_event."""
        import backend.services.run_manager as rm
        record = RunRecord(run_id="real-id", task=None)
        rm._active_run = record
        try:
            result = await approve_run("wrong-id")
            assert result is False
            assert not record.approval_event.is_set()
        finally:
            rm._active_run = None

    @pytest.mark.asyncio
    async def test_approve_run_no_active(self):
        """approve_run with no active run returns False."""
        import backend.services.run_manager as rm
        rm._active_run = None
        result = await approve_run("any-id")
        assert result is False

    @pytest.mark.asyncio
    async def test_pipeline_waits_for_approval(self):
        """approval_event.wait() blocks until event is set."""
        record = RunRecord(run_id="wait-test", task=None)
        # Should block (TimeoutError expected)
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(record.approval_event.wait(), timeout=0.05)
        # After setting, should complete immediately
        record.approval_event.set()
        await asyncio.wait_for(record.approval_event.wait(), timeout=0.05)


class TestPromptsGeneratedSseData:
    def test_format_sse_event_includes_prompts_array(self):
        """format_sse_event with prompts data includes prompts array in data field."""
        prompts = [{"title": "T1", "prompt": "P1"}, {"title": "T2", "prompt": "P2"}]
        result = format_sse_event(
            "prompts_generated",
            "10 prompts generated",
            {"count": 10, "prompts": prompts},
        )
        payload = json.loads(result[len("data: "):-2])
        assert payload["step"] == "prompts_generated"
        assert "data" in payload
        assert payload["data"]["count"] == 10
        assert payload["data"]["prompts"] == prompts
