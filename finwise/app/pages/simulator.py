"""Scenario simulator page for purchase and monthly decision inputs."""

from decimal import Decimal
import os

import pandas as pd
import plotly.express as px
import streamlit as st

from finwise.app.common import (
    active_profile,
    format_inr,
    render_explanation,
    render_safety_notice,
)
from finwise.app.runtime import get_explanation_service, get_repository
from finwise.core.models import Scenario, ScenarioType
from finwise.core.simulation import ScenarioResult, simulate_scenario

_SCENARIO_LABELS = {
    "One-time purchase": ScenarioType.ONE_TIME_PURCHASE,
    "New subscription": ScenarioType.NEW_SUBSCRIPTION,
    "New EMI": ScenarioType.NEW_EMI,
    "Income change": ScenarioType.INCOME_CHANGE,
    "Expense cut": ScenarioType.EXPENSE_CUT,
}


def _result_table(results: tuple[ScenarioResult, ...]) -> pd.DataFrame:
    rows = []
    for result in results:
        delays = [
            f"{item.goal_name}: "
            + (
                f"{item.delay_months} months"
                if item.delay_months is not None
                else "not reached within horizon"
            )
            for item in result.goal_delays
        ]
        rows.append(
            {
                "Variant": result.variant.replace("_", " ").title(),
                "Minimum balance": format_inr(result.minimum_balance),
                "First negative month": result.first_negative_balance_month or "None",
                "Total loan interest": format_inr(result.total_interest_paid),
                "Goal delays": "; ".join(delays) if delays else "No goals entered",
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    st.title("Scenario simulator")
    render_safety_notice()
    repository = get_repository()
    current = active_profile(repository)
    if current is None:
        return
    profile_id, profile = current

    with st.form("scenario_form"):
        scenario_label = st.selectbox("Decision type", list(_SCENARIO_LABELS))
        scenario_type = _SCENARIO_LABELS[scenario_label]
        if scenario_type == ScenarioType.INCOME_CHANGE:
            amount = st.number_input(
                "Monthly income change (₹; negative means a reduction)",
                min_value=-1000000,
                max_value=1000000,
                step=1000,
                value=0,
            )
        elif scenario_type == ScenarioType.EXPENSE_CUT:
            amount = st.number_input(
                "Monthly variable expense reduction (₹)",
                min_value=0,
                step=500,
                value=3000,
            )
        elif scenario_type == ScenarioType.NEW_SUBSCRIPTION:
            amount = st.number_input(
                "New subscription cost (₹/month)",
                min_value=0,
                step=100,
                value=500,
            )
        else:
            amount = st.number_input(
                "Purchase amount / EMI principal (₹)",
                min_value=0,
                step=1000,
                value=20000,
            )

        rate = Decimal("0")
        tenure = None
        if scenario_type in (
            ScenarioType.ONE_TIME_PURCHASE,
            ScenarioType.NEW_EMI,
        ):
            finance_columns = st.columns(2)
            rate = Decimal(
                str(
                    finance_columns[0].number_input(
                        "Annual installment rate (%)",
                        min_value=0.0,
                        max_value=100.0,
                        step=0.5,
                        value=18.0,
                    )
                )
            )
            tenure = finance_columns[1].number_input(
                "Installment tenure (months)",
                min_value=1,
                max_value=360,
                step=1,
                value=12,
            )
        delay_months = st.number_input(
            "Delay by full months",
            min_value=0,
            max_value=23,
            step=1,
            value=3,
        )
        horizon_months = st.slider(
            "Projection horizon (months)",
            min_value=12,
            max_value=24,
            value=12,
        )
        include_what_ifs = st.checkbox("Include income −10% and expenses +10% what-ifs")
        submitted = st.form_submit_button("Simulate", type="primary")

    if submitted:
        try:
            scenario = Scenario(
                scenario_type=scenario_type,
                amount=Decimal(str(amount)),
                annual_rate_percent=(
                    rate
                    if scenario_type
                    in (ScenarioType.ONE_TIME_PURCHASE, ScenarioType.NEW_EMI)
                    else None
                ),
                tenure_months=int(tenure) if tenure is not None else None,
                delay_months=int(delay_months),
                include_what_ifs=include_what_ifs,
            )
        except ValueError as error:
            st.error(str(error))
            return
        results = simulate_scenario(profile, scenario, int(horizon_months))
        scenario_id = repository.save_scenario(profile_id, scenario)
        run_ids = [
            repository.save_scenario_result(scenario_id, result) for result in results
        ]
        st.session_state["latest_simulation"] = {
            "profile_id": profile_id,
            "scenario_id": scenario_id,
            "run_ids": run_ids,
            "results": results,
            "scenario": scenario,
        }
        st.success("Calculated results saved.")

    latest = st.session_state.get("latest_simulation")
    if latest is None or latest["profile_id"] != profile_id:
        st.caption("Enter a decision above to see its cash-flow scenarios.")
        return

    results = tuple(latest["results"])
    st.subheader("Scenario outcomes")
    st.dataframe(_result_table(results), hide_index=True, width="stretch")

    balances = pd.DataFrame(
        [
            {
                "Month": item.month,
                "Liquid balance (₹)": float(item.closing_balance),
                "Variant": result.variant.replace("_", " ").title(),
            }
            for result in results
            for item in result.months
        ]
    )
    figure = px.line(
        balances,
        x="Month",
        y="Liquid balance (₹)",
        color="Variant",
        markers=True,
    )
    figure.add_hline(y=0, line_dash="dash", line_color="red")
    st.plotly_chart(figure, width="stretch")

    with st.expander("Plain-language explanation (optional)"):
        st.caption(
            "The explanation describes the Python-calculated results; it cannot "
            "change any figures."
        )
        if os.environ.get("USE_FAKE_LLM", "true").strip().lower() == "true":
            st.info("No-cost demo mode is enabled; no external AI API is called.")
        else:
            st.warning(
                "When live mode is enabled, profile and scenario figures are "
                "sent to Anthropic. Use synthetic/demo values only."
            )
        if st.button(
            "Explain calculated results",
            key=f"explain-{latest['scenario_id']}",
        ):
            outcome = get_explanation_service().explain(
                profile,
                results,
                scenario=latest["scenario"],
            )
            st.session_state["latest_explanation"] = {
                "scenario_id": latest["scenario_id"],
                "outcome": outcome,
            }
        explanation = st.session_state.get("latest_explanation")
        if (
            explanation is not None
            and explanation["scenario_id"] == latest["scenario_id"]
        ):
            render_explanation(explanation["outcome"])


if __name__ == "__main__":
    main()
