from pathlib import Path

import pymupdf as fitz


def extract_pdf_text(path):
    """Return (text, is_scanned). is_scanned=True when the PDF has almost no text."""
    doc = fitz.open(str(path))
    text = "\n".join(page.get_text() for page in doc)
    doc.close()
    is_scanned = len(text.strip()) < 50
    return text, is_scanned


if __name__ == "__main__":
    import sys

    folder = Path(sys.argv[1])
    for pdf in sorted(folder.glob("*.pdf")):
        text, scanned = extract_pdf_text(pdf)
        print("=" * 60)
        print(pdf.name, "| scanned:", scanned)
        print("=" * 60)
        print(text)
