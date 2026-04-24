# Launcher Scripts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create `start.sh` (Mac/Linux) and `start.ps1` (Windows) launcher scripts that auto-install dependencies on first run and start the FastAPI backend and Next.js frontend with coordinated startup and clean shutdown.

**Architecture:** Each script runs in two phases — Phase 1 checks/installs prerequisites (Python venv, pip packages, Node modules, claude CLI); Phase 2 starts both servers as background processes, polls the backend health endpoint, opens the browser, and kills both processes cleanly on exit.

**Tech Stack:** Bash (Mac/Linux), PowerShell 5.1+ (Windows), uvicorn (`.venv`-relative path), npm, `curl` for health check (Mac), `Invoke-WebRequest` (Windows).

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `start.sh` | Create | Mac/Linux launcher (bash) |
| `start.ps1` | Create | Windows launcher (PowerShell) |
| `README.md` | Create | Prerequisites and launch instructions |

---

### Task 1: Create start.sh (Mac/Linux launcher)

**Files:**
- Create: `start.sh`

- [ ] **Step 1: Create the script**

Create `start.sh` in the project root:

```bash
#!/usr/bin/env bash
# Microstock Automation — Mac/Linux launcher
set -euo pipefail

# Always run from the project root regardless of where the script is invoked
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

ok()   { printf '\033[32m[OK]  %s\033[0m\n' "$*"; }
err()  { printf '\033[31m[ERR] %s\033[0m\n' "$*" >&2; exit 1; }
info() { printf '[..]  %s\n' "$*"; }

# Initialise before the trap so cleanup never references unset variables
BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
    trap - EXIT INT TERM  # prevent re-entry if both INT and EXIT fire
    info "Shutting down..."
    [ -n "${BACKEND_PID:-}" ]  && kill "$BACKEND_PID"  2>/dev/null || true
    [ -n "${FRONTEND_PID:-}" ] && kill "$FRONTEND_PID" 2>/dev/null || true
    [ -n "${BACKEND_PID:-}" ]  && pkill -P "$BACKEND_PID"  2>/dev/null || true
    [ -n "${FRONTEND_PID:-}" ] && pkill -P "$FRONTEND_PID" 2>/dev/null || true
    exit 0
}
trap cleanup EXIT INT TERM

# ── Phase 1: Prerequisites ─────────────────────────────────────────────────────

# 1. Check Python >= 3.12
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then PYTHON="$cmd"; break; fi
done
[ -z "$PYTHON" ] && err "Python not found. Install Python 3.12+ from https://python.org/downloads"

PY_VER=$("$PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PY_MAJOR=$(echo "$PY_VER" | cut -d. -f1)
PY_MINOR=$(echo "$PY_VER" | cut -d. -f2)
{ [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 12 ]; }; } \
    && err "Python $PY_VER found but 3.12+ required. Install from https://python.org/downloads"
ok "Python $PY_VER"

# 2. Check Node.js >= 20
command -v node &>/dev/null \
    || err "Node.js not found. Install Node.js 20+ from https://nodejs.org"
NODE_MAJOR=$(node --version | sed 's/v//' | cut -d. -f1)
[ "$NODE_MAJOR" -lt 20 ] \
    && err "Node.js $(node --version) found but 20+ required. Install from https://nodejs.org"
ok "Node.js $(node --version)"

# 3. Check / install claude CLI
if ! command -v claude &>/dev/null; then
    info "Installing claude CLI..."
    npm install -g @anthropic-ai/claude-code
    echo ""
    echo "  claude CLI installed."
    echo "  Run 'claude login' to authenticate, then re-run this script."
    exit 0
fi
ok "claude CLI found"

# 4. Create .venv if missing
if [ ! -d ".venv" ]; then
    info "Creating Python virtual environment..."
    "$PYTHON" -m venv .venv
fi
ok ".venv ready"

# 5. Install Python dependencies
info "Installing Python dependencies..."
.venv/bin/pip install -q -r backend/requirements.txt
ok "Python dependencies ready"

# 6. Install Node dependencies (only if node_modules missing)
if [ ! -d "frontend/node_modules" ]; then
    info "Installing Node dependencies..."
    (cd frontend && npm install)
fi
ok "Node dependencies ready"

# ── Phase 2: Launch ────────────────────────────────────────────────────────────

# 7. Start backend
info "Starting backend..."
.venv/bin/uvicorn backend.main:app --reload &
BACKEND_PID=$!

# 8. Wait for backend (30s timeout)
info "Waiting for backend..."
DEADLINE=$(( $(date +%s) + 30 ))
until curl -sf http://localhost:8000/api/settings >/dev/null 2>&1; do
    [ "$(date +%s)" -ge "$DEADLINE" ] \
        && err "Backend did not start within 30s. Check output above."
    sleep 0.5
done
ok "Backend ready at http://localhost:8000"

# 9. Start frontend
info "Starting frontend..."
(cd frontend && npm run dev) &
FRONTEND_PID=$!

# 10. Open browser (wait 3s for Next.js initial compile)
sleep 3
open http://localhost:3000

echo ""
echo "  Microstock Automation running."
echo "  Dashboard → http://localhost:3000"
echo "  Press Ctrl+C to stop."
echo ""

# 11. Block until backend exits or user presses Ctrl+C
wait "$BACKEND_PID"
```

- [ ] **Step 2: Make executable**

```bash
chmod +x start.sh
```

- [ ] **Step 3: Verify on Mac (manual checklist)**

Run from the project root:
```bash
./start.sh
```

Confirm in order:
1. `[OK]  Python X.Y` printed (X.Y ≥ 3.12)
2. `[OK]  Node.js vX` printed (X ≥ 20)
3. `[OK]  claude CLI found` (or: installs CLI, prints login instruction, exits — stop here and run `claude login` then re-run)
4. `[OK]  .venv ready`
5. `[OK]  Python dependencies ready`
6. `[OK]  Node dependencies ready`
7. `[OK]  Backend ready at http://localhost:8000`
8. Browser opens `http://localhost:3000`
9. Press Ctrl+C → `[..] Shutting down...` printed, prompt returns cleanly

- [ ] **Step 4: Commit**

```bash
git add start.sh
git commit -m "feat: add Mac/Linux launcher script"
```

---

### Task 2: Create start.ps1 (Windows launcher)

**Files:**
- Create: `start.ps1`

- [ ] **Step 1: Create the script**

Create `start.ps1` in the project root:

```powershell
# Microstock Automation — Windows launcher
# Run from PowerShell: .\start.ps1
# Or: right-click -> "Run with PowerShell"
#
# If blocked by execution policy, run once in PowerShell as admin:
#   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Always run from the project root
Set-Location -Path (Split-Path -Parent $MyInvocation.MyCommand.Path)

function Write-Ok   { param($msg) Write-Host "[OK]  $msg" -ForegroundColor Green }
function Write-Err  { param($msg) Write-Host "[ERR] $msg" -ForegroundColor Red; exit 1 }
function Write-Info { param($msg) Write-Host "[..]  $msg" }

# ── Phase 1: Prerequisites ─────────────────────────────────────────────────────

# 1. Check Python >= 3.12
$python = $null
foreach ($cmd in @("python", "python3")) {
    if (Get-Command $cmd -ErrorAction SilentlyContinue) { $python = $cmd; break }
}
if (-not $python) {
    Write-Err "Python not found. Install Python 3.12+ from https://python.org/downloads"
}
$pyVer = & $python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
$pyVer = $pyVer.Trim()
$parts = $pyVer.Split(".")
if ([int]$parts[0] -lt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -lt 12)) {
    Write-Err "Python $pyVer found but 3.12+ required. Install from https://python.org/downloads"
}
Write-Ok "Python $pyVer"

# 2. Check Node.js >= 20
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Err "Node.js not found. Install Node.js 20+ from https://nodejs.org"
}
$nodeVer = (node --version) -replace "v", ""
$nodeMajor = [int]($nodeVer.Split(".")[0])
if ($nodeMajor -lt 20) {
    Write-Err "Node.js $nodeVer found but 20+ required. Install from https://nodejs.org"
}
Write-Ok "Node.js $nodeVer"

# 3. Check / install claude CLI
if (-not (Get-Command claude -ErrorAction SilentlyContinue)) {
    Write-Info "Installing claude CLI..."
    npm install -g @anthropic-ai/claude-code
    Write-Host ""
    Write-Host "  claude CLI installed."
    Write-Host "  Run 'claude login' to authenticate, then re-run this script."
    exit 0
}
Write-Ok "claude CLI found"

# 4. Create .venv if missing
if (-not (Test-Path ".venv")) {
    Write-Info "Creating Python virtual environment..."
    & $python -m venv .venv
}
Write-Ok ".venv ready"

# 5. Install Python dependencies
Write-Info "Installing Python dependencies..."
& ".\.venv\Scripts\pip.exe" install -q -r "backend\requirements.txt"
Write-Ok "Python dependencies ready"

# 6. Install Node dependencies (only if node_modules missing)
if (-not (Test-Path "frontend\node_modules")) {
    Write-Info "Installing Node dependencies..."
    npm install --prefix frontend
}
Write-Ok "Node dependencies ready"

# ── Phase 2: Launch ────────────────────────────────────────────────────────────

# 7. Start backend
Write-Info "Starting backend..."
$backend = Start-Process -FilePath ".\.venv\Scripts\uvicorn.exe" `
    -ArgumentList "backend.main:app", "--reload" `
    -PassThru -NoNewWindow

# 8. Wait for backend (30s timeout)
Write-Info "Waiting for backend..."
$deadline = (Get-Date).AddSeconds(30)
$ready = $false
while ((Get-Date) -lt $deadline) {
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8000/api/settings" `
            -UseBasicParsing -ErrorAction Stop
        if ($r.StatusCode -eq 200) { $ready = $true; break }
    } catch {}
    Start-Sleep -Milliseconds 500
}
if (-not $ready) {
    Stop-Process -Id $backend.Id -ErrorAction SilentlyContinue
    Write-Err "Backend did not start within 30s. Check output above."
}
Write-Ok "Backend ready at http://localhost:8000"

# 9. Start frontend
Write-Info "Starting frontend..."
$frontend = Start-Process -FilePath "npm" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory "$PWD\frontend" `
    -PassThru -NoNewWindow

# 10. Open browser (3s for Next.js initial compile)
Start-Sleep -Seconds 3
Start-Process "http://localhost:3000"

Write-Host ""
Write-Host "  Microstock Automation running."
Write-Host "  Dashboard -> http://localhost:3000"
Write-Host "  Press Ctrl+C to stop."
Write-Host ""

# 11. Block until backend exits or user presses Ctrl+C; clean up on exit
try {
    while ($true) {
        Start-Sleep -Seconds 1
        if ($backend.HasExited) {
            Write-Host "[..] Backend exited." -ForegroundColor Yellow
            break
        }
    }
} finally {
    Write-Info "Shutting down..."
    if (-not $backend.HasExited)  { Stop-Process -Id $backend.Id  -ErrorAction SilentlyContinue }
    if (-not $frontend.HasExited) { Stop-Process -Id $frontend.Id -ErrorAction SilentlyContinue }
    # Kill child processes (e.g. uvicorn worker, Next.js node processes)
    Get-CimInstance Win32_Process |
        Where-Object { $_.ParentProcessId -in @($backend.Id, $frontend.Id) } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
}
```

- [ ] **Step 2: Verify on Windows (manual checklist)**

Open PowerShell in the project root and run:
```powershell
.\start.ps1
```

If blocked by execution policy, run this once first (then re-run the script):
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Confirm in order:
1. `[OK]  Python X.Y` printed (X.Y ≥ 3.12)
2. `[OK]  Node.js X.Y` printed (X ≥ 20)
3. `[OK]  claude CLI found` (or: installs CLI, prints login instruction, exits — run `claude login` then re-run)
4. `[OK]  .venv ready`
5. `[OK]  Python dependencies ready`
6. `[OK]  Node dependencies ready`
7. `[OK]  Backend ready at http://localhost:8000`
8. Browser opens `http://localhost:3000`
9. Press Ctrl+C → `[..] Shutting down...` printed, prompt returns cleanly with no orphan processes

- [ ] **Step 3: Commit**

```bash
git add start.ps1
git commit -m "feat: add Windows PowerShell launcher script"
```

---

### Task 3: Create README with prerequisites

**Files:**
- Create: `README.md`

- [ ] **Step 1: Create README.md**

Create `README.md` in the project root:

```markdown
# Microstock Automation Tool

Automates microstock image creation: Claude AI handles research and prompt generation; Flow by Google generates and downloads the images.

## Prerequisites

Install these before running the launcher for the first time:

| Requirement | Minimum version | Download |
|---|---|---|
| Python | 3.12+ | https://python.org/downloads |
| Node.js | 20+ | https://nodejs.org |
| Google Chrome | any | https://google.com/chrome |

The launcher installs the `claude` CLI automatically on first run. After it installs, you must authenticate once:

```bash
claude login
```

Then re-run the launcher — it will proceed past that step.

## Launch

**Windows** — open PowerShell in the project folder and run:

```powershell
.\start.ps1
```

If PowerShell blocks the script with an execution policy error, run this once first:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**Mac/Linux:**

```bash
./start.sh
```

The first run installs all Python and Node dependencies automatically. Subsequent launches skip installation if dependencies are already present.

## Starting Chrome with remote debugging

The automation attaches to your existing Chrome session (preserving your Google login). Launch Chrome with the remote debugging flag **before** triggering a run from the dashboard:

**Windows:**
```
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
```

**Mac:**
```bash
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222
```

Log in to your Google account in this Chrome window before starting a pipeline run.

## Environment

Copy `.env.example` to `.env`. Defaults work out of the box:

```
CDP_PORT=9222
OUTPUT_DIR=./output
```

Change `CDP_PORT` if `9222` is already in use on your machine.

## Output

Generated images and metadata CSV are saved to `output/<topic-slug>/` after each run. Use the dashboard's download button to get all files as a ZIP.
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add README with prerequisites and launch instructions"
```
