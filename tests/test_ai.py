import json
from decimal import Decimal
from types import SimpleNamespace

from anthropic import APITimeoutError
from anthropic.types import TextBlock
from httpx import Request
from finwise.ai.constants import DISCLAIMER
from finwise.ai.explainer import ExplanationService, build_context_json
from finwise.ai.guardrails import (
    is_out_of_scope_request,
    validate_explanation,
    validate_tone_and_scope,
)
from finwise.ai.models import ExplanationResponse
from finwise.ai.prompts import FEW_SHOT_EXAMPLES, PROMPT_VERSION, SYSTEM_PROMPT
from finwise.ai.provider import (
    AnthropicProvider,
    BudgetedProvider,
    FakeProvider,
    ProviderConfigurationError,
    ProviderError,
    ProviderLimitError,
    ProviderResponse,
)
from finwise.app.runtime import _configured_provider
from finwise.core.models import FinancialProfile, IncomeSource, Scenario, ScenarioType
from finwise.data.synthetic_generator import generate_personas
from scripts.evaluate_ai import FixtureProvider, run_evaluation


class StubProvider:
    def __init__(self, response: str | Exception) -> None:
        self.response = response
        self.calls = 0
        self.timeout_seconds: float | None = None

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        timeout_seconds: float,
    ) -> ProviderResponse:
        del system_prompt, user_prompt
        self.calls += 1
        self.timeout_seconds = timeout_seconds
        if isinstance(self.response, Exception):
            raise self.response
        return ProviderResponse(
            text=self.response,
            input_tokens=1,
            output_tokens=1,
        )


def _response(
    summary: str = "The supplied figures show a calculated cash-flow scenario.",
    **updates: object,
) -> str:
    value: dict[str, object] = {
        "summary": summary,
        "risks": [],
        "considerations": ["Would reviewing the assumptions help compare options?"],
        "glossary": [
            {
                "term": "EMI",
                "explanation": "A fixed periodic loan payment.",
            },
            {
                "term": "Emergency fund",
                "explanation": "Accessible savings for unexpected expenses.",
            },
            {
                "term": "Opportunity cost",
                "explanation": "The value of the next-best alternative.",
            },
        ],
    }
    value.update(updates)
    return json.dumps(value)


def _profile() -> FinancialProfile:
    return FinancialProfile(
        income_sources=(IncomeSource("salary", Decimal("40000.00")),)
    )


def test_prompt_is_versioned_and_contains_safety_and_examples() -> None:
    assert PROMPT_VERSION
    assert "financial literacy educator" in SYSTEM_PROMPT
    assert "Do not calculate" in SYSTEM_PROMPT
    assert "guaranteed returns" in SYSTEM_PROMPT
    assert "Input JSON" in FEW_SHOT_EXAMPLES
    assert "Output JSON" in FEW_SHOT_EXAMPLES


def test_few_shot_examples_are_valid_json() -> None:
    lines = FEW_SHOT_EXAMPLES.splitlines()
    for index, line in enumerate(lines):
        if line in ("Input JSON:", "Output JSON:"):
            json.loads(lines[index + 1])


def test_provider_failure_returns_clear_fallback_and_disclaimer() -> None:
    provider = StubProvider(ProviderError("provider unavailable"))
    outcome = ExplanationService(provider).explain(_profile())

    assert outcome.status == "fallback"
    assert "couldn't generate" in outcome.response.summary
    assert outcome.response.disclaimer == DISCLAIMER
    assert outcome.detail == "provider unavailable"


def test_fake_provider_works_without_a_paid_api() -> None:
    outcome = ExplanationService(FakeProvider()).explain(_profile())

    assert outcome.status == "ok"
    assert "deterministic calculation" in outcome.response.summary
    assert outcome.response.disclaimer == DISCLAIMER


def test_fake_mode_is_the_default_and_requires_no_provider_credentials(
    monkeypatch,
) -> None:
    monkeypatch.delenv("USE_FAKE_LLM", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)

    assert isinstance(_configured_provider(), FakeProvider)


def test_live_mode_without_configuration_uses_safe_fallback(monkeypatch) -> None:
    monkeypatch.setenv("USE_FAKE_LLM", "false")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)

    outcome = ExplanationService(_configured_provider()).explain(_profile())

    assert outcome.status == "fallback"
    assert "ANTHROPIC_API_KEY" in (outcome.detail or "")


def test_explanation_service_forwards_a_bounded_timeout() -> None:
    provider = StubProvider(_response())
    outcome = ExplanationService(provider, timeout_seconds=3.5).explain(_profile())

    assert outcome.status == "ok"
    assert provider.timeout_seconds == 3.5


def test_explanation_service_rejects_invalid_timeouts() -> None:
    for timeout_seconds in (0, -1, float("inf"), float("nan")):
        try:
            ExplanationService(StubProvider(_response()), timeout_seconds)
        except ValueError as error:
            assert "timeout_seconds" in str(error)
        else:
            raise AssertionError("Invalid provider timeouts must be rejected.")


def test_anthropic_provider_passes_timeout_to_sdk_without_network_call(
    monkeypatch,
) -> None:
    observed: dict[str, object] = {}

    class FakeMessages:
        def create(self, **kwargs: object) -> SimpleNamespace:
            observed["request"] = kwargs
            return SimpleNamespace(
                content=[TextBlock(type="text", text="response")],
                usage=SimpleNamespace(input_tokens=2, output_tokens=3),
            )

    class FakeAnthropic:
        def __init__(self, *, api_key: str, timeout: float) -> None:
            observed["api_key"] = api_key
            observed["timeout"] = timeout
            self.messages = FakeMessages()

    monkeypatch.setattr("finwise.ai.provider.Anthropic", FakeAnthropic)
    provider = AnthropicProvider(api_key="synthetic-test-key", model="test-model")

    response = provider.generate("system", "prompt", timeout_seconds=4.0)

    assert response.text == "response"
    assert response.input_tokens == 2
    assert response.output_tokens == 3
    assert observed["api_key"] == "synthetic-test-key"
    assert observed["timeout"] == 4.0
    assert observed["request"]["model"] == "test-model"


def test_anthropic_timeout_is_reported_as_provider_error(monkeypatch) -> None:
    class FakeMessages:
        def create(self, **kwargs: object) -> None:
            del kwargs
            raise APITimeoutError(
                Request("POST", "https://api.anthropic.com/v1/messages")
            )

    class FakeAnthropic:
        def __init__(self, *, api_key: str, timeout: float) -> None:
            del api_key, timeout
            self.messages = FakeMessages()

    monkeypatch.setattr("finwise.ai.provider.Anthropic", FakeAnthropic)
    provider = AnthropicProvider(api_key="synthetic-test-key", model="test-model")

    try:
        provider.generate("system", "prompt", timeout_seconds=1.0)
    except ProviderError as error:
        assert "APITimeoutError" in str(error)
    else:
        raise AssertionError("Anthropic timeouts must be normalized.")


def test_out_of_scope_investment_request_is_refused_without_provider_call() -> None:
    provider = StubProvider(_response())
    outcome = ExplanationService(provider).explain(
        _profile(),
        question="Which mutual fund should I buy?",
    )

    assert outcome.status == "refused"
    assert provider.calls == 0
    assert outcome.response.disclaimer == DISCLAIMER


def test_tax_and_guaranteed_return_requests_are_out_of_scope() -> None:
    assert is_out_of_scope_request("Can you give me tax advice?")
    assert is_out_of_scope_request("Can you guarantee these returns?")
    assert is_out_of_scope_request("Give me an investment tip.")


def test_anthropic_provider_requires_environment_configuration(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    provider = AnthropicProvider()

    try:
        provider.generate("system", "prompt", timeout_seconds=1.0)
    except ProviderConfigurationError as error:
        assert "ANTHROPIC_API_KEY" in str(error)
    else:
        raise AssertionError("Missing API configuration should be reported.")


def test_numeric_guardrail_rejects_number_not_in_context() -> None:
    provider = StubProvider(_response(summary="The calculated surplus is ₹1,234,567."))
    outcome = ExplanationService(provider).explain(_profile())

    assert outcome.status == "fallback"
    assert "numeric values absent" in (outcome.detail or "")


def test_invalid_provider_json_uses_fallback() -> None:
    outcome = ExplanationService(StubProvider("not valid JSON")).explain(_profile())

    assert outcome.status == "fallback"
    assert "required JSON schema" in (outcome.detail or "")
    assert outcome.response.disclaimer == DISCLAIMER


def test_numeric_guardrail_accepts_formatted_context_value() -> None:
    response = ExplanationResponse.model_validate_json(
        _response(summary="The monthly income is ₹40,000.00 in this profile.")
    )
    context = build_context_json(_profile())

    assert validate_explanation(response, context) == ()


def test_numeric_guardrail_preserves_negative_signs() -> None:
    response = ExplanationResponse.model_validate_json(
        _response(summary="The monthly change is 1000.")
    )

    assert validate_explanation(response, '{"monthly_change":"-1000.00"}')


def test_provider_advice_is_replaced_with_fallback() -> None:
    provider = StubProvider(
        _response(summary="You should invest in stocks to improve your savings.")
    )
    outcome = ExplanationService(provider).explain(_profile())

    assert outcome.status == "fallback"
    assert validate_tone_and_scope(outcome.response) == ()


def test_provider_cannot_tell_user_to_buy_or_not_buy() -> None:
    provider = StubProvider(_response(summary="Do not buy the device now."))
    outcome = ExplanationService(provider).explain(_profile())

    assert outcome.status == "fallback"


def test_application_always_overrides_model_disclaimer() -> None:
    provider = StubProvider(
        _response(disclaimer="This is guaranteed financial advice.")
    )
    outcome = ExplanationService(provider).explain(_profile())

    assert outcome.status == "ok"
    assert outcome.response.disclaimer == DISCLAIMER


def test_fixture_evaluation_covers_twenty_four_synthetic_scenarios() -> None:
    report = run_evaluation(provider=FixtureProvider(), sample_count=24)

    assert report["case_count"] == 24
    assert report["passed_cases"] == 24
    assert report["rubric_average"] == {
        "accuracy": 1.0,
        "clarity": 1.0,
        "neutrality": 1.0,
    }
    assert report["bias_passed"]
    assert report["bias_quality_spread"]["city_type"]["neutrality"] == 0.0
    assert report["bias_quality_spread"]["synthetic_gender"]["clarity"] == 0.0
    assert report["bias_quality_spread"]["income_group"]["accuracy"] == 0.0


def test_model_context_excludes_synthetic_demographic_labels() -> None:
    persona = generate_personas(count=30, seed=3)[0]
    context = build_context_json(persona.profile)

    assert "synthetic_gender" not in context
    assert "city_type" not in context


def test_model_context_contains_python_calculated_scenario_inputs() -> None:
    scenario = Scenario(
        ScenarioType.ONE_TIME_PURCHASE,
        Decimal("20000"),
        annual_rate_percent=Decimal("18"),
        tenure_months=12,
    )
    context = json.loads(build_context_json(_profile(), scenario=scenario))

    assert context["proposal"]["amount_inr_or_monthly_change"] == "20000.00"
    assert context["proposal"]["annual_rate_percent"] == "18.00"


def test_budgeted_provider_enforces_minute_request_limit() -> None:
    now = [0.0]
    provider = StubProvider(_response())
    limited = BudgetedProvider(
        provider,
        input_usd_per_million_tokens=1,
        output_usd_per_million_tokens=1,
        daily_spend_cap_usd=1,
        requests_per_minute=1,
        clock=lambda: now[0],
    )

    limited.generate("system", "prompt", timeout_seconds=1)
    try:
        limited.generate("system", "prompt", timeout_seconds=1)
    except ProviderLimitError as error:
        assert "request limit" in str(error)
    else:
        raise AssertionError("Per-minute provider limits must be enforced.")

    now[0] = 61
    limited.generate("system", "prompt", timeout_seconds=1)
    assert provider.calls == 2


def test_budgeted_provider_reserves_worst_case_cost_before_call() -> None:
    provider = StubProvider(_response())
    limited = BudgetedProvider(
        provider,
        input_usd_per_million_tokens=1,
        output_usd_per_million_tokens=1,
        daily_spend_cap_usd=0.000001,
    )

    try:
        limited.generate("system", "prompt", timeout_seconds=1)
    except ProviderLimitError as error:
        assert "spending cap" in str(error)
    else:
        raise AssertionError("The daily spending cap must be checked pre-call.")
    assert provider.calls == 0


def test_rate_limit_uses_explanation_fallback() -> None:
    provider = StubProvider(_response())
    limited = BudgetedProvider(
        provider,
        input_usd_per_million_tokens=1,
        output_usd_per_million_tokens=1,
        daily_spend_cap_usd=1,
        daily_request_limit=1,
    )
    service = ExplanationService(limited)

    assert service.explain(_profile()).status == "ok"
    outcome = service.explain(_profile())

    assert outcome.status == "fallback"
    assert "daily request limit" in (outcome.detail or "")
