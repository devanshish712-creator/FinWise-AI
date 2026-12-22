"""EMI calculations and amortization schedules."""

from dataclasses import dataclass
from decimal import Decimal, localcontext

from finwise.core.money import ZERO, round_money, validate_non_negative


@dataclass(frozen=True)
class EMIPayment:
    month: int
    payment: Decimal
    principal_paid: Decimal
    interest_paid: Decimal
    remaining_principal: Decimal


@dataclass(frozen=True)
class EMISchedule:
    monthly_payment: Decimal
    payments: tuple[EMIPayment, ...]
    total_interest: Decimal


def calculate_emi(
    principal: Decimal,
    annual_rate_percent: Decimal,
    tenure_months: int,
) -> Decimal:
    """Calculate a fixed monthly EMI, rounded to the nearest paise."""
    validate_non_negative(principal, "principal")
    validate_non_negative(annual_rate_percent, "annual_rate_percent")
    if principal <= ZERO:
        raise ValueError("principal must be greater than zero")
    if tenure_months < 1:
        raise ValueError("tenure_months must be at least 1")

    if annual_rate_percent == ZERO:
        return round_money(principal / Decimal(tenure_months))

    with localcontext() as context:
        context.prec = 50
        monthly_rate = annual_rate_percent / Decimal("1200")
        growth = (Decimal("1") + monthly_rate) ** tenure_months
        payment = principal * monthly_rate * growth / (growth - Decimal("1"))
        return round_money(payment)


def build_emi_schedule(
    principal: Decimal,
    annual_rate_percent: Decimal,
    tenure_months: int,
) -> EMISchedule:
    """Build a paise-rounded amortization schedule with a final true-up."""
    monthly_payment = calculate_emi(principal, annual_rate_percent, tenure_months)
    monthly_rate = annual_rate_percent / Decimal("1200")
    balance = principal
    payments: list[EMIPayment] = []

    for month in range(1, tenure_months + 1):
        interest = round_money(balance * monthly_rate)
        payment = (
            balance + interest
            if month == tenure_months
            else min(monthly_payment, balance + interest)
        )
        payment = round_money(payment)
        principal_paid = round_money(payment - interest)
        balance = max(ZERO, round_money(balance - principal_paid))
        payments.append(
            EMIPayment(
                month=month,
                payment=payment,
                principal_paid=principal_paid,
                interest_paid=interest,
                remaining_principal=balance,
            )
        )

    if balance != ZERO:
        raise ArithmeticError("EMI schedule did not fully repay the principal")

    return EMISchedule(
        monthly_payment=monthly_payment,
        payments=tuple(payments),
        total_interest=round_money(
            sum((item.interest_paid for item in payments), ZERO)
        ),
    )
