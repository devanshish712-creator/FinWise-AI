from decimal import Decimal

import pytest

from finwise.core.emi import build_emi_schedule, calculate_emi
from finwise.core.comparison import compare_scenarios
from finwise.core.metrics import calculate_metrics, compute_health_score
from finwise.core.models import (
    CommitmentKind,
    Expense,
    FinancialProfile,
    Goal,
    IncomeSource,
    RecurringCommitment,
    Scenario,
    ScenarioType,
)
from finwise.core.simulation import ScenarioResult, simulate_scenario


def D(value: str) -> Decimal:
    return Decimal(value)


def test_emi_matches_known_payment() -> None:
    # ₹1,00,000 at 12% annual interest for 12 months.
    assert calculate_emi(D("100000"), D("12"), 12) == D("8884.88")


def test_zero_interest_schedule_reconciles_principal() -> None:
    schedule = build_emi_schedule(D("1000"), D("0"), 3)

    assert schedule.monthly_payment == D("333.33")
    assert schedule.total_interest == D("0.00")
    assert schedule.payments[-1].remaining_principal == D("0.00")
    assert sum((item.principal_paid for item in schedule.payments), D("0")) == D(
        "1000.00"
    )


def test_very_long_tenure_remains_finite_and_reconciles() -> None:
    payment = calculate_emi(D("500000"), D("8"), 1200)
    schedule = build_emi_schedule(D("500000"), D("8"), 1200)

    assert payment.is_finite()
    assert len(schedule.payments) == 1200
    assert schedule.payments[-1].remaining_principal == D("0.00")


def test_invalid_emi_inputs_are_rejected() -> None:
    with pytest.raises(ValueError):
        calculate_emi(D("0"), D("12"), 12)
    with pytest.raises(ValueError):
        calculate_emi(D("1000"), D("-1"), 12)
    with pytest.raises(ValueError):
        calculate_emi(D("1000"), D("12"), 0)


def test_metrics_handle_zero_income_without_dividing_by_zero() -> None:
    metrics = calculate_metrics(
        FinancialProfile(expenses=(Expense("food", D("5000")),))
    )

    assert metrics.savings_rate is None
    assert metrics.expense_to_income_ratio is None
    assert metrics.emi_to_income_ratio is None
    assert metrics.health_score.total == D("0")


def test_compute_health_score_matches_known_component_values() -> None:
    profile = FinancialProfile(
        income_sources=(IncomeSource("salary", D("10000")),),
        expenses=(Expense("essential", D("6000")),),
        commitments=(RecurringCommitment("loan", CommitmentKind.EMI, D("1000")),),
        current_savings=D("12000"),
    )

    metrics = calculate_metrics(profile)
    score = compute_health_score(metrics)

    assert score.savings == D("25")
    assert score.expense_to_income == D("7.5")
    assert score.emi_to_income == D("18.75")
    assert abs(score.emergency_fund - D("50") / D("7")) < D("1e-26")
    assert score.total == D("58.39285714285714285714285714")
    assert score == metrics.health_score


def test_metrics_flag_emi_ratio_above_forty_percent() -> None:
    profile = FinancialProfile(
        income_sources=(IncomeSource("salary", D("50000")),),
        commitments=(RecurringCommitment("loan", CommitmentKind.EMI, D("20001")),),
    )

    metrics = calculate_metrics(profile)

    assert metrics.emi_to_income_ratio == D("20001") / D("50000")
    assert metrics.emi_above_40_percent


def test_empty_profile_has_safe_metrics() -> None:
    metrics = calculate_metrics(FinancialProfile())

    assert metrics.monthly_income == D("0")
    assert metrics.emergency_fund_months is None
    assert D("0") <= metrics.health_score.total <= D("100")


def test_large_purchase_can_drive_balance_negative() -> None:
    profile = FinancialProfile(
        income_sources=(IncomeSource("stipend", D("10000")),),
        expenses=(Expense("living", D("9000")),),
        current_savings=D("1000"),
    )
    scenario = Scenario(
        ScenarioType.ONE_TIME_PURCHASE,
        D("50000"),
        annual_rate_percent=D("12"),
        tenure_months=12,
    )

    results = simulate_scenario(profile, scenario, horizon_months=6)
    upfront = next(result for result in results if result.variant == "pay_upfront")

    assert upfront.first_negative_balance_month == 1
    assert upfront.months[0].closing_balance == D("-48000.00")


def test_simulation_exposes_baseline_upfront_installment_and_delay() -> None:
    scenario = Scenario(
        ScenarioType.ONE_TIME_PURCHASE,
        D("12000"),
        annual_rate_percent=D("12"),
        tenure_months=12,
        delay_months=2,
    )

    results = simulate_scenario(FinancialProfile(), scenario, horizon_months=6)
    by_name = {result.variant: result for result in results}

    assert set(by_name) == {"baseline", "pay_upfront", "installment", "delay_purchase"}
    assert by_name["baseline"].months[0].closing_balance == D("0.00")
    assert by_name["pay_upfront"].months[0].decision_outflow == D("12000.00")
    assert by_name["delay_purchase"].months[0].decision_outflow == D("0.00")
    assert by_name["delay_purchase"].months[2].decision_outflow == D("12000.00")
    assert by_name["installment"].total_interest_paid > D("0")


def test_zero_interest_installment_has_no_interest_cost() -> None:
    scenario = Scenario(
        ScenarioType.ONE_TIME_PURCHASE,
        D("12000"),
        annual_rate_percent=D("0"),
        tenure_months=12,
    )
    results = simulate_scenario(FinancialProfile(), scenario, horizon_months=12)
    installment = next(result for result in results if result.variant == "installment")

    assert installment.total_interest_paid == D("0.00")


def test_goal_contributions_pause_when_cash_is_insufficient() -> None:
    profile = FinancialProfile(
        income_sources=(IncomeSource("salary", D("1000")),),
        expenses=(Expense("needs", D("900")),),
        goals=(Goal("course", D("500"), monthly_contribution=D("200")),),
        current_savings=D("0"),
    )
    scenario = Scenario(
        ScenarioType.NEW_SUBSCRIPTION,
        D("200"),
    )

    results = simulate_scenario(profile, scenario, horizon_months=2)
    proposed = next(result for result in results if result.variant == "proposed")

    assert proposed.months[0].goal_contributions == D("0.00")
    assert proposed.goal_delays[0].actual_completion_month is None
    assert proposed.goal_delays[0].delay_months is None


def test_optional_what_ifs_are_explicit_variants() -> None:
    scenario = Scenario(
        ScenarioType.NEW_SUBSCRIPTION,
        D("500"),
        include_what_ifs=True,
    )

    results = simulate_scenario(FinancialProfile(), scenario, horizon_months=2)

    assert {result.variant for result in results} == {
        "baseline",
        "proposed",
        "delayed",
        "income_minus_10_percent",
        "expenses_plus_10_percent",
    }


def test_invalid_scenario_inputs_are_rejected() -> None:
    with pytest.raises(ValueError):
        Scenario(ScenarioType.ONE_TIME_PURCHASE, D("1000"))
    with pytest.raises(ValueError):
        Scenario(ScenarioType.EXPENSE_CUT, D("-100"))
    with pytest.raises(ValueError):
        simulate_scenario(
            FinancialProfile(),
            Scenario(ScenarioType.INCOME_CHANGE, D("0")),
            25,
        )


def test_expense_cut_only_reduces_variable_expenses() -> None:
    profile = FinancialProfile(
        income_sources=(IncomeSource("salary", D("50000")),),
        expenses=(
            Expense("rent", D("20000"), is_fixed=True),
            Expense("food", D("10000"), is_fixed=False),
        ),
    )
    scenario = Scenario(ScenarioType.EXPENSE_CUT, D("15000"))
    proposed = next(
        result
        for result in simulate_scenario(profile, scenario, horizon_months=1)
        if result.variant == "proposed"
    )

    assert proposed.months[0].living_expenses == D("20000.00")


def test_compare_scenarios_returns_neutral_deltas_from_baseline() -> None:
    scenario = Scenario(
        ScenarioType.ONE_TIME_PURCHASE,
        D("12000"),
        annual_rate_percent=D("12"),
        tenure_months=12,
    )
    results = simulate_scenario(
        FinancialProfile(income_sources=(IncomeSource("salary", D("50000")),)),
        scenario,
        horizon_months=12,
    )

    comparison = compare_scenarios(results[:3])
    by_variant = {row.variant: row for row in comparison.rows}

    assert comparison.baseline_variant == "baseline"
    assert by_variant["baseline"].ending_balance_delta_vs_baseline == D("0.00")
    assert by_variant["pay_upfront"].ending_balance_delta_vs_baseline == D("-12000.00")
    assert by_variant["installment"].total_interest_delta_vs_baseline > D("0")


def test_compare_scenarios_without_baseline_leaves_deltas_unavailable() -> None:
    result = ScenarioResult(
        variant="proposed",
        months=(
            simulate_scenario(
                FinancialProfile(),
                Scenario(ScenarioType.INCOME_CHANGE, D("0")),
                horizon_months=1,
            )[0].months[0],
        ),
        first_negative_balance_month=None,
        minimum_balance=D("0"),
        total_interest_paid=D("0"),
        goal_delays=(),
    )

    comparison = compare_scenarios((result,))

    assert comparison.baseline_variant is None
    assert comparison.rows[0].ending_balance_delta_vs_baseline is None
    assert comparison.rows[0].total_interest_delta_vs_baseline is None


def test_compare_scenarios_rejects_empty_monthly_projection() -> None:
    result = ScenarioResult(
        variant="proposed",
        months=(),
        first_negative_balance_month=None,
        minimum_balance=D("0"),
        total_interest_paid=D("0"),
        goal_delays=(),
    )

    with pytest.raises(ValueError, match="at least one monthly result"):
        compare_scenarios((result,))


def test_compare_scenarios_rejects_empty_too_many_and_duplicate_variants() -> None:
    result = next(
        result
        for result in simulate_scenario(
            FinancialProfile(),
            Scenario(ScenarioType.INCOME_CHANGE, D("0")),
            horizon_months=1,
        )
        if result.variant == "baseline"
    )

    with pytest.raises(ValueError, match="At least one"):
        compare_scenarios(())
    with pytest.raises(ValueError, match="At most four"):
        compare_scenarios((result, result, result, result, result))
    with pytest.raises(ValueError, match="unique"):
        compare_scenarios((result, result))


def test_compare_scenarios_requires_matching_projection_horizons() -> None:
    results = simulate_scenario(
        FinancialProfile(),
        Scenario(ScenarioType.INCOME_CHANGE, D("0")),
        horizon_months=2,
    )
    baseline, proposed = results[:2]
    one_month_proposed = ScenarioResult(
        variant="proposed",
        months=proposed.months[:1],
        first_negative_balance_month=None,
        minimum_balance=D("0"),
        total_interest_paid=D("0"),
        goal_delays=(),
    )

    with pytest.raises(ValueError, match="matching projection horizons"):
        compare_scenarios((baseline, one_month_proposed))
