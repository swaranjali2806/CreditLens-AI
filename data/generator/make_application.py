import argparse
import csv
import json
import random
import string
import textwrap
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT = Path("data/synthetic")
ISSUES = ["NONE", "NAME_MISMATCH", "ARITHMETIC_ERROR", "INCOME_MISMATCH", "STALE_DOCUMENT", "ADDRESS_MISMATCH"]
BANKS = ["Northwind Bank", "Riverstone Bank", "Lakeview Bank", "Summit Trust Bank"]
FOOTER = "Synthetic document generated for testing. Not real data."


# ---------- helpers ----------
def month_start_back(n):
    d = date.today().replace(day=1)
    for _ in range(n):
        d = (d - timedelta(days=1)).replace(day=1)
    return d


def last_day(d):
    nxt = (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    return nxt - timedelta(days=1)


def fake_pan(rng):
    return ("".join(rng.choices(string.ascii_uppercase, k=5))
            + "".join(rng.choices(string.digits, k=4))
            + rng.choice(string.ascii_uppercase))


def fake_ifsc(rng):
    return ("".join(rng.choices(string.ascii_uppercase, k=4)) + "0"
            + "".join(rng.choices(string.ascii_uppercase + string.digits, k=6)))


def dmy(iso):
    return date.fromisoformat(iso).strftime("%d/%m/%Y")


# ---------- data builders ----------
def make_profile(rng, fake):
    first, last = fake.first_name(), fake.last_name()
    return {
        "full_name": first + " " + last,
        "father_name": fake.first_name() + " " + last,
        "dob": fake.date_of_birth(minimum_age=25, maximum_age=50).isoformat(),
        "pan": fake_pan(rng),
        "account_no": "".join(rng.choices(string.digits, k=12)),
        "ifsc": fake_ifsc(rng),
        "bank_name": rng.choice(BANKS),
        "employer": fake.company(),
        "address": fake.address().replace("\n", ", "),
    }


def make_slip(rng, p, issue):
    back = 7 if issue == "STALE_DOCUMENT" else 1
    pay_start = month_start_back(back)
    basic = rng.randrange(20000, 80000, 500)
    hra = round(basic * 0.4)
    special = rng.randrange(2000, 15000, 500)
    gross = basic + hra + special
    pf = round(basic * 0.12)
    tax = rng.randrange(0, 5000, 100)
    deductions = pf + tax
    true_net = gross - deductions
    printed_net = true_net
    if issue == "ARITHMETIC_ERROR":
        printed_net = true_net + rng.randrange(1000, 1800, 100)
    return {
        "doc_type": "SALARY_SLIP",
        "employee_name": p["full_name"],
        "employer": p["employer"],
        "pan": p["pan"],
        "account_no": p["account_no"],
        "pay_month": pay_start.strftime("%B %Y"),
        "pay_month_start": pay_start.isoformat(),
        "basic": basic,
        "hra": hra,
        "special_allowance": special,
        "gross_earnings": gross,
        "pf": pf,
        "income_tax": tax,
        "total_deductions": deductions,
        "net_salary": printed_net,
        "true_net_salary": true_net,
    }


def other_first_name(fake, name):
    first, last = name.split(" ", 1)
    other = fake.first_name()
    while other == first:
        other = fake.first_name()
    return other + " " + last


def make_bank(rng, fake, p, slip, issue):
    start = date.fromisoformat(slip["pay_month_start"])
    end = last_day(start)
    holder = p["full_name"]
    if issue == "NAME_MISMATCH":
        holder = other_first_name(fake, holder)

    # Salary credit equals the PRINTED net, so only the planted issue fires.
    credit = slip["net_salary"]
    if issue == "INCOME_MISMATCH":
        credit = round(slip["net_salary"] * 0.7)

    opening = rng.randrange(30000, 90000, 500)
    items = [
        (rng.randint(1, 5), "RENT PAYMENT", rng.randrange(8000, 15000, 500), 0),
        (rng.randint(5, 12), "UPI GROCERIES", rng.randrange(1500, 4000, 100), 0),
        (rng.randint(8, 15), "ELECTRICITY BILL", rng.randrange(800, 2500, 50), 0),
        (rng.randint(10, 18), "MOBILE RECHARGE", rng.randrange(299, 799, 50), 0),
        (rng.randint(15, 24), "ATM CASH WITHDRAWAL", rng.randrange(2000, 5000, 500), 0),
        (rng.randint(18, 27), "UPI GROCERIES", rng.randrange(1500, 4000, 100), 0),
        (28, "SALARY CREDIT " + p["employer"][:20].upper(), 0, credit),
    ]
    items.sort(key=lambda x: x[0])
    balance = opening
    rows = []
    for day, desc, debit, cr in items:
        balance = balance - debit + cr
        rows.append({
            "date": start.replace(day=day).isoformat(),
            "description": desc,
            "debit": debit,
            "credit": cr,
            "balance": balance,
        })
    return {
        "doc_type": "BANK_STATEMENT",
        "bank_name": p["bank_name"],
        "account_holder": holder,
        "account_no": p["account_no"],
        "ifsc": p["ifsc"],
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "opening_balance": opening,
        "closing_balance": balance,
        "salary_credit": credit,
        "transactions": rows,
    }


def make_id(p):
    return {
        "doc_type": "ID_PROOF",
        "name": p["full_name"],
        "father_name": p["father_name"],
        "dob": p["dob"],
        "pan": p["pan"],
        "address": p["address"],
    }


# ---------- PDF renderers ----------
def render_slip(d, path):
    c = canvas.Canvas(str(path), pagesize=A4)
    _, h = A4
    y = h - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, d["employer"])
    y -= 24
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "SALARY SLIP - " + d["pay_month"])
    y -= 36
    c.setFont("Helvetica", 11)
    for label, key in [("Employee Name", "employee_name"), ("PAN", "pan"),
                       ("Bank Account No", "account_no")]:
        c.drawString(50, y, label + ": " + str(d[key]))
        y -= 18
    y -= 12
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "EARNINGS")
    c.drawString(320, y, "DEDUCTIONS")
    y -= 20
    c.setFont("Helvetica", 11)
    earn = [("Basic", d["basic"]), ("HRA", d["hra"]),
            ("Special Allowance", d["special_allowance"])]
    ded = [("Provident Fund", d["pf"]), ("Income Tax", d["income_tax"])]
    for i in range(max(len(earn), len(ded))):
        if i < len(earn):
            c.drawString(50, y, f"{earn[i][0]}: {earn[i][1]:,}")
        if i < len(ded):
            c.drawString(320, y, f"{ded[i][0]}: {ded[i][1]:,}")
        y -= 18
    y -= 12
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, f"Gross Earnings: {d['gross_earnings']:,}")
    c.drawString(320, y, f"Total Deductions: {d['total_deductions']:,}")
    y -= 28
    c.drawString(50, y, f"NET SALARY: {d['net_salary']:,}")
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, 40, FOOTER)
    c.save()


def render_bank(d, path):
    c = canvas.Canvas(str(path), pagesize=A4)
    _, h = A4
    y = h - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, d["bank_name"])
    y -= 22
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "ACCOUNT STATEMENT")
    y -= 28
    c.setFont("Helvetica", 10)
    for line in [
        "Account Holder: " + d["account_holder"],
        "Account No: " + d["account_no"] + "     IFSC: " + d["ifsc"],
        "Period: " + dmy(d["period_start"]) + " to " + dmy(d["period_end"]),
        f"Opening Balance: {d['opening_balance']:,.2f}",
    ]:
        c.drawString(50, y, line)
        y -= 16
    y -= 10
    cols = [50, 120, 320, 395, 470]
    c.setFont("Helvetica-Bold", 9)
    for x, t in zip(cols, ["Date", "Description", "Debit", "Credit", "Balance"]):
        c.drawString(x, y, t)
    y -= 14
    c.setFont("Helvetica", 9)
    for r in d["transactions"]:
        c.drawString(cols[0], y, dmy(r["date"]))
        c.drawString(cols[1], y, r["description"])
        if r["debit"]:
            c.drawString(cols[2], y, f"{r['debit']:,.2f}")
        if r["credit"]:
            c.drawString(cols[3], y, f"{r['credit']:,.2f}")
        c.drawString(cols[4], y, f"{r['balance']:,.2f}")
        y -= 14
    y -= 10
    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, y, f"Closing Balance: {d['closing_balance']:,.2f}")
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, 40, FOOTER)
    c.save()


def render_id(d, path):
    c = canvas.Canvas(str(path), pagesize=A4)
    _, h = A4
    y = h - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "SAMPLE IDENTITY CARD")
    y -= 36
    c.setFont("Helvetica", 11)
    for label, key in [("Name", "name"), ("Father's Name", "father_name")]:
        c.drawString(50, y, label + ": " + d[key])
        y -= 20
    c.drawString(50, y, "Date of Birth: " + dmy(d["dob"]))
    y -= 20
    c.drawString(50, y, "PAN: " + d["pan"])
    y -= 20
    c.drawString(50, y, "Address:")
    for line in textwrap.wrap(d["address"], 70):
        c.drawString(110, y, line)
        y -= 16
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, 40, FOOTER)
    c.save()


def make_address_proof(fake, p, issue):
    address = p["address"]
    if issue == "ADDRESS_MISMATCH":
        address = fake.address().replace("\n", ", ")
    return {
        "doc_type": "ADDRESS_PROOF",
        "name": p["full_name"],
        "address": address,
        "issued_on": date.today().isoformat(),
    }


def render_address(d, path):
    c = canvas.Canvas(str(path), pagesize=A4)
    _, h = A4
    y = h - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "SAMPLE UTILITY BILL / ADDRESS PROOF")
    y -= 36
    c.setFont("Helvetica", 11)
    c.drawString(50, y, "Customer Name: " + d["name"])
    y -= 20
    c.drawString(50, y, "Issue Date: " + dmy(d["issued_on"]))
    y -= 20
    c.drawString(50, y, "Service Address:")
    for line in textwrap.wrap(d["address"], 70):
        c.drawString(150, y, line)
        y -= 16
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, 40, FOOTER)
    c.save()


# ---------- main ----------
def build_application(app_no, issue):
    rng = random.Random(app_no)
    fake = Faker("en_IN")
    fake.seed_instance(app_no)

    p = make_profile(rng, fake)
    slip = make_slip(rng, p, issue)
    bank = make_bank(rng, fake, p, slip, issue)
    idp = make_id(p)
    addr = make_address_proof(fake, p, issue)

    out = ROOT / f"app_{app_no:03d}"
    out.mkdir(parents=True, exist_ok=True)
    render_slip(slip, out / "salary_slip.pdf")
    render_bank(bank, out / "bank_statement.pdf")
    render_id(idp, out / "id_proof.pdf")
    render_address(addr, out / "address_proof.pdf")

    truth = {
        "application": f"app_{app_no:03d}",
        "planted_issue": issue,
        "expected_flags": [] if issue == "NONE" else [issue],
        "profile": p,
        "documents": {"salary_slip": slip, "bank_statement": bank, "id_proof": idp, "address_proof": addr},
    }
    (out / "ground_truth.json").write_text(json.dumps(truth, indent=2))
    return issue


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", type=int, default=1)
    ap.add_argument("--issue", choices=ISSUES, default="NONE")
    ap.add_argument("--count", type=int, default=0, help="batch of N apps")
    ap.add_argument("--demo", action="store_true", help="make 5 apps, one per issue type")
    a = ap.parse_args()
    if a.count:
        rng = random.Random(2026)
        problems = ISSUES[1:]
        schedule = [x for x in problems for _ in range(8)]
        schedule += ["NONE"] * (a.count - len(schedule))
        random.Random(2026).shuffle(schedule)
        rows = []
        for i in range(1, a.count + 1):
            issue = schedule[i - 1]
            build_application(i, issue)
            rows.append({"application": f"app_{i:03d}", "planted_issue": issue})
        with open(ROOT / "labels.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["application", "planted_issue"])
            w.writeheader()
            w.writerows(rows)
        bad = sum(r["planted_issue"] != "NONE" for r in rows)
        print(f"Made {a.count} applications, {bad} with planted issues. See {ROOT / 'labels.csv'}")
    elif a.demo:
        for i, issue in enumerate(ISSUES, start=1):
            build_application(i, issue)
    else:
        build_application(a.app, a.issue)


if __name__ == "__main__":
    main()
