---
phase: 5
slug: dashboard
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-02
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest + pytest-asyncio (existing) |
| **Config file** | `pytest.ini` (asyncio_mode = auto, testpaths = tests) |
| **Quick run command** | `pytest tests/test_run_manager.py tests/test_run_api.py -x -q` |
| **Full suite command** | `pytest -q` |
| **Estimated runtime** | ~10 seconds |

**Note:** Frontend (Next.js) has no automated test framework in this phase — single-user local tool. Manual verification against running backend suffices for all UI requirements.

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/test_run_manager.py tests/test_run_api.py -x -q`
- **After every plan wave:** Run `pytest -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** ~10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 5-W0-01 | W0 | 0 | PREV-01 | unit | `pytest tests/test_run_manager.py::TestApprovalGate -x` | ❌ W0 | ⬜ pending |
| 5-W0-02 | W0 | 0 | PREV-02 | unit | `pytest tests/test_run_api.py::TestApproveRun -x` | ❌ W0 | ⬜ pending |
| 5-W0-03 | W0 | 0 | DASH-08 | unit | `pytest tests/test_run_api.py::TestSettings -x` | ❌ W0 | ⬜ pending |
| 5-BE-01 | backend | 1 | PREV-01 | unit | `pytest tests/test_run_manager.py::TestApprovalGate -x` | ❌ W0 | ⬜ pending |
| 5-BE-02 | backend | 1 | PREV-02 | unit | `pytest tests/test_run_api.py::TestApproveRun -x` | ❌ W0 | ⬜ pending |
| 5-BE-03 | backend | 1 | DASH-08 | unit | `pytest tests/test_run_api.py::TestSettings -x` | ❌ W0 | ⬜ pending |
| 5-FE-01 | frontend | 2 | DASH-01 | manual | n/a (UI) | n/a | ⬜ pending |
| 5-FE-02 | frontend | 2 | DASH-02 | manual | n/a (UI) | n/a | ⬜ pending |
| 5-FE-03 | frontend | 2 | DASH-03 | manual | n/a (UI) | n/a | ⬜ pending |
| 5-FE-04 | frontend | 2 | DASH-04 | manual | n/a (UI) | n/a | ⬜ pending |
| 5-FE-05 | frontend | 2 | DASH-05 | manual + existing | `pytest tests/test_run_api.py::TestCancelRun -x` | ✅ exists | ⬜ pending |
| 5-FE-06 | frontend | 2 | DASH-06 | manual | n/a (UI) | n/a | ⬜ pending |
| 5-FE-07 | frontend | 2 | DASH-07 | manual | n/a (UI) | n/a | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_run_manager.py::TestApprovalGate` — stubs for PREV-01: `approval_event` on `RunRecord`, `await approval_event.wait()` pause behavior, `approve_run()` sets event
- [ ] `tests/test_run_api.py::TestApproveRun` — stubs for PREV-02: `POST /api/run/{id}/approve` returns 200, 404 for unknown ID
- [ ] `tests/test_run_api.py::TestSettings` — stubs for DASH-08: `PATCH /api/settings/cdp-port` writes `.env`, clears cache, returns updated value; `GET /api/settings` returns current cdp_port

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Form submit disabled while run active | DASH-01 | UI state, no test framework | Open dashboard, start a run, verify submit button is disabled |
| SSE log lines render in order | DASH-02 | UI rendering | Start a run, observe log — lines appear in event order with timestamps |
| image_generating updates last line in-place | DASH-03 | UI mutation behavior | During image generation, verify counter line updates (N/10) not appended |
| Error events render as red log lines | DASH-04 | UI styling | Trigger an error, verify red color and ✗ prefix in log |
| Output file listing appears after complete | DASH-06 | UI rendering | Complete a run, verify filenames + sizes listed below log |
| CSV download link resolves to valid file | DASH-07 | File download | Click download, verify CSV opens correctly |
| Prompt review: approve proceeds to images | PREV-01/02 | Full pipeline flow | Submit a run, approve prompts, verify images generate |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
