# backend/automation/flow_selectors.py
# Flow by Google DOM selectors — PLACEHOLDER values, must be verified via:
#   python scripts/discover_flow_selectors.py
# Last verified: not yet
#
# To update:
#   1. Run start-chrome.bat and open labs.google.com/flow in a tab
#   2. python scripts/discover_flow_selectors.py
#   3. Replace values below with confirmed values from live DOM output

FLOW_INPUT_SELECTOR = '[contenteditable="true"]'
# Verified 2026-03-27 — contenteditable DIV is the prompt input ("What do you want to create?")
# NOTE: [aria-label="Editable text"] targets the project TITLE field — do not use

FLOW_SUBMIT_SELECTOR = 'button:has-text("arrow_forward")'
# Verified 2026-03-27 — the → submit button next to the prompt input
# Uses icon text "arrow_forward" to distinguish from the + Create button ("add_2\nCreate")

FLOW_IMAGE_SELECTOR = 'img[alt="Generated image"]'
# Verified 2026-03-27 — all generated images use alt="Generated image";
# src pattern: labs.google/fx/api/trpc/media.getMediaUrlRedirect?name=...

FLOW_DOTS_MENU_SELECTOR = 'button:has-text("More options")'
# Not used in trigger_download (direct Download button approach); kept for reference

FLOW_DOWNLOAD_OPTION_SELECTOR = 'button:has-text("Download")'
# Verified 2026-03-27 — Download button in image detail view (top-right);
# clicking it opens a resolution picker (1K / 2K / 4K)

FLOW_2K_SELECTOR = 'button:has-text("2K")'
# Verified 2026-03-27 — 2K Upscaled option in the resolution picker;
# "4K" does not contain "2K" so this selector is unambiguous

FLOW_NEW_PROJECT_SELECTOR = 'button:has-text("New project")'
# Homepage "+ New project" button at labs.google/fx/tools/flow
# Clicked at the start of each run to ensure a clean project context

FLOW_HOME_URL = "https://labs.google/fx/tools/flow"
