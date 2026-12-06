import json
import random
import string
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT_DIR = Path("data/synthetic/app_001")


def fake_pan() -> str:
    letters = "".join(random.choices(string.ascii_uppercase, k=5))
    digits = "".join(random.choices(string.digits, k=4))
    return letters + digits + random.choice(string.ascii_uppercase)


def build_slip_data(seed: int) -> dict:
    random.seed(seed)
    Faker.seed(seed)
    fake = Faker("en_IN")

    basic = random.randrange(20000, 80000, 500)
    hra = round(basic * 0.4)
    special = random.randrange(2000, 15000, 500)
    gross = basic + hra + special
    pf = round(basic * 0.12)
    tax = random.randrange(0, 5000, 100)
    total_deductions = pf + tax
    net = gross - total_deductions

    pay_month = date.today().replace(day=1) - timedelta(days=1)

    return {
        "doc_type": "SALARY_SLIP",
        "employee_name": fake.name(),
        "employer": fake.company(),
        "pan": fake_pan(),
        "account_no": "".join(random.choices(string.digits, k=12)),
        "pay_month": pay_month.strftime("%B %Y"),
        "basic": basic,
        "hra": hra,
        "special_allowance": special,
        "gross_earnings": gross,
        "pf": pf,
        "income_tax": tax,
        "total_deductions": total_deductions,
        "net_salary": net,
    }


def render_slip_pdf(data: dict, path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    _, h = A4
    y = h - 60

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, data["employer"])
    y -= 24
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "SALARY SLIP - " + data["pay_month"])
    y -= 36

    c.setFont("Helvetica", 11)
    for label, key in [
        ("Employee Name", "employee_name"),
        ("PAN", "pan"),
        ("Bank Account No", "account_no"),
    ]:
        c.drawString(50, y, label + ": " + str(data[key]))
        y -= 18
    y -= 12

    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "EARNINGS")
    c.drawString(320, y, "DEDUCTIONS")
    y -= 20
    c.setFont("Helvetica", 11)
    earnings = [
        ("Basic", data["basic"]),
        ("HRA", data["hra"]),
        ("Special Allowance", data["special_allowance"]),
    ]
    deductions = [
        ("Provident Fund", data["pf"]),
        ("Income Tax", data["income_tax"]),
    ]
    for i in range(max(len(earnings), len(deductions))):
        if i < len(earnings):
            c.drawString(50, y, f"{earnings[i][0]}: {earnings[i][1]:,}")
        if i < len(deductions):
            c.drawString(320, y, f"{deductions[i][0]}: {deductions[i][1]:,}")
        y -= 18
    y -= 12

    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, f"Gross Earnings: {data['gross_earnings']:,}")
    c.drawString(320, y, f"Total Deductions: {data['total_deductions']:,}")
    y -= 28
    c.drawString(50, y, f"NET SALARY: {data['net_salary']:,}")

    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, 40, "Synthetic document generated for testing. Not real data.")
    c.save()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = build_slip_data(seed=1)
    render_slip_pdf(data, OUT_DIR / "salary_slip.pdf")
    (OUT_DIR / "salary_slip.json").write_text(json.dumps(data, indent=2))
    print("Created files in", OUT_DIR)


if __name__ == "__main__":
    main()
