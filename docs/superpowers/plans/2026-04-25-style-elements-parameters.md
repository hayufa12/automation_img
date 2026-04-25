# Style & Elements Parameters Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `style` (photography composition) and `elements` (must-include objects/mood) parameters throughout the backend pipeline and frontend form, so they are woven into every Claude-generated image prompt.

**Architecture:** `style` and `elements` are optional strings that flow from the frontend form → `RunRequest` model → `start_run()` → `_execute_pipeline()` → `run_research()` → both prompt builders. The prompt builders inject them into the Claude conversation so all 10 generated image prompts reflect the user's visual preferences.

**Tech Stack:** Python 3.12, FastAPI, Pydantic v2, pytest, React/Next.js, TypeScript

---

## File Map

| File | Change |
|------|--------|
| `backend/automation/prompts.py` | Add `style`/`elements` params to both builders; inject into prompt text |
| `backend/services/research.py` | Add `style`/`elements` params to `run_research`; pass to builders |
| `backend/models.py` | Add `style: str = ""` and `elements: str = ""` to `RunRequest` |
| `backend/services/run_manager.py` | Thread `style`/`elements` through `start_run` → `_execute_pipeline` → `run_research` |
| `backend/main.py` | Pass `req.style`, `req.elements` to `start_run` |
| `frontend/src/components/RunForm.tsx` | Add `style` and `elements` input fields; update `onSubmit` type |
| `frontend/src/hooks/useDashboard.ts` | Update `formDataRef`, `startRun`, and fetch body |
| `tests/test_prompts.py` (new) | Tests for prompt builder style/elements injection |
| `tests/test_research.py` | Add test that `run_research` passes style/elements to builders |
| `tests/test_run_manager.py` | Add tests for new `RunRequest` fields |

---

## Task 1: Test and implement prompt builder changes

**Files:**
- Create: `tests/test_prompts.py`
- Modify: `backend/automation/prompts.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_prompts.py`:

```python
from backend.automation.prompts import build_research_prompt, build_generation_prompt


def test_build_research_prompt_includes_style():
    result = build_research_prompt("sunset", "nature", style="editorial, shallow DOF")
    assert "editorial, shallow DOF" in result


def test_build_research_prompt_includes_elements_when_provided():
    result = build_research_prompt("sunset", "nature", elements="bamboo, terracotta pots")
    assert "bamboo, terracotta pots" in result


def test_build_research_prompt_omits_elements_label_when_empty():
    result = build_research_prompt("sunset", "nature", elements="")
    assert "Required elements" not in result


def test_build_research_prompt_preserves_topic_and_niche():
    result = build_research_prompt("mountain lakes", "travel", style="cinematic")
    assert "mountain lakes" in result
    assert "travel" in result


def test_build_generation_prompt_includes_style():
    result = build_generation_prompt(style="cinematic, wide-angle")
    assert "cinematic, wide-angle" in result


def test_build_generation_prompt_includes_elements_when_provided():
    result = build_generation_prompt(style="editorial", elements="red umbrella, cobblestones")
    assert "red umbrella, cobblestones" in result


def test_build_generation_prompt_omits_elements_line_when_empty():
    result = build_generation_prompt(style="editorial", elements="")
    assert "Must include these specific elements" not in result


def test_build_generation_prompt_preserves_mandatory_fields():
    result = build_generation_prompt(style="any style")
    assert "16:9 landscape orientation" in result
    assert "No visible human faces" in result
    assert "Camera model" in result
    assert "Shot type" in result
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_prompts.py -v
```

Expected: All 8 tests FAIL — `build_research_prompt` and `build_generation_prompt` don't accept `style`/`elements` yet.

- [ ] **Step 3: Implement prompt builder changes**

Replace the entire contents of `backend/automation/prompts.py`:

```python
"""
backend/automation/prompts.py

Prompt templates for the two-turn Claude.ai research + generation conversation.

build_research_prompt  — Turn 1: ask Claude to research the topic and share findings.
build_generation_prompt — Turn 2: ask Claude to generate 10 JSON prompts from its research.
"""


def build_research_prompt(
    topic: str,
    niche: str,
    notes: str = "",
    style: str = "",
    elements: str = "",
) -> str:
    """
    Turn 1 — Research prompt.

    Args:
        topic:    Subject to research (e.g. "sustainable farming").
        niche:    Adobe Stock niche context (e.g. "agriculture").
        notes:    Optional additional instructions from the user.
        style:    Photography style and composition preferences (e.g. "editorial, shallow DOF").
        elements: Optional specific objects/mood/atmosphere constraints (e.g. "bamboo, terracotta pots").

    Returns:
        A multi-line string ready to submit to Claude.ai.
    """
    prompt = (
        f"You are an expert microstock photographer and visual content strategist for Adobe Stock.\n\n"
        f"Topic: {topic}\n"
        f"Niche: {niche}\n"
        f"Photography style: {style}\n"
    )
    if elements:
        prompt += f"Required elements: {elements}\n"
    prompt += (
        f"\nResearch this topic thoroughly. Analyze and share your findings on:\n"
        f"- Trending visual themes and aesthetics in the '{niche}' niche\n"
        f"- Seasonal demand patterns and timing\n"
        f"- Market gaps and underserved visual concepts\n"
        f"- Commercial buyer needs and primary use cases\n"
        f"- Color palettes, moods, and compositional styles performing well\n\n"
        f"Be specific and detailed — your analysis will be used in the next step to generate image prompts.\n\n"
        f"IMPORTANT: Respond in plain paragraphs only. No tables, no bullet lists, no markdown headers, no charts."
    )
    if notes:
        prompt += f"\n\nAdditional context: {notes}"
    return prompt


def build_generation_prompt(style: str = "", elements: str = "") -> str:
    """
    Turn 2 — Generation prompt.

    Args:
        style:    Photography style and composition preferences to weave into every prompt.
        elements: Optional specific elements to require in every prompt.

    Returns:
        A multi-line string ready to submit to Claude.ai.
    """
    requirements = (
        "- 16:9 landscape orientation (explicitly stated)\n"
        "- No visible human faces\n"
        "- Camera model (e.g. Canon EOS R5, Sony A7R IV, Nikon Z9)\n"
        "- Shot type (e.g. wide-angle, close-up, aerial, macro)\n"
        "- Lens focal length (e.g. 24-70mm f/2.8, 50mm f/1.4)\n"
        "- Lighting conditions (e.g. golden hour, overcast diffused, blue hour)\n"
        "- Specific place or setting\n"
        "- Primary subjects\n"
        "- Objects present in the scene\n"
        f"- Photography style and composition: {style}\n"
    )
    if elements:
        requirements += f"- Must include these specific elements: {elements}\n"

    return (
        "Based on your research above, generate exactly 10 commercially viable image prompts "
        "for Adobe Stock.\n\n"
        "Each prompt MUST include ALL of the following:\n"
        + requirements + "\n"
        "OUTPUT FORMAT — THIS IS MANDATORY:\n"
        "Start your response with [ and end with ]. "
        "Output ONLY a raw JSON array of exactly 10 objects. "
        "No text before the [. No text after the ]. No code fences. No explanation.\n\n"
        "Each object must have exactly these 4 keys:\n"
        '  "prompt"   — full detailed image prompt string\n'
        '  "title"    — Adobe Stock title (title-cased, suitable as filename)\n'
        '  "keywords" — JSON array of exactly 50 strings\n'
        '  "category" — Adobe Stock category string\n\n'
        "Example (structure only — do not copy content):\n"
        '[{"prompt":"Wide-angle shot, 16:9 landscape...","title":"Urban Rooftop Garden",'
        '"keywords":["urban","garden",...],"category":"Lifestyle"}]'
    )
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_prompts.py -v
```

Expected: All 8 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_prompts.py backend/automation/prompts.py
git commit -m "feat: add style and elements params to prompt builders"
```

---

## Task 2: Thread style/elements through run_research

**Files:**
- Modify: `tests/test_research.py`
- Modify: `backend/services/research.py`

- [ ] **Step 1: Write the failing test**

Add this test at the bottom of `tests/test_research.py`:

```python
@pytest.mark.asyncio
async def test_run_research_passes_style_and_elements_to_prompt_builders(tmp_path):
    """run_research passes style and elements to build_research_prompt and build_generation_prompt."""
    from backend.services.research import run_research

    with patch("backend.services.research.read_state", return_value=None), \
         patch("backend.services.research.write_state"), \
         patch("backend.services.research.write_csv"), \
         patch("backend.services.research.get_settings") as mock_settings, \
         patch("backend.services.research.run_claude", new_callable=AsyncMock, return_value="research text"), \
         patch("backend.services.research.run_claude_continue", new_callable=AsyncMock, return_value=sample_claude_json()), \
         patch("backend.services.research.build_research_prompt", return_value="rp") as mock_rp, \
         patch("backend.services.research.build_generation_prompt", return_value="gp") as mock_gp:

        mock_settings.return_value.claude_automation_config_dir = str(tmp_path / "cfg")
        await run_research(
            "sunset", "nature", tmp_path,
            style="cinematic", elements="red umbrella",
        )

    mock_rp.assert_called_once_with("sunset", "nature", "", style="cinematic", elements="red umbrella")
    mock_gp.assert_called_once_with(style="cinematic", elements="red umbrella")
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_research.py::test_run_research_passes_style_and_elements_to_prompt_builders -v
```

Expected: FAIL — `run_research` doesn't accept `style`/`elements` yet.

- [ ] **Step 3: Update run_research signature and builder calls**

In `backend/services/research.py`, update the `run_research` function signature and its two internal prompt builder calls.

Replace lines 95–101 (the `async def run_research` signature):

```python
async def run_research(
    topic: str,
    niche: str,
    output_dir: Path,
    notes: str = "",
    on_line: Callable[[str], None] | None = None,
    style: str = "",
    elements: str = "",
) -> PipelineState:
```

Replace the Turn 1 call (lines 135–139):

```python
    await run_claude(
        build_research_prompt(topic, niche, notes, style=style, elements=elements),
        config_dir,
        on_line=on_line,
    )
```

Replace the Turn 2 call (lines 144–148):

```python
    generation_text = await run_claude_continue(
        build_generation_prompt(style=style, elements=elements),
        config_dir,
        on_line=on_line,
    )
```

- [ ] **Step 4: Run all research tests to verify they pass**

```bash
pytest tests/test_research.py -v
```

Expected: All tests PASS (existing tests still pass because `style`/`elements` default to `""`).

- [ ] **Step 5: Commit**

```bash
git add backend/services/research.py tests/test_research.py
git commit -m "feat: add style and elements params to run_research"
```

---

## Task 3: Thread style/elements through API layer

**Files:**
- Modify: `backend/models.py`
- Modify: `backend/services/run_manager.py`
- Modify: `backend/main.py`
- Modify: `tests/test_run_manager.py`

- [ ] **Step 1: Write failing tests for RunRequest model**

In `tests/test_run_manager.py`, find `class TestRunRequestModel` (line 206) and add three new test methods inside it:

```python
    def test_style_field_defaults_to_empty(self):
        req = RunRequest(topic="Nature", niche="landscapes")
        assert req.style == ""

    def test_elements_field_defaults_to_empty(self):
        req = RunRequest(topic="Nature", niche="landscapes")
        assert req.elements == ""

    def test_with_style_and_elements(self):
        req = RunRequest(topic="Nature", niche="landscapes", style="cinematic", elements="red umbrella")
        assert req.style == "cinematic"
        assert req.elements == "red umbrella"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_run_manager.py::TestRunRequestModel -v
```

Expected: `test_style_field_defaults_to_empty`, `test_elements_field_defaults_to_empty`, and `test_with_style_and_elements` FAIL — `RunRequest` doesn't have those fields yet.

- [ ] **Step 3: Update RunRequest model**

Replace the entire `RunRequest` class in `backend/models.py`:

```python
class RunRequest(BaseModel):
    topic: str
    niche: str
    notes: str = ""
    style: str = ""
    elements: str = ""
```

- [ ] **Step 4: Run model tests to verify they pass**

```bash
pytest tests/test_run_manager.py::TestRunRequestModel -v
```

Expected: All 5 tests in `TestRunRequestModel` PASS.

- [ ] **Step 5: Update run_manager.py — thread style/elements through start_run and _execute_pipeline**

In `backend/services/run_manager.py`, update `_execute_pipeline` signature (line 154):

```python
async def _execute_pipeline(
    record: "RunRecord",
    topic: str,
    niche: str,
    notes: str,
    settings: Settings,
    style: str = "",
    elements: str = "",
) -> None:
```

Update the `run_research` call inside `_execute_pipeline` (line 191):

```python
                state = await run_research(topic, niche, output_dir, notes, on_line=_on_research_line, style=style, elements=elements)
```

Update `start_run` signature (line 266):

```python
async def start_run(topic: str, niche: str, notes: str, settings: Settings, style: str = "", elements: str = "") -> "RunRecord":
```

Update the `asyncio.create_task` call inside `start_run` (line 281):

```python
    record.task = asyncio.create_task(
        _execute_pipeline(record, topic, niche, notes, settings, style=style, elements=elements)
    )
```

- [ ] **Step 6: Update main.py — pass req.style and req.elements to start_run**

In `backend/main.py`, update the `create_run` endpoint (line 81):

```python
    record = await start_run(req.topic, req.niche, req.notes, settings, style=req.style, elements=req.elements)
```

- [ ] **Step 7: Run all backend tests**

```bash
pytest tests/ -v --ignore=tests/test_flow_chat.py --ignore=tests/test_chrome.py
```

Expected: All tests PASS. (Excluding tests that require a live browser.)

- [ ] **Step 8: Commit**

```bash
git add backend/models.py backend/services/run_manager.py backend/main.py tests/test_run_manager.py
git commit -m "feat: thread style and elements through API layer and run manager"
```

---

## Task 4: Add style and elements inputs to the frontend

**Files:**
- Modify: `frontend/src/hooks/useDashboard.ts`
- Modify: `frontend/src/components/RunForm.tsx`

- [ ] **Step 1: Update useDashboard.ts**

Replace line 24 (`formDataRef` type) in `frontend/src/hooks/useDashboard.ts`:

```ts
  const formDataRef = useRef<{ topic: string; niche: string; notes: string; style: string; elements: string } | null>(null)
```

Replace the `startRun` function signature and body (lines 116–149):

```ts
  const startRun = useCallback(async (topic: string, niche: string, notes: string, style: string, elements: string) => {
    formDataRef.current = { topic, niche, notes, style, elements }
    setLogLines([])
    setPrompts([])
    setOutputFiles([])
    setErrorMsg(null)

    try {
      const res = await fetch('/api/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic, niche, notes, style, elements }),
      })

      if (res.status === 409) {
        const data = await res.json()
        setErrorMsg(data.detail || 'A run is already in progress')
        return
      }

      if (!res.ok) {
        setErrorMsg(`Failed to start run: ${res.status}`)
        return
      }

      const data = await res.json()
      const id: string = data.run_id
      setRunId(id)
      setPhase('running')
      connectSSE(id)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to start run')
    }
  }, [connectSSE])
```

Replace the `regeneratePrompts` destructure (lines 178–180):

```ts
    setTimeout(() => {
      if (formDataRef.current) {
        const { topic, niche, notes, style, elements } = formDataRef.current
        startRun(topic, niche, notes, style, elements)
      }
    }, 100)
```

- [ ] **Step 2: Update RunForm.tsx**

Replace the entire contents of `frontend/src/components/RunForm.tsx`:

```tsx
'use client'
import { useState } from 'react'
import type { Phase } from '@/hooks/useDashboard'

type Props = {
  phase: Phase
  onSubmit: (topic: string, niche: string, notes: string, style: string, elements: string) => void
}

export default function RunForm({ phase, onSubmit }: Props) {
  const [topic, setTopic] = useState('')
  const [niche, setNiche] = useState('')
  const [notes, setNotes] = useState('')
  const [style, setStyle] = useState('')
  const [elements, setElements] = useState('')

  const isDisabled = phase !== 'idle' && phase !== 'complete' && phase !== 'error' && phase !== 'cancelled'

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!isDisabled) {
      onSubmit(topic, niche, notes, style, elements)
    }
  }

  const inputClass =
    'w-full bg-terminal-input border border-terminal-border text-terminal-text rounded px-3 py-2 font-mono focus:outline-none focus:border-terminal-green'

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="topic">
          Topic
        </label>
        <input
          id="topic"
          type="text"
          value={topic}
          onChange={e => setTopic(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. Mountain landscapes at sunset"
          className={inputClass}
          required
        />
      </div>

      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="niche">
          Niche
        </label>
        <input
          id="niche"
          type="text"
          value={niche}
          onChange={e => setNiche(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. Adobe Stock, travel photography"
          className={inputClass}
          required
        />
      </div>

      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="style">
          Photography Style
        </label>
        <input
          id="style"
          type="text"
          value={style}
          onChange={e => setStyle(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. editorial lifestyle, shallow depth of field, rule of thirds"
          className={inputClass}
        />
      </div>

      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="elements">
          Required Elements
        </label>
        <input
          id="elements"
          type="text"
          value={elements}
          onChange={e => setElements(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. bamboo, terracotta pots, airy feel (optional)"
          className={inputClass}
        />
      </div>

      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="notes">
          Special Requests
        </label>
        <textarea
          id="notes"
          value={notes}
          onChange={e => setNotes(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. Focus on golden hour lighting, no people"
          rows={3}
          className={inputClass}
        />
      </div>

      <button
        type="submit"
        disabled={isDisabled}
        className="bg-terminal-green text-black font-bold px-6 py-2 rounded disabled:opacity-40 disabled:cursor-not-allowed hover:brightness-110 transition"
      >
        {isDisabled ? 'Running...' : 'Start Run'}
      </button>
    </form>
  )
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/hooks/useDashboard.ts frontend/src/components/RunForm.tsx
git commit -m "feat: add style and elements inputs to dashboard form"
```

---

## Task 5: Full verification

**Files:** None (verification only)

- [ ] **Step 1: Run the full backend test suite**

```bash
pytest tests/ -v --ignore=tests/test_flow_chat.py --ignore=tests/test_chrome.py
```

Expected output: All tests PASS. Count should be at least as high as before this plan was started (plus the new tests added in Tasks 1–3).

- [ ] **Step 2: Check TypeScript types compile**

```bash
cd frontend && npx tsc --noEmit
```

Expected: No type errors.

- [ ] **Step 3: Start the dev server and manually verify the form**

```bash
cd frontend && npm run dev
```

Open `http://localhost:3000` in a browser. Verify:
- "Photography Style" input field appears between Niche and Special Requests
- "Required Elements" input field appears below Photography Style
- Both fields are disabled while a run is active (test by submitting a run)
- Both fields are cleared correctly on reset

- [ ] **Step 4: Final commit if any corrections were needed**

If any TypeScript or runtime fixes were needed in Step 2/3:

```bash
git add -p
git commit -m "fix: correct TypeScript types after style/elements frontend integration"
```
