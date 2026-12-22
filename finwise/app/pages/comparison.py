"""Side-by-side comparison of up to four saved scenario runs."""

import pandas as pd
import plotly.express as px
import streamlit as st

from finwise.app.common import active_profile, format_inr, render_safety_notice
from finwise.app.runtime import get_repository
from finwise.core.simulation import ScenarioResult
from finwise.data.repository import ScenarioRunSummary


def _run_label(run: ScenarioRunSummary) -> str:
    amount = format_inr(run.amount)
    return (
        f"#{run.id} · {run.scenario_type.replace('_', ' ').title()} · "
        f"{run.variant.replace('_', ' ').title()} · {amount}"
    )


def _tradeoffs(result: ScenarioResult) -> str:
    observations = []
    if result.first_negative_balance_month is None:
        observations.append("No negative balance in this horizon")
    else:
        observations.append(
            f"Negative balance first appears in month "
            f"{result.first_negative_balance_month}"
        )
    if result.total_interest_paid > 0:
        observations.append(
            f"Loan interest over term: {format_inr(result.total_interest_paid)}"
        )
    delayed_goals = [
        item
        for item in result.goal_delays
        if item.delay_months is not None and item.delay_months > 0
    ]
    if delayed_goals:
        observations.append(
            "Goal delay: "
            + ", ".join(
                f"{item.goal_name} {item.delay_months} months" for item in delayed_goals
            )
        )
    return "; ".join(observations)


def main() -> None:
    st.title("Scenario comparison")
    render_safety_notice()
    repository = get_repository()
    current = active_profile(repository)
    if current is None:
        return
    profile_id, _ = current
    runs = repository.list_scenario_runs(profile_id)
    if not runs:
        st.caption("Run a simulation first; saved results will appear here.")
        return

    run_by_id = {run.id: run for run in runs}
    selected_ids = st.multiselect(
        "Choose up to four saved scenario variants",
        options=list(run_by_id),
        format_func=lambda run_id: _run_label(run_by_id[run_id]),
        max_selections=4,
    )
    if not selected_ids:
        st.caption("Select one or more variants to compare.")
        return

    selected_runs = [run_by_id[run_id] for run_id in selected_ids]
    results = [(run, repository.get_scenario_result(run.id)) for run in selected_runs]
    valid_results = [(run, result) for run, result in results if result is not None]
    if not valid_results:
        st.warning("No selected result is available.")
        return

    table_rows = []
    chart_rows = []
    for run, result in valid_results:
        assert result is not None
        table_rows.append(
            {
                "Scenario / variant": _run_label(run),
                "Horizon": f"{run.horizon_months} months",
                "Minimum balance": format_inr(result.minimum_balance),
                "First negative month": result.first_negative_balance_month or "None",
                "Loan interest": format_inr(result.total_interest_paid),
                "Neutral trade-offs": _tradeoffs(result),
            }
        )
        chart_rows.extend(
            {
                "Month": month.month,
                "Liquid balance (₹)": float(month.closing_balance),
                "Variant": _run_label(run),
            }
            for month in result.months
        )
    st.dataframe(
        pd.DataFrame(table_rows),
        hide_index=True,
        width="stretch",
    )
    figure = px.line(
        pd.DataFrame(chart_rows),
        x="Month",
        y="Liquid balance (₹)",
        color="Variant",
        markers=True,
    )
    figure.add_hline(y=0, line_dash="dash", line_color="red")
    st.plotly_chart(figure, width="stretch")
    st.caption(
        "Comparisons show calculated trade-offs only; they do not rank options "
        "or recommend a decision."
    )


if __name__ == "__main__":
    main()
