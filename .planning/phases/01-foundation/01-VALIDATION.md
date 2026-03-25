---
phase: 1
slug: foundation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-25
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x + pytest-asyncio 0.23+ |
| **Config file** | `pytest.ini` — Wave 0 gap |
| **Quick run command** | `pytest tests/ -x -q` |
| **Full suite command** | `pytest tests/ -v` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/ -x -q`
- **After every plan wave:** Run `pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** ~5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 1-01-01 | 01 | 0 | SETUP-01 | unit | `pytest tests/test_config.py -x` | ❌ W0 | ⬜ pending |
| 1-01-02 | 01 | 0 | SETUP-02 | unit (mock) | `pytest tests/test_chrome.py::test_attach_fails_cleanly -x` | ❌ W0 | ⬜ pending |
| 1-01-03 | 01 | 0 | SETUP-03 | unit (mock) | `pytest tests/test_chrome.py::test_find_tab_by_url -x` | ❌ W0 | ⬜ pending |
| 1-01-04 | 01 | 1 | SETUP-04 | integration | `pytest tests/test_api.py::test_status_endpoint_no_chrome -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/conftest.py` — shared fixtures: `app`, `settings_override`, `mock_browser_context`
- [ ] `tests/test_config.py` — covers SETUP-01 (settings from `.env`, `CDP_PORT` override)
- [ ] `tests/test_chrome.py` — covers SETUP-02, SETUP-03 (mock-based automation unit tests)
- [ ] `tests/test_api.py` — covers SETUP-04 (status endpoint integration test)
- [ ] `pytest.ini` — asyncio mode: `asyncio_mode = "auto"`
- [ ] Framework install: `pip install pytest pytest-asyncio httpx anyio` in requirements.txt

*Wave 0 must be fully green before Wave 1 tasks execute.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| `start-chrome.bat` launches Chrome with debug port and opens both tabs | SETUP-02 | Requires live Chrome on Windows | Double-click `start-chrome.bat`, confirm Chrome opens on correct port, verify `claude.ai` and `flow.google.com` tabs are open |
| Download routing lands file in `output/` dir | SETUP-04 | Requires live Chrome + download trigger | Run download proof-of-concept script against live Chrome, verify file appears in `output/test_download/` |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
