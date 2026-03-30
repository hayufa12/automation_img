---
phase: 4
slug: pipeline-orchestration-and-backend
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-30
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest |
| **Config file** | pytest.ini or pyproject.toml (existing) |
| **Quick run command** | `pytest tests/ -x -q` |
| **Full suite command** | `pytest tests/ -v` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/ -x -q`
- **After every plan wave:** Run `pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 4-01-01 | 01 | 1 | ORCH-01 | unit | `pytest tests/test_run_manager.py -x -q` | ❌ W0 | ⬜ pending |
| 4-01-02 | 01 | 1 | ORCH-01 | integration | `pytest tests/test_run_manager.py::test_start_run -x -q` | ❌ W0 | ⬜ pending |
| 4-02-01 | 02 | 2 | ORCH-02 | integration | `pytest tests/test_sse_stream.py -x -q` | ❌ W0 | ⬜ pending |
| 4-03-01 | 03 | 2 | ORCH-03 | unit | `pytest tests/test_run_manager.py::test_concurrent_runs -x -q` | ❌ W0 | ⬜ pending |
| 4-04-01 | 04 | 3 | ORCH-04 | integration | `pytest tests/test_cancel.py -x -q` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_run_manager.py` — stubs for ORCH-01, ORCH-03
- [ ] `tests/test_sse_stream.py` — stubs for ORCH-02
- [ ] `tests/test_cancel.py` — stubs for ORCH-04
- [ ] `tests/conftest.py` — shared fixtures (AsyncClient, mock run_flow)

*Existing test infrastructure (pytest) detected — only new test files needed.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| SSE stream mid-run reconnect | ORCH-02 | Requires live client connect mid-run timing | Start run, wait 2s, connect new SSE client, verify it receives current+subsequent events |
| Cancel stops pipeline cleanly | ORCH-04 | Requires observing filesystem state during cancel | Start run, cancel mid-image, verify no orphaned processes with `ps aux` and no partial files |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
