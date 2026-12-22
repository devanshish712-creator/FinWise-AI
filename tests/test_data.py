from datetime import date
from decimal import Decimal

import pytest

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
from finwise.core.metrics import calculate_metrics
from finwise.core.simulation import simulate_scenario
from finwise.data.database import Database
from finwise.data.history import HistoryKind
from finwise.data.repository import FinanceRepository
from finwise.data.synthetic_generator import generate_personas


def D(value: str) -> Decimal:
    return Decimal(value)


def test_generator_creates_30_personas_with_12_months_of_history() -> None:
    personas = generate_personas(count=30, seed=12, as_of=date(2025, 12, 15))

    assert len(personas) == 30
    assert {persona.persona_type for persona in personas} == {
        "student",
        "fresher",
        "professional",
    }
    assert any(persona.irregular_income for persona in personas)
    high_debt_personas = [persona for persona in personas if persona.high_debt]
    assert high_debt_personas
    assert all(
        calculate_metrics(persona.profile).emi_above_40_percent
        for persona in high_debt_personas
    )
    assert all(
        calculate_metrics(persona.profile).expense_to_income_ratio < D("0.96")
        for persona in personas
        if not persona.high_debt
    )
    for persona in personas:
        months = {entry.record_date for entry in persona.history}
        assert len(months) == 12
        assert any(entry.kind == HistoryKind.INCOME for entry in persona.history)
        assert any(entry.kind == HistoryKind.EXPENSE for entry in persona.history)


def test_generator_is_repeatable_for_same_seed_and_date() -> None:
    first = generate_personas(count=30, seed=4, as_of=date(2025, 6, 1))
    second = generate_personas(count=30, seed=4, as_of=date(2025, 6, 1))

    assert first == second


def test_generator_rejects_fewer_than_30_personas() -> None:
    with pytest.raises(ValueError):
        generate_personas(count=29)


def test_user_account_creation_and_login() -> None:
    database = Database("sqlite://")
    database.create_schema()
    repository = FinanceRepository(database)

    try:
        user_id = repository.create_user(
            "  TestUser  ",
            "secure-pass",
            "Test User",
        )
        assert repository.authenticate_user("testuser", "secure-pass") == (
            user_id,
            "Test User",
        )
        assert repository.authenticate_user("testuser", "wrong-pass") is None
        with pytest.raises(ValueError):
            repository.create_user("testuser", "another-pass", "Duplicate")
    finally:
        database.dispose()


def test_profile_history_and_scenario_result_round_trip() -> None:
    database = Database("sqlite://")
    database.create_schema()
    repository = FinanceRepository(database)
    profile = FinancialProfile(
        income_sources=(IncomeSource("salary", D("60000")),),
        expenses=(Expense("rent", D("20000"), is_fixed=True),),
        commitments=(
            RecurringCommitment(
                "phone",
                CommitmentKind.SUBSCRIPTION,
                D("500"),
                remaining_months=12,
            ),
        ),
        goals=(
            Goal(
                "course",
                D("30000"),
                current_amount=D("5000"),
                monthly_contribution=D("2500"),
            ),
        ),
        current_savings=D("10000"),
    )
    persona = generate_personas(count=30, seed=2, as_of=date(2025, 6, 1))[0]

    try:
        profile_id = repository.save_profile(
            profile,
            "Synthetic test profile",
            persona_type=persona.persona_type,
            synthetic_gender=persona.synthetic_gender,
            city_type=persona.city_type,
            history=persona.history,
        )
        assert repository.get_profile(profile_id) == profile
        assert repository.list_profiles()[0].display_name == "Synthetic test profile"
        assert repository.get_history(profile_id) == tuple(
            sorted(
                persona.history,
                key=lambda entry: (
                    entry.record_date,
                    entry.kind.value,
                    entry.category,
                ),
            )
        )

        scenario = Scenario(
            ScenarioType.ONE_TIME_PURCHASE,
            D("12000"),
            annual_rate_percent=D("12"),
            tenure_months=12,
        )
        scenario_id = repository.save_scenario(profile_id, scenario)
        assert repository.get_scenario(scenario_id) == scenario
        expected = simulate_scenario(profile, scenario, horizon_months=6)[1]
        run_id = repository.save_scenario_result(scenario_id, expected)

        assert repository.get_scenario_result(run_id) == expected
        summaries = repository.list_scenario_runs(profile_id)
        assert len(summaries) == 1
        assert summaries[0].scenario_type == ScenarioType.ONE_TIME_PURCHASE.value
        assert summaries[0].variant == "pay_upfront"
    finally:
        database.dispose()


def test_repository_reports_missing_profile_and_scenario() -> None:
    database = Database("sqlite://")
    database.create_schema()
    repository = FinanceRepository(database)
    scenario = Scenario(
        ScenarioType.ONE_TIME_PURCHASE,
        D("1000"),
        annual_rate_percent=D("0"),
        tenure_months=1,
    )

    try:
        with pytest.raises(LookupError):
            repository.save_scenario(999, scenario)
        with pytest.raises(LookupError):
            repository.save_scenario_result(
                999,
                simulate_scenario(FinancialProfile(), scenario, horizon_months=1)[0],
            )
    finally:
        database.dispose()
