import sys
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def ocr_pdf(path):
    doc = pymupdf.open(str(path))
    parts = []
    for page in doc:
        pix = page.get_pixmap(dpi=200)
        img = Image.frombytes("RGB", (pix.w, pix.h), pix.samples)
        parts.append(pytesseract.image_to_string(img))
    doc.close()
    return "\n".join(parts)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    for pdf in sorted(folder.glob("*.pdf")):
        print("=" * 60)
        print(pdf.name, "| OCR")
        print("=" * 60)
        print(ocr_pdf(pdf))
