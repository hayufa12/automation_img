import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from backend.automation.chrome import attach_to_chrome, find_tab_by_url


async def test_attach_fails_cleanly():
    """SETUP-02: attach_to_chrome raises ConnectionError with actionable message when Chrome not running"""
    with patch("backend.automation.chrome.async_playwright") as mock_pw:
        mock_instance = AsyncMock()
        mock_pw.return_value.start = AsyncMock(return_value=mock_instance)
        mock_instance.chromium.connect_over_cdp = AsyncMock(
            side_effect=Exception("Connection refused")
        )
        mock_instance.stop = AsyncMock()

        with pytest.raises(ConnectionError) as exc_info:
            await attach_to_chrome(cdp_port=19999)
        assert "19999" in str(exc_info.value)
        assert "start-chrome.bat" in str(exc_info.value)


def test_find_tab_by_url_returns_matching_page():
    """SETUP-03: find_tab_by_url returns page whose URL contains the fragment"""
    mock_context = MagicMock()
    mock_page_claude = MagicMock()
    mock_page_claude.url = "https://claude.ai/chat/abc123"
    mock_page_flow = MagicMock()
    mock_page_flow.url = "https://labs.google/fx/tools/flow"
    mock_context.pages = [mock_page_claude, mock_page_flow]

    result = find_tab_by_url(mock_context, "claude.ai")
    assert result is mock_page_claude


def test_find_tab_by_url_raises_when_not_found():
    """SETUP-03: find_tab_by_url raises RuntimeError with actionable message when tab not found"""
    mock_context = MagicMock()
    mock_context.pages = []

    with pytest.raises(RuntimeError) as exc_info:
        find_tab_by_url(mock_context, "claude.ai")
    assert "claude.ai" in str(exc_info.value)


async def test_attach_to_chrome_timeout():
    """SETUP-02: attach_to_chrome uses 5000ms timeout for fast failure"""
    with patch("backend.automation.chrome.async_playwright") as mock_pw:
        mock_instance = AsyncMock()
        mock_pw.return_value.start = AsyncMock(return_value=mock_instance)
        mock_browser = AsyncMock()
        mock_browser.contexts = [MagicMock()]
        mock_instance.chromium.connect_over_cdp = AsyncMock(return_value=mock_browser)

        await attach_to_chrome(cdp_port=9222)

        mock_instance.chromium.connect_over_cdp.assert_called_once_with(
            "http://localhost:9222",
            timeout=5000
        )
