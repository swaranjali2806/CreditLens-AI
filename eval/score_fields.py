import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from app.extraction.fields import extract_fields
from app.extraction.pdf_text import extract_pdf_text

DOCS = {
    "salary_slip.pdf": "salary_slip",
    "bank_statement.pdf": "bank_statement",
    "id_proof.pdf": "id_proof",
    "address_proof.pdf": "address_proof",
}
FIELDS = {
    "salary_slip": ["employee_name", "employer", "pan", "account_no", "pay_month",
                    "basic", "hra", "special_allowance", "gross_earnings", "pf",
                    "income_tax", "total_deductions", "net_salary"],
    "bank_statement": ["bank_name", "account_holder", "account_no", "ifsc",
                       "period_start", "period_end", "opening_balance",
                       "closing_balance", "salary_credit"],
    "id_proof": ["name", "father_name", "dob", "pan", "address"],
    "address_proof": ["name", "address", "issued_on"],
}


def norm(v):
    return re.sub(r"\s+", " ", str(v)).strip().lower()


def same(got, exp):
    if got is None:
        return False
    if isinstance(exp, (int, float)):
        try:
            return abs(float(got) - float(exp)) < 0.5
        except (TypeError, ValueError):
            return False
    return norm(got) == norm(exp)


def clean_reader(path):
    return extract_pdf_text(path)[0]


def scanned_reader(path):
    from app.extraction.ocr import ocr_pdf
    return ocr_pdf(path)


def run_extractor(kind, text, dkey):
    if kind == "regex":
        return extract_fields(text, dkey)
    from app.llm.extract import extract_hybrid, extract_llm

    if kind == "llm":
        return extract_llm(text, dkey)
    if kind == "llm_raw":
        return extract_llm(text, dkey, validate=False)
    return extract_hybrid(text, dkey)


def score(root, reader, limit, extractor="regex"):
    stats = defaultdict(lambda: [0, 0])
    misses = []
    errors = 0
    apps = sorted(p for p in root.glob("app_*") if p.is_dir())
    if limit:
        apps = apps[:limit]
    used = 0
    for app in apps:
        gt = app / "ground_truth.json"
        if not gt.exists():
            continue
        truth = json.loads(gt.read_text())["documents"]
        used += 1
        for fname, dkey in DOCS.items():
            pdf = app / fname
            if not pdf.exists():
                continue
            try:
                got = run_extractor(extractor, reader(pdf), dkey)
            except Exception as e:
                errors += 1
                print(f"  ! {app.name}/{fname}: {str(e)[:150]}")
                got = {}
            for field in FIELDS[dkey]:
                exp = truth[dkey][field]
                val = got.get(field)
                ok = same(val, exp)
                stats[(dkey, field)][0] += int(ok)
                stats[(dkey, field)][1] += 1
                if not ok:
                    misses.append((app.name, dkey, field, exp, val))
    return used, stats, misses, errors


def report(label, used, stats, misses, errors):
    print(f"\n=== {label}: {used} applications ===")
    total_ok = total = 0
    rows = []
    for (dkey, field), (ok, n) in sorted(stats.items()):
        acc = 100.0 * ok / n if n else 0.0
        rows.append((dkey, field, ok, n, round(acc, 1)))
        total_ok += ok
        total += n
        print(f"{dkey:15s} {field:18s} {ok:4d}/{n:<4d} {acc:6.1f}%")
    overall = 100.0 * total_ok / total if total else 0.0
    print(f"OVERALL field accuracy: {total_ok}/{total} = {overall:.1f}%")
    if errors:
        print(f"Documents that failed to extract: {errors}")
    if misses:
        print(f"\nFirst 15 mistakes (of {len(misses)}):")
        for m in misses[:15]:
            print("  ", m)
    out = Path("eval/results")
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"field_accuracy_{label}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["doc", "field", "correct", "total", "accuracy_pct"])
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["clean", "scanned", "both"], default="clean")
    ap.add_argument("--limit", type=int, default=0, help="only first N apps")
    ap.add_argument("--extractor", choices=["regex", "llm", "llm_raw", "hybrid"],
                    default="regex")
    a = ap.parse_args()
    if a.mode in ("clean", "both"):
        report("clean_" + a.extractor,
               *score(Path("data/synthetic"), clean_reader, a.limit, a.extractor))
    if a.mode in ("scanned", "both"):
        report("scanned_" + a.extractor,
               *score(Path("data/synthetic_scanned"), scanned_reader, a.limit, a.extractor))
    if a.extractor != "regex":
        from app.llm.client import STATS
        from app.llm.extract import COUNTS
        print("\nLLM usage:", STATS, COUNTS)


if __name__ == "__main__":
    main()
