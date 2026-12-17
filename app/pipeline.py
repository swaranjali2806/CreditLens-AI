import sys
from datetime import date
from pathlib import Path

from app.checks.flags import check_application
from app.extraction.fields import extract_fields
from app.extraction.pdf_text import extract_pdf_text
from app.rules.decision import decide
from app.rules.engine import run_rules

DOCS = {
    "salary_slip.pdf": "salary_slip",
    "bank_statement.pdf": "bank_statement",
    "id_proof.pdf": "id_proof",
    "address_proof.pdf": "address_proof",
}


def process_folder(folder, read_text=None, extract=extract_fields, today=None):
    read_text = read_text or (lambda p: extract_pdf_text(p)[0])
    today = today or date.today()
    docs = {}
    for fname, dkey in DOCS.items():
        pdf = Path(folder) / fname
        docs[dkey] = extract(read_text(pdf), dkey) if pdf.exists() else {}
    flags = check_application(docs, today)
    rules = run_rules(docs, today)
    return {"fields": docs, "flags": flags, "rules": rules, "decision": decide(rules)}


if __name__ == "__main__":
    out = process_folder(sys.argv[1])
    print("FLAGS:", out["flags"]["flags"], "| unreadable:", out["flags"]["unreadable"])
    for r in out["rules"]:
        print(f"  {r['status']:8s} {r['severity']:5s} {r['rule_code']:20s} {r['detail']}")
    print("DECISION:", out["decision"]["recommendation"])
    for reason in out["decision"]["reasons"]:
        print("   -", reason)
