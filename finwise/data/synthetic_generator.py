"""Deterministic generator for synthetic Indian financial personas."""

import random
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finwise.core.emi import calculate_emi
from finwise.core.models import (
    CommitmentKind,
    Expense,
    FinancialProfile,
    Goal,
    IncomeSource,
    RecurringCommitment,
)
from finwise.data.history import HistoryKind, MonthlyHistoryEntry

_GROUPS = ("student", "fresher", "professional")
_GENDERS = ("woman", "man", "nonbinary", "not_specified")
_CITIES = ("metro", "tier_2", "tier_3")


@dataclass(frozen=True)
class SyntheticPersona:
    display_name: str
    persona_type: str
    synthetic_gender: str
    city_type: str
    profile: FinancialProfile
    history: tuple[MonthlyHistoryEntry, ...]
    irregular_income: bool
    high_debt: bool


def generate_personas(
    count: int = 36,
    seed: int = 2026,
    as_of: date | None = None,
) -> tuple[SyntheticPersona, ...]:
    """Generate 30+ fictional personas with 12 months of categorized history."""
    if count < 30:
        raise ValueError("count must be at least 30")
    rng = random.Random(seed)
    current_month = (as_of or date.today()).replace(day=1)
    personas: list[SyntheticPersona] = []

    for index in range(count):
        persona_type = _GROUPS[index % len(_GROUPS)]
        city_type = rng.choice(_CITIES)
        gender = rng.choice(_GENDERS)
        irregular_income = index % 12 == 0
        high_debt = index % 12 == 1
        income_sources = _income_sources(persona_type, rng, index)
        total_income = sum(
            (item.monthly_amount for item in income_sources), Decimal("0")
        )
        expenses = _expenses(persona_type, city_type, total_income, rng)
        commitments = _commitments(total_income, high_debt, rng, index)
        goals = _goals(persona_type, total_income, rng)
        savings = (total_income * Decimal(str(rng.uniform(0.2, 1.8)))).quantize(
            Decimal("0.01")
        )
        profile = FinancialProfile(
            income_sources=tuple(income_sources),
            expenses=tuple(expenses),
            commitments=tuple(commitments),
            goals=tuple(goals),
            current_savings=savings,
        )
        history = _history(
            current_month,
            income_sources,
            expenses,
            commitments,
            irregular_income,
            rng,
        )
        personas.append(
            SyntheticPersona(
                display_name=f"Synthetic {index + 1:03d} - {persona_type.title()}",
                persona_type=persona_type,
                synthetic_gender=gender,
                city_type=city_type,
                profile=profile,
                history=history,
                irregular_income=irregular_income,
                high_debt=high_debt,
            )
        )
    return tuple(personas)


def _income_sources(
    persona_type: str, rng: random.Random, index: int
) -> list[IncomeSource]:
    if persona_type == "student":
        monthly_base = rng.randint(9000, 22000)
        label = "stipend"
    elif persona_type == "fresher":
        monthly_base = rng.randint(26000, 58000)
        label = "salary"
    else:
        monthly_base = rng.randint(62000, 145000)
        label = "salary"

    sources = [IncomeSource(label, Decimal(monthly_base))]
    if index % 4 == 0:
        extra = Decimal(rng.randint(1000, 9000))
        sources.append(IncomeSource("freelance", extra))
    return sources


def _expenses(
    persona_type: str,
    city_type: str,
    income: Decimal,
    rng: random.Random,
) -> list[Expense]:
    rent_shares = {
        "student": {
            "metro": (0.25, 0.35),
            "tier_2": (0.18, 0.28),
            "tier_3": (0.12, 0.22),
        },
        "fresher": {
            "metro": (0.25, 0.33),
            "tier_2": (0.18, 0.27),
            "tier_3": (0.14, 0.23),
        },
        "professional": {
            "metro": (0.20, 0.30),
            "tier_2": (0.16, 0.25),
            "tier_3": (0.12, 0.22),
        },
    }
    lifestyle_shares = {
        "student": {
            "food": (0.18, 0.24),
            "transport": (0.04, 0.07),
            "utilities": (0.04, 0.06),
            "personal": (0.03, 0.07),
        },
        "fresher": {
            "food": (0.13, 0.19),
            "transport": (0.05, 0.08),
            "utilities": (0.03, 0.05),
            "personal": (0.04, 0.08),
        },
        "professional": {
            "food": (0.11, 0.17),
            "transport": (0.04, 0.08),
            "utilities": (0.03, 0.06),
            "personal": (0.05, 0.10),
        },
    }
    rent = _amount_for_share(income, rent_shares[persona_type][city_type], rng)
    shares = lifestyle_shares[persona_type]
    return [
        Expense("rent", rent, is_fixed=True),
        Expense("food", _amount_for_share(income, shares["food"], rng)),
        Expense("transport", _amount_for_share(income, shares["transport"], rng)),
        Expense(
            "utilities",
            _amount_for_share(income, shares["utilities"], rng),
            is_fixed=True,
        ),
        Expense(
            "personal",
            _amount_for_share(income, shares["personal"], rng),
            is_essential=False,
        ),
    ]


def _amount_for_share(
    income: Decimal,
    share_range: tuple[float, float],
    rng: random.Random,
) -> Decimal:
    share = Decimal(str(rng.uniform(*share_range)))
    return (income * share).quantize(Decimal("0.01"))


def _commitments(
    income: Decimal,
    high_debt: bool,
    rng: random.Random,
    index: int,
) -> list[RecurringCommitment]:
    subscriptions = [
        RecurringCommitment(
            name="Mobile plan",
            kind=CommitmentKind.SUBSCRIPTION,
            monthly_amount=Decimal(rng.randint(250, 800)),
        )
    ]
    if index % 2 == 0:
        subscriptions.append(
            RecurringCommitment(
                name="Streaming",
                kind=CommitmentKind.SUBSCRIPTION,
                monthly_amount=Decimal(rng.randint(150, 500)),
            )
        )

    if high_debt:
        principal = income * Decimal("9.5")
        rate = Decimal("16")
        tenure = 24
        emi = calculate_emi(principal, rate, tenure)
        subscriptions.append(
            RecurringCommitment(
                name="Education or vehicle EMI",
                kind=CommitmentKind.EMI,
                monthly_amount=emi,
                remaining_months=tenure,
                principal=principal,
                annual_rate_percent=rate,
            )
        )
    elif index % 4 == 2:
        principal = income * Decimal("4")
        rate = Decimal("14")
        tenure = 36
        subscriptions.append(
            RecurringCommitment(
                name="Personal EMI",
                kind=CommitmentKind.EMI,
                monthly_amount=calculate_emi(principal, rate, tenure),
                remaining_months=tenure,
                principal=principal,
                annual_rate_percent=rate,
            )
        )
    return subscriptions


def _goals(persona_type: str, income: Decimal, rng: random.Random) -> list[Goal]:
    target_multiplier = Decimal("4") if persona_type == "student" else Decimal("8")
    target = income * target_multiplier
    contribution = income * Decimal(str(rng.uniform(0.05, 0.12)))
    return [
        Goal(
            name="Emergency buffer",
            target_amount=target,
            current_amount=target * Decimal(str(rng.uniform(0.05, 0.4))),
            monthly_contribution=contribution,
            priority=1,
            deadline_month=12,
        ),
        Goal(
            name="Skill development",
            target_amount=income * Decimal("2"),
            current_amount=income * Decimal("0.1"),
            monthly_contribution=income * Decimal("0.03"),
            priority=2,
            deadline_month=18,
        ),
    ]


def _history(
    current_month: date,
    income_sources: list[IncomeSource],
    expenses: list[Expense],
    commitments: list[RecurringCommitment],
    irregular_income: bool,
    rng: random.Random,
) -> tuple[MonthlyHistoryEntry, ...]:
    entries: list[MonthlyHistoryEntry] = []
    for month_offset in range(11, -1, -1):
        year, month = _month_subtract(
            current_month.year, current_month.month, month_offset
        )
        record_date = date(year, month, 1)
        income_variation = (
            rng.uniform(0.68, 1.32) if irregular_income else rng.uniform(0.94, 1.06)
        )
        for source in income_sources:
            amount = (source.monthly_amount * Decimal(str(income_variation))).quantize(
                Decimal("0.01")
            )
            entries.append(
                MonthlyHistoryEntry(
                    record_date, HistoryKind.INCOME, source.name, amount
                )
            )

        for expense in expenses:
            variation = (
                rng.uniform(0.82, 1.22)
                if not expense.is_fixed
                else rng.uniform(0.98, 1.02)
            )
            amount = (expense.monthly_amount * Decimal(str(variation))).quantize(
                Decimal("0.01")
            )
            entries.append(
                MonthlyHistoryEntry(
                    record_date,
                    HistoryKind.EXPENSE,
                    expense.category,
                    amount,
                )
            )
        for commitment in commitments:
            entries.append(
                MonthlyHistoryEntry(
                    record_date,
                    HistoryKind.EXPENSE,
                    commitment.name,
                    commitment.monthly_amount,
                )
            )
    return tuple(entries)


def _month_subtract(year: int, month: int, months_back: int) -> tuple[int, int]:
    absolute_month = year * 12 + month - 1 - months_back
    result_year, zero_based_month = divmod(absolute_month, 12)
    return result_year, zero_based_month + 1
