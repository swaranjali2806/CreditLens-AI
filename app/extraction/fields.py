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


_AMT = r"\d[\d,]*\.\d{2}"


def _period(t):
    flat = re.sub(r"\s+", "", t)
    m = re.search(r"(\d{1,2}/\d{1,2}/\d{4})to(\d{1,2}/\d{1,2}/\d{4})", flat, re.I)
    if m:
        return _date(m.group(1)), _date(m.group(2))
    return None, None


def _salary_credit(t):
    vals = [float(x.replace(",", "")) for x in re.findall(_AMT, t)]
    close = _amt(t, "Closing Balance")
    if len(vals) >= 3 and close is not None and abs(vals[-1] - close) < 0.5:
        diff = vals[-1] - vals[-2]
        if diff > 0.5:
            return int(round(diff))
    m = re.search(r"SALARY\s+CREDIT", t, re.I)
    if m:
        tail = re.split(r"Closing\s+Balance", t[m.end():], maxsplit=1, flags=re.I)[0]
        nums = re.findall(_AMT, tail[:200])
        if nums:
            return _num(nums[0])
    return None


def bank_statement(t):
    lines = [x.strip() for x in t.splitlines() if x.strip()]
    period = _period(t)
    credit = _salary_credit(t)
    return {
        "bank_name": lines[0] if lines else None,
        "account_holder": _line(t, "Account Holder"),
        "account_no": _search(t, r"Account No\s*:?\s*(\d+)"),
        "ifsc": _search(t, r"IFSC\s*:?\s*([A-Z0-9]+)"),
        "period_start": period[0],
        "period_end": period[1],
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


_LET = {"0": "O", "1": "I", "5": "S", "8": "B", "2": "Z", "6": "G", "4": "A"}
_DIG = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "S": "5", "B": "8", "Z": "2", "G": "6"}


def _to_letters(s):
    return "".join(_LET.get(c, c) for c in s)


def _to_digits(s):
    return "".join(_DIG.get(c, c) for c in s)


def _fix_pan(v):
    if not v:
        return v
    v = v.strip().upper()
    if len(v) != 10:
        return v
    return _to_letters(v[:5]) + _to_digits(v[5:9]) + _to_letters(v[9])


def _fix_ifsc(v):
    if not v:
        return v
    v = v.strip().upper()
    if len(v) != 11:
        return None
    return _to_letters(v[:4]) + "0" + v[5:]


def _fix_address(v):
    if not v:
        return v
    v = re.split(r"\W*Synthetic", v, maxsplit=1, flags=re.I)[0]
    v = re.sub(r"^[^A-Za-z0-9]+", "", v)
    return " ".join(v.split()).rstrip(" ,;:|_-'`")


def _fix_account(v):
    if v and len(v) == 12 and v.isdigit():
        return v
    return None


def clean_fields(f):
    if "pan" in f:
        f["pan"] = _fix_pan(f["pan"])
    if "ifsc" in f:
        f["ifsc"] = _fix_ifsc(f["ifsc"])
    if "address" in f:
        f["address"] = _fix_address(f["address"])
    if "account_no" in f:
        f["account_no"] = _fix_account(f["account_no"])
    return f


def extract_fields(text, doc_type):
    return clean_fields(EXTRACTORS[doc_type](text))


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
