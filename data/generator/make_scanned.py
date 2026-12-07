import argparse
import zlib
import random
from pathlib import Path

import cv2
import numpy as np
import pymupdf

SRC = Path("data/synthetic")
DST = Path("data/synthetic_scanned")


def degrade(img, rng):
    h, w = img.shape[:2]

    # small rotation (skew), like a hand-held scan
    angle = rng.uniform(-2.5, 2.5)
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    img = cv2.warpAffine(img, m, (w, h), borderValue=(255, 255, 255))

    # blur
    k = rng.choice([3, 5])
    img = cv2.GaussianBlur(img, (k, k), 0)

    # gaussian noise
    noise = np.random.default_rng(rng.randint(0, 10**6)).normal(0, 12, img.shape)
    img = np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)

    # uneven lighting (darker towards one side)
    grad = np.linspace(rng.uniform(0.85, 1.0), 1.0, w, dtype=np.float32)
    img = np.clip(img.astype(np.float32) * grad[None, :, None], 0, 255).astype(np.uint8)

    # lower quality via JPEG round trip
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(40, 70)])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def degrade_pdf(src, dst, seed):
    rng = random.Random(seed)
    doc = pymupdf.open(str(src))
    out = pymupdf.open()
    for page in doc:
        pix = page.get_pixmap(dpi=150)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
        if pix.n == 4:
            arr = arr[:, :, :3]
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        bad = degrade(bgr, rng)
        ok, png = cv2.imencode(".jpg", bad, [cv2.IMWRITE_JPEG_QUALITY, 80])
        new = out.new_page(width=page.rect.width, height=page.rect.height)
        new.insert_image(new.rect, stream=png.tobytes())
    out.save(str(dst))
    out.close()
    doc.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="e.g. app_001 (default: all)")
    a = ap.parse_args()
    apps = [SRC / a.only] if a.only else sorted(p for p in SRC.glob("app_*") if p.is_dir())
    n = 0
    for app in apps:
        out = DST / app.name
        out.mkdir(parents=True, exist_ok=True)
        for pdf in sorted(app.glob("*.pdf")):
            degrade_pdf(pdf, out / pdf.name, seed=zlib.crc32((app.name + pdf.name).encode()) % 10**6)
            n += 1
        gt = app / "ground_truth.json"
        if gt.exists():
            (out / "ground_truth.json").write_text(gt.read_text())
    print(f"Made {n} scanned-look PDFs in {DST}")


if __name__ == "__main__":
    main()
