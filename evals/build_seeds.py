"""Build evals/data/seeds/<seed>.pdf from the phone photos of the hand-made test letters.

    python evals/build_seeds.py            # photos in sampletests/, page order in evals/data/seeds/sources.json

Each photo becomes one page (300 dpi at 8.5 x 11.33 in, the photo's 3:4 shape). It is cleaned up the way a
scanner would: grayscale, even lighting, light grey background pushed to white. Without this, the instruction
sheet printed on the back of the page (which contains the answers) shows through in the photo.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PHOTOS = ROOT / "sampletests"
SEEDS = ROOT / "evals" / "data" / "seeds"


def scanlike(img: np.ndarray, lo: int = 90, hi: int = 215) -> np.ndarray:
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    background = cv2.GaussianBlur(cv2.dilate(g, np.ones((25, 25), np.uint8)), (0, 0), 25)
    flat = np.clip(g / np.maximum(background, 1) * 255, 0, 255)      # paper -> ~255 everywhere
    return np.clip((flat - lo) / (hi - lo) * 255, 0, 255).astype(np.uint8)   # faint show-through -> white


def main() -> None:
    sources = json.loads((SEEDS / "sources.json").read_text(encoding="utf-8"))["sources"]
    for seed, files in sources.items():
        doc = pymupdf.open()
        for name in files:
            img = cv2.imread(str(PHOTOS / name))                      # applies the photo's EXIF rotation
            img = cv2.resize(img, (2550, 3400), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", scanlike(img), [cv2.IMWRITE_JPEG_QUALITY, 85])
            page = doc.new_page(width=612, height=816)
            page.insert_image(page.rect, stream=buf.tobytes())
        out = SEEDS / f"{seed}.pdf"
        doc.save(str(out), deflate=True)
        doc.close()
        print(f"{out.name}: {len(files)} page(s) from {', '.join(files)}")


if __name__ == "__main__":
    main()
