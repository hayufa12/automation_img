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
