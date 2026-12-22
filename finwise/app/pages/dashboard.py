"""Financial health dashboard with transparent metric and projection charts."""

from decimal import Decimal

import pandas as pd
import plotly.express as px
import streamlit as st

from finwise.app.common import (
    active_profile,
    format_inr,
    render_safety_notice,
)
from finwise.app.runtime import get_repository
from finwise.core.metrics import calculate_metrics
from finwise.core.models import FinancialProfile, Scenario, ScenarioType
from finwise.core.simulation import ScenarioResult, simulate_scenario


def _ratio(value: Decimal | None) -> str:
    return "Not available" if value is None else f"{value:.1%}"


def _baseline(profile: FinancialProfile) -> ScenarioResult:
    baseline_scenario = Scenario(
        scenario_type=ScenarioType.INCOME_CHANGE,
        amount=Decimal("0"),
    )
    return next(
        result
        for result in simulate_scenario(profile, baseline_scenario, 12)
        if result.variant == "baseline"
    )


def main() -> None:
    st.title("Financial health dashboard")
    render_safety_notice()
    current = active_profile(get_repository())
    if current is None:
        return
    _, profile = current
    metrics = calculate_metrics(profile)

    st.subheader("Monthly snapshot")
    columns = st.columns(4)
    columns[0].metric("Monthly income", format_inr(metrics.monthly_income))
    columns[1].metric(
        "Expense-to-income",
        _ratio(metrics.expense_to_income_ratio),
    )
    columns[2].metric("Savings rate", _ratio(metrics.savings_rate))
    columns[3].metric(
        "EMI-to-income",
        _ratio(metrics.emi_to_income_ratio),
        "Above 40% threshold" if metrics.emi_above_40_percent else None,
        delta_color="off",
    )

    emergency = (
        "Not available"
        if metrics.emergency_fund_months is None
        else f"{metrics.emergency_fund_months:.1f} months"
    )
    st.metric("Emergency fund coverage", emergency)
    st.subheader("Transparent health score")
    score = metrics.health_score
    st.metric("Health score (0–100)", f"{score.total:.0f}")
    st.caption(
        "Heuristic breakdown: savings rate / 25, expense-to-income / 25, "
        "EMI-to-income / 25, emergency fund / 25. This is an educational "
        "indicator, not a financial rating."
    )
    score_frame = pd.DataFrame(
        [
            {"Component": "Savings rate", "Points": float(score.savings)},
            {
                "Component": "Expense-to-income",
                "Points": float(score.expense_to_income),
            },
            {"Component": "EMI-to-income", "Points": float(score.emi_to_income)},
            {"Component": "Emergency fund", "Points": float(score.emergency_fund)},
        ]
    )
    st.dataframe(score_frame, hide_index=True, width="stretch")

    left, right = st.columns(2)
    with left:
        st.subheader("Monthly expense breakdown")
        categories = [
            {"Category": expense.category, "Amount": float(expense.monthly_amount)}
            for expense in profile.expenses
            if expense.monthly_amount > 0
        ]
        categories.extend(
            {
                "Category": commitment.name,
                "Amount": float(commitment.monthly_amount),
            }
            for commitment in profile.commitments
            if commitment.monthly_amount > 0
        )
        if categories:
            figure = px.pie(
                pd.DataFrame(categories),
                names="Category",
                values="Amount",
                hole=0.45,
            )
            st.plotly_chart(figure, width="stretch")
        else:
            st.caption("No expenses or commitments are entered yet.")

    with right:
        st.subheader("12-month baseline cash-flow projection")
        baseline = _baseline(profile)
        cashflow_frame = pd.DataFrame(
            [
                {
                    "Month": item.month,
                    "Liquid balance (₹)": float(item.closing_balance),
                }
                for item in baseline.months
            ]
        )
        figure = px.line(
            cashflow_frame,
            x="Month",
            y="Liquid balance (₹)",
            markers=True,
        )
        figure.add_hline(y=0, line_dash="dash", line_color="red")
        st.plotly_chart(figure, width="stretch")

    st.subheader("Goal progress")
    if profile.goals:
        goals_frame = pd.DataFrame(
            [
                {
                    "Goal": goal.name,
                    "Saved (₹)": float(goal.current_amount),
                    "Remaining (₹)": float(goal.target_amount - goal.current_amount),
                    "Target (₹)": float(goal.target_amount),
                }
                for goal in profile.goals
            ]
        )
        figure = px.bar(
            goals_frame,
            x="Goal",
            y=["Saved (₹)", "Remaining (₹)"],
            barmode="stack",
        )
        st.plotly_chart(figure, width="stretch")
    else:
        st.caption("Add a savings goal to see progress here.")


if __name__ == "__main__":
    main()
