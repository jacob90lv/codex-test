from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Protocol

from .classifier import classify
from .entities import extract_entities
from .models import IngestedRecord
from .ocr import extract_text

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}


class Store(Protocol):
    def write(self, item: IngestedRecord) -> None: ...


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_images(folder: Path) -> list[Path]:
    return sorted(path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)


def process_image(path: Path, *, sidecar_text_dir: Path | None = None) -> IngestedRecord:
    sha = sha256_file(path)
    item = IngestedRecord.empty_for_path(path, sha)
    item.extracted_text = _load_text(path, sidecar_text_dir)
    item.entities = extract_entities(item.extracted_text)
    node, confidence, signals = classify(item.extracted_text)
    item.workflow_node = node
    item.workflow_confidence = confidence
    item.workflow_signals = signals
    return item


def ingest_folder(folder: Path, store: Store, *, sidecar_text_dir: Path | None = None) -> list[IngestedRecord]:
    results = []
    for image_path in discover_images(folder):
        result = process_image(image_path, sidecar_text_dir=sidecar_text_dir)
        store.write(result)
        results.append(result)
    return results


def watch_folder(folder: Path, store: Store, *, sidecar_text_dir: Path | None = None, interval: float = 5.0) -> None:
    """Poll a local evidence folder and ingest newly changed source images."""
    seen: dict[Path, tuple[int, int]] = {}
    while True:
        for image_path in discover_images(folder):
            stat = image_path.stat()
            signature = (stat.st_mtime_ns, stat.st_size)
            if seen.get(image_path) == signature:
                continue
            result = process_image(image_path, sidecar_text_dir=sidecar_text_dir)
            store.write(result)
            seen[image_path] = signature
        time.sleep(interval)


def _load_text(image_path: Path, sidecar_text_dir: Path | None) -> str:
    if sidecar_text_dir is not None:
        sidecar = sidecar_text_dir / f"{image_path.stem}.txt"
        if sidecar.exists():
            return sidecar.read_text(encoding="utf-8").strip()
    return extract_text(image_path)
