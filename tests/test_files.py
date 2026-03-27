"""
tests/test_files.py
Unit tests for PNG-to-JPG conversion and file organization in backend/services/files.py.
"""
import pytest
from pathlib import Path
from PIL import Image
from backend.services.files import convert_png_to_jpg, process_downloaded_image
from backend.state import PromptRecord


def _make_rgba_png(path: Path) -> Path:
    """Helper: create a real 10x10 RGBA PNG at path."""
    img = Image.new("RGBA", (10, 10), (255, 0, 0, 128))
    img.save(str(path), "PNG")
    return path


def _make_prompt_record(title: str = "Sunset Over Mountains: A View") -> PromptRecord:
    return PromptRecord(
        index=1,
        prompt="test prompt",
        title=title,
        keywords=["kw"] * 50,
        category="Nature",
    )


# ---------------------------------------------------------------------------
# convert_png_to_jpg tests
# ---------------------------------------------------------------------------

def test_convert_png_to_jpg_creates_valid_jpeg(tmp_path: Path) -> None:
    """Output file is a valid JPEG."""
    png = _make_rgba_png(tmp_path / "source.png")
    jpg = tmp_path / "output.jpg"

    convert_png_to_jpg(png, jpg)

    assert jpg.exists(), "Output JPG should exist"
    with Image.open(str(jpg)) as img:
        assert img.format == "JPEG", f"Expected JPEG format, got {img.format}"


def test_convert_png_to_jpg_deletes_original(tmp_path: Path) -> None:
    """Original PNG is removed after conversion."""
    png = _make_rgba_png(tmp_path / "source.png")
    jpg = tmp_path / "output.jpg"

    convert_png_to_jpg(png, jpg)

    assert not png.exists(), "Original PNG should be deleted after conversion"


def test_convert_png_to_jpg_rgb_mode(tmp_path: Path) -> None:
    """Output JPEG is RGB (not RGBA)."""
    png = _make_rgba_png(tmp_path / "source.png")
    jpg = tmp_path / "output.jpg"

    convert_png_to_jpg(png, jpg)

    with Image.open(str(jpg)) as img:
        assert img.mode == "RGB", f"Expected RGB mode, got {img.mode}"


# ---------------------------------------------------------------------------
# process_downloaded_image tests
# ---------------------------------------------------------------------------

def test_process_downloaded_image_renames_correctly(tmp_path: Path) -> None:
    """Output filename uses sanitize_filename(title) + .jpg (colon stripped)."""
    png = _make_rgba_png(tmp_path / "raw.png")
    record = _make_prompt_record(title="Sunset Over Mountains: A View")
    output_dir = tmp_path / "output"

    result = process_downloaded_image(png, record, output_dir)

    assert result.name == "Sunset Over Mountains A View.jpg"


def test_process_downloaded_image_returns_jpg_path(tmp_path: Path) -> None:
    """process_downloaded_image returns the Path to the final JPG file."""
    png = _make_rgba_png(tmp_path / "raw.png")
    record = _make_prompt_record(title="Simple Title")
    output_dir = tmp_path / "output"

    result = process_downloaded_image(png, record, output_dir)

    assert isinstance(result, Path)
    assert result.suffix == ".jpg"
    assert result.exists()


def test_process_downloaded_image_in_output_dir(tmp_path: Path) -> None:
    """Final JPG is inside the provided output_dir."""
    png = _make_rgba_png(tmp_path / "raw.png")
    record = _make_prompt_record(title="My Image Title")
    output_dir = tmp_path / "subdir" / "output"

    result = process_downloaded_image(png, record, output_dir)

    assert result.parent == output_dir, f"Expected parent {output_dir}, got {result.parent}"
    assert output_dir.exists(), "output_dir should be created automatically"
