"""Make lower-quality variants of seed letters (blur, rotation, low resolution, JPEG, noise,
faint ink, phone-photo perspective). Variants keep the seed's label because the content is unchanged.

    python evals/degrade.py samples/Donation-scan.pdf samples/Donation-scan-2.pdf
    python evals/degrade.py evals/data/seeds/ --n 3

Output: evals/data/variants/<seed>__v1.png, __v2.png, ... (reproducible: fixed random seed per file).
Partial covering ("occlusion") is NOT done here: it can hide a field and change the correct answer,
so occluded variants are made by hand and labelled separately.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import pymupdf
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from donation_intake.preprocess import IMAGE_SUFFIXES, load_pages  # noqa: E402

OUT = ROOT / "evals" / "data" / "variants"


def blur(img, rng):
    k = int(rng.choice([3, 5]))
    return cv2.GaussianBlur(img, (k, k), 0), f"blur k={k}"


def rotate(img, rng):
    angle = float(rng.uniform(-5, 5))
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(img, m, (w, h), borderValue=(255, 255, 255)), f"rotate {angle:+.1f}°"


def low_res(img, rng):
    f = float(rng.uniform(0.6, 0.75))          # 200 dpi -> ~120-150 dpi
    small = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    return small, f"downscale x{f:.2f}"


def jpeg(img, rng):
    q = int(rng.integers(25, 50))
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR), f"jpeg q={q}"


def noise(img, rng):
    sigma = float(rng.uniform(6, 14))
    n = rng.normal(0, sigma, img.shape)
    return np.clip(img.astype(np.float32) + n, 0, 255).astype(np.uint8), f"noise σ={sigma:.0f}"


def faint(img, rng):
    alpha = float(rng.uniform(0.55, 0.75))
    beta = 255 * (1 - alpha)
    return cv2.convertScaleAbs(img, alpha=alpha, beta=beta), f"faint ink α={alpha:.2f}"


def perspective(img, rng):
    h, w = img.shape[:2]
    j = float(rng.uniform(0.015, 0.035))
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    d = lambda: rng.uniform(0, j)  # noqa: E731
    dst = np.float32([[w * d(), h * d()], [w * (1 - d()), h * d()],
                      [w * (1 - d()), h * (1 - d())], [w * d(), h * (1 - d())]])
    m = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(img, m, (w, h), borderValue=(255, 255, 255)), f"perspective {j:.3f}"


OPS = [blur, rotate, low_res, jpeg, noise, faint, perspective]


def make_variants(path: Path, n: int = 3) -> list[dict]:
    seed_name = path.stem
    pages = load_pages(path, dpi=200)
    rng_seed = int(hashlib.sha256(seed_name.encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(rng_seed)
    OUT.mkdir(parents=True, exist_ok=True)
    made = []
    for i in range(1, n + 1):
        ops = rng.choice(len(OPS), size=int(rng.integers(2, 4)), replace=False)
        state = rng.bit_generator.state
        imgs = []
        for page in pages:                         # same damage, same settings, on every page
            rng.bit_generator.state = state
            img, steps = page.copy(), []
            for k in sorted(ops, key=lambda k: OPS[k] is jpeg):   # JPEG last, if chosen
                img, desc = OPS[k](img, rng)
                steps.append(desc)
            imgs.append(img)
        if len(imgs) == 1:                         # one page -> PNG, several pages -> PDF
            out = OUT / f"{seed_name}__v{i}.png"
            ok, buf = cv2.imencode(".png", imgs[0])
            buf.tofile(str(out))
        else:
            out = OUT / f"{seed_name}__v{i}.pdf"
            doc = pymupdf.open()
            for img in imgs:
                h, w = img.shape[:2]
                pg = doc.new_page(width=w * 72 / 200, height=h * 72 / 200)
                pg.insert_image(pg.rect, stream=cv2.imencode(".png", img)[1].tobytes())
            doc.save(str(out), deflate=True)
            doc.close()
        made.append({"file": out.name, "seed": seed_name, "pages": len(imgs), "ops": steps})
    return made


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--n", type=int, default=3)
    args = ap.parse_args()
    files = []
    for p in map(Path, args.inputs):
        files += sorted(f for f in p.iterdir() if f.suffix.lower() in IMAGE_SUFFIXES | {".pdf"}) if p.is_dir() else [p]
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    for f in files:
        for v in make_variants(f, args.n):
            manifest[v["file"]] = v
            print(f"{v['file']}: {', '.join(v['ops'])}")
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
