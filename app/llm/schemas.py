from typing import Optional

from pydantic import BaseModel, ConfigDict


class Doc(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)


class SalarySlip(Doc):
    employer: Optional[str] = None
    pay_month: Optional[str] = None
    employee_name: Optional[str] = None
    pan: Optional[str] = None
    account_no: Optional[str] = None
    basic: Optional[int] = None
    hra: Optional[int] = None
    special_allowance: Optional[int] = None
    gross_earnings: Optional[int] = None
    pf: Optional[int] = None
    income_tax: Optional[int] = None
    total_deductions: Optional[int] = None
    net_salary: Optional[int] = None


class BankStatement(Doc):
    bank_name: Optional[str] = None
    account_holder: Optional[str] = None
    account_no: Optional[str] = None
    ifsc: Optional[str] = None
    period_start: Optional[str] = None
    period_end: Optional[str] = None
    opening_balance: Optional[int] = None
    closing_balance: Optional[int] = None
    salary_credit: Optional[int] = None


class IdProof(Doc):
    name: Optional[str] = None
    father_name: Optional[str] = None
    dob: Optional[str] = None
    pan: Optional[str] = None
    address: Optional[str] = None


class AddressProof(Doc):
    name: Optional[str] = None
    address: Optional[str] = None
    issued_on: Optional[str] = None


SCHEMAS = {
    "salary_slip": SalarySlip,
    "bank_statement": BankStatement,
    "id_proof": IdProof,
    "address_proof": AddressProof,
}
