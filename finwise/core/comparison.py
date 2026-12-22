"""Neutral comparison summaries for deterministic scenario results."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from finwise.core.simulation import GoalDelay, ScenarioResult


@dataclass(frozen=True)
class ScenarioComparisonRow:
    variant: str
    ending_balance: Decimal
    minimum_balance: Decimal
    first_negative_balance_month: int | None
    total_interest_paid: Decimal
    goal_delays: tuple[GoalDelay, ...]
    ending_balance_delta_vs_baseline: Decimal | None
    total_interest_delta_vs_baseline: Decimal | None


@dataclass(frozen=True)
class ScenarioComparison:
    baseline_variant: str | None
    rows: tuple[ScenarioComparisonRow, ...]


def compare_scenarios(
    results: Sequence[ScenarioResult],
) -> ScenarioComparison:
    """Build neutral side-by-side metrics for one to four scenario variants.

    Deltas are included only when a baseline variant is supplied. This function
    describes trade-offs; it does not rank or recommend a variant.
    """
    if not results:
        raise ValueError("At least one scenario result is required")
    if len(results) > 4:
        raise ValueError("At most four scenario results can be compared")

    variants = [result.variant for result in results]
    if len(set(variants)) != len(variants):
        raise ValueError("Scenario result variants must be unique")

    horizons = {len(result.months) for result in results}
    if 0 in horizons:
        raise ValueError(
            "Every scenario result must contain at least one monthly result"
        )
    if len(horizons) != 1:
        raise ValueError("Scenario results must have matching projection horizons")

    baseline = next(
        (result for result in results if result.variant == "baseline"),
        None,
    )
    baseline_ending = baseline.months[-1].closing_balance if baseline else None
    baseline_interest = baseline.total_interest_paid if baseline else None

    rows = tuple(
        ScenarioComparisonRow(
            variant=result.variant,
            ending_balance=result.months[-1].closing_balance,
            minimum_balance=result.minimum_balance,
            first_negative_balance_month=result.first_negative_balance_month,
            total_interest_paid=result.total_interest_paid,
            goal_delays=result.goal_delays,
            ending_balance_delta_vs_baseline=(
                result.months[-1].closing_balance - baseline_ending
                if baseline_ending is not None
                else None
            ),
            total_interest_delta_vs_baseline=(
                result.total_interest_paid - baseline_interest
                if baseline_interest is not None
                else None
            ),
        )
        for result in results
    )
    return ScenarioComparison(
        baseline_variant=baseline.variant if baseline is not None else None,
        rows=rows,
    )
