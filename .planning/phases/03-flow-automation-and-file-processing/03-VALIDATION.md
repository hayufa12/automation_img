---
phase: 3
slug: flow-automation-and-file-processing
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-27
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | `pytest.ini` (root) |
| **Quick run command** | `pytest tests/test_flow_chat.py tests/test_files.py -q` |
| **Full suite command** | `pytest -q` |
| **Estimated runtime** | ~10 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/test_flow_chat.py tests/test_files.py -q`
- **After every plan wave:** Run `pytest -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 3-01-01 | 01 | 0 | IMGN-01 | unit stub | `pytest tests/test_flow_chat.py -q` | ❌ W0 | ⬜ pending |
| 3-01-02 | 01 | 1 | IMGN-01 | unit | `pytest tests/test_flow_chat.py::test_submit_flow_prompt -q` | ❌ W0 | ⬜ pending |
| 3-01-03 | 01 | 1 | IMGN-02 | unit | `pytest tests/test_flow_chat.py::test_wait_for_image -q` | ❌ W0 | ⬜ pending |
| 3-01-04 | 01 | 1 | IMGN-03 | unit | `pytest tests/test_flow_chat.py::test_trigger_download -q` | ❌ W0 | ⬜ pending |
| 3-02-01 | 02 | 1 | FILE-01,FILE-02,FILE-03 | unit | `pytest tests/test_files.py -q` | ❌ W0 | ⬜ pending |
| 3-02-02 | 02 | 1 | FILE-04,FILE-05 | unit | `pytest tests/test_files.py::test_output_organization -q` | ❌ W0 | ⬜ pending |
| 3-03-01 | 03 | 2 | IMGN-04,IMGN-05 | unit | `pytest tests/test_flow_service.py -q` | ❌ W0 | ⬜ pending |
| 3-03-02 | 03 | 2 | IMGN-05 | unit | `pytest tests/test_flow_service.py::test_idempotency -q` | ❌ W0 | ⬜ pending |
| 3-03-03 | 03 | 2 | all | integration | `pytest -q` (full suite, 34+ tests) | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_flow_chat.py` — stubs for IMGN-01, IMGN-02, IMGN-03
- [ ] `tests/test_files.py` — stubs for FILE-01 through FILE-05
- [ ] `tests/test_flow_service.py` — stubs for IMGN-04, IMGN-05 (run_flow orchestration)
- [ ] `backend/automation/flow_selectors.py` — placeholder constants (Wave 0 creates with best-guess values)
- [ ] `scripts/discover_flow_selectors.py` — live DOM inspector for Flow tab (same pattern as discover_selectors.py)

*Existing pytest infrastructure covers Phase 3 — no new framework install needed.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Flow chat input accepts prompt and generates image | IMGN-01 | Flow DOM selectors undiscovered — can only confirm with live tab | Run `scripts/test_live_flow.py` against live Chrome with Flow tab open |
| Hover → 3-dot menu → download triggers file | IMGN-03 | Hover mechanics and menu timing require live browser | Observe download file appears in output dir during live test |
| Generated image is 2k resolution | IMGN-03 | Cannot verify resolution without live Flow generation | Check downloaded PNG dimensions before conversion |
| Stop button / streaming signal confirms end of generation | IMGN-02 | img element detection timing depends on live Flow DOM | Verify script does not read image before it fully appears |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
