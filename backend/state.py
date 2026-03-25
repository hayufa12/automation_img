import csv
import json
from pathlib import Path

from pydantic import BaseModel


class PromptRecord(BaseModel):
    index: int          # 1-10
    prompt: str         # full image prompt text
    title: str          # Adobe Stock title (becomes filename stem)
    keywords: list[str] # exactly 50 keywords
    category: str       # Adobe Stock category
    completed: bool = False  # set True after image downloaded in Phase 3


class PipelineState(BaseModel):
    topic: str
    niche: str
    output_dir: str
    prompts: list[PromptRecord]


def write_state(state: PipelineState, output_dir: Path) -> Path:
    """Persist pipeline state to state.json in output_dir. Creates directory if needed."""
    path = output_dir / "state.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
    return path


def read_state(output_dir: Path) -> "PipelineState | None":
    """Read pipeline state from state.json. Returns None if missing or corrupted."""
    path = output_dir / "state.json"
    if not path.exists():
        return None
    try:
        return PipelineState.model_validate_json(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def sanitize_filename(name: str) -> str:
    """Remove Windows-invalid characters from a filename string."""
    invalid = r'\/:*?"<>|'
    result = "".join(ch for ch in name if ch not in invalid)
    return result.strip()


ADOBE_STOCK_FIELDNAMES = ["Filename", "Title", "Keywords", "Category", "Releases", "Prompt"]


def write_csv(state: PipelineState, output_dir: Path) -> Path:
    """Write Adobe Stock metadata CSV for all prompts in state."""
    path = output_dir / "metadata.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=ADOBE_STOCK_FIELDNAMES)
        writer.writeheader()
        for record in state.prompts:
            writer.writerow({
                "Filename": f"{sanitize_filename(record.title)}.jpg",
                "Title": record.title,
                "Keywords": ", ".join(record.keywords),
                "Category": record.category,
                "Releases": "",
                "Prompt": record.prompt,
            })
    return path
