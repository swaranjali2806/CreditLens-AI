import argparse
import hashlib
from pathlib import Path

from sqlalchemy import select

from app.db.models import Applicant, Application, Document, ExtractedField
from app.db.session import SessionLocal, init_db
from app.extraction.fields import extract_fields

DOCS = {
    "salary_slip.pdf": ("salary_slip", "SALARY_SLIP"),
    "bank_statement.pdf": ("bank_statement", "BANK_STATEMENT"),
    "id_proof.pdf": ("id_proof", "ID_PROOF"),
    "address_proof.pdf": ("address_proof", "ADDRESS_PROOF"),
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_text(pdf, scanned):
    if scanned:
        from app.extraction.ocr import ocr_pdf
        return ocr_pdf(pdf)
    from app.extraction.pdf_text import extract_pdf_text
    return extract_pdf_text(pdf)[0]


def save_app(session, app_dir, scanned):
    ref = f"{app_dir.name}:{'scanned' if scanned else 'clean'}"
    if session.scalar(select(Application).where(Application.external_ref == ref)):
        print("skip (already saved):", ref)
        return 0
    extracted = {}
    for fname, (dkey, _) in DOCS.items():
        pdf = app_dir / fname
        if pdf.exists():
            extracted[dkey] = (pdf, extract_fields(read_text(pdf, scanned), dkey))

    slip = extracted.get("salary_slip", (None, {}))[1]
    idp = extracted.get("id_proof", (None, {}))[1]
    name = slip.get("employee_name") or idp.get("name") or "UNKNOWN"
    applicant = Applicant(full_name=name)
    dob = idp.get("dob")
    if dob:
        from datetime import date
        applicant.dob = date.fromisoformat(dob)
    application = Application(external_ref=ref, applicant=applicant, status="COMPLETED")
    session.add(application)

    rows = 0
    for fname, (dkey, dtype) in DOCS.items():
        if dkey not in extracted:
            continue
        pdf, fields = extracted[dkey]
        doc = Document(application=application, doc_type=dtype, file_path=str(pdf),
                       file_hash=sha256(pdf), is_scanned=scanned)
        session.add(doc)
        for k, v in fields.items():
            if v is None:
                continue
            session.add(ExtractedField(document=doc, field_name=k, field_value=str(v),
                                       source="OCR" if scanned else "TEXT"))
            rows += 1
    session.commit()
    print(f"saved {ref}: {rows} fields")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["clean", "scanned"], default="clean")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    scanned = a.mode == "scanned"
    root = Path("data/synthetic_scanned" if scanned else "data/synthetic")
    apps = sorted(p for p in root.glob("app_*") if p.is_dir())
    if a.limit:
        apps = apps[: a.limit]
    init_db()
    with SessionLocal() as s:
        total = sum(save_app(s, d, scanned) for d in apps)
    print("total field rows inserted:", total)


if __name__ == "__main__":
    main()
