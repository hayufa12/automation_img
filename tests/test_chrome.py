import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from backend.automation.chrome import attach_to_chrome, find_tab_by_url


@pytest.mark.skip(reason="Plan 02 implements attach_to_chrome")
async def test_attach_fails_cleanly():
    """SETUP-02: attach_to_chrome raises ConnectionError with actionable message when Chrome not running"""
    with pytest.raises(ConnectionError) as exc_info:
        await attach_to_chrome(cdp_port=19999)
    assert "19999" in str(exc_info.value)
    assert "start-chrome.bat" in str(exc_info.value)


@pytest.mark.skip(reason="Plan 02 implements find_tab_by_url")
def test_find_tab_by_url_returns_matching_page():
    """SETUP-03: find_tab_by_url returns page whose URL contains the fragment"""
    mock_context = MagicMock()
    mock_page_claude = MagicMock()
    mock_page_claude.url = "https://claude.ai/chat/abc123"
    mock_page_flow = MagicMock()
    mock_page_flow.url = "https://flow.google.com/generate"
    mock_context.pages = [mock_page_claude, mock_page_flow]

    result = find_tab_by_url(mock_context, "claude.ai")
    assert result is mock_page_claude


@pytest.mark.skip(reason="Plan 02 implements find_tab_by_url")
def test_find_tab_by_url_raises_when_not_found():
    """SETUP-03: find_tab_by_url raises RuntimeError with actionable message when tab not found"""
    mock_context = MagicMock()
    mock_context.pages = []

    with pytest.raises(RuntimeError) as exc_info:
        find_tab_by_url(mock_context, "claude.ai")
    assert "claude.ai" in str(exc_info.value)
