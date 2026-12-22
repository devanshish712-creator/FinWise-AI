"""Deterministic monthly cash-flow scenario simulation."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING

from finwise.core.emi import EMISchedule, build_emi_schedule
from finwise.core.models import (
    FinancialProfile,
    Goal,
    Scenario,
    ScenarioType,
)
from finwise.core.money import ZERO, round_money


@dataclass(frozen=True)
class MonthlyResult:
    month: int
    income: Decimal
    living_expenses: Decimal
    commitment_payments: Decimal
    decision_outflow: Decimal
    goal_contributions: Decimal
    closing_balance: Decimal
    goal_progress: tuple[tuple[str, Decimal], ...]


@dataclass(frozen=True)
class GoalDelay:
    goal_name: str
    planned_completion_month: int | None
    actual_completion_month: int | None
    delay_months: int | None


@dataclass(frozen=True)
class ScenarioResult:
    variant: str
    months: tuple[MonthlyResult, ...]
    first_negative_balance_month: int | None
    minimum_balance: Decimal
    total_interest_paid: Decimal
    goal_delays: tuple[GoalDelay, ...]


@dataclass(frozen=True)
class _Plan:
    name: str
    mode: str
    start_month: int = 1
    stress: str | None = None


def simulate_scenario(
    profile: FinancialProfile,
    scenario: Scenario,
    horizon_months: int = 12,
) -> tuple[ScenarioResult, ...]:
    """Simulate baseline and decision variants over a 1–24 month horizon.

    Goal contributions are funded only from cash available after obligations.
    Scenario interest is the total interest over the proposed loan term, even
    when some repayments fall beyond the selected cash-flow horizon.
    """
    if not 1 <= horizon_months <= 24:
        raise ValueError("horizon_months must be between 1 and 24")

    plans = _build_plans(scenario)
    return tuple(
        _simulate_plan(profile, scenario, horizon_months, plan) for plan in plans
    )


def _build_plans(scenario: Scenario) -> tuple[_Plan, ...]:
    purchase = scenario.scenario_type in (
        ScenarioType.ONE_TIME_PURCHASE,
        ScenarioType.NEW_EMI,
    )
    delay_start = scenario.delay_months + 1
    if purchase:
        primary_mode = (
            "installment"
            if scenario.scenario_type == ScenarioType.NEW_EMI
            else "upfront"
        )
        delayed_mode = (
            "delayed_installment"
            if scenario.scenario_type == ScenarioType.NEW_EMI
            else "delayed"
        )
        plans = [
            _Plan("baseline", "none"),
            _Plan("pay_upfront", "upfront"),
            _Plan("installment", "installment"),
            _Plan("delay_purchase", delayed_mode, delay_start),
        ]
    else:
        primary_mode = "proposed"
        plans = [
            _Plan("baseline", "none"),
            _Plan("proposed", "proposed"),
            _Plan("delayed", "proposed", delay_start),
        ]

    if scenario.include_what_ifs:
        plans.extend(
            (
                _Plan("income_minus_10_percent", primary_mode, 1, "income_down"),
                _Plan("expenses_plus_10_percent", primary_mode, 1, "expenses_up"),
            )
        )
    return tuple(plans)


def _simulate_plan(
    profile: FinancialProfile,
    scenario: Scenario,
    horizon_months: int,
    plan: _Plan,
) -> ScenarioResult:
    schedule = _create_schedule(scenario)
    income_base = sum((item.monthly_amount for item in profile.income_sources), ZERO)
    expenses_base = sum((item.monthly_amount for item in profile.expenses), ZERO)
    variable_expenses = sum(
        (item.monthly_amount for item in profile.expenses if not item.is_fixed), ZERO
    )
    balance = profile.current_savings
    goal_progress = {goal.name: goal.current_amount for goal in profile.goals}
    completion_months: dict[str, int | None] = {
        goal.name: (0 if goal.current_amount >= goal.target_amount else None)
        for goal in profile.goals
    }
    results: list[MonthlyResult] = []
    interest_total = (
        schedule.total_interest
        if plan.mode
        in (
            "installment",
            "delayed_installment",
        )
        else ZERO
    )

    for month in range(1, horizon_months + 1):
        active = month >= plan.start_month
        income = income_base
        living_expenses = expenses_base
        commitment_payments = sum(
            (
                commitment.monthly_amount
                for commitment in profile.commitments
                if commitment.remaining_months is None
                or month <= commitment.remaining_months
            ),
            ZERO,
        )
        decision_outflow = ZERO

        if plan.stress == "income_down":
            income *= Decimal("0.90")
        elif plan.stress == "expenses_up":
            living_expenses *= Decimal("1.10")

        if active:
            if (
                scenario.scenario_type == ScenarioType.NEW_SUBSCRIPTION
                and plan.mode == "proposed"
            ):
                living_expenses += scenario.amount
            elif (
                scenario.scenario_type == ScenarioType.INCOME_CHANGE
                and plan.mode == "proposed"
            ):
                income += scenario.amount
            elif (
                scenario.scenario_type == ScenarioType.EXPENSE_CUT
                and plan.mode == "proposed"
            ):
                living_expenses -= min(scenario.amount, variable_expenses)

            if plan.mode in ("upfront", "delayed") and month == plan.start_month:
                decision_outflow = scenario.amount
            elif plan.mode in ("installment", "delayed_installment"):
                payment_index = month - plan.start_month
                if (
                    active
                    and schedule is not None
                    and 0 <= payment_index < len(schedule.payments)
                ):
                    commitment_payments += schedule.payments[payment_index].payment

        available = (
            balance + income - living_expenses - commitment_payments - decision_outflow
        )
        contribution_total = ZERO
        for goal in sorted(profile.goals, key=lambda item: (item.priority, item.name)):
            progress = goal_progress[goal.name]
            remaining = goal.target_amount - progress
            contribution = min(
                goal.monthly_contribution,
                remaining,
                max(ZERO, available),
            )
            contribution = round_money(contribution)
            available -= contribution
            contribution_total += contribution
            goal_progress[goal.name] = round_money(progress + contribution)
            if (
                completion_months[goal.name] is None
                and goal_progress[goal.name] >= goal.target_amount
            ):
                completion_months[goal.name] = month

        balance = round_money(available)
        results.append(
            MonthlyResult(
                month=month,
                income=round_money(income),
                living_expenses=round_money(living_expenses),
                commitment_payments=round_money(commitment_payments),
                decision_outflow=round_money(decision_outflow),
                goal_contributions=round_money(contribution_total),
                closing_balance=balance,
                goal_progress=tuple(
                    (goal.name, goal_progress[goal.name]) for goal in profile.goals
                ),
            )
        )

    negative_month = next(
        (item.month for item in results if item.closing_balance < ZERO), None
    )
    delays = tuple(
        _goal_delay(goal, completion_months[goal.name]) for goal in profile.goals
    )
    return ScenarioResult(
        variant=plan.name,
        months=tuple(results),
        first_negative_balance_month=negative_month,
        minimum_balance=min(
            (item.closing_balance for item in results), default=balance
        ),
        total_interest_paid=round_money(interest_total),
        goal_delays=delays,
    )


def _create_schedule(scenario: Scenario) -> EMISchedule | None:
    if (
        scenario.scenario_type
        not in (ScenarioType.ONE_TIME_PURCHASE, ScenarioType.NEW_EMI)
        or scenario.annual_rate_percent is None
        or scenario.tenure_months is None
    ):
        return None
    return build_emi_schedule(
        scenario.amount, scenario.annual_rate_percent, scenario.tenure_months
    )


def _goal_delay(goal: Goal, actual_month: int | None) -> GoalDelay:
    remaining = goal.target_amount - goal.current_amount
    if remaining <= ZERO:
        planned_month: int | None = 0
    elif goal.monthly_contribution <= ZERO:
        planned_month = None
    else:
        planned_month = int(
            (remaining / goal.monthly_contribution).to_integral_value(
                rounding=ROUND_CEILING
            )
        )
    delay = (
        max(0, actual_month - planned_month)
        if actual_month is not None and planned_month is not None
        else None
    )
    return GoalDelay(
        goal_name=goal.name,
        planned_completion_month=planned_month,
        actual_completion_month=actual_month,
        delay_months=delay,
    )
