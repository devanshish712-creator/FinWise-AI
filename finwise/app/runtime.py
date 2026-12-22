"""Shared Streamlit runtime setup and profile selection helpers."""

import os

import streamlit as st

from finwise.ai.explainer import ExplanationService
from finwise.ai.provider import (
    MAX_OUTPUT_TOKENS,
    AnthropicProvider,
    BudgetedProvider,
    FakeProvider,
    ProviderConfigurationError,
    ProviderResponse,
    TextProvider,
)
from finwise.data.database import Database
from finwise.data.repository import FinanceRepository
from finwise.data.synthetic_generator import generate_personas


class _UnavailableProvider:
    def __init__(self, error: ProviderConfigurationError) -> None:
        self._error = error

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        timeout_seconds: float,
    ) -> ProviderResponse:
        del system_prompt, user_prompt, timeout_seconds
        raise self._error


def _positive_float_setting(name: str, default: float | None = None) -> float:
    raw_value = os.environ.get(name)
    if raw_value is None and default is not None:
        return default
    try:
        value = float(raw_value) if raw_value is not None else 0.0
    except ValueError as error:
        raise ProviderConfigurationError(
            f"{name} must be a positive number."
        ) from error
    if value <= 0:
        raise ProviderConfigurationError(f"{name} must be a positive number.")
    return value


def _positive_int_setting(name: str, default: int) -> int:
    raw_value = os.environ.get(name)
    try:
        value = int(raw_value) if raw_value is not None else default
    except ValueError as error:
        raise ProviderConfigurationError(
            f"{name} must be a positive integer."
        ) from error
    if value < 1:
        raise ProviderConfigurationError(f"{name} must be a positive integer.")
    return value


def _configured_provider() -> TextProvider:
    fake_mode = os.environ.get("USE_FAKE_LLM", "true").strip().lower()
    if fake_mode == "true":
        return FakeProvider()
    if fake_mode != "false":
        return _UnavailableProvider(
            ProviderConfigurationError("USE_FAKE_LLM must be set to true or false.")
        )
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return _UnavailableProvider(
            ProviderConfigurationError(
                "Set ANTHROPIC_API_KEY to enable Claude explanations."
            )
        )
    if not os.environ.get("ANTHROPIC_MODEL"):
        return _UnavailableProvider(
            ProviderConfigurationError(
                "Set ANTHROPIC_MODEL to enable Claude explanations."
            )
        )

    try:
        return BudgetedProvider(
            AnthropicProvider(max_tokens=MAX_OUTPUT_TOKENS),
            input_usd_per_million_tokens=_positive_float_setting(
                "FINWISE_LLM_INPUT_USD_PER_MILLION_TOKENS"
            ),
            output_usd_per_million_tokens=_positive_float_setting(
                "FINWISE_LLM_OUTPUT_USD_PER_MILLION_TOKENS"
            ),
            daily_spend_cap_usd=_positive_float_setting(
                "FINWISE_LLM_DAILY_SPEND_CAP_USD", default=0.25
            ),
            requests_per_minute=_positive_int_setting(
                "FINWISE_LLM_REQUESTS_PER_MINUTE", default=5
            ),
            daily_request_limit=_positive_int_setting(
                "FINWISE_LLM_DAILY_REQUEST_LIMIT", default=25
            ),
        )
    except ProviderConfigurationError as error:
        return _UnavailableProvider(error)
    except ValueError:
        return _UnavailableProvider(
            ProviderConfigurationError(
                "LLM budget settings must be finite positive values."
            )
        )


@st.cache_resource
def get_repository() -> FinanceRepository:
    database = Database(os.environ.get("FINWISE_DATABASE_URL", "sqlite:///finwise.db"))
    database.create_schema()
    return FinanceRepository(database)


@st.cache_resource
def get_explanation_service() -> ExplanationService:
    return ExplanationService(_configured_provider())


def ensure_synthetic_profiles(repository: FinanceRepository) -> None:
    """Seed the local demo with synthetic personas when the database is empty."""
    if repository.list_profiles():
        return
    for persona in generate_personas():
        repository.save_profile(
            profile=persona.profile,
            display_name=persona.display_name,
            persona_type=persona.persona_type,
            synthetic_gender=persona.synthetic_gender,
            city_type=persona.city_type,
            history=persona.history,
        )


def selected_profile_id() -> int | None:
    value = st.session_state.get("active_profile_id")
    return int(value) if value is not None else None
