import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

from app.checks.flags import check_application
from eval.score_fields import DOCS, clean_reader, run_extractor

ALL_FLAGS = ["ARITHMETIC_ERROR", "INCOME_MISMATCH", "NAME_MISMATCH",
             "ADDRESS_MISMATCH", "STALE_DOCUMENT"]
OCR_CACHE = Path(".cache/ocr")


def cached_ocr(path):
    from app.extraction.ocr import ocr_pdf

    key = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    f = OCR_CACHE / (key + ".txt")
    if f.exists():
        return f.read_text(encoding="utf-8")
    text = ocr_pdf(path)
    OCR_CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    return text


def ratio(num, den):
    return None if den == 0 else num / den


def pct(x):
    return "  n/a " if x is None else f"{100 * x:5.1f}%"


def evaluate(root, reader, limit, extractor, today):
    apps = sorted(p for p in root.glob("app_*") if p.is_dir())
    if limit:
        apps = apps[:limit]
    tp, fp, fn = defaultdict(int), defaultdict(int), defaultdict(int)
    unreadable = defaultdict(int)
    wrong_apps = []
    used = exact = clean_apps = clean_flagged = 0
    for app in apps:
        gt_file = app / "ground_truth.json"
        if not gt_file.exists():
            continue
        expected = set(json.loads(gt_file.read_text()).get("expected_flags", []))
        docs = {}
        for fname, dkey in DOCS.items():
            pdf = app / fname
            docs[dkey] = {}
            if not pdf.exists():
                continue
            try:
                docs[dkey] = run_extractor(extractor, reader(pdf), dkey)
            except Exception as e:
                print(f"  ! {app.name}/{fname}: {str(e)[:120]}")
        res = check_application(docs, today)
        got = set(res["flags"])
        used += 1
        for u in res["unreadable"]:
            unreadable[u] += 1
        for f in ALL_FLAGS:
            if f in got and f in expected:
                tp[f] += 1
            elif f in got:
                fp[f] += 1
            elif f in expected:
                fn[f] += 1
        if got == expected:
            exact += 1
        else:
            wrong_apps.append((app.name, sorted(expected), sorted(got), res["unreadable"]))
        if not expected:
            clean_apps += 1
            if got:
                clean_flagged += 1
    return used, exact, clean_apps, clean_flagged, tp, fp, fn, unreadable, wrong_apps


def report(label, used, exact, clean_apps, clean_flagged, tp, fp, fn, unreadable, wrong_apps):
    print(f"\n=== flags {label}: {used} applications ===")
    print(f"{'flag':18s} {'TP':>3s} {'FP':>3s} {'FN':>3s} {'precision':>10s} {'recall':>8s} {'unreadable':>11s}")
    rows = []
    for f in ALL_FLAGS:
        p = ratio(tp[f], tp[f] + fp[f])
        r = ratio(tp[f], tp[f] + fn[f])
        rows.append([f, tp[f], fp[f], fn[f], p, r, unreadable[f]])
        print(f"{f:18s} {tp[f]:3d} {fp[f]:3d} {fn[f]:3d} {pct(p):>10s} {pct(r):>8s} {unreadable[f]:11d}")
    print(f"\nApplications with exactly the right flags: {exact}/{used}")
    print(f"Clean applications wrongly flagged: {clean_flagged}/{clean_apps}")
    if wrong_apps:
        print(f"\nFirst 15 wrong applications (of {len(wrong_apps)}):")
        for w in wrong_apps[:15]:
            print(f"   {w[0]}  expected={w[1]}  got={w[2]}  unreadable={w[3]}")
    out = Path("eval/results")
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"flags_{label}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["flag", "tp", "fp", "fn", "precision", "recall", "unreadable"])
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["clean", "scanned", "both"], default="clean")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--extractor", choices=["regex", "llm", "llm_raw", "hybrid"],
                    default="regex")
    ap.add_argument("--today", default=None, help="YYYY-MM-DD, for the stale-document check")
    a = ap.parse_args()
    today = date.fromisoformat(a.today) if a.today else date.today()
    if a.mode in ("clean", "both"):
        report("clean_" + a.extractor,
               *evaluate(Path("data/synthetic"), clean_reader, a.limit, a.extractor, today))
    if a.mode in ("scanned", "both"):
        report("scanned_" + a.extractor,
               *evaluate(Path("data/synthetic_scanned"), cached_ocr, a.limit, a.extractor, today))


if __name__ == "__main__":
    main()
