# backend/automation/flow_selectors.py
# Flow by Google DOM selectors — PLACEHOLDER values, must be verified via:
#   python scripts/discover_flow_selectors.py
# Last verified: not yet
#
# To update:
#   1. Run start-chrome.bat and open labs.google.com/flow in a tab
#   2. python scripts/discover_flow_selectors.py
#   3. Replace values below with confirmed values from live DOM output

FLOW_INPUT_SELECTOR = '[aria-label="Editable text"]'
# Verified 2026-03-27 — INPUT with aria-label="Editable text" in project gallery DOM

FLOW_IMAGE_SELECTOR = 'img[alt="Generated image"]'
# Verified 2026-03-27 — all generated images use alt="Generated image";
# src pattern: labs.google/fx/api/trpc/media.getMediaUrlRedirect?name=...

FLOW_DOTS_MENU_SELECTOR = 'button:has-text("More options")'
# Not used in trigger_download (direct Download button approach); kept for reference

FLOW_DOWNLOAD_OPTION_SELECTOR = 'button:has-text("Download")'
# Verified 2026-03-27 — direct Download button in image action panel (class sc-a431b188-3);
# appears after clicking the newest generated image
