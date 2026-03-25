import csv
import pytest
from pathlib import Path
from backend.state import (
    PromptRecord,
    PipelineState,
    write_state,
    read_state,
    write_csv,
    sanitize_filename,
)


def sample_state(output_dir: str = "/tmp/test") -> PipelineState:
    """Build a PipelineState with 10 PromptRecords for testing."""
    prompts = [
        PromptRecord(
            index=i,
            prompt=f"A 16:9 landscape photo of scene {i} with Canon EOS R5, 24-70mm lens, golden hour lighting",
            title=f"Professional Scene {i} Stock Photo",
            keywords=[f"keyword{j}" for j in range(50)],
            category="Nature",
            completed=False,
        )
        for i in range(1, 11)
    ]
    return PipelineState(
        topic="test topic",
        niche="test niche",
        output_dir=output_dir,
        prompts=prompts,
    )


def test_state_roundtrip(tmp_path):
    """write_state then read_state returns PipelineState with all 10 records, each field preserved exactly."""
    state = sample_state(str(tmp_path))
    write_state(state, tmp_path)
    loaded = read_state(tmp_path)

    assert loaded is not None
    assert loaded.topic == "test topic"
    assert loaded.niche == "test niche"
    assert loaded.output_dir == str(tmp_path)
    assert len(loaded.prompts) == 10

    for i, record in enumerate(loaded.prompts, start=1):
        assert record.index == i
        assert record.prompt == f"A 16:9 landscape photo of scene {i} with Canon EOS R5, 24-70mm lens, golden hour lighting"
        assert record.title == f"Professional Scene {i} Stock Photo"
        assert record.keywords == [f"keyword{j}" for j in range(50)]
        assert record.category == "Nature"
        assert record.completed is False


def test_read_state_missing(tmp_path):
    """read_state on nonexistent directory returns None."""
    nonexistent = tmp_path / "does_not_exist"
    result = read_state(nonexistent)
    assert result is None


def test_read_state_corrupted(tmp_path):
    """read_state where state.json contains invalid JSON returns None."""
    state_file = tmp_path / "state.json"
    state_file.write_text("{{invalid json", encoding="utf-8")
    result = read_state(tmp_path)
    assert result is None


def test_write_state_creates_dir(tmp_path):
    """write_state with nonexistent output_dir creates the directory."""
    new_dir = tmp_path / "new_subdir" / "deep"
    state = sample_state(str(new_dir))
    write_state(state, new_dir)
    assert new_dir.exists()
    assert (new_dir / "state.json").exists()


def test_write_csv_headers(tmp_path):
    """write_csv produces file whose first line is 'Filename,Title,Keywords,Category,Releases'."""
    state = sample_state(str(tmp_path))
    csv_path = write_csv(state, tmp_path)
    lines = csv_path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "Filename,Title,Keywords,Category,Releases,Prompt"


def test_write_csv_row_count(tmp_path):
    """write_csv with 10 prompts produces file with 11 lines (1 header + 10 data)."""
    state = sample_state(str(tmp_path))
    csv_path = write_csv(state, tmp_path)
    lines = csv_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 11


def test_csv_keyword_count(tmp_path):
    """Each Keywords cell in the CSV contains exactly 50 comma-separated terms."""
    state = sample_state(str(tmp_path))
    csv_path = write_csv(state, tmp_path)
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            keywords = [k.strip() for k in row["Keywords"].split(",")]
            assert len(keywords) == 50


def test_csv_filename_has_jpg(tmp_path):
    """Each Filename cell ends with '.jpg'."""
    state = sample_state(str(tmp_path))
    csv_path = write_csv(state, tmp_path)
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            assert row["Filename"].endswith(".jpg")


def test_sanitize_filename_removes_invalid():
    """sanitize_filename strips all 8 Windows-invalid characters."""
    result = sanitize_filename('test\\/:*?"<>|file')
    assert result == "testfile"


def test_sanitize_filename_preserves_valid():
    """sanitize_filename preserves valid filename characters."""
    result = sanitize_filename("Beautiful Sunset Beach")
    assert result == "Beautiful Sunset Beach"
