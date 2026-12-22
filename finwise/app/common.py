"""Shared formatting and safety UI for result pages."""

from decimal import Decimal

import streamlit as st

from finwise.ai.models import ExplanationOutcome
from finwise.core.models import FinancialProfile
from finwise.data.repository import FinanceRepository

DISCLAIMER = (
    "Educational financial-literacy information only — not financial, "
    "investment, tax, or legal advice. You make the final decision."
)
ASSUMPTIONS = (
    "Projection assumes the profile's monthly income and expenses stay constant, "
    "unless a selected scenario changes them. It excludes taxes, inflation, "
    "investment returns, and unentered costs. Results are estimates from the "
    "inputs shown, not predictions."
)


def render_safety_notice() -> None:
    st.info(DISCLAIMER)
    st.caption(f"Assumptions: {ASSUMPTIONS}")


def format_inr(amount: Decimal) -> str:
    return f"₹{amount:,.2f}"


def active_profile(
    repository: FinanceRepository,
) -> tuple[int, FinancialProfile] | None:
    profile_id = selected_profile_id()
    if profile_id is None:
        st.warning("Choose or create a profile to continue.")
        return None
    profile = repository.get_profile(profile_id)
    if profile is None:
        st.warning("The selected profile is no longer available.")
        return None
    return profile_id, profile


def render_explanation(outcome: ExplanationOutcome) -> None:
    if outcome.status == "fallback":
        st.warning(
            "AI explanation unavailable; the deterministic results are unchanged."
        )
        if outcome.detail:
            st.caption(outcome.detail)
    elif outcome.status == "refused":
        st.warning("This request is outside the app's financial-literacy scope.")

    st.write(outcome.response.summary)
    if outcome.response.risks:
        st.markdown("**Key risks to review**")
        for risk in outcome.response.risks:
            st.write(f"- {risk}")
    if outcome.response.considerations:
        st.markdown("**Questions to consider**")
        for question in outcome.response.considerations:
            st.write(f"- {question}")
    if outcome.response.glossary:
        st.markdown("**Glossary**")
        for term in outcome.response.glossary:
            st.write(f"**{term.term}:** {term.explanation}")
    st.caption(outcome.response.disclaimer)


def selected_profile_id() -> int | None:
    value = st.session_state.get("active_profile_id")
    return int(value) if value is not None else None
