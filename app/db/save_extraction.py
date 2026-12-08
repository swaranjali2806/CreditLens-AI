import argparse
from datetime import date
from pathlib import Path

from app.db.models import ApplicationData, ApplicationDataScanned
from app.db.session import SessionLocal, init_db
from app.extraction.fields import extract_fields

DOCS = {
    "salary_slip.pdf": "salary_slip",
    "bank_statement.pdf": "bank_statement",
    "id_proof.pdf": "id_proof",
    "address_proof.pdf": "address_proof",
}
PREFIX = {"salary_slip": "slip_", "bank_statement": "bank_",
          "id_proof": "id_", "address_proof": "addr_"}
DATE_COLS = {"bank_period_start", "bank_period_end", "id_dob", "addr_issued_on"}


def column_for(dkey, field):
    if dkey == "bank_statement" and field == "bank_name":
        return "bank_name"
    return PREFIX[dkey] + field


def read_text(pdf, scanned):
    if scanned:
        from app.extraction.ocr import ocr_pdf
        return ocr_pdf(pdf)
    from app.extraction.pdf_text import extract_pdf_text
    return extract_pdf_text(pdf)[0]


def build_row(app_dir, scanned):
    row = {"app_id": app_dir.name}
    for fname, dkey in DOCS.items():
        pdf = app_dir / fname
        if not pdf.exists():
            continue
        fields = extract_fields(read_text(pdf, scanned), dkey)
        for k, v in fields.items():
            col = column_for(dkey, k)
            if v is not None and col in DATE_COLS:
                v = date.fromisoformat(v)
            row[col] = v
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["clean", "scanned"], default="clean")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    scanned = a.mode == "scanned"
    Model = ApplicationDataScanned if scanned else ApplicationData
    root = Path("data/synthetic_scanned" if scanned else "data/synthetic")
    apps = sorted(p for p in root.glob("app_*") if p.is_dir())
    if a.limit:
        apps = apps[: a.limit]
    init_db()
    with SessionLocal() as s:
        for d in apps:
            s.merge(Model(**build_row(d, scanned)))
            print("saved", d.name, a.mode)
        s.commit()
    print("done:", len(apps), "rows in", Model.__tablename__)


if __name__ == "__main__":
    main()
