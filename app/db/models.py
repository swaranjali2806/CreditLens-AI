from sqlalchemy import Date, DateTime, Numeric, String, func
from sqlalchemy.orm import DeclarativeBase, mapped_column


class Base(DeclarativeBase):
    pass


def money():
    return mapped_column(Numeric(14, 2), nullable=True)


class AppMixin:
    app_id = mapped_column(String(20), primary_key=True)

    slip_employer = mapped_column(String(150))
    slip_pay_month = mapped_column(String(20))
    slip_employee_name = mapped_column(String(150))
    slip_pan = mapped_column(String(30))
    slip_account_no = mapped_column(String(30))
    slip_basic = money()
    slip_hra = money()
    slip_special_allowance = money()
    slip_gross_earnings = money()
    slip_pf = money()
    slip_income_tax = money()
    slip_total_deductions = money()
    slip_net_salary = money()

    bank_name = mapped_column(String(100))
    bank_account_holder = mapped_column(String(150))
    bank_account_no = mapped_column(String(30))
    bank_ifsc = mapped_column(String(30))
    bank_period_start = mapped_column(Date)
    bank_period_end = mapped_column(Date)
    bank_opening_balance = money()
    bank_closing_balance = money()
    bank_salary_credit = money()

    id_name = mapped_column(String(150))
    id_father_name = mapped_column(String(150))
    id_dob = mapped_column(Date)
    id_pan = mapped_column(String(30))
    id_address = mapped_column(String(500))

    addr_name = mapped_column(String(150))
    addr_address = mapped_column(String(500))
    addr_issued_on = mapped_column(Date)

    created_at = mapped_column(DateTime, server_default=func.now())


class ApplicationData(AppMixin, Base):
    __tablename__ = "application_data"


class ApplicationDataScanned(AppMixin, Base):
    __tablename__ = "application_data_scanned"
