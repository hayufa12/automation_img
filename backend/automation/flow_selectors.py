# backend/automation/flow_selectors.py
# Flow by Google DOM selectors — PLACEHOLDER values, must be verified via:
#   python scripts/discover_flow_selectors.py
# Last verified: not yet
#
# To update:
#   1. Run start-chrome.bat and open labs.google.com/flow in a tab
#   2. python scripts/discover_flow_selectors.py
#   3. Replace values below with confirmed values from live DOM output

FLOW_INPUT_SELECTOR = 'textarea'
# Best guess — Flow likely uses a textarea or contenteditable div for chat input

FLOW_IMAGE_SELECTOR = 'img[src*="generated"]'
# Best guess — generated images likely have a distinctive src pattern

FLOW_DOTS_MENU_SELECTOR = 'button[aria-label="More options"]'
# Best guess — 3-dot menu button that appears on image hover

FLOW_DOWNLOAD_OPTION_SELECTOR = '[role="menuitem"]:has-text("Download")'
# Best guess — download option inside the 3-dot dropdown menu
