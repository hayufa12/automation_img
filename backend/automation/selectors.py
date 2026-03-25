# backend/automation/selectors.py
# Claude.ai DOM selectors — PLACEHOLDERS until discover_selectors.py is run
# Last verified: NOT YET VERIFIED
#
# To update:
#   1. Run start-chrome.bat and open claude.ai in a tab
#   2. python scripts/discover_selectors.py
#   3. Replace placeholder values below with confirmed values from live DOM output
#   4. Update the "Last verified" comment above with today's date

CLAUDE_INPUT_SELECTOR = 'div[contenteditable="true"].ProseMirror'
# Fallback: 'div[contenteditable="true"][data-testid]'
# Fallback: 'div[contenteditable="true"][placeholder]'

CLAUDE_STOP_BUTTON_SELECTOR = 'button[aria-label="Stop"]'
# Fallback by text: 'button:has-text("Stop")'

CLAUDE_SEND_BUTTON_SELECTOR = 'button[aria-label="Send message"]'
# Fallback: 'button[type="submit"]'

CLAUDE_RESPONSE_SELECTOR = '[data-testid="message-content"]'
# Fallback: 'div.font-claude-message'
# MUST be discovered live — these are placeholder hypotheses
