# Launcher Scripts Design

**Date:** 2026-04-24
**Topic:** Cross-platform launcher scripts for Microstock Automation Tool
**Status:** Approved

---

## Goal

Replace the manual startup process (separate terminal commands for backend and frontend) with two launcher scripts — one for Windows, one for Mac/Linux — that any user can run on a fresh machine to set up and launch the full tool.

---

## Files Created

```
Automation_Ugi/
├── start.ps1        ← Windows launcher (PowerShell)
├── start.sh         ← Mac/Linux launcher (bash, chmod +x)
├── backend/
├── frontend/
└── ...
```

Both scripts live in the project root. `.ps1` is used over `.bat` on Windows because clean process management (PID capture, child process kill on exit) is straightforward in PowerShell and unreliable in batch.

**How to run:**
- Windows: right-click `start.ps1` → "Run with PowerShell" (or double-click if `.ps1` association is set)
- Mac: double-click `start.sh` in Finder, or run `./start.sh` from terminal

---

## Prerequisites (user must install manually)

The scripts handle everything else automatically, but these three must be present first:

| Prerequisite | Minimum version | Install |
|---|---|---|
| Python | 3.12+ | https://python.org/downloads |
| Node.js | 20+ | https://nodejs.org |
| Claude CLI | any | installed automatically by script, but `claude login` must be run interactively once |

---

## Phase 1 — Setup (runs every launch, skips steps already done)

### Step 1: Check Python ≥ 3.12
Run `python --version` (or `python3 --version` on Mac). Parse the version. If missing or below 3.12, print a clear error with the install URL and exit.

### Step 2: Check Node.js ≥ 20
Run `node --version`. Parse the version. If missing or below 20, print a clear error with the install URL and exit.

### Step 3: Check / install `claude` CLI
- Run `claude --version` to check if it is installed.
- If missing: run `npm install -g @anthropic-ai/claude-code` automatically.
- After a fresh install: print `"claude CLI installed. Run 'claude login' to authenticate, then re-run this script."` and exit.
- Authentication (`claude login`) is an interactive OAuth browser flow that cannot be automated; the script cannot proceed without it.

### Step 4: Create Python virtual environment
- Check if `.venv/` exists in the project root.
- If not: run `python -m venv .venv` (Windows) or `python3 -m venv .venv` (Mac).

### Step 5: Install Python dependencies
- Run `.venv/Scripts/pip install -r backend/requirements.txt` (Windows) or `.venv/bin/pip install -r backend/requirements.txt` (Mac).
- This is a fast no-op if packages are already current.

### Step 6: Install Node dependencies
- Check if `frontend/node_modules/` exists.
- If not: run `npm install` inside `frontend/`.
- If `node_modules/` already exists, skip — no `npm install` on every launch (intentional; keeps startup fast). If packages become stale, the user deletes `node_modules/` and re-runs the script.

---

## Phase 2 — Launch

### Step 7: Start backend
- Spawn `.venv/Scripts/uvicorn backend.main:app --reload` (Windows) or `.venv/bin/uvicorn backend.main:app --reload` (Mac) as a background process.
- Capture the PID.

### Step 8: Wait for backend to be ready
- Poll `GET http://localhost:8000/api/settings` every 500ms.
- On first 200 OK response, proceed.
- Timeout after 30 seconds: print error and kill the backend process, then exit.

### Step 9: Start frontend
- Spawn `npm run dev` inside `frontend/` as a background process.
- Capture the PID.

### Step 10: Open browser
- Wait 3 seconds for Next.js initial compile.
- Open `http://localhost:3000` in the default browser (`Start-Process` on Windows, `open` on Mac).

### Step 11: Wait and handle shutdown
- Print `"Microstock Automation running. Press Ctrl+C to stop."`
- Block until Ctrl+C or script exit.
- On exit: kill the backend PID, the frontend PID, and all their child processes cleanly.

---

## Error handling

| Scenario | Behaviour |
|---|---|
| Python not installed / too old | Print error + python.org link, exit |
| Node not installed / too old | Print error + nodejs.org link, exit |
| `claude` CLI not installed | Install automatically via npm |
| `claude` CLI not authenticated | Print `claude login` instruction, exit |
| Backend never starts (30s timeout) | Kill backend process, print error, exit |
| Port 8000 or 3000 already in use | uvicorn / Next.js will print their own error; user sees it in the terminal |

---

## Constraints and decisions

- **No venv activation** — scripts call the venv's Python/pip/uvicorn executables directly by path to avoid PATH inheritance issues with `Start-Process` on Windows.
- **`npm run dev` not `npm start`** — avoids requiring a build step on each new machine; acceptable for a personal tool.
- **3-second browser delay** — pragmatic workaround for Next.js compile time; no cheap polling option without adding a dependency.
- **Single active run enforced by backend** — the backend returns HTTP 409 if a run is already in progress; the scripts do not need to enforce this.
- **No bundling of Python or Node** — users install them via standard installers. The scripts handle everything from venv creation onward.
