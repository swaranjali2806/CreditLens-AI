import json
from pathlib import Path

from sqlalchemy import text

from app.db.session import engine

DOCMAP = {"SALARY_SLIP": "salary_slip", "BANK_STATEMENT": "bank_statement",
          "ID_PROOF": "id_proof", "ADDRESS_PROOF": "address_proof"}


def show(title, rows, limit=15):
    print(f"\n--- {title} ---")
    rows = list(rows)
    if not rows:
        print("(no rows)")
    for r in rows[:limit]:
        print(tuple(r))
    if len(rows) > limit:
        print(f"... {len(rows)} rows total")


with engine.connect() as c:
    q = lambda sql: c.execute(text(sql)).fetchall()

    # 1. Row counts
    for t in ["applicants", "applications", "documents", "extracted_fields"]:
        print(t, q(f"select count(*) from {t}")[0][0])

    # 2. Fields saved per document type (expect 13 / 9 / 5 / 3 per document)
    show("fields per doc type", q("""
        select d.doc_type, count(*) as total_rows, count(distinct d.document_id) as docs
        from extracted_fields f join documents d on d.document_id = f.document_id
        group by d.doc_type"""))

    # 3. One application, all its values
    show("app_001 all fields", q("""
        select d.doc_type, f.field_name, f.field_value, f.source
        from extracted_fields f
        join documents d on d.document_id = f.document_id
        join applications a on a.application_id = d.application_id
        where a.external_ref = 'app_001:clean'
        order by d.doc_type, f.field_name"""), limit=40)

    # 4. Salary slip net vs bank salary credit (basis of INCOME_MISMATCH later)
    rows = q("""
        select a.external_ref,
          max(case when d.doc_type='SALARY_SLIP' and f.field_name='net_salary' then f.field_value end),
          max(case when d.doc_type='BANK_STATEMENT' and f.field_name='salary_credit' then f.field_value end)
        from extracted_fields f
        join documents d on d.document_id = f.document_id
        join applications a on a.application_id = d.application_id
        group by a.external_ref order by a.external_ref""")
    show("slip net vs bank credit (first 10)", rows, 10)
    bad = [r for r in rows if r[1] != r[2]]
    show("income differs or missing", bad)

    # 5. Name across the four documents
    rows = q("""
        select a.external_ref,
          max(case when d.doc_type='SALARY_SLIP' and f.field_name='employee_name' then f.field_value end),
          max(case when d.doc_type='BANK_STATEMENT' and f.field_name='account_holder' then f.field_value end),
          max(case when d.doc_type='ID_PROOF' and f.field_name='name' then f.field_value end),
          max(case when d.doc_type='ADDRESS_PROOF' and f.field_name='name' then f.field_value end)
        from extracted_fields f
        join documents d on d.document_id = f.document_id
        join applications a on a.application_id = d.application_id
        group by a.external_ref order by a.external_ref""")
    show("name differs across documents", [r for r in rows if len(set(r[1:])) > 1])

    # 6. Duplicate files (basis of DUPLICATE_FILE later)
    show("duplicate file hashes", q("""
        select file_hash, count(*) from documents
        group by file_hash having count(*) > 1"""))

    # 7. Same account number on different applicants
    show("account no used by >1 application", q("""
        select f.field_value, count(distinct a.application_id)
        from extracted_fields f
        join documents d on d.document_id = f.document_id
        join applications a on a.application_id = d.application_id
        where f.field_name = 'account_no'
        group by f.field_value having count(distinct a.application_id) > 1"""))

    # 8. DB vs ground truth (the real correctness check)
    rows = q("""
        select a.external_ref, d.doc_type, f.field_name, f.field_value
        from extracted_fields f
        join documents d on d.document_id = f.document_id
        join applications a on a.application_id = d.application_id""")
    ok = total = 0
    misses = []
    for ref, dtype, field, val in rows:
        app, kind = ref.split(":")
        root = "data/synthetic_scanned" if kind == "scanned" else "data/synthetic"
        gt = Path(root) / app / "ground_truth.json"
        if not gt.exists():
            continue
        exp = json.loads(gt.read_text())["documents"][DOCMAP[dtype]].get(field)
        try:
            same = abs(float(val) - float(exp)) < 0.5
        except (TypeError, ValueError):
            same = " ".join(str(val).split()).lower() == " ".join(str(exp).split()).lower()
        total += 1
        ok += same
        if not same:
            misses.append((ref, dtype, field, exp, val))
    print(f"\n--- DB vs ground truth: {ok}/{total} stored values match ---")
    show("mismatches", misses)
