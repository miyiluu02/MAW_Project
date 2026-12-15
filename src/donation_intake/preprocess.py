"""Step 1 – local preprocessing: PDF/image -> page images -> redaction -> files for the model."""
from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .redact import RedactionReport, redact_page

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}


@dataclass
class PreparedDoc:
    doc_id: str
    source_path: Path
    sha256: str
    work_dir: Path
    image_files: list[str] = field(default_factory=list)   # names inside work_dir, sent to the model
    full_page_files: list[str] = field(default_factory=list)
    redaction: list[RedactionReport] = field(default_factory=list)

    @property
    def redaction_ok(self) -> bool:
        return all(r.check_passed for r in self.redaction)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_pages(path: Path, dpi: int = 200) -> list[np.ndarray]:
    """Render a PDF (every page) or load an image file as BGR arrays."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        import pymupdf
        pages = []
        with pymupdf.open(path) as doc:
            for page in doc:
                pix = page.get_pixmap(dpi=dpi)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
                code = cv2.COLOR_RGBA2BGR if pix.n == 4 else cv2.COLOR_RGB2BGR
                pages.append(cv2.cvtColor(arr, code))
        return pages
    if suffix in IMAGE_SUFFIXES:
        img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Could not read image {path}")
        return [img]
    raise ValueError(f"Unsupported file type: {path.suffix}")


def tiles(img: np.ndarray, overlap: float = 0.12) -> list[tuple[str, np.ndarray]]:
    """Overlapping top / bottom halves, so small handwriting keeps more pixels."""
    h = img.shape[0]
    cut = h // 2
    ov = int(h * overlap)
    return [("top", img[: cut + ov]), ("bottom", img[cut - ov:])]


def _write_png(path: Path, img: np.ndarray) -> None:
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise RuntimeError(f"PNG encode failed for {path}")
    buf.tofile(str(path))


def prepare(path: Path, work_root: Path, rules: dict[str, Any], dpi: int = 200,
            use_tiles: bool = True) -> PreparedDoc:
    sha = file_sha256(path)
    doc_id = f"{datetime.now():%Y%m%d}-{sha[:8]}"
    work_dir = work_root / doc_id
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True)
    doc = PreparedDoc(doc_id=doc_id, source_path=path, sha256=sha, work_dir=work_dir)

    for i, page in enumerate(load_pages(path, dpi=dpi), start=1):
        redacted, report = redact_page(page, rules)
        doc.redaction.append(report)
        full = f"page{i}_full.png"
        _write_png(work_dir / full, redacted)
        doc.image_files.append(full)
        doc.full_page_files.append(full)
        if use_tiles:
            for name, tile in tiles(redacted):
                fn = f"page{i}_{name}.png"
                _write_png(work_dir / fn, tile)
                doc.image_files.append(fn)
    return doc
