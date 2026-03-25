# backend/automation/selectors.py
# Claude.ai DOM selectors — verified against live DOM 2026-03-25
# Last verified: 2026-03-25
#
# To update:
#   1. Run start-chrome.bat and open claude.ai in a tab
#   2. python scripts/discover_selectors.py
#   3. Replace values below with confirmed values from live DOM output

CLAUDE_INPUT_SELECTOR = '[data-testid="chat-input"]'
# Confirmed: div.tiptap.ProseMirror with data-testid="chat-input", aria-label="Write your prompt to Claude"

CLAUDE_STOP_BUTTON_SELECTOR = 'button[aria-label="Stop"]'
# Not visible during discovery (Claude wasn't generating) — best known value from community
# Fallback: 'button:has-text("Stop")'

CLAUDE_SEND_BUTTON_SELECTOR = 'button[type="submit"]'
# Confirmed: submit button with no aria-label or testid

CLAUDE_RESPONSE_SELECTOR = '[data-testid="message-content"]'
# Not visible during discovery (new chat page, no response yet) — hypothesis
# Fallback: 'div.font-claude-message'
# Verify after first live run
