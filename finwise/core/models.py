"""Typed domain models for deterministic finance calculations."""

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from finwise.core.money import ZERO, validate_decimal, validate_non_negative


class CommitmentKind(str, Enum):
    SUBSCRIPTION = "subscription"
    EMI = "emi"


class ScenarioType(str, Enum):
    ONE_TIME_PURCHASE = "one_time_purchase"
    NEW_SUBSCRIPTION = "new_subscription"
    NEW_EMI = "new_emi"
    INCOME_CHANGE = "income_change"
    EXPENSE_CUT = "expense_cut"


@dataclass(frozen=True)
class IncomeSource:
    name: str
    monthly_amount: Decimal

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Income source name cannot be empty")
        validate_non_negative(self.monthly_amount, "monthly_amount")


@dataclass(frozen=True)
class Expense:
    category: str
    monthly_amount: Decimal
    is_fixed: bool = False
    is_essential: bool = True

    def __post_init__(self) -> None:
        if not self.category.strip():
            raise ValueError("Expense category cannot be empty")
        validate_non_negative(self.monthly_amount, "monthly_amount")


@dataclass(frozen=True)
class RecurringCommitment:
    name: str
    kind: CommitmentKind
    monthly_amount: Decimal
    remaining_months: int | None = None
    principal: Decimal | None = None
    annual_rate_percent: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Commitment name cannot be empty")
        validate_non_negative(self.monthly_amount, "monthly_amount")
        if self.remaining_months is not None and self.remaining_months < 1:
            raise ValueError("remaining_months must be at least 1")
        if self.principal is not None:
            validate_non_negative(self.principal, "principal")
        if self.annual_rate_percent is not None:
            validate_non_negative(self.annual_rate_percent, "annual_rate_percent")


@dataclass(frozen=True)
class Goal:
    name: str
    target_amount: Decimal
    current_amount: Decimal = ZERO
    monthly_contribution: Decimal = ZERO
    priority: int = 1
    deadline_month: int | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Goal name cannot be empty")
        validate_non_negative(self.target_amount, "target_amount")
        validate_non_negative(self.current_amount, "current_amount")
        validate_non_negative(self.monthly_contribution, "monthly_contribution")
        if self.current_amount > self.target_amount:
            raise ValueError("current_amount cannot exceed target_amount")
        if self.priority < 1:
            raise ValueError("priority must be at least 1")
        if self.deadline_month is not None and self.deadline_month < 1:
            raise ValueError("deadline_month must be at least 1")


@dataclass(frozen=True)
class FinancialProfile:
    income_sources: tuple[IncomeSource, ...] = ()
    expenses: tuple[Expense, ...] = ()
    commitments: tuple[RecurringCommitment, ...] = ()
    goals: tuple[Goal, ...] = ()
    current_savings: Decimal = ZERO

    def __post_init__(self) -> None:
        validate_non_negative(self.current_savings, "current_savings")


@dataclass(frozen=True)
class Scenario:
    scenario_type: ScenarioType
    amount: Decimal
    annual_rate_percent: Decimal | None = None
    tenure_months: int | None = None
    delay_months: int = 3
    include_what_ifs: bool = False

    def __post_init__(self) -> None:
        validate_decimal(self.amount, "amount")
        if self.scenario_type == ScenarioType.INCOME_CHANGE:
            pass
        else:
            validate_non_negative(self.amount, "amount")

        if self.delay_months < 0:
            raise ValueError("delay_months cannot be negative")
        if self.tenure_months is not None and self.tenure_months < 1:
            raise ValueError("tenure_months must be at least 1")
        if self.annual_rate_percent is not None:
            validate_non_negative(self.annual_rate_percent, "annual_rate_percent")

        if self.scenario_type in (
            ScenarioType.ONE_TIME_PURCHASE,
            ScenarioType.NEW_EMI,
        ):
            if self.amount <= ZERO:
                raise ValueError("Purchase amount must be greater than zero")
            if self.annual_rate_percent is None or self.tenure_months is None:
                raise ValueError(
                    "Purchase scenarios require an installment rate and tenure"
                )
        elif (
            self.scenario_type == ScenarioType.NEW_SUBSCRIPTION and self.amount <= ZERO
        ):
            raise ValueError("Subscription amount must be greater than zero")
        elif self.scenario_type == ScenarioType.EXPENSE_CUT and self.amount <= ZERO:
            raise ValueError("Expense cut must be greater than zero")
