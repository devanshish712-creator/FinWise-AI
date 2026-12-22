"""FinWise AI Streamlit application entry point."""

from pathlib import Path

import streamlit as st

from finwise.app.runtime import ensure_synthetic_profiles, get_repository


def main() -> None:
    st.set_page_config(
        page_title="FinWise AI",
        page_icon="₹",
        layout="wide",
    )
    repository = get_repository()

    if not st.session_state.get("authenticated_user_id"):
        st.title("Welcome to FinWise AI")
        st.caption("Create an account, then log in to use the application.")
        create_tab, login_tab = st.tabs(["Create account", "Log in"])

        with create_tab:
            with st.form("create_account_form"):
                display_name = st.text_input("Display name")
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                confirm_password = st.text_input(
                    "Confirm password",
                    type="password",
                )
                submitted = st.form_submit_button(
                    "Create account",
                    type="primary",
                )
            if submitted:
                if password != confirm_password:
                    st.error("Passwords do not match.")
                else:
                    try:
                        repository.create_user(
                            username,
                            password,
                            display_name,
                        )
                    except ValueError as error:
                        st.error(str(error))
                    else:
                        st.success(
                            "Account created. You can now log in."
                        )

        with login_tab:
            with st.form("login_form"):
                username = st.text_input("Username", key="login_username")
                password = st.text_input(
                    "Password",
                    type="password",
                    key="login_password",
                )
                submitted = st.form_submit_button("Log in", type="primary")
            if submitted:
                account = repository.authenticate_user(username, password)
                if account is None:
                    st.error("Invalid username or password.")
                else:
                    user_id, display_name = account
                    st.session_state["authenticated_user_id"] = user_id
                    st.session_state["authenticated_display_name"] = display_name
                    st.session_state.pop("pending_profile_id", None)
                    st.rerun()
        return

    ensure_synthetic_profiles(repository)
    profiles = repository.list_profiles()
    profile_ids = [profile.id for profile in profiles]
    profile_names = {profile.id: profile.display_name for profile in profiles}

    pending_profile_id = st.session_state.pop("pending_profile_id", None)
    if pending_profile_id in profile_ids:
        st.session_state["active_profile_id"] = pending_profile_id
    if st.session_state.get("active_profile_id") not in profile_ids:
        st.session_state["active_profile_id"] = profile_ids[0] if profile_ids else None

    st.sidebar.caption(
        f"Signed in as {st.session_state['authenticated_display_name']}"
    )
    if st.sidebar.button("Log out"):
        for key in (
            "authenticated_user_id",
            "authenticated_display_name",
            "active_profile_id",
            "pending_profile_id",
        ):
            st.session_state.pop(key, None)
        st.rerun()
    st.sidebar.selectbox(
        "Active profile",
        options=profile_ids,
        format_func=lambda profile_id: profile_names[profile_id],
        key="active_profile_id",
    )
    st.sidebar.caption("Demo profiles and history are synthetic.")
    pages_directory = Path(__file__).parent / "pages"
    page = st.navigation(
        [
            st.Page(pages_directory / "profile.py", title="Profile", icon="👤"),
            st.Page(pages_directory / "dashboard.py", title="Dashboard", icon="📊"),
            st.Page(pages_directory / "simulator.py", title="Simulator", icon="🧪"),
            st.Page(pages_directory / "comparison.py", title="Compare", icon="⚖️"),
            st.Page(pages_directory / "learn.py", title="Learn", icon="📚"),
        ]
    )
    page.run()


if __name__ == "__main__":
    main()
