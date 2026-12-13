from datetime import date

from app.checks.flags import (
    check_address,
    check_application,
    check_arithmetic,
    check_income,
    check_name,
    check_stale,
)

TODAY = date(2026, 12, 13)
SLIP = {
    "employee_name": "Krish Bhatnagar",
    "pay_month": "November 2026",
    "basic": 68500,
    "hra": 27400,
    "special_allowance": 9000,
    "gross_earnings": 104900,
    "pf": 8220,
    "income_tax": 1800,
    "total_deductions": 10020,
    "net_salary": 94880,
}


def test_arithmetic_ok():
    assert check_arithmetic(SLIP) is False


def test_arithmetic_error_is_flagged():
    assert check_arithmetic(dict(SLIP, net_salary=95880)) is True


def test_arithmetic_unreadable_is_none():
    assert check_arithmetic(dict(SLIP, net_salary=None)) is None


def test_misread_component_is_unreadable_not_a_flag():
    assert check_arithmetic(dict(SLIP, basic=42)) is None


def test_income_match_and_mismatch():
    assert check_income(SLIP, {"salary_credit": 94880}) is False
    assert check_income(SLIP, {"salary_credit": 66416}) is True
    assert check_income(SLIP, {"salary_credit": None}) is None


def test_name_checks():
    name = "Krish Bhatnagar"
    assert check_name({"employee_name": name}, {"account_holder": name},
                      {"name": name}, {"name": name}) is False
    assert check_name({"employee_name": name}, {"account_holder": "Aarav Bhatnagar"},
                      {"name": name}, {"name": name}) is True
    assert check_name({"employee_name": name}, {"account_holder": None},
                      {"name": name}, {"name": name}) is None


def test_address_checks():
    a = {"address": "H.No. 706, Agate Marg, Shimoga-915000"}
    assert check_address(a, dict(a)) is False
    assert check_address(a, {"address": "36/083, Tandon Chowk, Hapur 374068"}) is True
    assert check_address(a, {"address": None}) is None


def test_stale_check():
    assert check_stale({"pay_month": "November 2026"}, TODAY) is False
    assert check_stale({"pay_month": "May 2026"}, TODAY) is True
    assert check_stale({"pay_month": None}, TODAY) is None


def test_arithmetic_error_alone_does_not_raise_income_mismatch():
    # the generator sets the bank credit to the PRINTED net salary
    docs = {
        "salary_slip": dict(SLIP, net_salary=95880),
        "bank_statement": {"account_holder": "Krish Bhatnagar", "salary_credit": 95880},
        "id_proof": {"name": "Krish Bhatnagar", "address": "A"},
        "address_proof": {"name": "Krish Bhatnagar", "address": "A"},
    }
    assert check_application(docs, TODAY)["flags"] == ["ARITHMETIC_ERROR"]
