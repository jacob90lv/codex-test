from __future__ import annotations

import shutil
from pathlib import Path


class OcrUnavailableError(RuntimeError):
    """Raised when OCR dependencies are not available on the workstation."""


def extract_text(image_path: Path) -> str:
    """Extract text from a source image using local Tesseract OCR."""
    if shutil.which("tesseract") is None:
        raise OcrUnavailableError(
            "The tesseract executable is not installed or is not on PATH. "
            "Install Tesseract OCR, or use --sidecar-text-dir for test/demo ingestion."
        )

    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise OcrUnavailableError(
            "The pytesseract and pillow Python packages are required. Run `pip install -e .`."
        ) from exc

    with Image.open(image_path) as image:
        return pytesseract.image_to_string(image).strip()
