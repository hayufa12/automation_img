# Phase 5: Dashboard - Research

**Researched:** 2026-04-02
**Domain:** React/Next.js 15 frontend + FastAPI backend extension (approval gate)
**Confidence:** HIGH

## Summary

Phase 5 builds the React/Next.js web dashboard from scratch and adds one new backend endpoint (`POST /api/run/{id}/approve`). The entire frontend is scaffolded fresh — no existing frontend code. The backend already exposes all necessary endpoints from Phase 4; Phase 5 only extends `run_manager.py` with an asyncio.Event-based approval gate and adds the corresponding FastAPI route.

The frontend consumes three backend endpoints via `EventSource` SSE streaming, standard `fetch` for POST/cancel/approve, and a PATCH endpoint for settings persistence. The terminal aesthetic requires Tailwind CSS v4 dark mode with a fixed monospace font. The in-place image counter update (key differentiator from standard log viewers) requires tracking the last log line in React state and mutating it rather than appending.

The most consequential technical decision is the **approval gate architecture**: `_execute_pipeline` in `run_manager.py` must `await approval_event.wait()` between `prompts_generated` and image generation start. The new `approve_run()` function simply calls `approval_event.set()`. This pause must not block the FastAPI event loop — it uses `await asyncio.Event.wait()` which yields correctly to the event loop while waiting.

**Primary recommendation:** Scaffold with `npx create-next-app@latest frontend --typescript --tailwind --eslint --app --src-dir --import-alias "@/*"`, connect to backend at `http://localhost:8000` via `next.config.ts` rewrites, and implement all state in a single `useDashboard` hook.

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **Single scrolling page** — stacked vertically: form at top → live log below → output section below that
- **Idle state (between runs):** only the run form is visible — no history, no last-run summary, no chrome status widget
- **Output section** appears below the log after a run completes (the log stays visible)
- **Visual style:** dark background, terminal-like aesthetic — monospace or semi-monospace text in the log area, dev-tool feel throughout
- When `prompts_generated` SSE event fires, the pipeline pauses; the dashboard displays the 10 prompts as a **numbered list inline below the log entries** (not a modal, not a grid)
- User actions: **two buttons only — "Approve — start image generation" and "Regenerate"**; no per-prompt editing, no deselection
- **Approve:** sends `POST /api/run/{id}/approve` to signal the backend to proceed to image generation
- **Regenerate:** sends the regenerate signal to the backend; the prompt list section clears immediately and the log resumes showing new events as Claude re-runs the research/prompt step
- Each SSE event renders as a **timestamped log line**, terminal-style, monospace font, append-only, auto-scrolls to the bottom
  - Format: `[HH:MM:SS] ▶ {step} — {message}`
- **Image generation counter (DASH-03):** the `image_generating` events update the **most recent log line in place** rather than appending new lines
- **Errors (DASH-04):** `error` events render as **red-colored log lines** — format: `[HH:MM:SS] ✗ {step} — {message}`
- `cancelled` event renders as a yellow/amber log line and ends the stream
- The `/api/run/{id}/approve` endpoint does not yet exist — Phase 5 must add it to `backend/main.py` wired to a new `approve_run()` function in `run_manager.py`

### Claude's Discretion
- Settings panel placement — a simple modal/drawer triggered by a settings icon is reasonable
- Exact color palette within the dark terminal theme (background, text, accent, error red, cancel amber)
- Next.js version (14+ with App Router is standard) and project scaffold details
- `run_manager.py` changes needed for the approval gate (asyncio.Event to pause pipeline between prompts_generated and image generation start)
- Log container scroll behavior details (max-height, sticky bottom, scroll-to-top button)
- Chrome connection status widget placement (if any — user said idle state is just the form, so if Chrome status is shown it's within or near the form)
- Settings panel: changing Chrome port either writes `.env` directly (simple) or via a new `PATCH /api/settings/cdp-port` endpoint — Claude decides the approach

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope.
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| DASH-01 | Dashboard displays run trigger form with topic, niche, special requests; submit disabled during active run | React controlled form, `is_run_active` state gate |
| DASH-02 | Dashboard displays real-time step-by-step log via SSE as pipeline executes | EventSource hook, append-only log state array |
| DASH-03 | Dashboard shows per-image progress counter ("Generating image N/10") within active generation step | In-place mutation of last log line on `image_generating` events |
| DASH-04 | Dashboard displays errors with step context | Red-colored log line on `error` event, same log stream |
| DASH-05 | Dashboard has abort/cancel button that cleanly stops pipeline | `POST /api/run/{id}/cancel` fetch, button shown only during active run |
| DASH-06 | Dashboard lists output files after run completes | `complete` event `data` field; need backend to include file list or query `/api/run/{id}/outputs` |
| DASH-07 | Dashboard provides download link for metadata CSV | Link to `/api/run/{id}/download/csv` or static file serving from backend |
| DASH-08 | Dashboard has settings panel for Chrome debug port, persists across reloads | `PATCH /api/settings/cdp-port` endpoint + `dotenv.set_key()` in backend |
| PREV-01 | System pauses after prompt generation, displays 10 prompts for review | `asyncio.Event` approval gate in `_execute_pipeline`, UI renders numbered list on `prompts_generated` event |
| PREV-02 | User can approve or regenerate prompts | `POST /api/run/{id}/approve` endpoint; Regenerate calls cancel + new run or dedicated endpoint |
</phase_requirements>

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| next | 15.2.2 (current) | React framework, App Router | Project decision; latest stable with React 19 |
| react | 19.2.4 (current) | UI library | Peer dep of Next.js 15 |
| react-dom | 19.2.4 (current) | DOM renderer | Peer dep of Next.js 15 |
| typescript | 5.x (bundled) | Type safety | Project uses TypeScript throughout |
| tailwindcss | 4.2.2 (current) | Utility CSS | CSS-first config, no tailwind.config.ts needed in v4 |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| @tailwindcss/typography | latest | Prose formatting | Not needed — log is custom, not prose |
| python-dotenv `set_key` | (backend) | Write `.env` at runtime | For `PATCH /api/settings/cdp-port` backend handler |

### Backend additions (Python)
| Module | Purpose |
|--------|---------|
| `asyncio.Event` (stdlib) | Approval gate — `await approval_event.wait()` in pipeline |
| `dotenv.set_key` (python-dotenv, already installed via pydantic-settings dep) | Write updated `cdp_port` to `.env` file |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Next.js App Router | Vite + React SPA | App Router is project decision; also gives free SSR for settings page load |
| EventSource native | `fetch` + ReadableStream | EventSource is simpler for SSE; no POST support needed for streams |
| Tailwind v4 | Tailwind v3 | v4 is current Next.js 15 default; CSS-first config is cleaner |
| `PATCH /api/settings/cdp-port` | Direct `.env` write from frontend | Backend endpoint is safer; keeps `.env` path server-side only |

**Installation:**
```bash
# Scaffold frontend (run from project root)
npx create-next-app@latest frontend --typescript --tailwind --eslint --app --src-dir --import-alias "@/*" --no-git

# No additional npm packages needed — EventSource is native browser API
# python-dotenv is already a transitive dependency via pydantic-settings
```

**Version verification (confirmed 2026-04-02):**
- `next`: 15.2.2 (npm view next version)
- `react`: 19.2.4 (npm view react version)
- `tailwindcss`: 4.2.2 (npm view tailwindcss version)
- `typescript`: 5.8.2 (bundled by create-next-app)

---

## Architecture Patterns

### Recommended Project Structure
```
frontend/
├── src/
│   ├── app/
│   │   ├── layout.tsx        # Root layout, dark background CSS var
│   │   ├── page.tsx          # Single page: <Dashboard />
│   │   └── globals.css       # Tailwind v4 @theme, dark palette vars
│   ├── components/
│   │   ├── RunForm.tsx        # DASH-01: topic/niche/notes form
│   │   ├── LogPanel.tsx       # DASH-02/03/04: terminal log view
│   │   ├── PromptReview.tsx   # PREV-01/02: numbered list + Approve/Regenerate
│   │   ├── OutputPanel.tsx    # DASH-06/07: file list + CSV download
│   │   └── SettingsModal.tsx  # DASH-08: cdp_port input, modal triggered by gear icon
│   └── hooks/
│       └── useDashboard.ts    # Central state: run lifecycle, SSE, log lines
backend/
├── main.py                    # Add: POST /api/run/{id}/approve, PATCH /api/settings/cdp-port
├── services/
│   └── run_manager.py         # Add: approve_run(), approval_event on RunRecord
└── ...
```

### Pattern 1: Central Dashboard Hook
**What:** All run state, SSE connection, log lines, and prompt data live in a single `useDashboard` hook. Components are pure presentational.
**When to use:** Single-page app with tight state coupling between log, prompts, and form.
**Example:**
```typescript
// src/hooks/useDashboard.ts
'use client'
import { useState, useCallback, useRef } from 'react'

type LogLine = { id: number; ts: string; kind: 'info' | 'error' | 'cancel'; text: string; mutable?: boolean }
type Phase = 'idle' | 'running' | 'awaiting_approval' | 'complete' | 'error'

export function useDashboard() {
  const [phase, setPhase] = useState<Phase>('idle')
  const [runId, setRunId] = useState<string | null>(null)
  const [logLines, setLogLines] = useState<LogLine[]>([])
  const [prompts, setPrompts] = useState<string[]>([])
  const [outputFiles, setOutputFiles] = useState<Array<{ name: string; size: number }>>([])
  const esRef = useRef<EventSource | null>(null)
  // ...
}
```

### Pattern 2: In-Place Log Line Mutation (DASH-03)
**What:** Track whether the last-appended line is a mutable `image_generating` line. On each subsequent `image_generating` event, replace that line's text rather than append a new entry.
**When to use:** Whenever SSE emits repeated events for the same logical step (image N of 10).
**Example:**
```typescript
// In useDashboard.ts — handle SSE events
function handleEvent(event: MessageEvent) {
  const payload = JSON.parse(event.data) as { step: string; message: string; data?: unknown }
  const ts = new Date().toLocaleTimeString('en-GB', { hour12: false })

  if (payload.step === 'image_generating') {
    setLogLines(prev => {
      const last = prev[prev.length - 1]
      if (last?.mutable) {
        // Replace last line in-place
        return [...prev.slice(0, -1), { ...last, text: payload.message, ts }]
      }
      // First image_generating: append mutable line
      return [...prev, { id: Date.now(), ts, kind: 'info', text: payload.message, mutable: true }]
    })
  } else {
    // All other events: append immutable line, clearing mutability
    setLogLines(prev => [
      ...prev.map(l => ({ ...l, mutable: false })),  // seal previous mutable line
      { id: Date.now(), ts, kind: payload.step === 'error' ? 'error' : payload.step === 'cancelled' ? 'cancel' : 'info', text: `${payload.step} — ${payload.message}`, mutable: false }
    ])
  }
}
```

### Pattern 3: SSE Connection Lifecycle
**What:** Open EventSource after receiving `run_id` from `POST /api/run`. Close on `complete`, `error`, or `cancelled` event (or on component cleanup). This is a local tool so reconnect complexity is low.
**When to use:** Every run start.
**Example:**
```typescript
// After POST /api/run returns run_id
const es = new EventSource(`/api/run/${runId}/stream`)
esRef.current = es
es.onmessage = handleEvent
es.onerror = () => { es.close(); setPhase('error') }
// In cleanup or on terminal event:
es.close()
esRef.current = null
```

### Pattern 4: Approval Gate (Backend — run_manager.py)
**What:** Add `approval_event: asyncio.Event` to `RunRecord`. In `_execute_pipeline`, after `prompts_generated` emit, `await record.approval_event.wait()` before proceeding to `run_flow`. `approve_run()` calls `record.approval_event.set()`.
**When to use:** The gate must be added before pipeline can pause for PREV-01/02.
**Example:**
```python
# In RunRecord dataclass
approval_event: asyncio.Event = field(default_factory=asyncio.Event)

# In _execute_pipeline, after prompts_generated emit:
_emit(record, "prompts_generated", "10 prompts generated", {
    "count": len(state.prompts),
    "prompts": [p.prompt for p in state.prompts]  # NEW: include prompt text in data
})
# Pause until frontend calls /api/run/{id}/approve
await record.approval_event.wait()

# New function:
async def approve_run(run_id: str) -> bool:
    global _active_run
    if _active_run is None or _active_run.run_id != run_id:
        return False
    _active_run.approval_event.set()
    return True
```

### Pattern 5: Settings Persistence via PATCH endpoint
**What:** Frontend POSTs `{ cdp_port: 9222 }` to `PATCH /api/settings/cdp-port`. Backend calls `dotenv.set_key('.env', 'CDP_PORT', str(value))` then invalidates `lru_cache` on `get_settings`.
**When to use:** Settings panel save action.
**Critical detail:** `get_settings` uses `@lru_cache`. After writing the new value to `.env`, the cache must be cleared with `get_settings.cache_clear()` so the next request reads the updated value.
**Example:**
```python
# backend/main.py
from dotenv import set_key

@app.patch("/api/settings/cdp-port")
async def update_cdp_port(body: CdpPortUpdate):
    set_key(".env", "CDP_PORT", str(body.cdp_port))
    get_settings.cache_clear()
    return {"cdp_port": body.cdp_port}
```

### Pattern 6: Next.js Rewrites as Backend Proxy
**What:** Configure `next.config.ts` rewrites to proxy `/api/**` to `http://localhost:8000/api/**`. Frontend code calls `/api/run` (same-origin), avoiding CORS issues entirely.
**When to use:** This is the standard approach for Next.js + separate backend.
**Example:**
```typescript
// next.config.ts
const nextConfig = {
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://localhost:8000/api/:path*',
      },
    ]
  },
}
export default nextConfig
```

### Pattern 7: Tailwind v4 Dark Terminal Theme
**What:** Tailwind v4 uses CSS-first configuration. Define color variables in `globals.css` with `@theme`. No `tailwind.config.ts` needed for this project.
**When to use:** Phase 5 — entire UI is dark terminal.
**Example:**
```css
/* src/app/globals.css */
@import "tailwindcss";

@theme {
  --color-terminal-bg: #0d1117;
  --color-terminal-text: #c9d1d9;
  --color-terminal-green: #3fb950;
  --color-terminal-red: #f85149;
  --color-terminal-amber: #d29922;
  --color-terminal-dim: #6e7681;
  --font-mono: "JetBrains Mono", "Fira Code", "Cascadia Code", ui-monospace, monospace;
}

html {
  background-color: var(--color-terminal-bg);
  color: var(--color-terminal-text);
  font-family: var(--font-mono);
}
```

### Anti-Patterns to Avoid
- **Appending a new log line per `image_generating` event:** Produces 10 separate lines instead of an in-place counter. Must use the mutable-line pattern.
- **Opening EventSource before receiving `run_id`:** Race condition — the run may not be registered yet.
- **Blocking the event loop in `approve_run`:** `approval_event.set()` is synchronous and safe. Never call `asyncio.Event.wait()` in a sync FastAPI route.
- **Calling `get_settings()` directly in the PATCH endpoint instead of invalidating cache:** Updated `.env` value won't take effect until server restart if cache is not cleared.
- **Storing `prompts` data only in the frontend via `prompts_generated` event:** The `prompts_generated` SSE event's `data` field must include the prompt text so the frontend can render the review list. This requires a backend change to `_execute_pipeline`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSE connection | Custom WebSocket or polling loop | Native browser `EventSource` | One-directional, auto-reconnects, built into every browser |
| `.env` file writes | Custom file parser/writer | `dotenv.set_key()` from python-dotenv | Preserves comments, handles quoting, already a transitive dep |
| Dark theme CSS variables | Custom CSS preprocessor | Tailwind v4 `@theme` directive | CSS-native, no build step config |
| Timestamp formatting | `moment.js` or `date-fns` | `new Date().toLocaleTimeString('en-GB')` | Zero deps, produces `HH:MM:SS` format natively |
| Scroll-to-bottom | Scroll library | `useEffect` + `scrollIntoView` on a sentinel `div` at bottom of log | 3 lines, no dependency |

**Key insight:** This is a local single-user tool. Every dependency adds maintenance cost with no multi-user or deployment benefit. Prefer stdlib and browser APIs.

---

## Common Pitfalls

### Pitfall 1: Prompts Not Included in SSE Event Data
**What goes wrong:** Frontend receives `prompts_generated` event but has no prompts to display. The current `_execute_pipeline` emits `{"count": 10}` in `data` but not the prompt text.
**Why it happens:** Phase 4 designed events for progress tracking, not data transfer.
**How to avoid:** Extend the `prompts_generated` emit in `_execute_pipeline` to include `"prompts": [p.prompt for p in state.prompts]` in the data dict. Also useful: include `"titles"` for display.
**Warning signs:** Prompt review section renders with empty list.

### Pitfall 2: EventSource Cannot Send POST Body
**What goes wrong:** Developer tries to use `EventSource` for the `/api/run` POST trigger.
**Why it happens:** `EventSource` is GET-only by spec.
**How to avoid:** Use standard `fetch` POST for `/api/run`, `/api/run/{id}/approve`, `/api/run/{id}/cancel`. Only use `EventSource` for the GET `/api/run/{id}/stream`.

### Pitfall 3: LRU Cache Not Cleared After Settings Update
**What goes wrong:** Chrome port is updated in `.env` but the backend still uses the old port for new runs.
**Why it happens:** `get_settings()` is decorated with `@lru_cache`. The cache is module-level and persists until process restart.
**How to avoid:** Call `get_settings.cache_clear()` immediately after `dotenv.set_key()` in the settings PATCH handler.

### Pitfall 4: Approval Gate Blocks Uvicorn Event Loop
**What goes wrong:** `approval_event.wait()` is called inside a `sync def` endpoint or a synchronous helper, freezing the entire server.
**Why it happens:** Forgetting that `asyncio.Event.wait()` is a coroutine that must be `await`-ed inside an `async def`.
**How to avoid:** `_execute_pipeline` is already `async def`. The `await record.approval_event.wait()` call is correct there. `approve_run()` only calls `approval_event.set()` (synchronous), which is safe to call from an `async def` endpoint without `await`.

### Pitfall 5: Log Auto-Scroll Fights User Scroll
**What goes wrong:** Every new log line forces the view to the bottom, making it impossible to scroll up to review earlier lines.
**Why it happens:** Unconditional `scrollIntoView` on every log update.
**How to avoid:** Track whether the user has manually scrolled up (via `onScroll` event on the log container). Only auto-scroll if the container was already at or near the bottom before the new line was appended.

### Pitfall 6: No Output File Data in `complete` Event
**What goes wrong:** Run completes but DASH-06/07 (file listing and CSV download) cannot be populated — `complete` SSE event only contains `{skipped: []}`.
**Why it happens:** Phase 4 `complete` event was designed before file listing was a dashboard requirement.
**How to avoid:** Two options: (a) extend `complete` event data to include file list (requires backend change to scan output dir before emitting `complete`), or (b) add `GET /api/run/{id}/outputs` endpoint that frontend calls after `complete` event. Option (b) is simpler and keeps SSE event schema clean.

### Pitfall 7: `image_complete` data field has `title` not `filename`
**What goes wrong:** Attempting to build output file list from `image_complete` events using `data.filename` — field is actually `data.title`.
**Why it happens:** Phase 4 SSE schema uses `{index: N, title: "..."}` for `image_complete`. Filename is derived by the backend (sanitized title + `.jpg`).
**How to avoid:** Either query a new `/api/run/{id}/outputs` endpoint after completion, or extend `image_complete` data to include `filename`.

---

## Code Examples

Verified patterns from official sources and existing codebase:

### EventSource SSE Consumption (Client Component)
```typescript
// Source: MDN EventSource API + Next.js App Router "use client" pattern
'use client'
import { useEffect, useRef } from 'react'

function useSSE(runId: string | null, onEvent: (data: string) => void) {
  const esRef = useRef<EventSource | null>(null)

  useEffect(() => {
    if (!runId) return
    const es = new EventSource(`/api/run/${runId}/stream`)
    esRef.current = es
    es.onmessage = (e) => onEvent(e.data)
    es.onerror = () => {
      es.close()
      esRef.current = null
    }
    return () => {
      es.close()
      esRef.current = null
    }
  }, [runId])
}
```

### Submit Run (fetch POST)
```typescript
// Source: existing backend/models.py RunRequest + RunResponse shapes
async function startRun(topic: string, niche: string, notes: string): Promise<string> {
  const res = await fetch('/api/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ topic, niche, notes }),
  })
  if (res.status === 409) throw new Error('A run is already in progress')
  if (!res.ok) throw new Error(`Start failed: ${res.status}`)
  const data = await res.json()  // { run_id: string, status: "started" }
  return data.run_id
}
```

### Approve Prompts (fetch POST)
```typescript
async function approvePrompts(runId: string): Promise<void> {
  const res = await fetch(`/api/run/${runId}/approve`, { method: 'POST' })
  if (!res.ok) throw new Error(`Approve failed: ${res.status}`)
}
```

### Backend: approve_run + endpoint
```python
# backend/services/run_manager.py addition
async def approve_run(run_id: str) -> bool:
    global _active_run
    if _active_run is None or _active_run.run_id != run_id:
        return False
    _active_run.approval_event.set()
    return True

# backend/main.py addition
@app.post("/api/run/{run_id}/approve")
async def approve_run_endpoint(run_id: str):
    """Signal backend to proceed past prompt review gate."""
    success = await approve_run(run_id)
    if not success:
        raise HTTPException(status_code=404, detail="No active run with that ID")
    return {"status": "approved", "run_id": run_id}
```

### Backend: Settings PATCH endpoint
```python
# backend/models.py addition
class CdpPortUpdate(BaseModel):
    cdp_port: int

# backend/main.py addition
from dotenv import set_key

@app.patch("/api/settings/cdp-port")
async def update_cdp_port(
    body: CdpPortUpdate,
    _settings: Annotated[Settings, Depends(get_settings)],
):
    set_key(".env", "CDP_PORT", str(body.cdp_port))
    get_settings.cache_clear()
    return {"cdp_port": body.cdp_port}

@app.get("/api/settings")
async def get_current_settings(settings: Annotated[Settings, Depends(get_settings)]):
    return {"cdp_port": settings.cdp_port}
```

### Next.js rewrites config (avoids CORS entirely)
```typescript
// frontend/next.config.ts
import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://localhost:8000/api/:path*',
      },
    ]
  },
}

export default nextConfig
```

### Settings persistence read on page load
```typescript
// Read current settings from backend on mount to pre-populate settings form
useEffect(() => {
  fetch('/api/settings')
    .then(r => r.json())
    .then(d => setCdpPort(d.cdp_port))
    .catch(() => {})  // silently ignore if backend not running
}, [])
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| tailwind.config.js/ts | CSS-first `@theme` in globals.css | Tailwind v4 (2025) | No JS config file needed |
| `darkMode: 'class'` in config | CSS `@media (prefers-color-scheme)` or `.dark` selector in CSS | Tailwind v4 | Config-free dark mode |
| Next.js Pages Router | App Router (`app/` directory) | Next.js 13+ (stable in 14) | Server Components, layouts, colocation |
| `getServerSideProps` | `async` Server Components | Next.js 13+ | Direct data fetching in components |

**Deprecated/outdated:**
- `tailwind.config.ts` with `content` arrays: No longer needed in v4 — content detection is automatic
- `pages/api/` route files: Not used — App Router uses `app/api/` route handlers (but we don't need API routes since we proxy to FastAPI)

---

## Open Questions

1. **Output file listing after completion (DASH-06/07)**
   - What we know: `complete` SSE event carries `{skipped: [N,...]}` only; no file list
   - What's unclear: Which approach — extend `complete` event data or add `GET /api/run/{id}/outputs` endpoint?
   - Recommendation: Add `GET /api/run/{id}/outputs` to backend. Frontend calls it after `complete` event. Keeps SSE schema stable and allows full directory scan at the right moment.

2. **Regenerate button backend contract**
   - What we know: CONTEXT.md says "sends the regenerate signal"; `POST /api/run/{id}/cancel` exists
   - What's unclear: Is regenerate a cancel + new `POST /api/run`, or a dedicated endpoint?
   - Recommendation: Implement as cancel current run then immediately `POST /api/run` with same parameters. Simpler than a new endpoint; already fully supported by existing backend. Frontend must store the original `{topic, niche, notes}` in state to re-submit.

3. **Prompts data in `prompts_generated` event**
   - What we know: Current emit is `{"count": len(state.prompts)}` only
   - What's unclear: Should we include full prompt text + title in `data`?
   - Recommendation: Yes, extend to `{"count": 10, "prompts": [{"title": p.title, "prompt": p.prompt} for p in state.prompts]}`. Required for PREV-01 display.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest + pytest-asyncio (existing) |
| Config file | `pytest.ini` (asyncio_mode = auto, testpaths = tests) |
| Quick run command | `pytest tests/test_run_manager.py tests/test_run_api.py -x -q` |
| Full suite command | `pytest -q` |

**Note:** The frontend (Next.js) does not require automated tests in this phase — it is a local single-user tool with no test framework configured. Manual verification against running backend suffices.

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| DASH-01 | Form submit disabled when run active | manual | n/a (UI test) | n/a |
| DASH-02 | SSE log lines render in order | manual | n/a | n/a |
| DASH-03 | `image_generating` events update last line in-place | manual | n/a | n/a |
| DASH-04 | `error` events render as red log lines | manual | n/a | n/a |
| DASH-05 | Cancel button calls POST /cancel, receives 200 | manual + existing `test_run_api.py::TestCancelRun` | `pytest tests/test_run_api.py::TestCancelRun -x` | ✅ exists |
| DASH-06 | Output file listing appears after complete | manual | n/a | n/a |
| DASH-07 | CSV download link resolves to valid file | manual | n/a | n/a |
| DASH-08 | Settings PATCH updates `.env` and returns 200 | unit | `pytest tests/test_run_api.py::TestSettings -x` | ❌ Wave 0 |
| PREV-01 | `prompts_generated` event pauses pipeline | unit | `pytest tests/test_run_manager.py::TestApprovalGate -x` | ❌ Wave 0 |
| PREV-02 | `POST /api/run/{id}/approve` sets approval_event | unit | `pytest tests/test_run_api.py::TestApproveRun -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_run_manager.py tests/test_run_api.py -x -q`
- **Per wave merge:** `pytest -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_run_manager.py::TestApprovalGate` — covers PREV-01: `approval_event` on `RunRecord`, `await approval_event.wait()` pause behavior, `approve_run()` sets event
- [ ] `tests/test_run_api.py::TestApproveRun` — covers PREV-02: `POST /api/run/{id}/approve` returns 200, returns 404 for unknown ID
- [ ] `tests/test_run_api.py::TestSettings` — covers DASH-08: `PATCH /api/settings/cdp-port` writes to `.env`, clears cache, returns updated value; `GET /api/settings` returns current cdp_port

---

## Sources

### Primary (HIGH confidence)
- `backend/services/run_manager.py` — Full source read; RunRecord dataclass, approval_event gap confirmed
- `backend/main.py` — Full source read; existing endpoints, missing approve + settings confirmed
- `backend/models.py` — Confirmed RunStatusEvent shape `{step, message, data}`
- `backend/config.py` — Confirmed `@lru_cache` on `get_settings`, `cdp_port` field name
- `.planning/phases/04-pipeline-orchestration-and-backend/04-CONTEXT.md` — Full SSE event schema verified
- `.planning/phases/05-dashboard/05-CONTEXT.md` — All locked user decisions

### Secondary (MEDIUM confidence)
- [Next.js Installation docs](https://nextjs.org/docs/app/getting-started/installation) — `create-next-app` flags verified
- [Next.js rewrites docs](https://nextjs.org/docs/app/api-reference/config/next-config-js/rewrites) — proxy pattern verified
- [python-dotenv PyPI](https://pypi.org/project/python-dotenv/) — `set_key()` function confirmed
- [FastAPI CORS docs](https://fastapi.tiangolo.com/tutorial/cors/) — CORS middleware; not needed if using Next.js rewrites proxy
- npm registry — `next@15.2.2`, `react@19.2.4`, `tailwindcss@4.2.2` confirmed current

### Tertiary (LOW confidence)
- WebSearch: Tailwind v4 `@theme` CSS-first configuration pattern — confirmed by multiple 2025 sources but not read official v4 docs directly
- WebSearch: `asyncio.Event` approval gate pattern — standard Python asyncio; well understood

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versions verified from npm registry 2026-04-02
- Architecture: HIGH — based on direct codebase reads of existing run_manager.py, models.py, main.py
- Pitfalls: HIGH — grounded in actual gaps found in existing code (prompts not in SSE data, lru_cache, etc.)

**Research date:** 2026-04-02
**Valid until:** 2026-05-02 (stable stack; Next.js patch releases unlikely to break patterns)
