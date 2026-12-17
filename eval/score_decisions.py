import argparse
import json
from datetime import date
from pathlib import Path

from app.pipeline import process_folder
from eval.score_fields import clean_reader, run_extractor
from eval.score_flags import cached_ocr


def evaluate(root, reader, limit, extractor, today):
    apps = sorted(p for p in root.glob("app_*") if p.is_dir())
    if limit:
        apps = apps[:limit]
    c = {"clean_total": 0, "clean_approved": 0, "problem_total": 0,
         "problem_review": 0, "false_approve": 0}
    wrong = []
    for app in apps:
        gt = app / "ground_truth.json"
        if not gt.exists():
            continue
        expected = json.loads(gt.read_text()).get("expected_flags", [])
        out = process_folder(app, read_text=reader,
                             extract=lambda t, d: run_extractor(extractor, t, d),
                             today=today)
        rec = out["decision"]["recommendation"]
        if not expected:
            c["clean_total"] += 1
            if rec == "APPROVE":
                c["clean_approved"] += 1
            else:
                wrong.append((app.name, "clean but got " + rec, out["decision"]["reasons"]))
        else:
            c["problem_total"] += 1
            if rec == "APPROVE":
                c["false_approve"] += 1
                wrong.append((app.name, "FALSE APPROVE of " + str(expected), []))
            else:
                c["problem_review"] += 1
    return c, wrong


def report(label, c, wrong):
    print(f"\n=== decisions {label} ===")
    print(f"Clean applications approved:           {c['clean_approved']}/{c['clean_total']}")
    print(f"Problem applications not approved:     {c['problem_review']}/{c['problem_total']}")
    print(f"FALSE APPROVES (problem got APPROVE):  {c['false_approve']}")
    if wrong:
        print(f"\nWrong decisions ({len(wrong)}), first 15:")
        for w in wrong[:15]:
            print("  ", w[0], "|", w[1])
            for r in w[2][:3]:
                print("        -", r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["clean", "scanned", "both"], default="clean")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--extractor", choices=["regex", "llm", "llm_raw", "hybrid"], default="regex")
    ap.add_argument("--today", default=None, help="YYYY-MM-DD, pins the date for the recency rule")
    a = ap.parse_args()
    today = date.fromisoformat(a.today) if a.today else date.today()
    if a.mode in ("clean", "both"):
        report("clean_" + a.extractor,
               *evaluate(Path("data/synthetic"), lambda p: clean_reader(p), a.limit, a.extractor, today))
    if a.mode in ("scanned", "both"):
        report("scanned_" + a.extractor,
               *evaluate(Path("data/synthetic_scanned"), cached_ocr, a.limit, a.extractor, today))


if __name__ == "__main__":
    main()
