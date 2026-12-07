import re
from datetime import datetime


def _line(text, label):
    m = re.search(rf"^[ \t]*{label}[ \t]*:[ \t]*(.+?)[ \t]*$", text, re.M | re.I)
    return m.group(1).strip() if m else None


def _search(text, pattern):
    m = re.search(pattern, text, re.I)
    return m.group(1).strip() if m else None


def _num(s):
    if s is None:
        return None
    s = re.sub(r"[^\d.]", "", s)
    try:
        return int(round(float(s)))
    except ValueError:
        return None


def _amt(text, label):
    m = re.search(rf"{label}[ \t]*:?[ \t]*(\d[\d,]*(?:\.\d+)?)", text, re.I)
    return _num(m.group(1)) if m else None


def _date(s):
    if not s:
        return None
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if not m:
        return None
    d, mo, y = map(int, m.groups())
    try:
        return datetime(y, mo, d).date().isoformat()
    except ValueError:
        return None


def _address(text, label):
    pat = rf"^[ \t]*{label}[ \t]*:?[ \t]*\n?(.*?)(?:\n[ \t]*Synthetic|\Z)"
    m = re.search(pat, text, re.I | re.S | re.M)
    return " ".join(m.group(1).split()) if m else None


def salary_slip(t):
    lines = [x.strip() for x in t.splitlines() if x.strip()]
    return {
        "employer": lines[0] if lines else None,
        "pay_month": _search(t, r"SALARY SLIP\s*-\s*([A-Za-z]+\s+\d{4})"),
        "employee_name": _line(t, "Employee Name"),
        "pan": _search(t, r"\bPAN\b\s*:?\s*([A-Z0-9]{10})"),
        "account_no": _search(t, r"Account No\s*:?\s*(\d+)"),
        "basic": _amt(t, "Basic"),
        "hra": _amt(t, "HRA"),
        "special_allowance": _amt(t, "Special Allowance"),
        "gross_earnings": _amt(t, "Gross Earnings"),
        "pf": _amt(t, "Provident Fund"),
        "income_tax": _amt(t, "Income Tax"),
        "total_deductions": _amt(t, "Total Deductions"),
        "net_salary": _amt(t, "NET SALARY"),
    }


def bank_statement(t):
    lines = [x.strip() for x in t.splitlines() if x.strip()]
    period = re.search(
        r"Period\s*:?\s*(\d{1,2}/\d{1,2}/\d{4})\s*to\s*(\d{1,2}/\d{1,2}/\d{4})", t, re.I
    )
    credit = None
    m = re.search(r"SALARY CREDIT", t, re.I)
    if m:
        nums = re.findall(r"\d[\d,]*\.\d{2}", t[m.end(): m.end() + 200])
        if nums:
            credit = _num(nums[0])
    return {
        "bank_name": lines[0] if lines else None,
        "account_holder": _line(t, "Account Holder"),
        "account_no": _search(t, r"Account No\s*:?\s*(\d+)"),
        "ifsc": _search(t, r"IFSC\s*:?\s*([A-Z0-9]{11})"),
        "period_start": _date(period.group(1)) if period else None,
        "period_end": _date(period.group(2)) if period else None,
        "opening_balance": _amt(t, "Opening Balance"),
        "closing_balance": _amt(t, "Closing Balance"),
        "salary_credit": credit,
    }


def id_proof(t):
    return {
        "name": _line(t, "Name"),
        "father_name": _line(t, r"Father'?s Name"),
        "dob": _date(_line(t, "Date of Birth")),
        "pan": _search(t, r"\bPAN\b\s*:?\s*([A-Z0-9]{10})"),
        "address": _address(t, "Address"),
    }


def address_proof(t):
    return {
        "name": _line(t, "Customer Name"),
        "issued_on": _date(_line(t, "Issue Date")),
        "address": _address(t, "Service Address"),
    }


EXTRACTORS = {
    "salary_slip": salary_slip,
    "bank_statement": bank_statement,
    "id_proof": id_proof,
    "address_proof": address_proof,
}


def extract_fields(text, doc_type):
    return EXTRACTORS[doc_type](text)


if __name__ == "__main__":
    import json
    import sys
    from pathlib import Path

    from app.extraction.pdf_text import extract_pdf_text

    folder = Path(sys.argv[1])
    for name in EXTRACTORS:
        text, _ = extract_pdf_text(folder / (name + ".pdf"))
        print(name)
        print(json.dumps(extract_fields(text, name), indent=2))
