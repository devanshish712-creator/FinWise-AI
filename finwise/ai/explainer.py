"""Build Python-calculated context and validate provider explanations."""

import json
from collections.abc import Sequence
from decimal import Decimal
from math import isfinite

from pydantic import ValidationError

from finwise.ai.constants import DISCLAIMER
from finwise.ai.guardrails import (
    is_out_of_scope_request,
    validate_explanation,
)
from finwise.ai.models import ExplanationOutcome, ExplanationResponse, GlossaryTerm
from finwise.ai.prompts import PROMPT_VERSION, SYSTEM_PROMPT, build_user_prompt
from finwise.ai.provider import ProviderError, TextProvider
from finwise.core.metrics import calculate_metrics
from finwise.core.models import FinancialProfile, Scenario
from finwise.core.simulation import ScenarioResult

FALLBACK_SUMMARY = (
    "I couldn't generate an AI explanation right now. The deterministic "
    "calculation remains unchanged; review the calculated results and "
    "assumptions shown in the app."
)

REFUSAL_SUMMARY = (
    "I can't provide specific investment, product, tax, or legal advice. "
    "I can explain general financial concepts and summarize the supplied "
    "calculated scenarios."
)

DEFAULT_PROVIDER_TIMEOUT_SECONDS = 20.0


class ExplanationService:
    """Orchestrates provider calls without allowing model output to change math."""

    def __init__(
        self,
        provider: TextProvider,
        timeout_seconds: float = DEFAULT_PROVIDER_TIMEOUT_SECONDS,
    ) -> None:
        if not isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be finite and greater than zero")
        self._provider = provider
        self._timeout_seconds = timeout_seconds

    def explain(
        self,
        profile: FinancialProfile,
        results: Sequence[ScenarioResult] = (),
        question: str | None = None,
        scenario: Scenario | None = None,
    ) -> ExplanationOutcome:
        context_json = build_context_json(profile, results, question, scenario)
        if question and is_out_of_scope_request(question):
            return ExplanationOutcome(
                response=_refusal_response(),
                status="refused",
                detail="Request is outside the financial-literacy scope.",
            )

        user_prompt = build_user_prompt(
            context_json,
            json.dumps(
                ExplanationResponse.model_json_schema(),
                ensure_ascii=False,
                separators=(",", ":"),
            ),
        )
        try:
            raw_response = self._provider.generate(
                SYSTEM_PROMPT,
                user_prompt,
                timeout_seconds=self._timeout_seconds,
            )
        except ProviderError as error:
            return _fallback_outcome(str(error))

        try:
            response = ExplanationResponse.model_validate_json(raw_response.text)
        except ValidationError:
            return _fallback_outcome(
                "The provider response did not match the required JSON schema."
            )

        response = response.model_copy(update={"disclaimer": DISCLAIMER})
        issues = validate_explanation(response, context_json)
        if issues:
            return _fallback_outcome("; ".join(issues))
        return ExplanationOutcome(response=response, status="ok")


def build_context_json(
    profile: FinancialProfile,
    results: Sequence[ScenarioResult] = (),
    question: str | None = None,
    scenario: Scenario | None = None,
) -> str:
    """Serialize only profile facts and already-computed scenario results."""
    metrics = calculate_metrics(profile)
    context = {
        "prompt_version": PROMPT_VERSION,
        "currency": "INR",
        "profile": {
            "monthly_income_inr": _money(metrics.monthly_income),
            "monthly_expenses_inr": _money(metrics.monthly_expenses),
            "monthly_commitments_inr": _money(metrics.monthly_commitments),
            "current_liquid_savings_inr": _money(profile.current_savings),
            "savings_rate_percent": _percentage(metrics.savings_rate),
            "savings_rate_display_percent": _percentage(metrics.savings_rate, places=1),
            "expense_to_income_percent": _percentage(metrics.expense_to_income_ratio),
            "expense_to_income_display_percent": _percentage(
                metrics.expense_to_income_ratio, places=1
            ),
            "emi_to_income_percent": _percentage(metrics.emi_to_income_ratio),
            "emi_to_income_display_percent": _percentage(
                metrics.emi_to_income_ratio, places=1
            ),
            "emi_warning_threshold_percent": "40",
            "emergency_fund_months": (
                str(metrics.emergency_fund_months)
                if metrics.emergency_fund_months is not None
                else None
            ),
            "emergency_fund_display_months": (
                f"{metrics.emergency_fund_months:.1f}"
                if metrics.emergency_fund_months is not None
                else None
            ),
            "goals": [
                {
                    "name": goal.name,
                    "target_inr": _money(goal.target_amount),
                    "current_inr": _money(goal.current_amount),
                    "monthly_contribution_inr": _money(goal.monthly_contribution),
                    "deadline_month": goal.deadline_month,
                }
                for goal in profile.goals
            ],
        },
        "proposal": (
            {
                "type": scenario.scenario_type.value,
                "amount_inr_or_monthly_change": _money(scenario.amount),
                "annual_rate_percent": (
                    f"{scenario.annual_rate_percent:.2f}"
                    if scenario.annual_rate_percent is not None
                    else None
                ),
                "tenure_months": scenario.tenure_months,
                "delay_months": scenario.delay_months,
                "include_what_ifs": scenario.include_what_ifs,
            }
            if scenario is not None
            else None
        ),
        "calculated_results": [
            {
                "variant": result.variant,
                "first_negative_balance_month": (result.first_negative_balance_month),
                "minimum_balance_inr": _money(result.minimum_balance),
                "total_interest_paid_inr": _money(result.total_interest_paid),
                "goal_delays": [
                    {
                        "goal_name": delay.goal_name,
                        "planned_completion_month": (delay.planned_completion_month),
                        "actual_completion_month": delay.actual_completion_month,
                        "delay_months": delay.delay_months,
                    }
                    for delay in result.goal_delays
                ],
                "monthly_balances": [
                    {
                        "month": month.month,
                        "closing_balance_inr": _money(month.closing_balance),
                        "income_inr": _money(month.income),
                        "living_expenses_inr": _money(month.living_expenses),
                        "commitment_payments_inr": _money(month.commitment_payments),
                        "decision_outflow_inr": _money(month.decision_outflow),
                        "goal_contributions_inr": _money(month.goal_contributions),
                    }
                    for month in result.months
                ],
            }
            for result in results
        ],
        "question": question,
        "assumptions": [
            "Monthly income and expenses stay constant unless a scenario changes them.",
            "Taxes, inflation, investment returns, and unentered costs are excluded.",
            "The supplied figures are deterministic calculations, not predictions.",
        ],
    }
    return json.dumps(context, ensure_ascii=False, separators=(",", ":"))


def _money(value: Decimal) -> str:
    return f"{value:.2f}"


def _percentage(value: Decimal | None, places: int = 2) -> str | None:
    return f"{value * Decimal('100'):.{places}f}" if value is not None else None


def _fallback_outcome(detail: str) -> ExplanationOutcome:
    return ExplanationOutcome(
        response=ExplanationResponse(
            summary=FALLBACK_SUMMARY,
            risks=[],
            considerations=[
                "You can use the deterministic tables and charts "
                "without an AI explanation."
            ],
            glossary=_educational_glossary(),
            disclaimer=DISCLAIMER,
        ),
        status="fallback",
        detail=detail,
    )


def _refusal_response() -> ExplanationResponse:
    return ExplanationResponse(
        summary=REFUSAL_SUMMARY,
        risks=[],
        considerations=[
            "You can ask for a general explanation of financial-literacy terms."
        ],
        glossary=_educational_glossary(),
        disclaimer=DISCLAIMER,
    )


def _educational_glossary() -> list[GlossaryTerm]:
    return [
        GlossaryTerm(
            term="EMI",
            explanation=(
                "A fixed periodic loan payment that includes principal and interest."
            ),
        ),
        GlossaryTerm(
            term="Emergency fund",
            explanation="Accessible savings set aside for unexpected expenses.",
        ),
        GlossaryTerm(
            term="Opportunity cost",
            explanation="The value of the next-best use of money or time.",
        ),
    ]
