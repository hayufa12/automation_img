"""
backend/services/files.py
File processing utilities — PNG-to-JPG conversion, renaming, output organization.
"""
import logging
from pathlib import Path

from PIL import Image

from backend.state import PromptRecord, sanitize_filename

logger = logging.getLogger(__name__)


def convert_png_to_jpg(png_path: Path, jpg_path: Path) -> None:
    """Convert a PNG file to JPEG, delete the original PNG.

    Args:
        png_path: Path to the source PNG file.
        jpg_path: Destination path for the output JPEG file.
    """
    with Image.open(png_path) as img:
        rgb = img.convert("RGB")
        rgb.save(str(jpg_path), format="JPEG", quality=95, subsampling=0)
    png_path.unlink()
    logger.info("Converted %s -> %s", png_path.name, jpg_path.name)


def process_downloaded_image(
    png_path: Path,
    record: PromptRecord,
    output_dir: Path,
) -> Path:
    """Rename and convert a downloaded PNG to a properly named JPG.

    Computes the output filename from the record title using sanitize_filename,
    ensures the output directory exists, and delegates to convert_png_to_jpg.

    Args:
        png_path: Path to the raw downloaded PNG.
        record: PromptRecord whose title provides the output filename stem.
        output_dir: Directory where the final JPG should be written.

    Returns:
        Path to the converted JPG file.
    """
    filename = sanitize_filename(record.title) + ".jpg"
    jpg_path = output_dir / filename
    output_dir.mkdir(parents=True, exist_ok=True)
    convert_png_to_jpg(png_path, jpg_path)
    return jpg_path
