"""Financial health metrics and transparent score breakdown."""

from dataclasses import dataclass
from decimal import Decimal

from finwise.core.models import CommitmentKind, FinancialProfile
from finwise.core.money import ZERO, validate_non_negative


@dataclass(frozen=True)
class HealthScoreBreakdown:
    savings: Decimal
    expense_to_income: Decimal
    emi_to_income: Decimal
    emergency_fund: Decimal
    total: Decimal


@dataclass(frozen=True)
class FinancialMetrics:
    monthly_income: Decimal
    monthly_expenses: Decimal
    monthly_commitments: Decimal
    monthly_net_before_goals: Decimal
    savings_rate: Decimal | None
    expense_to_income_ratio: Decimal | None
    emi_to_income_ratio: Decimal | None
    emi_above_40_percent: bool
    emergency_fund_months: Decimal | None
    health_score: HealthScoreBreakdown


def calculate_metrics(profile: FinancialProfile) -> FinancialMetrics:
    """Calculate dashboard metrics; ratios are None when income is zero."""
    monthly_income = sum(
        (source.monthly_amount for source in profile.income_sources), ZERO
    )
    monthly_expenses = sum(
        (expense.monthly_amount for expense in profile.expenses), ZERO
    )
    monthly_commitments = sum(
        (commitment.monthly_amount for commitment in profile.commitments), ZERO
    )
    monthly_net = monthly_income - monthly_expenses - monthly_commitments
    emi_payments = sum(
        (
            commitment.monthly_amount
            for commitment in profile.commitments
            if commitment.kind == CommitmentKind.EMI
        ),
        ZERO,
    )
    essential_outflow = (
        sum(
            (
                expense.monthly_amount
                for expense in profile.expenses
                if expense.is_essential
            ),
            ZERO,
        )
        + emi_payments
    )

    if monthly_income > ZERO:
        savings_rate = monthly_net / monthly_income
        expense_ratio = (monthly_expenses + monthly_commitments) / monthly_income
        emi_ratio = emi_payments / monthly_income
    else:
        savings_rate = None
        expense_ratio = None
        emi_ratio = None

    emergency_months = (
        profile.current_savings / essential_outflow
        if essential_outflow > ZERO
        else None
    )
    score = _calculate_score(
        savings_rate=savings_rate,
        expense_ratio=expense_ratio,
        emi_ratio=emi_ratio,
        emergency_months=emergency_months,
    )
    return FinancialMetrics(
        monthly_income=monthly_income,
        monthly_expenses=monthly_expenses,
        monthly_commitments=monthly_commitments,
        monthly_net_before_goals=monthly_net,
        savings_rate=savings_rate,
        expense_to_income_ratio=expense_ratio,
        emi_to_income_ratio=emi_ratio,
        emi_above_40_percent=emi_ratio is not None and emi_ratio > Decimal("0.40"),
        emergency_fund_months=emergency_months,
        health_score=score,
    )


def compute_health_score(metrics: FinancialMetrics) -> HealthScoreBreakdown:
    """Recompute the transparent score from its component financial metrics."""
    return _calculate_score(
        savings_rate=metrics.savings_rate,
        expense_ratio=metrics.expense_to_income_ratio,
        emi_ratio=metrics.emi_to_income_ratio,
        emergency_months=metrics.emergency_fund_months,
    )


def _calculate_score(
    savings_rate: Decimal | None,
    expense_ratio: Decimal | None,
    emi_ratio: Decimal | None,
    emergency_months: Decimal | None,
) -> HealthScoreBreakdown:
    savings_score = (
        _clamp(savings_rate / Decimal("0.20"), ZERO, Decimal("1")) * Decimal("25")
        if savings_rate is not None
        else ZERO
    )
    expense_score = (
        _clamp(Decimal("1") - expense_ratio, ZERO, Decimal("1")) * Decimal("25")
        if expense_ratio is not None
        else ZERO
    )
    emi_score = (
        _clamp(Decimal("1") - emi_ratio / Decimal("0.40"), ZERO, Decimal("1"))
        * Decimal("25")
        if emi_ratio is not None
        else ZERO
    )
    emergency_score = (
        _clamp(emergency_months / Decimal("6"), ZERO, Decimal("1")) * Decimal("25")
        if emergency_months is not None
        else ZERO
    )
    total = savings_score + expense_score + emi_score + emergency_score
    return HealthScoreBreakdown(
        savings=savings_score,
        expense_to_income=expense_score,
        emi_to_income=emi_score,
        emergency_fund=emergency_score,
        total=total,
    )


def _clamp(value: Decimal, minimum: Decimal, maximum: Decimal) -> Decimal:
    validate_non_negative(minimum, "minimum")
    validate_non_negative(maximum, "maximum")
    return max(minimum, min(value, maximum))
