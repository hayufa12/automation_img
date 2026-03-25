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
# Not visible during discovery (Claude wasn't generating) — run again while generating to confirm
# Fallback: 'button[aria-label="Stop generating"]'

CLAUDE_SEND_BUTTON_SELECTOR = 'button[type="submit"]'
# Confirmed: submit button with no aria-label or testid

CLAUDE_RESPONSE_SELECTOR = '.standard-markdown'
# Confirmed: div.standard-markdown (class also contains: grid-cols-1 grid gap-3)
# 2 elements per conversation = one per Claude turn; last() gives most recent response
