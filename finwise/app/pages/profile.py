"""Financial profile selection and entry page."""

from decimal import Decimal

import streamlit as st

from finwise.app.common import active_profile, format_inr, render_safety_notice
from finwise.app.runtime import get_repository
from finwise.core.models import (
    CommitmentKind,
    Expense,
    FinancialProfile,
    Goal,
    IncomeSource,
    RecurringCommitment,
)


def _decimal(value: int | float) -> Decimal:
    return Decimal(str(value))


def main() -> None:
    st.title("Financial profile")
    render_safety_notice()
    repository = get_repository()

    st.subheader("Create a profile")
    st.caption(
        "Enter synthetic or demo values only in this prototype. "
        "Zero-valued optional fields are ignored."
    )
    with st.form("profile_form"):
        display_name = st.text_input("Profile name", value="My demo profile")
        primary_income = st.number_input(
            "Primary monthly income (₹)", min_value=0, step=1000, value=40000
        )
        secondary_income = st.number_input(
            "Other monthly income (₹)", min_value=0, step=1000, value=0
        )
        current_savings = st.number_input(
            "Current liquid savings (₹)", min_value=0, step=1000, value=25000
        )

        st.markdown("**Monthly expenses**")
        expense_columns = st.columns(3)
        rent = expense_columns[0].number_input(
            "Rent (₹)", min_value=0, step=500, value=10000
        )
        food = expense_columns[1].number_input(
            "Food (₹)", min_value=0, step=500, value=7000
        )
        transport = expense_columns[2].number_input(
            "Transport (₹)", min_value=0, step=500, value=2000
        )
        utilities = expense_columns[0].number_input(
            "Utilities (₹)", min_value=0, step=500, value=1500
        )
        personal = expense_columns[1].number_input(
            "Personal / discretionary (₹)", min_value=0, step=500, value=2500
        )

        st.markdown("**Recurring commitments**")
        commitment_columns = st.columns(3)
        subscription = commitment_columns[0].number_input(
            "Subscriptions (₹/month)", min_value=0, step=100, value=500
        )
        emi_amount = commitment_columns[1].number_input(
            "Existing EMI (₹/month)", min_value=0, step=500, value=0
        )
        emi_principal = commitment_columns[2].number_input(
            "EMI principal remaining (₹)",
            min_value=0,
            step=5000,
            value=0,
        )
        emi_rate = commitment_columns[0].number_input(
            "EMI annual rate (%)", min_value=0.0, step=0.5, value=0.0
        )
        emi_tenure = commitment_columns[1].number_input(
            "EMI months remaining", min_value=0, step=1, value=0
        )

        st.markdown("**Savings goal**")
        goal_columns = st.columns(3)
        goal_target = goal_columns[0].number_input(
            "Goal target (₹)", min_value=0, step=5000, value=50000
        )
        goal_current = goal_columns[1].number_input(
            "Already saved for goal (₹)", min_value=0, step=1000, value=5000
        )
        goal_contribution = goal_columns[2].number_input(
            "Planned monthly contribution (₹)",
            min_value=0,
            step=500,
            value=2500,
        )
        submitted = st.form_submit_button("Save profile", type="primary")

    if submitted:
        if not display_name.strip():
            st.error("Enter a profile name.")
            return
        if goal_current > goal_target:
            st.error("Goal savings cannot exceed the goal target.")
            return
        if emi_amount > 0 and (emi_principal <= 0 or emi_tenure <= 0):
            st.error("An EMI requires a positive remaining principal and tenure.")
            return

        incomes = []
        if primary_income > 0:
            incomes.append(IncomeSource("Primary income", _decimal(primary_income)))
        if secondary_income > 0:
            incomes.append(IncomeSource("Other income", _decimal(secondary_income)))
        expenses = (
            Expense("Rent", _decimal(rent), is_fixed=True),
            Expense("Food", _decimal(food)),
            Expense("Transport", _decimal(transport)),
            Expense("Utilities", _decimal(utilities), is_fixed=True),
            Expense("Personal", _decimal(personal), is_essential=False),
        )
        commitments = []
        if subscription > 0:
            commitments.append(
                RecurringCommitment(
                    "Subscriptions",
                    CommitmentKind.SUBSCRIPTION,
                    _decimal(subscription),
                )
            )
        if emi_amount > 0:
            commitments.append(
                RecurringCommitment(
                    name="Existing EMI",
                    kind=CommitmentKind.EMI,
                    monthly_amount=_decimal(emi_amount),
                    remaining_months=int(emi_tenure),
                    principal=_decimal(emi_principal),
                    annual_rate_percent=_decimal(emi_rate),
                )
            )
        goals = (
            (
                Goal(
                    "Primary goal",
                    _decimal(goal_target),
                    current_amount=_decimal(goal_current),
                    monthly_contribution=_decimal(goal_contribution),
                    priority=1,
                    deadline_month=12,
                ),
            )
            if goal_target > 0
            else ()
        )
        try:
            profile = FinancialProfile(
                income_sources=tuple(incomes),
                expenses=expenses,
                commitments=tuple(commitments),
                goals=goals,
                current_savings=_decimal(current_savings),
            )
        except ValueError as error:
            st.error(str(error))
            return

        profile_id = repository.save_profile(profile, display_name.strip())
        st.session_state["pending_profile_id"] = profile_id
        st.success("Profile saved.")
        st.rerun()

    current = active_profile(repository)
    if current is None:
        return
    profile_id, profile = current
    st.subheader("Selected profile")
    st.caption(f"Profile ID {profile_id} · currency INR (₹)")
    col1, col2, col3 = st.columns(3)
    col1.metric(
        "Monthly income",
        format_inr(
            sum(
                (item.monthly_amount for item in profile.income_sources),
                Decimal("0"),
            )
        ),
    )
    col2.metric(
        "Monthly expenses",
        format_inr(
            sum(
                (item.monthly_amount for item in profile.expenses),
                Decimal("0"),
            )
        ),
    )
    col3.metric("Liquid savings", format_inr(profile.current_savings))


if __name__ == "__main__":
    main()
