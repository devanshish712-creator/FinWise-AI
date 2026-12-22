"""Financial-literacy Q&A grounded in the selected profile."""

import os

import streamlit as st

from finwise.app.common import (
    active_profile,
    render_explanation,
    render_safety_notice,
)
from finwise.app.runtime import get_explanation_service, get_repository


def main() -> None:
    st.title("Learn")
    render_safety_notice()
    current = active_profile(get_repository())
    if current is None:
        return
    profile_id, profile = current
    st.caption(
        "Ask about financial concepts or the profile context. The app does not "
        "provide personalized investment, tax, or legal advice."
    )
    if os.environ.get("USE_FAKE_LLM", "true").strip().lower() == "true":
        st.info("No-cost demo mode is enabled; no external AI API is called.")
    else:
        st.warning(
            "Your question and selected profile figures may be sent to "
            "Anthropic. Use synthetic/demo values only."
        )

    history_key = f"financial_literacy_chat_{profile_id}"
    history = st.session_state.setdefault(history_key, [])
    for message in history:
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.write(message["content"])
            else:
                render_explanation(message["content"])

    question = st.chat_input("Ask a financial-literacy question")
    if question:
        history.append({"role": "user", "content": question})
        outcome = get_explanation_service().explain(
            profile,
            question=question,
        )
        history.append({"role": "assistant", "content": outcome})
        st.rerun()


if __name__ == "__main__":
    main()
