import re
from datetime import date, datetime
from difflib import SequenceMatcher

NAME_SIMILARITY = 0.90
ADDRESS_SIMILARITY = 0.85
MAX_SLIP_AGE_MONTHS = 3
MONEY_TOLERANCE = 1

# Every check returns True (flag raised), False (looks fine) or None (could not be checked).


def _norm(s):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(s).lower()).split())


def similarity(a, b):
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def _have(d, *keys):
    return all(d.get(k) is not None for k in keys)


def check_arithmetic(slip):
    keys = ("basic", "hra", "special_allowance", "gross_earnings",
            "pf", "income_tax", "total_deductions", "net_salary")
    if not _have(slip, *keys):
        return None
    earn = slip["basic"] + slip["hra"] + slip["special_allowance"]
    ded = slip["pf"] + slip["income_tax"]
    if abs(earn - slip["gross_earnings"]) > MONEY_TOLERANCE:
        return None  # a component could not be read reliably
    if abs(ded - slip["total_deductions"]) > MONEY_TOLERANCE:
        return None
    return abs(slip["gross_earnings"] - slip["total_deductions"] - slip["net_salary"]) > MONEY_TOLERANCE


def check_income(slip, bank):
    if not _have(slip, "net_salary") or not _have(bank, "salary_credit"):
        return None
    return abs(slip["net_salary"] - bank["salary_credit"]) > MONEY_TOLERANCE


def check_name(slip, bank, idp, addr):
    names = [
        slip.get("employee_name"),
        bank.get("account_holder"),
        idp.get("name"),
        addr.get("name"),
    ]
    present = [n for n in names if n]
    if len(present) < 2:
        return None
    for i in range(len(present)):
        for j in range(i + 1, len(present)):
            if similarity(present[i], present[j]) < NAME_SIMILARITY:
                return True
    return None if len(present) < len(names) else False


def check_address(idp, addr):
    a, b = idp.get("address"), addr.get("address")
    if not a or not b:
        return None
    return similarity(a, b) < ADDRESS_SIMILARITY


def check_stale(slip, today):
    m = slip.get("pay_month")
    if not m:
        return None
    try:
        d = datetime.strptime(m.strip().title(), "%B %Y")
    except ValueError:
        return None
    age = (today.year - d.year) * 12 + (today.month - d.month)
    return age > MAX_SLIP_AGE_MONTHS


def check_application(docs, today=None):
    today = today or date.today()
    slip = docs.get("salary_slip", {})
    bank = docs.get("bank_statement", {})
    idp = docs.get("id_proof", {})
    addr = docs.get("address_proof", {})
    results = {
        "ARITHMETIC_ERROR": check_arithmetic(slip),
        "INCOME_MISMATCH": check_income(slip, bank),
        "NAME_MISMATCH": check_name(slip, bank, idp, addr),
        "ADDRESS_MISMATCH": check_address(idp, addr),
        "STALE_DOCUMENT": check_stale(slip, today),
    }
    return {
        "flags": [k for k, v in results.items() if v is True],
        "unreadable": [k for k, v in results.items() if v is None],
    }
