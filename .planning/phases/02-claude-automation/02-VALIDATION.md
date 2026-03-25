---
phase: 2
slug: claude-automation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-25
---

# Phase 2 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x (already installed) |
| **Config file** | `pytest.ini` |
| **Quick run command** | `pytest tests/ -x -q` |
| **Full suite command** | `pytest tests/ -v` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/ -x -q`
- **After every plan wave:** Run `pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 2-01-01 | 01 | 0 | RSCH-01 | unit stub | `pytest tests/test_claude_chat.py -x -q` | ❌ W0 | ⬜ pending |
| 2-01-02 | 01 | 1 | RSCH-01 | unit | `pytest tests/test_claude_chat.py -x -q` | ✅ W0 | ⬜ pending |
| 2-02-01 | 02 | 0 | RSCH-02, RSCH-03 | unit stub | `pytest tests/test_prompt_parser.py -x -q` | ❌ W0 | ⬜ pending |
| 2-02-02 | 02 | 1 | RSCH-02, RSCH-03 | unit | `pytest tests/test_prompt_parser.py -x -q` | ✅ W0 | ⬜ pending |
| 2-03-01 | 03 | 0 | RSCH-04, RSCH-05 | unit stub | `pytest tests/test_state.py -x -q` | ❌ W0 | ⬜ pending |
| 2-03-02 | 03 | 1 | RSCH-04, RSCH-05 | unit | `pytest tests/test_state.py -x -q` | ✅ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_claude_chat.py` — stubs for RSCH-01 (submit prompt, wait for completion)
- [ ] `tests/test_prompt_parser.py` — stubs for RSCH-02, RSCH-03 (extract 10 prompts, titles)
- [ ] `tests/test_state.py` — stubs for RSCH-04, RSCH-05 (JSON state write/read, idempotency)

*Existing `pytest.ini` and `tests/conftest.py` carry over from Phase 1.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Claude.ai responds to submitted prompt | RSCH-01 | Requires live Chrome + Claude.ai session | Run `start-chrome.bat`, open Claude tab, trigger automation, observe tab interaction |
| Streaming completes before extraction | RSCH-01 | Live browser only; stop-button detection not mockable end-to-end | Watch stop button disappear before extraction fires |
| Selector discovery script works | RSCH-01 | DOM selectors are live-site dependent | Run `scripts/discover_selectors.py` against live Chrome |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
