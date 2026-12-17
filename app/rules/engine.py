import json
import re
from datetime import date, datetime
from pathlib import Path

from app.checks.flags import check_address, check_arithmetic, check_income, check_name

RULES_FILE = Path("data/rulebook/rules.json")


def load_rules(path=RULES_FILE):
    return [r for r in json.loads(Path(path).read_text()) if r.get("is_active", True)]


def _min_net_salary(docs, p, today):
    net = docs["salary_slip"].get("net_salary")
    if net is None:
        return None, "net salary not readable"
    return net >= p["min_net_salary"], f"net salary {net}, minimum {p['min_net_salary']}"


def _slip_recency(docs, p, today):
    m = docs["salary_slip"].get("pay_month")
    try:
        d = datetime.strptime((m or "").strip().title(), "%B %Y")
    except ValueError:
        return None, "pay month not readable"
    age = (today.year - d.year) * 12 + (today.month - d.month)
    return age <= p["max_age_months"], f"slip is {age} months old, limit {p['max_age_months']}"


def _format(docs, p, doc_keys, field):
    rx = re.compile(p["regex"])
    vals = [docs[k].get(field) for k in doc_keys if docs[k].get(field)]
    if not vals:
        return None, f"{field} not readable"
    bad = [v for v in vals if not rx.match(str(v))]
    return not bad, f"{field} invalid: {bad}" if bad else f"{field} format ok"


def _pan_format(docs, p, today):
    return _format(docs, p, ["salary_slip", "id_proof"], "pan")


def _ifsc_format(docs, p, today):
    return _format(docs, p, ["bank_statement"], "ifsc")


def _flag_rule(flag, label):
    # a flag check returns True when something is wrong, so the rule passes when it is False
    if flag is None:
        return None, f"{label} could not be checked (a field was unreadable)"
    return (not flag), f"{label} mismatch found" if flag else f"{label} consistent"


def _name_consistency(docs, p, today):
    return _flag_rule(check_name(docs["salary_slip"], docs["bank_statement"],
                                 docs["id_proof"], docs["address_proof"]), "name")


def _address_consistency(docs, p, today):
    return _flag_rule(check_address(docs["id_proof"], docs["address_proof"]), "address")


def _salary_credit_match(docs, p, today):
    return _flag_rule(check_income(docs["salary_slip"], docs["bank_statement"]), "salary credit")


def _slip_arithmetic(docs, p, today):
    return _flag_rule(check_arithmetic(docs["salary_slip"]), "salary slip arithmetic")


def _applicant_age(docs, p, today):
    try:
        d = datetime.strptime(docs["id_proof"].get("dob") or "", "%Y-%m-%d").date()
    except ValueError:
        return None, "date of birth not readable"
    age = today.year - d.year - ((today.month, today.day) < (d.month, d.day))
    return p["min_age"] <= age <= p["max_age"], f"age {age}, allowed {p['min_age']} to {p['max_age']}"


CHECKS = {
    "min_net_salary": _min_net_salary,
    "slip_recency": _slip_recency,
    "pan_format": _pan_format,
    "ifsc_format": _ifsc_format,
    "name_consistency": _name_consistency,
    "address_consistency": _address_consistency,
    "salary_credit_match": _salary_credit_match,
    "slip_arithmetic": _slip_arithmetic,
    "applicant_age": _applicant_age,
}


def run_rules(docs, today=None, rules=None):
    today = today or date.today()
    results = []
    for r in rules or load_rules():
        ok, detail = CHECKS[r["check"]](docs, r["parameters"], today)
        status = "UNKNOWN" if ok is None else ("PASS" if ok else "FAIL")
        results.append({"rule_code": r["rule_code"], "severity": r["severity"],
                        "status": status, "detail": detail})
    return results
